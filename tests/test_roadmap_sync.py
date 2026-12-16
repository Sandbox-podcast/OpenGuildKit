"""Roadmap synchronization uses issue metadata and touches only the two mirrored project fields."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import call, patch

from scripts import sync_roadmap as sync
from tests.test_workflows import ROOT, parse


def item(number=788, labels=("P1",), blockers=(789,)):
    repo = {"nameWithOwner": "Sandbox-podcast/OpenGuildKit", "visibility": "PUBLIC"}
    return {
        "id": f"item{number}",
        "isArchived": False,
        "content": {
            "__typename": "Issue",
            "number": number,
            "repository": repo,
            "labels": {"totalCount": len(labels), "nodes": [{"name": label} for label in labels]},
            "blockedBy": {
                "totalCount": len(blockers),
                "nodes": [{"number": n, "repository": repo.copy()} for n in blockers],
            },
        },
        "priority": {"name": "P1"},
        "prerequisites": {"text": "#789"},
    }


def page(*items, cursor=None):
    info = {"hasNextPage": cursor is not None, "endCursor": cursor}
    options = [{"id": name.lower(), "name": name} for name in ("P1", "P2", "P3")]
    project = {
        "id": sync.PROJECT_ID,
        "viewerCanUpdate": True,
        "priority": {"id": "P", "dataType": "SINGLE_SELECT", "options": options},
        "prerequisites": {"id": "D", "dataType": "TEXT"},
        "items": {"pageInfo": info, "nodes": list(items)},
    }
    return {"organization": {"projectV2": project}}


class RoadmapSyncTests(unittest.TestCase):
    def setUp(self):
        self.graphql = self.enterContext(patch.object(sync, "graphql"))
        self.write = self.enterContext(patch.object(sync, "write"))
        self.enterContext(patch.object(sync.time, "sleep"))
        self.log = io.StringIO()
        self.enterContext(redirect_stdout(self.log))
        self.enterContext(redirect_stderr(self.log))

    def test_read_only_project_access_is_detected_even_without_changes(self):
        data = page(item())
        data["organization"]["projectV2"]["viewerCanUpdate"] = False
        self.graphql.return_value = data
        with self.assertRaisesRegex(RuntimeError, "cannot update"):
            sync.run(apply=True)
        self.write.assert_not_called()

    def test_matching_fields_are_left_alone(self):
        self.graphql.return_value = page(item(labels=("rfc", "P1")))
        self.assertEqual(sync.run(apply=True), 0)
        self.write.assert_not_called()

    def test_dry_run_and_apply_fill_both_fields_in_numeric_order(self):
        row = item(800, labels=("P2",), blockers=(1000, 789, 788))
        row["priority"] = row["prerequisites"] = None
        self.graphql.return_value = page(row)
        self.assertEqual(sync.run(apply=False), 0)
        self.write.assert_not_called()
        self.assertEqual(sync.run(apply=True), 0)
        self.assertCountEqual(self.write.call_args_list, [
            call("item800", "P", {"singleSelectOptionId": "p2"}),
            call("item800", "D", {"text": "#788 · #789 · #1000"}),
        ])

    def test_removing_the_priority_label_clears_the_selection(self):
        self.graphql.return_value = page(item(labels=("rfc",)))
        self.assertEqual(sync.run(apply=True), 0)
        self.write.assert_called_once_with("item788", "P", None)

    def test_conflicting_labels_report_a_failure_without_picking_a_winner(self):
        self.graphql.return_value = page(item(labels=("P2", "P3"), blockers=(790,)))
        self.assertEqual(sync.run(apply=True), 1)
        self.write.assert_called_once_with("item788", "D", {"text": "#790"})

    def test_removing_the_last_blocker_on_a_later_page(self):
        self.graphql.side_effect = [page(item(), cursor="more"), page(item(790, blockers=()))]
        self.assertEqual(sync.run(apply=True), 0)
        self.assertEqual(self.graphql.call_args_list[1].kwargs["cursor"], "more")
        self.write.assert_called_once_with("item790", "D", {"text": "Aucun"})

    def test_truncated_connections_stop_writes_even_for_earlier_pages(self):
        for connection in ("labels", "blockedBy"):
            with self.subTest(connection=connection):
                row = item()
                row["content"][connection]["nodes"] = []
                self.graphql.side_effect = [page(item(790, labels=("P3",)), cursor="more"), page(row)]
                with self.assertRaises(RuntimeError):
                    sync.run(apply=True)
                self.write.assert_not_called()

    def test_archived_items_pull_requests_and_other_repositories_are_skipped(self):
        archived, pull_request, other = (item(n, labels=("P2",)) for n in range(790, 793))
        archived["isArchived"] = True
        pull_request["content"]["__typename"] = "PullRequest"
        other["content"]["repository"]["nameWithOwner"] = "elsewhere/OpenGuildKit"
        self.graphql.return_value = page(item(), archived, pull_request, other)
        self.assertEqual(sync.run(apply=True), 0)
        self.write.assert_not_called()

    def test_hidden_content_makes_a_mixed_page_partial_without_disclosing_item_ids(self):
        """Issue #814: an unreadable project item could make a partial scan appear complete."""
        hidden = {"id": "redacted-id", "isArchived": False, "content": None}
        archived = dict(hidden, isArchived=True)
        self.graphql.return_value = page(item(labels=("P2",)), hidden, archived)
        self.assertEqual(sync.run(apply=True), 1)
        self.write.assert_called_once_with("item788", "P", {"singleSelectOptionId": "p2"})
        self.assertIn("1 issue,", self.log.getvalue())
        self.assertIn("Partial sync", self.log.getvalue())
        self.assertIn("1 unreadable", self.log.getvalue())
        self.assertNotIn(hidden["id"], self.log.getvalue())

    def test_private_blockers_are_not_disclosed_in_the_project_or_logs(self):
        row = item(blockers=(987654,))
        row["content"]["blockedBy"]["nodes"][0]["repository"] = {
            "nameWithOwner": "example/private-project", "visibility": "PRIVATE",
        }
        self.graphql.return_value = page(row)
        self.assertEqual(sync.run(apply=True), 1)
        self.write.assert_not_called()
        output = self.log.getvalue() + str(self.write.call_args_list)
        self.assertNotIn("987654", output)
        self.assertNotIn("#788", output)
        self.assertIn("0 blockers", output)
        self.assertNotIn("private-project", output)


class RoadmapApiTests(unittest.TestCase):
    def test_priority_and_prerequisite_writes_have_the_exact_project_scope(self):
        for value in (None, {"text": "Aucun"}, {"singleSelectOptionId": "p1"}):
            with self.subTest(value=value), patch.object(sync, "graphql") as api:
                api.return_value = {"result": {"projectV2Item": {"id": "item"}}}
                sync.write("item", "field", value)
                expected = {"projectId": sync.PROJECT_ID, "itemId": "item", "fieldId": "field"}
                if value is not None:
                    expected["value"] = value
                api.assert_called_once_with(sync.CLEAR if value is None else sync.UPDATE, input=expected)

    def test_partial_graphql_response_is_rejected(self):
        with patch.object(sync.subprocess, "run") as process:
            process.return_value.returncode = 0
            process.return_value.stdout = b'{"data": {}, "errors": [{"message": "partial"}]}'
            with self.assertRaises(RuntimeError):
                sync.graphql(sync.READ, cursor=None)

    def test_workflow_only_uses_the_dedicated_token_on_main(self):
        workflow = parse(ROOT / ".github" / "workflows" / "sync-roadmap.yml")
        self.assertEqual(set(workflow["on"]), {"workflow_dispatch", "issues", "schedule"})
        self.assertEqual(workflow["on"]["issues"]["types"], ["labeled", "unlabeled"])
        self.assertEqual(workflow["on"]["schedule"][0]["cron"], "7,22,37,52 * * * *")
        job = workflow["jobs"]["sync"]
        self.assertIn("refs/heads/main", job["if"])
        self.assertIn(sync.REPOSITORY, job["if"])
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertEqual(job["environment"]["name"], "roadmap-sync")
        step = job["steps"][-1]
        self.assertEqual(step["env"]["GH_TOKEN"], "${{ secrets.ROADMAP_PROJECT_TOKEN }}")
        self.assertIn("python -I scripts/sync_roadmap.py --apply", step["run"])
