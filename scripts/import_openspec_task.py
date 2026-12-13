"""Preview local OpenSpec scenarios and optionally create an OpenGuildKit draft (#737)."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SUPPORTED = {"Requirements", "ADDED Requirements", "MODIFIED Requirements"}
STEP = re.compile(r"^\s*[-*]\s+(?:\*\*)?(GIVEN|WHEN|THEN|AND)(?:\*\*)?\s+(\S.*)$")
HEADING = re.compile(r"^(#{2,6})\s+(\S.*)$")


def _outside_examples(text):
    """Keep source line numbers while skipping fenced Markdown examples."""
    fence = None
    pattern = re.compile(r"^\s*([`]{3,}|~{3,})(.*)$")
    for line_no, line in enumerate(text.splitlines(), 1):
        marker = pattern.fullmatch(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        else:
            yield line_no, line


def scenarios(text):
    section = "Requirements"
    requirement = ""
    scenario = None
    for line_no, line in _outside_examples(text):
        heading = HEADING.fullmatch(line)
        if heading:
            level, title = heading.groups()
            title = title.strip()
            boundary = title.startswith("Scenario:") or (level == "###" and title.startswith("Requirement:"))
            boundary = boundary or (level == "##" and (title == "Requirements" or title.endswith(" Requirements")))
            if scenario and not boundary:
                scenario["unreadable"] = True
                continue
            if scenario:
                yield scenario
                scenario = None
            if title.startswith("Scenario:"):
                scenario = {"line": line_no, "requirement": requirement, "title": title.removeprefix("Scenario:").strip(),
                            "supported": level == "####" and section in SUPPORTED, "steps": [], "unreadable": False}
            elif level == "##":
                section, requirement = title, ""
            elif level == "###":
                requirement = title.removeprefix("Requirement:").strip() if title.startswith("Requirement:") else ""
        elif scenario and line.strip():
            if step := STEP.fullmatch(line):
                scenario["steps"].append(step.groups())
            else:
                scenario["unreadable"] = True
    if scenario:
        yield scenario


def preview(folder):
    digest = hashlib.sha256()
    criteria, clarify = [], []
    sources, excluded = [], []
    for path in sorted(folder.rglob("spec.md")):
        name = path.relative_to(folder).as_posix()
        sources.append(name)
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError):
            resolved = None
        if resolved is None or not resolved.is_relative_to(folder):
            clarify.append({"file": name, "line": 1, "reason": "Source cannot be resolved inside the specification directory"})
            excluded.append(name)
            digest.update(name.encode() + b"\0excluded\0")
            continue
        data = resolved.read_bytes()
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
        found = list(scenarios(data.decode("utf-8-sig")))
        if not found:
            clarify.append({"file": name, "line": 1, "reason": "No structured scenarios"})
        for item in found:
            source = {"file": name, "line": item["line"], "scenario": item["title"]}
            steps = [kind for kind, _ in item["steps"]]
            first_outcome = steps.index("THEN") if "THEN" in steps else 0
            valid_order = any(kind in ("GIVEN", "WHEN") for kind in steps[:first_outcome])
            valid_order = valid_order and all(kind not in ("GIVEN", "WHEN") for kind in steps[first_outcome:])
            description = " ".join(f"{kind} {value.strip()}" for kind, value in item["steps"])
            criterion = f'{item["requirement"]} / {item["title"]}: {description}'
            permitted = item["supported"] and item["title"] and item["requirement"] and not item["unreadable"]
            if not permitted or not valid_order or len(criterion) > 500:
                clarify.append({**source, "reason": "Review the section, headers, steps or length"})
            elif all(row["text"] != criterion for row in criteria):
                criteria.append({"id": f"c{len(criteria) + 1}", **source, "text": criterion})
            else:
                clarify.append({**source, "reason": "Duplicate criterion"})
    return {"source_revision": digest.hexdigest(), "sources": sources, "criteria": criteria, "clarify": clarify,
            "excluded_sources": excluded}


def create(args, plan, parser):
    if args.confirm != plan["source_revision"]:
        parser.error("The confirmation must match the source revision shown by the current preview.")
    if plan["excluded_sources"]:
        parser.error("Restore every excluded specification source inside the directory before importing.")
    if not args.id or not args.goal or not 1 <= len(plan["criteria"]) <= 20:
        parser.error("Creation needs --id, --goal and 1 to 20 importable criteria.")
    rationale = f'OpenSpec source revision {plan["source_revision"]}'
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(root / "src"), "GIT_NO_LAZY_FETCH": "1", "OPENGUILDKIT_JSON_ENVELOPE": "0"}
    cli = [sys.executable, "-m", "openguildkit", "--project", str(args.project), "task"]
    existing = subprocess.run([*cli, "show", args.id, "--json"], env=env, capture_output=True, check=False)
    if existing.returncode == 0:
        intent = json.loads(existing.stdout).get("intent") or {}
        if intent.get("rationale") == rationale:
            return {"task": args.id, "status": "already-imported"}
        parser.error("This task ID already exists with a different source. Review and revise the task explicitly.")
    fields = ["--criterion=" + row["text"] for row in plan["criteria"]]
    requester = ["--requested-by", args.requested_by] if args.requested_by else []
    subprocess.run([*cli, "new", "--id", args.id, "--rationale", rationale, *requester, *fields, "--", args.goal],
                   env=env, check=True, stdout=subprocess.DEVNULL)
    return {"task": args.id, "status": "draft", "source_revision": plan["source_revision"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Local OpenSpec specs directory or change directory")
    parser.add_argument("--project", type=Path, default=Path("."))
    parser.add_argument("--confirm", metavar="SOURCE_REVISION", help="Create the draft from this exact preview")
    parser.add_argument("--id", help="Stable task ID for repeat imports")
    parser.add_argument("--goal", help="Brief of the new draft")
    parser.add_argument("--requested-by", help="Requester when required by the project")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if not folder.is_dir():
        parser.error("Expected a local OpenSpec directory.")
    try:
        plan = preview(folder)
        result = create(args, plan, parser) if args.confirm else plan
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
