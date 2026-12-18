"""Local roadmap projections and snapshot comparisons."""

import json
from pathlib import Path

from openguildkit.storage import canonical_sha256, write_json
from openguildkit.task_roadmap import roadmap
from tests.test_approval_lifecycle import ApprovalCase


class RoadmapTests(ApprovalCase):
    def setUp(self):
        super().setUp()
        self.init()
        self.file = self.root / "links.json"
        self.data = json.loads((Path(__file__).parent / "fixtures/roadmap.json").read_text(encoding="utf-8"))
        self.local = {"a": "done", "b": "done-with-reservations", "c": "draft", "d": "approved"}

    def report(self, *args, code=0):
        write_json(self.file, self.data)
        out, err = self.run_cli("task", "roadmap", "--file", self.file, *args, code=code)
        return err if code else json.loads(out)

    def test_move_and_reverse(self):
        """Issue #789: count a shared task once across versions and retain reservations."""
        first = roadmap(self.data, self.local)
        self.assertEqual(first["versions"]["v1"], first["overall"])
        self.assertEqual(first["overall"], dict(tasks=list("abcd"), done=2, total=4, percent=50,
                                               remaining=["c", "d"], reservations=["b"], unavailable=[]))
        generator = self.data["features"]["generator"]
        generator["version"] = "v2"
        previous = self.root / "previous.json"
        write_json(previous, first)
        moved = roadmap(self.data, self.local, previous)
        self.assertEqual(moved["comparison"]["version_moves"], {"generator": {"from": "v1", "to": "v2"}})
        self.assertEqual(moved["comparison"]["changed"], {})
        self.assertEqual(moved["comparison"]["percentage_points"], 0)
        self.assertEqual(moved["versions"]["v1"]["tasks"], list("bcd"))
        self.assertEqual(moved["versions"]["v1"]["done"], 1)
        self.assertEqual(moved["versions"]["v2"]["percent"], 100)
        self.assertEqual(moved["overall"], first["overall"])
        generator["version"] = "v1"
        self.assertEqual(roadmap(self.data, self.local), first)

    def test_compare_scope(self):
        """Issue #794: two of five after adding work is a ten-point drop without reopening."""
        previous = self.root / "week-one.json"
        first = roadmap(self.data, self.local)
        write_json(previous, first)
        before = previous.read_bytes()
        self.data["features"]["button"]["tasks"].append("e")
        self.local["e"] = "draft"
        result = roadmap(self.data, self.local, previous)
        self.assertEqual(result["overall"]["percent"], 40)
        diff = result["comparison"]
        self.assertEqual(diff["percentage_points"], -10)
        self.assertEqual(diff["added"], ["e"])
        self.assertEqual(diff["changed"], {})
        self.assertEqual(diff["previous_revision"], first["revision"])
        self.assertEqual(diff["previous"], first["overall"])
        self.assertEqual(previous.read_bytes(), before)

    def test_live_cli(self):
        """Issue #789: missing tasks stay visible when the project reopens."""
        self.run_cli("task", "new", "Build CSV", "--id", "a")
        records = {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()}
        first = self.report()
        self.assertEqual(first["overall"]["unavailable"], ["b", "c", "d"])
        self.assertEqual(first, self.report())
        previous = self.root / "previous.json"
        write_json(previous, first)
        del self.data["features"]["button"]["version"]
        current = self.report("--compare", previous)
        self.assertEqual(current["unplanned"], ["button"])
        self.assertEqual(current["comparison"]["percentage_points"], 0)
        self.assertEqual(current["comparison"]["version_moves"], {"button": {"from": "v1", "to": None}})
        self.assertEqual(current["versions"]["v1"]["tasks"], ["a", "b"])
        self.assertEqual(records, {p: p.read_bytes() for p in self.state.rglob("*") if p.is_file()})
        self.data = {"features": {}}
        self.assertIsNone(self.report()["overall"]["percent"])

    def test_bad_inputs(self):
        """Issue #794: reject malformed links or inconsistent snapshots."""
        for data, error in (({"features": {"a": {"tasks": [1]}}}, "OGK-TASK-154"),
                            ({}, "OGK-TASK-155"), ({"features": {"a": {}}}, "OGK-TASK-156")):
            self.data = data
            self.assertIn(error, self.report(code=1))
        self.data = {"features": {}}
        previous = self.root / "bad.json"
        report = self.report()
        for change, error in (({"date": "invalid"}, "OGK-TASK-158"), ({"statuses": {"x": "done"}}, "OGK-TASK-159")):
            snapshot = {**report["snapshot"], **change}
            write_json(previous, {"snapshot": snapshot, "revision": canonical_sha256(snapshot)})
            self.assertIn(error, self.report("--compare", previous, code=1))
        write_json(previous, {**report, "revision": "wrong"})
        self.assertIn("OGK-TASK-157", self.report("--compare", previous, code=1))
