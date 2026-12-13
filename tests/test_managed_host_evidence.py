"""The managed host evidence command reads only supplied fixtures, not a host installation."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ManagedHostEvidenceTests(unittest.TestCase):
    def test_issue_735_keeps_generation_readback_and_execution_distinct(self):
        """Issue #735: a generated value does not establish readback or runtime behavior."""
        script = Path(__file__).resolve().parents[1] / "scripts" / "managed_host_evidence.py"
        with tempfile.TemporaryDirectory() as folder:
            generated = Path(folder) / "generated.json"
            local = Path(folder) / "local.json"
            generated.write_text('{"allowManagedHooksOnly":true}', encoding="utf-8")
            command = [sys.executable, str(script), "--host", "claude-code", "--os", "Windows", "--version", "2.0",
                       "--generated", str(generated), "--local", str(local)]

            def run():
                return json.loads(subprocess.check_output(command))

            result = run()
            self.assertEqual(result["generated"], {"status": "read", "value": True})
            self.assertEqual(result["local_read"], {"status": "missing-file"})
            for text, expected in (("{", {"status": "invalid"}), ("{}", {"status": "absent"}),
                                   ('{"allowManagedHooksOnly":false}', {"status": "read", "value": False}),
                                   ('{"unrelated":"example"}', {"status": "outside-scope"})):
                with self.subTest(text=text):
                    local.write_text(text, encoding="utf-8")
                    result = run()
                    self.assertEqual(result["local_read"], expected)
                    self.assertEqual(result["runtime"], {"status": "unknown"})
                    self.assertEqual(local.read_text(encoding="utf-8"), text)
            local.write_text('{"allowManagedHooksOnly":false,"allowManagedHooksOnly":true}', encoding="utf-8")
            self.assertEqual(run()["local_read"], {"status": "invalid"})
            local.write_text("[" * 10_000 + "0" + "]" * 10_000, encoding="utf-8")
            self.assertEqual(run()["local_read"], {"status": "invalid"})
            command[3] = "codex"
            self.assertEqual(run()["local_read"], {"status": "outside-scope"})
