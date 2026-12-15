"""The time and budget a task has used, as the agent reads them at the start and on resuming (issue #627).

`task progress` shows the time since the task started and what a host, a pilot or a person reported with `task
observe` (a deadline, tokens used, a token limit, a budget status), each value with its source, and a value nobody
reported as unknown: null, never 0 or unlimited. `task stop` records why work stops before the end (a spent budget, a
wait for the person, an early stop, a failing tool), what is verified and what remains, and changes no status.

The two scenarios of examples/host-validation/protocol.md are replayed with the CLI on its fictional portal:
short-status on a host that reports neither a deadline nor tokens, and request-export with a deadline the pilot
supplies, a wait for the person's approval, and a token limit the host reports, reached once.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta, timezone
from itertools import product
from pathlib import Path
from unittest.mock import patch

from openguildkit.storage import write_json
from openguildkit.task_waits import task_waits
from openguildkit.tasks_budget import budget_lines, budget_view
from tests.support import CapturedCli, load_script

REPO = Path(__file__).resolve().parents[1]
HOST_VALIDATION = REPO / "examples" / "host-validation"
with patch.object(sys, "path", [str(HOST_VALIDATION), *sys.path]):
    EVALUATION = load_script(HOST_VALIDATION / "evaluate.py")
    import rehearse
    import verify_delivery
# 2026-12-08 10:00:00 UTC on the record clock, which SOURCE_DATE_EPOCH sets.
EPOCH = 1_796_724_000
HOUR = 3600
SHORT = {"kind": "bug", "surface": ["customer"], "data": "personal", "research": "local", "concerns": ["none"],
         "outcome": "The closed request shows Request resolved as its next step; open requests keep theirs.",
         "affected": "Customers of the support portal"}
UNKNOWN = {"value": None, "source": None}


class BudgetTests(CapturedCli, unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        shutil.copytree(HOST_VALIDATION / "project", self.root / "project")
        profile = json.loads((HOST_VALIDATION / "profile.json").read_text(encoding="utf-8"))
        profile["checks"] = [check.replace("python ", f'"{sys.executable}" ', 1) for check in profile["checks"]]
        write_json(self.root / "profile.json", profile)
        self.at(0, "init", "--answers", self.root / "profile.json")

    def at(self, seconds, *arguments, code=0, typed=None):
        """Run a command at EPOCH + seconds on the record clock, the clock that dates the task and its reports."""
        with patch.dict(os.environ, {"SOURCE_DATE_EPOCH": str(EPOCH + seconds)}):
            return self.run_cli(*arguments, code=code, typed=typed)

    def budget(self, seconds, task_id):
        return json.loads(self.at(seconds, "task", "progress", task_id, "--budget", "--json")[0])

    def reviewed(self, seconds, task_id, answers, brief=None):
        """The task (created with brief when given) consulted and reviewed, every board proceeding on the project's
        own files."""
        if brief is not None:
            self.at(seconds, "task", "new", brief, "--id", task_id)
        write_json(self.root / f"{task_id}-answers.json", answers)
        self.at(seconds, "task", "consult", task_id, "--answers", self.root / f"{task_id}-answers.json")
        template = json.loads(self.at(seconds, "task", "template", task_id)[0])
        items = [rehearse.evidence("project/app.py", "requests_for filters requests by owner."),
                 rehearse.evidence("project/test_app.py", "A test checks that a user only sees their own requests.",
                                   "test")]
        boards = [rehearse.entry(board, "proceed", "Make the change on the requests a user owns.", items)
                  for board in template["boards"]]
        write_json(self.root / f"{task_id}-review.json", {"consultation_id": template["consultation_id"],
                                                          "summary": "The boards agree.", "boards": boards})
        self.at(seconds, "task", "review", task_id, "--file", self.root / f"{task_id}-review.json")

    def approve(self, seconds, task_id):
        self.at(seconds, "task", "decide", task_id, "--approve", "--by", "Camille", "--reason", "Agreed", typed=task_id)

    def deliver(self, scenario):
        app = self.root / "project" / "app.py"
        original = app.read_text(encoding="utf-8")
        app.write_text(original + EVALUATION.REFERENCE_EXPORT if scenario == "request-export" else
                       original.replace('"next_step": "None"', '"next_step": "Request resolved"'), encoding="utf-8")

    def close(self, seconds, task_id, outcome, *, completed_at=None):
        self.at(seconds, "task", "verify", task_id)
        checks = json.loads(self.at(seconds, "task", "checks", task_id, "--json")[0])
        result = {"criteria": [{"criterion": outcome, "status": "met", "evidence": "project/test_app.py"}],
                  "checks": [{"check": item["id"], "status": "not-applicable", "owner": "Camille",
                              "reason": "No rule pack in the scenario."} for item in checks if item["kind"] == "rule"]}
        write_json(self.root / f"{task_id}-result.json", result)
        self.at(seconds, "task", "result", task_id, "--file", self.root / f"{task_id}-result.json")
        if completed_at is not None:
            with patch("openguildkit.clock.now", return_value=completed_at):
                return self.at(seconds, "task", "complete", task_id)[0].splitlines()[0]
        return self.at(seconds, "task", "complete", task_id)[0].splitlines()[0]

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True).stdout

    def test_issue_627_a_short_task_on_a_host_that_reports_nothing_goes_to_its_end_with_no_cap(self):
        """Issue #627: the agent saw no deadline, no token count and no time since the task started."""
        brief = "Change the next step on the closed request to Request resolved. Keep open requests unchanged."
        self.reviewed(0, "short-status", SHORT, brief)
        start = self.budget(0, "short-status")
        self.assertEqual((start["started_at"], start["elapsed_seconds"]),
                         ({"value": "2026-12-08T10:00:00+00:00", "source": "task"}, {"value": 0, "source": "task"}))
        for name in ("deadline", "remaining_seconds", "tokens_used", "token_limit", "budget_status"):
            self.assertEqual(start[name], UNKNOWN, name)
        self.assertEqual((start["limit_reached"], start["stops"]), ([], []))
        text = self.at(0, "task", "progress", "short-status")[0]
        self.assertIn("Deadline: unknown, no host, pilot or person reported one.", text)
        self.assertIn("Tokens: used unknown, limit unknown, budget status unknown.", text)

        # A day and a half later, with nothing reported, nothing stops the task: OpenGuildKit sets no cap of its own.
        late = 36 * HOUR
        self.approve(late, "short-status")
        self.deliver("short-status")
        self.assertEqual(self.close(late, "short-status", SHORT["outcome"]), "done")
        self.assertTrue(verify_delivery.verify_delivery(self.root, "short-status"))
        end = self.budget(late, "short-status")
        self.assertEqual((end["elapsed_seconds"]["value"], end["limit_reached"], end["stops"]), (late, [], []))
        self.assertIn("Elapsed: 1 d 12 h 00 min since the task started", self.at(late, "task", "progress",
                                                                                 "short-status")[0])
        # OGK-BUDGET-005: a closed task has no work left to stop.
        refused = self.at(late, "task", "stop", "short-status", "--cause", "early-stop", "--verified", "Done.",
                          "--remaining", "Nothing.", code=1)[1]
        self.assertIn("short-status is done: no work on it is left to stop", refused)

    def test_deadline_matches_the_exact_instant_in_progress_and_inventory(self):
        """Issue #763: the last fraction of a second before a deadline appeared as a budget stop."""
        end = datetime(2026, 12, 8, 11, tzinfo=UTC)
        offsets = (-1_000_000, -500_000, -1, 0, 1, 500_000, 1_000_000)
        for minutes, micros in product((-420, 0, 60, 345), offsets):
            deadline = end.astimezone(timezone(timedelta(minutes=minutes))).isoformat()
            observed = end + timedelta(microseconds=micros)
            task = {"id": "draft", "status": "draft", "created_at": "2026-12-08T10:00:00Z",
                    "budget": {"deadline": {"value": deadline, "source": "pilot"}}}
            reached = observed >= end
            with self.subTest(deadline=deadline, micros=micros), patch("openguildkit.clock.now", return_value=observed):
                view = budget_view(task)
                self.assertEqual(view["remaining_seconds"]["value"] > 0, not reached)
                self.assertEqual(view["limit_reached"], ["deadline"] if reached else [])
                self.assertEqual("task stop" in " ".join(budget_lines(view)), reached)
                blocked = [{"task": "draft", "limits": ["deadline"]}] if reached else []
                self.assertEqual(task_waits([task])["budget"]["value"], blocked)
            for status in ("done", "done-with-reservations"):
                closed = {**task, "status": status, "completed_at": observed.isoformat()}
                with self.subTest(status=status, micros=micros), patch("openguildkit.clock.now", return_value=end + timedelta(days=1)):
                    frozen = budget_view(closed)
                    self.assertEqual(frozen["remaining_seconds"], view["remaining_seconds"])
                    self.assertEqual(frozen["limit_reached"], view["limit_reached"])

    def test_observe_preserves_fractional_deadlines(self):
        """Issue #763: observing a deadline dropped the fractional part before measuring it."""
        self.at(0, "task", "new", "Update the request status", "--id", "draft")
        self.at(0, "task", "observe", "draft", "--source", "pilot", "--deadline", "2026-12-08T12:00:00.500+01:00")
        before = self.budget(HOUR, "draft")
        self.assertEqual(before["deadline"]["value"], "2026-12-08T11:00:00.500000+00:00")
        self.assertEqual(before["remaining_seconds"], {"value": 1, "source": "pilot"})
        self.assertEqual(before["limit_reached"], [])
        self.assertEqual(self.budget(HOUR + 1, "draft")["limit_reached"], ["deadline"])

    def test_issue_690_completed_task_budget_is_frozen_at_closure(self):
        """Issue #690: time spent and time left must not drift after delivery."""
        brief = "Change the next step on the closed request to Request resolved. Keep open requests unchanged."
        self.reviewed(0, "short-status", SHORT, brief)
        self.at(0, "task", "observe", "short-status", "--source", "pilot", "--deadline", "2026-12-08T12:00:00Z")
        self.approve(HOUR, "short-status")
        self.deliver("short-status")
        self.assertEqual(self.close(HOUR, "short-status", SHORT["outcome"]), "done")
        for when in (HOUR, 3 * HOUR):
            view = self.budget(when, "short-status")
            self.assertEqual(view["elapsed_seconds"]["value"], HOUR)
            self.assertEqual(view["remaining_seconds"]["value"], HOUR)
            self.assertEqual(view["limit_reached"], [])
            text = self.at(when, "task", "progress", "short-status", "--budget")[0]
            self.assertIn("1 h 00 min left", text)
            self.assertNotIn("task stop", text)
        task_path = self.root / ".openguildkit/tasks/short-status.json"
        task = json.loads(task_path.read_text(encoding="utf-8"))
        task.update(status="done-with-reservations", completed_at="2026-12-08T13:00:00+00:00")
        write_json(task_path, task)
        late = self.budget(4 * HOUR, "short-status")
        self.assertEqual((late["elapsed_seconds"]["value"], late["remaining_seconds"]["value"]), (3 * HOUR, -HOUR))
        text = self.at(4 * HOUR, "task", "progress", "short-status", "--budget")[0]
        self.assertIn("Limit reached at completion (deadline)", text)
        self.assertNotIn("task stop", text)
        del task["completed_at"]
        write_json(task_path, task)
        self.assertEqual(self.budget(4 * HOUR, "short-status")["remaining_seconds"], UNKNOWN)

    def test_completion_captures_the_fraction_that_decides_the_deadline(self):
        """Issue #763: actual task completion must not round a reached fractional deadline back into the future."""
        brief = "Change the next step on the closed request to Request resolved. Keep open requests unchanged."
        self.reviewed(0, "short-status", SHORT, brief)
        self.at(0, "task", "observe", "short-status", "--source", "pilot", "--deadline", "2026-12-08T11:00:00.500Z")
        self.approve(HOUR, "short-status")
        self.deliver("short-status")
        completed_at = datetime(2026, 12, 8, 11, 0, 0, 750_000, tzinfo=UTC)
        self.assertEqual(self.close(HOUR, "short-status", SHORT["outcome"], completed_at=completed_at), "done")
        view = self.budget(2 * HOUR, "short-status")
        self.assertEqual(view["remaining_seconds"], {"value": 0, "source": "pilot"})
        self.assertEqual(view["limit_reached"], ["deadline"])
        task_path = self.root / ".openguildkit/tasks/short-status.json"
        task = json.loads(task_path.read_text(encoding="utf-8"))
        self.assertEqual(task["completed_at"], "2026-12-08T11:00:00+00:00")
        self.assertEqual(task.pop("completed_at_microsecond"), 750_000)
        # A legacy record carries no fraction: keep its stored instant rather than trying to infer it.
        write_json(task_path, task)
        self.assertEqual(self.budget(2 * HOUR, "short-status")["limit_reached"], [])

    def test_issue_627_a_long_task_sees_its_deadline_waits_for_the_person_and_stops_at_the_host_limit(self):
        """Issue #627: the agent had no deadline to plan by and nowhere to say why it stopped and what was left."""
        task = json.loads((HOST_VALIDATION / "tasks.json").read_text(encoding="utf-8"))[0]
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.at(0, "task", "new", task["brief"], "--id", "request-export")
        recorded = self.at(0, "task", "observe", "request-export", "--source", "pilot", "--deadline",
                           "2026-12-08T19:00:00+01:00")[0]
        self.assertIn("Recorded on request-export from the pilot: deadline.", recorded)
        start = self.budget(0, "request-export")
        self.assertEqual(start["deadline"], {"value": "2026-12-08T18:00:00+00:00", "source": "pilot",
                                             "at": "2026-12-08T10:00:00+00:00"})
        self.assertEqual(start["remaining_seconds"], {"value": 8 * HOUR, "source": "pilot"})
        self.assertEqual((start["tokens_used"], start["token_limit"], start["budget_status"]), (UNKNOWN,) * 3)
        self.assertIn("Deadline: 2026-12-08T18:00:00+00:00, 8 h 00 min left (pilot, reported less than a minute ago).",
                      self.at(0, "task", "progress", "request-export")[0])

        # The review is recorded; the decision is the person's. The agent stops and says so: the task still waits.
        self.reviewed(HOUR, task["id"], task["answers"])
        # OGK-BUDGET-006: a wait for the person is not a spent budget.
        refused = self.at(HOUR, "task", "stop", "request-export", "--cause", "budget-exhausted", "--verified", "x",
                          "--remaining", "y", code=1)[1]
        self.assertIn("give the cause that applies: human-wait, early-stop or tool-failure", refused)
        self.at(HOUR, "task", "stop", "request-export", "--cause", "human-wait", "--verified",
                "The boards' review is recorded.", "--remaining",
                "The person's decision, then the export and its test.")
        self.assertEqual(self.budget(HOUR, "request-export")["status"], "reviewed")
        self.at(HOUR, "task", "handoff", "request-export", code=1)
        self.approve(2 * HOUR, "request-export")

        # On resuming, the same contract: the start, the pilot's deadline and the stop with what remained.
        resumed = self.budget(3 * HOUR, "request-export")
        self.assertEqual(set(resumed), set(start))
        self.assertEqual((resumed["deadline"]["source"], resumed["remaining_seconds"]["value"]), ("pilot", 5 * HOUR))
        text = self.at(3 * HOUR, "task", "progress", "request-export")[0]
        self.assertIn("Last stop (1 recorded): human-wait 2 h 00 min ago, at status reviewed (now approved), commit ",
                      text)
        self.assertIn("Remaining: The person's decision, then the export and its test.", text)

        # The host reports its tokens; at its limit, the agent records what is verified and what remains.
        self.at(3 * HOUR, "task", "observe", "request-export", "--source", "host", "--tokens-used", "150000",
                "--token-limit", "200000", "--budget-status", "within")
        self.at(3 * HOUR, "task", "handoff", "request-export")
        self.deliver("request-export")
        self.at(4 * HOUR, "task", "observe", "request-export", "--source", "host", "--tokens-used", "200000")
        reached = self.budget(4 * HOUR, "request-export")
        self.assertEqual((reached["limit_reached"], reached["tokens_used"]["value"], reached["token_limit"]["source"]),
                         (["token_limit"], 200000, "host"))
        self.assertIn("Limit reached (token_limit): record what is verified and what remains with openguildkit task "
                      "stop request-export --cause budget-exhausted", self.at(4 * HOUR, "task", "progress",
                                                                             "request-export")[0])
        self.at(4 * HOUR, "task", "stop", "request-export", "--cause", "budget-exhausted", "--verified",
                "export_requests returns the header and the owner's rows; the project tests pass.",
                "--remaining", "Run task verify, record the result and complete the task.")
        stopped = self.budget(4 * HOUR, "request-export")["stops"][-1]
        head = self.git("rev-parse", "HEAD").strip()
        self.assertEqual({key: stopped[key] for key in ("cause", "status", "revision", "at")},
                         {"cause": "budget-exhausted", "status": "approved", "at": "2026-12-08T14:00:00+00:00",
                          "revision": {"commit": head, "dirty": True}})
        self.assertIn("  stopped (2): budget-exhausted at approved, remaining: Run task verify",
                      self.at(4 * HOUR, "task", "show", "request-export")[0])
        self.assertIn("Limit reached (token_limit) before the last stop: report the deadline or the budget",
                      self.at(5 * HOUR, "task", "progress", "request-export")[0])

        # A new session of the host reports its own budget, and the task ends before the pilot's deadline.
        self.at(6 * HOUR, "task", "observe", "request-export", "--source", "host", "--tokens-used", "1000")
        again = self.budget(6 * HOUR, "request-export")
        self.assertEqual((again["limit_reached"], again["remaining_seconds"]["value"]), ([], 2 * HOUR))
        self.assertEqual(self.close(6 * HOUR, "request-export", task["answers"]["outcome"]), "done")
        self.assertTrue(verify_delivery.verify_delivery(self.root, "request-export"))
        causes = [(stop["cause"], stop["status"]) for stop in self.budget(6 * HOUR, "request-export")["stops"]]
        self.assertEqual(causes, [("human-wait", "reviewed"), ("budget-exhausted", "approved")])

    def test_issue_627_each_stop_keeps_its_cause_and_leaves_the_status_and_the_person_s_decision_alone(self):
        """Issue #627: a wait for the person, an early stop, a failing tool and a spent budget were not told apart."""
        self.reviewed(0, "causes", SHORT, "Change the next step on the closed request.")
        self.at(0, "task", "observe", "causes", "--source", "pilot", "--budget-status", "exhausted")
        causes = ("human-wait", "early-stop", "tool-failure", "budget-exhausted")
        for cause in causes:
            _, note = self.at(HOUR, "task", "stop", "causes", "--cause", cause, "--verified",
                              "The review is recorded; password=hunter2 stays out.", "--remaining", "The decision.")
            self.assertEqual("openguildkit task report-environment causes" in note, cause == "tool-failure", cause)
        record = json.loads(self.at(HOUR, "task", "show", "causes", "--json")[0])
        self.assertEqual([stop["cause"] for stop in record["stops"]], list(causes))
        self.assertEqual({stop["status"] for stop in record["stops"]} | {record["status"]}, {"reviewed"})
        self.assertNotIn("hunter2", json.dumps(record))
        self.assertNotIn("revision", record["stops"][0], "the project is not in Git")
        # No stop stands in for the person: the handoff still waits for their decision.
        self.at(HOUR, "task", "handoff", "causes", code=1)

    def test_issue_627_an_observation_names_its_source_and_replaces_only_the_values_it_reports(self):
        """Issue #627: an unreported value must read as unknown, never as 0 or as no limit."""
        self.at(0, "task", "new", "Change the next step on the closed request.", "--id", "draft")
        # OGK-BUDGET-001, OGK-BUDGET-002, OGK-BUDGET-003, OGK-BUDGET-004
        for extra, words in ((("--source", "host"), "Give at least one value to record"),
                             (("--source", "host", "--deadline", "2026-12-08T18:00"), "with its time zone"),
                             (("--source", "host", "--tokens-used", "-1"), "rather than write 0"),
                             (("--source", "host", "--token-limit", "0"), "rather than write 0")):
            with self.subTest(extra=extra):
                self.assertIn(words, self.at(0, "task", "observe", "draft", *extra, code=1)[1])
        self.assertIn("Say what is verified", self.at(0, "task", "stop", "draft", "--cause", "early-stop", "--verified",
                                                      " ", "--remaining", "All of it.", code=1)[1])
        self.at(0, "task", "observe", "draft", "--source", "person", "--deadline", "2026-12-08T11:00:00Z",
                "--token-limit", "5000")
        self.at(HOUR // 2, "task", "observe", "draft", "--source", "host", "--tokens-used", "4000",
                "--budget-status", "low")
        view = self.budget(2 * HOUR, "draft")
        sources = {name: view[name]["source"] for name in ("deadline", "token_limit", "tokens_used", "budget_status")}
        self.assertEqual(sources, {"deadline": "person", "token_limit": "person", "tokens_used": "host",
                                   "budget_status": "host"})
        self.assertEqual((view["remaining_seconds"], view["limit_reached"]),
                         ({"value": -HOUR, "source": "person"}, ["deadline"]))
        text = self.at(2 * HOUR, "task", "progress", "draft")[0]
        self.assertIn("Deadline: 2026-12-08T11:00:00+00:00, passed 1 h 00 min ago (person, reported 2 h 00 min ago).",
                      text)
        self.assertIn("Tokens: used 4000 (host, reported 1 h 30 min ago), limit 5000 (person, reported 2 h 00 min "
                      "ago), budget status low (host, reported 1 h 30 min ago).", text)
        self.assertIn("Board passes: none yet, the task has no consultation.", text)
        budget_only = self.at(2 * HOUR, "task", "progress", "draft", "--budget")[0]
        self.assertEqual(budget_only.splitlines(), text.splitlines()[:4])

    def test_issue_627_progress_json_stays_the_list_of_passes_and_an_unreadable_start_is_unknown(self):
        """Issue #627: scripts and the web interface read the passes from task progress --json; a record whose start
        has no time zone gives no elapsed time rather than a wrong one."""
        self.reviewed(0, "older", SHORT, "Change the next step on the closed request.")
        self.assertEqual(json.loads(self.at(0, "task", "progress", "older", "--json")[0])[0]["status"], "done")
        path = self.root / ".openguildkit" / "tasks" / "older.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**record, "created_at": "2026-12-08 10:00"}), encoding="utf-8")
        view = self.budget(HOUR, "older")
        self.assertEqual((view["started_at"], view["elapsed_seconds"]), (UNKNOWN, UNKNOWN))
        self.assertIn("Elapsed: unknown, the task record has no start time it can read.",
                      self.at(HOUR, "task", "progress", "older")[0])
