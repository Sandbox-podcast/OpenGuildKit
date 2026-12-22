"""Requirements and media impact on fictional manifests."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.errors import OgkError
from openguildkit.evidence_impact import impact_report
from openguildkit.storage import write_json
from tests.support import run_cli


class ImpactTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.previous = Path(__file__).parent / "fixtures" / "impact-manifest.json"
        self.data = json.loads(self.previous.read_text(encoding="utf-8"))
        self.nodes = self.data["items"]

    def compare(self, expect):
        path = self.root / "current.json"
        write_json(path, self.data)
        before = path.read_bytes()
        result = run_cli(self.root, "evidence", "impact", "--previous", self.previous,
                         "--current", "current.json", expect=expect)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [path])
        return json.loads(result.stdout)

    def test_move_then_edit(self):
        """Issue #809: moving a section cannot invalidate the generator or lose a ticket."""
        button = self.nodes["button"]
        button["location"] = "elsewhere"
        del button["ticket"]
        report = self.compare(0)
        self.assertTrue(report["items"]["button"]["moved"])
        self.assertEqual(report["items"]["button"]["ticket"], "#42")
        self.assertEqual(self.compare(0), report)
        button["criterion"] = "Download CSV in under two seconds"
        changed = self.compare(1)
        self.assertEqual(changed["review"], ["button"])
        self.assertIn("generator", changed["unchanged_content"])
        self.assertEqual(changed["items"]["button"]["changes"]["criterion"]["before"], "Download CSV")

    def test_descendants(self):
        """Issue #810: replacing the master affects both extracts and their kit, not the thumbnail."""
        self.nodes["master"]["sha256"] = "f" * 64
        report = self.compare(1)
        self.assertEqual(report["review"], ["kit", "master", "short-a", "short-b"])
        self.assertEqual(report["items"]["kit"]["affected_by"], ["short-a", "short-b"])
        self.assertIn("thumbnail", report["unchanged_content"])

    def test_removed_and_added(self):
        del self.nodes["generator"]
        self.nodes["extra"] = {"criterion": "Extra"}
        report = self.compare(1)
        self.assertEqual(report["removed"], ["generator"])
        self.assertEqual(report["review"], ["extra"])

    def test_invalid_manifests(self):
        cases = [
            ({"bad": True}, "OGK-EVIDENCE-009"),
            ({}, "OGK-EVIDENCE-010"),
            ({"criterion": ""}, "OGK-EVIDENCE-011"),
            ({"criterion": "x", "depends": "y"}, "OGK-EVIDENCE-012"),
            ({"sha256": "bad"}, "OGK-EVIDENCE-013"),
            ({"criterion": "x", "depends": ["absent"]}, "OGK-EVIDENCE-015"),
            ({"criterion": "x", "depends": ["self"]}, "OGK-EVIDENCE-016"),
        ]
        for value, code in cases:
            with self.subTest(code=code), self.assertRaises(OgkError) as caught:
                impact_report(self.data, {"items": {"self": value}})
            self.assertEqual(caught.exception.code, code)
        with self.assertRaises(OgkError) as caught:
            impact_report({}, self.data)
        self.assertEqual(caught.exception.code, "OGK-EVIDENCE-014")
