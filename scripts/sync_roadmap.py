"""Mirror issue labels and native blockers into the public OpenGuildKit roadmap."""

import argparse
import json
import re
import subprocess
import sys
import time

PROJECT_ID = "PVT_kwDOFCaULs4BwH1X"
REPOSITORY = "Sandbox-podcast/OpenGuildKit"
PRIORITIES = {"P1", "P2", "P3"}

READ = """
query Roadmap($cursor: String) {
  organization(login: "Sandbox-podcast") {
    projectV2(number: 1) {
      id viewerCanUpdate
      priority: field(name: "Priorité") {
        ... on ProjectV2SingleSelectField { id dataType options { id name } }
      }
      prerequisites: field(name: "Prérequis RFC") {
        ... on ProjectV2Field { id dataType }
      }
      items(first: 50, after: $cursor) {
        pageInfo { endCursor hasNextPage }
        nodes {
          id isArchived
          content {
            __typename
            ... on Issue {
              number
              repository { nameWithOwner visibility }
              labels(first: 100) { totalCount nodes { name } }
              blockedBy(first: 100) { totalCount nodes { number repository { nameWithOwner visibility } } }
            }
          }
          priority: fieldValueByName(name: "Priorité") {
            ... on ProjectV2ItemFieldSingleSelectValue { name }
          }
          prerequisites: fieldValueByName(name: "Prérequis RFC") {
            ... on ProjectV2ItemFieldTextValue { text }
          }
        }
      }
    }
  }
}
"""
UPDATE = """
mutation Update($input: UpdateProjectV2ItemFieldValueInput!) {
  result: updateProjectV2ItemFieldValue(input: $input) { projectV2Item { id } }
}
"""
CLEAR = """
mutation Clear($input: ClearProjectV2ItemFieldValueInput!) {
  result: clearProjectV2ItemFieldValue(input: $input) { projectV2Item { id } }
}
"""


def graphql(query, **variables):
    """Send only structured variables and keep raw GitHub responses out of public logs."""
    request = json.dumps({"query": query, "variables": variables}).encode()
    response = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "graphql", "--input", "-"],
        input=request, capture_output=True, timeout=60, check=False,
    )
    if response.returncode:
        raise RuntimeError("GitHub API request failed. Check connectivity, rate limits and token permissions.")
    result = json.loads(response.stdout)
    if result.get("errors") or not result.get("data"):
        raise RuntimeError("GitHub returned incomplete GraphQL data.")
    return result["data"]


def write(item_id, field_id, value):
    fields = {"projectId": PROJECT_ID, "itemId": item_id, "fieldId": field_id}
    if value is not None:
        fields["value"] = value
    data = graphql(CLEAR if value is None else UPDATE, input=fields)
    if data["result"]["projectV2Item"]["id"] != item_id:
        raise RuntimeError("GitHub did not confirm the requested project item.")


def pages():
    cursor = None
    while True:
        project = graphql(READ, cursor=cursor)["organization"]["projectV2"]
        if not project or project["id"] != PROJECT_ID:
            raise RuntimeError("Cannot access the expected OpenGuildKit project.")
        if not project["viewerCanUpdate"]:
            raise RuntimeError("The token cannot update the organization project.")
        priority = project["priority"] or {}
        prerequisites = project["prerequisites"] or {}
        if priority.get("dataType") != "SINGLE_SELECT" or prerequisites.get("dataType") != "TEXT":
            raise RuntimeError("Expected project fields Priorité and Prérequis RFC are missing or changed.")
        options = {option["name"]: option["id"] for option in priority["options"]}
        if not PRIORITIES.issubset(options):
            raise RuntimeError("Missing P1, P2 or P3 option.")
        yield priority["id"], prerequisites["id"], options, project["items"]["nodes"]
        info = project["items"]["pageInfo"]
        if not info["hasNextPage"]:
            return
        if not info["endCursor"] or info["endCursor"] == cursor:
            raise RuntimeError("Invalid project pagination cursor.")
        cursor = info["endCursor"]


def complete(connection):
    nodes = connection["nodes"]
    if len(nodes) != connection["totalCount"] or not all(nodes):
        raise RuntimeError("Incomplete list of labels or blockers. No fields were written.")
    return nodes


def blockers(links):
    """Keep closed prerequisites. Never disclose a private repository on the public board."""
    refs = []
    for link in links:
        repo = link["repository"]
        if not repo or repo["visibility"] != "PUBLIC":
            return None
        name = repo["nameWithOwner"]
        refs.append(("" if name == REPOSITORY else name, link["number"]))
    return " · ".join(f"{name}#{number}" for name, number in sorted(refs)) or "Aucun"


def changes(item, priority_id, dependencies_id, options, warnings):
    issue = item["content"]
    number = issue["number"]
    labels = {node["name"].upper() for node in complete(issue["labels"])}
    priorities = {name for name in labels if re.fullmatch(r"P[0-9]+", name)}
    if len(priorities) > 1 or not priorities.issubset(PRIORITIES):
        warnings.append(f"#{number} has conflicting or unsupported priorities. Keeping the current priority.")
    else:
        priority = next(iter(priorities), None)
        if (item["priority"] or {}).get("name") != priority:
            value = {"singleSelectOptionId": options[priority]} if priority else None
            yield number, item["id"], priority_id, value

    text = blockers(complete(issue["blockedBy"]))
    if text is None:
        warnings.append("Some prerequisites could not be verified as public. Keeping the current field.")
    elif (item["prerequisites"] or {}).get("text") != text:
        yield number, item["id"], dependencies_id, {"text": text}


def run(apply=False):
    """Read the entire project before the first write. Reruns only repair outstanding differences."""
    fields = {}
    pending = []
    warnings = []
    count = links = unreadable = 0
    for priority_id, dependencies_id, options, items in pages():
        fields.update({priority_id: "priority", dependencies_id: "prerequisites"})
        for item in items:
            if item["isArchived"]:
                continue
            issue = item.get("content")
            if not issue:
                unreadable += 1
                continue
            if issue["__typename"] != "Issue":
                continue
            repo = issue["repository"]
            if repo["nameWithOwner"] != REPOSITORY or repo["visibility"] != "PUBLIC":
                continue
            pending.extend(changes(item, priority_id, dependencies_id, options, warnings))
            count += 1
            links += sum(1 for link in issue["blockedBy"]["nodes"]
                         if link["repository"] and link["repository"]["visibility"] == "PUBLIC")
    if unreadable:
        noun = "item" if unreadable == 1 else "items"
        warnings.append(f"Partial sync. {unreadable} unreadable project {noun}. Check issue read permissions.")
    elif not count:
        raise RuntimeError("No OpenGuildKit issues visible. Check issue read permissions.")
    print(f"{count} {'issue' if count == 1 else 'issues'}, {links} blockers, "
          f"{len(pending)} field changes, {len(warnings)} warnings.")
    for warning in warnings:
        print(warning, file=sys.stderr)
    for index, (number, item_id, field_id, value) in enumerate(pending):
        print(f"#{number} {'update' if apply else 'would update'} {fields[field_id]}")
        if apply:
            if index:
                time.sleep(1)
            write(item_id, field_id, value)
    return int(bool(warnings))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Update the two project fields. Default is read-only.")
    try:
        return run(apply=parser.parse_args().apply)
    except (RuntimeError, subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError) as error:
        print(f"Roadmap sync failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
