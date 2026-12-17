"""Read-only dependency projections for local feature proposals (#788)."""

import json
from pathlib import Path

from openguildkit.storage import write_json
from openguildkit.task_plan import preview_plan
from tests.test_approval_lifecycle import ApprovalCase


class PlanTests(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.path = self.root / "plan.json"
        fixture = Path(__file__).parent / "fixtures" / "feature-plan.json"
        self.plan = json.loads(fixture.read_text(encoding="utf-8"))
        self.rows = self.plan["tasks"]

    def preview(self, code=0):
        write_json(self.path, self.plan)
        return self.run_cli("task", "preview-plan", "--file", self.path, code=code)

    def test_csv_dependency_stages_are_stable_separate_from_permissions_and_read_only(self):
        self.run_cli("task", "new", "Keep this draft", "--id", "unrelated")

        def records():
            return {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()}

        before = records()
        first, _ = self.preview()
        result = json.loads(first)
        self.assertEqual(result["stages"], [["a"], ["b", "c"], ["d"]])
        self.assertEqual(result["status"], "preview")
        self.assertIs(result["authorized"], False)
        self.assertEqual(result["tasks"][-1]["after"], ["b", "c"])
        self.assertEqual(result["tasks"][1]["intent"]["scope"], ["api"])
        self.rows.reverse()
        self.rows[0]["after"] = ["c", "b", "b"]
        self.assertEqual(first, self.preview()[0])
        self.assertEqual(before, records())

    def test_critical_path_and_agent_overlap(self):
        """Issue #790: estimate from actual edges, never from a global stage barrier."""
        self.assertIsNone(json.loads(self.preview()[0])["schedule"]["minimum_days"])
        for task, days in zip(self.rows, (1, 3, 2, 1), strict=True):
            task["days"] = days
        self.rows[1]["agent"] = "dev"
        self.rows[2]["agent"] = "qa"
        first = json.loads(self.preview()[0])
        schedule = first["schedule"]
        self.assertEqual(schedule["minimum_days"], 5)
        self.assertEqual(schedule["critical_path"], ["a", "b", "d"])
        self.assertEqual(schedule["overlaps"], [])
        self.assertFalse(first["authorized"])
        previous = self.root / "previous.json"
        write_json(previous, self.plan)
        self.rows[2]["agent"] = "dev"
        self.rows[1]["days"] = 4
        self.rows.append(dict(self.rows[-1], id="e", after=["c"]))
        self.preview()
        result = preview_plan(self.path, [], previous)
        self.assertEqual(result["comparison"]["previous_minimum_days"], 5)
        self.assertFalse(result["comparison"]["same_revision"])
        schedule = result["schedule"]
        self.assertEqual(schedule["minimum_days"], 6)
        self.assertEqual(schedule["dependents"]["c"], ["d", "e"])
        self.assertEqual(schedule["intervals"]["e"]["start"], 3)
        self.assertEqual(schedule["intervals"]["d"]["start"], 5)
        self.assertEqual(schedule["overlaps"], [{"agent": "dev", "tasks": ["b", "c"]}])
        for bad in (False, 0, -1, "1", 1.5):
            self.rows[0]["days"] = bad
            self.assertIn("OGK-CONTRACT-027", self.preview(1)[1])

    def test_review_scope_change(self):
        """Issue #788: a broader scope must be visible against the original revision."""
        original = self.root / "original.json"
        write_json(original, self.plan)
        before = original.read_bytes()

        def compare():
            write_json(self.path, self.plan)
            return json.loads(self.run_cli("task", "preview-plan", "--file", self.path, "--compare", original)[0])

        self.rows.reverse()
        self.assertTrue(compare()["comparison"]["same_revision"])
        self.rows[2]["scope"].append("admin")
        result = compare()
        diff = result["comparison"]
        self.assertFalse(diff["same_revision"])
        self.assertNotEqual(result["revision"], diff["previous_revision"])
        self.assertEqual(diff["changed"]["b"]["intent"]["after"]["scope"], ["api", "admin"])
        self.assertFalse(result["authorized"])
        self.assertEqual(original.read_bytes(), before)

    def test_failures_identify_the_bad_links_and_never_publish_the_good_prefix(self):
        original = self.rows[-1]
        for changes, code, name in (
            ({"id": "a"}, "OGK-CONTRACT-026", "a"),
            ({"after": ["missing"]}, "OGK-CONTRACT-023", "missing"),
            ({"after": ["d"]}, "OGK-CONTRACT-024", "d -> d"),
        ):
            with self.subTest(changes=changes):
                self.rows[-1] = {**original, **changes}
                out, err = self.preview(1)
                self.assertEqual(out, "")
                self.assertIn(code, err)
                self.assertIn(name, err)
        self.rows[-1]["after"] = ["b"]
        self.rows[0]["after"] = ["d"]
        _, err = self.preview(1)
        self.assertIn("Dependency cycle", err)
        self.assertEqual(json.loads(self.run_cli("task", "list", "--json")[0]), [])

    def test_reuse_the_project_check_instead_of_accepting_an_arbitrary_command(self):
        self.rows[1]["proofs"] = ["c1=command:1"]
        result = json.loads(self.preview()[0])
        proof = result["tasks"][1]["intent"]["criteria"][0]
        self.assertEqual(proof["planned_check"], "command:1")
        self.assertIn("command_sha256", proof)
        self.rows[1]["proofs"] = ["c1=command:2"]
        self.assertIn("OGK-CONTRACT-017", self.preview(1)[1])

    def test_invalid_input_is_refused_not_coerced(self):
        original = self.rows[0]
        for changes, code in (
            ({"scope": "src"}, "OGK-CONTRACT-019"),
            ({"scope": ["../outside"]}, "OGK-CONTRACT-003"),
            ({"criteria": ["first", "second"]}, "OGK-CONTRACT-022"),
            ({"id": None}, "OGK-CONTRACT-020"),
            ({"id": "con"}, "OGK-TASK-019"),
            ({"approved": True}, "OGK-CONTRACT-021"),
        ):
            with self.subTest(changes=changes):
                self.rows[0] = {**original, **changes}
                self.assertIn(code, self.preview(1)[1])
        self.plan["tasks"] = []
        self.assertIn("OGK-CONTRACT-025", self.preview(1)[1])

    def test_stages_match_the_longest_predecessor_chain_for_every_forward_graph_on_four_tasks(self):
        edges = [(i, j) for i in range(4) for j in range(i)]
        for mask in range(1 << len(edges)):
            depths = {}
            for i, row in enumerate(self.rows):
                row["after"] = [self.rows[j]["id"] for bit, (k, j) in enumerate(edges)
                                if i == k and mask & (1 << bit)]
                depths[row["id"]] = max((depths[dep] for dep in row["after"]), default=-1) + 1
            write_json(self.path, self.plan)
            stages = preview_plan(self.path, [])["stages"]
            self.assertEqual([[k for k, d in depths.items() if d == i] for i in range(max(depths.values()) + 1)],
                             stages, mask)

    def test_long_reverse_chain_does_not_depend_on_python_recursion_limit(self):
        row = self.rows[0]
        self.plan["tasks"] = [dict(row, id=str(i), after=[str(i - 1)] if i else []) for i in reversed(range(1050))]
        write_json(self.path, self.plan)
        self.assertEqual(preview_plan(self.path, [])["stages"], [[str(i)] for i in range(1050)])
