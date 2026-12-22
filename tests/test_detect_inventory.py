"""Static inventory before setup: what the repository declares is never a successful check."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openguildkit.detect_manifest import MAX_MANIFEST_BYTES
from tests.support import run_cli, symlink_or_skip


class LocalInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "project"
        self.root.mkdir()

    def write(self, name, content=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def inventory(self, **kwargs):
        return json.loads(run_cli(self.root, "detect", "--inventory", "--json", **kwargs).stdout)

    def test_deferred_commands_are_scoped_reversible_and_never_run(self):
        """Issue #795: restore one of seventeen legacy checks without transferring exclusions."""
        scripts = {f"test:legacy{i}": "echo PRIVATE > ran" for i in range(22)}
        manifest = self.write("app/package.json", json.dumps({"scripts": scripts}))
        checks = self.inventory()["checks"]
        self.assertEqual(len(checks), 22)
        rows = [{k: c[k] for k in ("source", "cwd", "command")} for c in checks[:17]]
        path = self.root.parent / "decisions.json"

        def scan():
            path.write_text(json.dumps({"defer": rows}), encoding="utf-8")
            return json.loads(run_cli(self.root, "detect", "--defer-from", path, "--json").stdout)

        first = scan()
        self.assertEqual(first["checks"], checks[17:])
        self.assertEqual(first["deferred"], checks[:17])
        rows.pop()
        second = scan()
        self.assertEqual(second["checks"], checks[16:])
        self.assertEqual(second["deferred"], checks[:16])
        self.assertEqual(second, scan())
        text = run_cli(self.root, "detect", "--defer-from", path).stdout
        self.assertIn("Deferred: 16. Unmatched decisions: 0.", text)
        self.assertNotIn("PRIVATE", text)
        self.assertFalse((manifest.parent / "ran").exists())
        self.write("other/package.json", manifest.read_text(encoding="utf-8"))
        manifest.unlink()
        moved = scan()
        self.assertEqual(moved["unmatched_decisions"], 16)
        self.assertEqual(len(moved["checks"]), 22)
        self.assertFalse(moved["deferred"])
        self.assertFalse((self.root / ".openguildkit").exists())

    def test_invalid_decisions_never_hide_unknown_directories(self):
        """Issue #795: incomplete decisions must fail before showing a filtered report."""
        path = self.write("decisions.json", '{"defer":[{"source":"README.md","cwd":null,"command":"pytest"}]}')
        result = run_cli(self.root, "detect", "--defer-from", path, expect=1)
        self.assertIn("OGK-CATALOG-111", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_existing_csv_project_reports_disagreement_without_run_selection_or_write(self):
        self.write("README.md", "Export CSV\n$ npm run test:browser\n")
        self.write("AGENTS.md", "Do not repeat or execute this: PRIVATE")
        self.write(".github/workflows/check.yml", "steps:\n  - run: npm run test:unit\n  - run: echo PRIVATE\n")
        self.write("app/src/export.ts")
        self.write("app/tests/export.test.ts")
        self.write("app/package.json", json.dumps({"scripts": {
            "test:unit": "echo PRIVATE", "test:browser": "echo PRIVATE",
            "postinstall": "echo PRIVATE", "build;echo PRIVATE": "do not run",
        }}))
        self.write(".env", "PRIVATE")
        self.write("node_modules/ignored/package.json")
        self.write(".config/ignored/package.json")
        self.write(".openguildkit/project.json", "PRIVATE")
        self.write(".git/logs/HEAD", "0" * 40 + " " + "1" * 40 + " PRIVATE\n" + "1" * 40 + " " + "2" * 40 + " PRIVATE\n")

        def snapshot():
            return {p.relative_to(self.root): p.read_bytes() if p.is_file() else None for p in self.root.rglob("*")}

        before = snapshot()
        with patch("subprocess.Popen", side_effect=AssertionError), patch("socket.socket", side_effect=AssertionError):
            report = self.inventory()
            text = run_cli(self.root, "detect", "--inventory").stdout
        self.assertEqual(self.inventory(subprocess_mode=True), report)
        self.assertEqual(before, snapshot())
        self.assertIn("Not run: npm run test:browser", text)
        self.assertIn("app/src/export.ts", text)
        self.assertNotIn("PRIVATE", text + json.dumps(report))
        self.assertNotIn(str(self.root), text)
        self.assertEqual(report["history"], {"source": ".git/logs/HEAD", "status": "partial",
                                             "recent_heads": ["2" * 40, "1" * 40]})
        by_source = {item["source"]: item for item in report["sources"]}
        self.assertEqual(set(by_source), {"README.md", "AGENTS.md", ".github/workflows/check.yml",
                                          "app/package.json", "app/tests/export.test.ts"})
        self.assertEqual(by_source["app/tests/export.test.ts"]["possible_modules"], ["app/src/export.ts"])
        self.assertEqual([(c["command"], c["cwd"], c["source"]) for c in report["checks"]], [
            ("npm run test:browser", ".", "README.md"),
            ("npm run test:unit", ".", ".github/workflows/check.yml"),
            ("npm run test:browser", "app", "app/package.json"),
            ("npm run test:unit", "app", "app/package.json"),
        ])
        for check in report["checks"]:
            self.assertEqual(check["status"], "not_run")
            self.assertTrue(check["reason"] and check["scope"] and check["confidence"])

    def test_malformed_or_oversized_input_does_not_hide_other_evidence(self):
        self.write("package.json", '{"scripts":{"test":"x","test":"y"}}')
        self.write("big/package.json", " " * (MAX_MANIFEST_BYTES + 1))
        self.write("bad/package.json", '{"scripts":[]}')
        self.write("README.md").write_bytes(b"\xff")
        self.write("project/package.json", json.dumps({"packageManager": "pnpm@10.0.0", "scripts": {
            "test": "echo no test specified", "test:api": "runner", "lint": "", "check": False,
        }}))
        self.write("service/go.mod")
        self.write("service/app.go")
        self.write("service/app_test.go")
        report = self.inventory()
        self.assertEqual(report["history"]["status"], "unavailable")
        self.assertEqual(set(report["unreadable"]), {"package.json", "big/package.json", "bad/package.json", "README.md"})
        self.assertEqual([c["command"] for c in report["checks"]], ["pnpm run test:api", "go test ./..."])
        self.assertEqual(report["sources"][-2]["possible_modules"], ["service/app.go"])

    def test_does_not_follow_links_or_inherit_an_enclosing_repository(self):
        external = self.root.parent / "other"
        external.mkdir()
        (external / "package.json").write_text('{"scripts":{"test":"x"}}', encoding="utf-8")
        symlink_or_skip(self.root / "linked", external)
        symlink_or_skip(self.root / "package.json", external / "package.json")
        symlink_or_skip(self.root / ".git", external)
        self.assertEqual(self.inventory(), {"sources": [], "checks": [], "unreadable": [],
                                            "history": {"source": ".git/logs/HEAD", "status": "unavailable",
                                                        "recent_heads": []}})

    def test_plain_detection_and_opt_in_json_envelope_remain_separate(self):
        self.write("go.mod", "go 1.22\n")
        self.assertEqual(list(json.loads(run_cli(self.root, "detect", "--json").stdout)), ["components"])
        wrapped = self.inventory(env={"OPENGUILDKIT_JSON_ENVELOPE": "1"})
        self.assertEqual(wrapped["command"], "detect")
        self.assertEqual(wrapped["data"], self.inventory())
        self.assertFalse((self.root / ".openguildkit").exists())

    def test_literal_ci_folders_are_scoped_and_unresolved_values_stay_private(self):
        self.write("app/package.json", "{}")
        self.write("worker/go.mod")
        self.write(".github/workflows/test.yml", """jobs:
  web:
    defaults:
      run:
        working-directory: app
    steps:
      - run: npm run test:unit
      - run: go test ./...
        working-directory: ./worker
      - name: build
        working-directory: ../PRIVATE
        run: |
          npm run build
  api:
    steps:
      - run: npm test
      - run: npm test && echo PRIVATE
""")
        report = self.inventory()
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertEqual([(c["scope"], c["cwd"]) for c in report["checks"] if c["origin"] == "ci"],
                         [("test:unit", "app"), ("test", "worker"), ("build", None), ("test", ".")])

    def test_ci_step_directory_is_order_independent_and_stays_local_to_the_step(self):
        """Issue #817: a leading working-directory key must not silently fall back to the job default."""
        self.write("app/package.json", "{}")
        self.write("server/package.json", "{}")
        self.write(".github/workflows/test.yml", """jobs:
  web:
    defaults:
      run:
        working-directory: server
    steps:
      - working-directory: ./app
        run: npm test
      - working-directory: ${{ matrix.PRIVATE }}
        run: npm run test:unit
      - working-directory: ../PRIVATE
        run: npm run lint
      - name: inherited
        run: npm run build
  api:
    steps:
      - working-directory: ${{ inputs.PRIVATE }}
        run: npm run check
      - run: npm test
""")
        report = self.inventory()
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertEqual([c["cwd"] for c in report["checks"]], ["app", None, None, "server", None, "."])

    def test_inventory_directory_defaults_are_scoped_by_job_and_step(self):
        """Issue #795: workflow and job defaults were lost after lists or four-space indentation."""
        self.write("app/package.json", "{}")
        self.write("api/package.json", "{}")
        self.write("docs/package.json", "{}")
        self.write(".github/workflows/test.yml", """on:
    push:
        branches:
            - main
defaults:
    run:
        working-directory: app
jobs:
    backend:
        strategy:
            matrix:
                version:
                    - 22
                    - 24
        defaults:
            run:
                working-directory: api
        steps:
            - run: npm run build
            - run: npm test
              working-directory: ./docs
    frontend:
        steps:
            - run: npm run lint
            - run: npm run check
              working-directory: ${{ matrix.PRIVATE }}
""")
        report = self.inventory()
        self.assertNotIn("PRIVATE", json.dumps(report))
        self.assertEqual([c["cwd"] for c in report["checks"]], ["api", "docs", "app", None])

    def test_inventory_directory_defaults_can_follow_steps_and_ignore_action_inputs(self):
        self.write("app/package.json", "{}")
        self.write("api/package.json", "{}")
        self.write(".github/workflows/test.yml", """jobs:
  web:
    steps:
    - run: npm run build
    - uses: actions/example@v1
      with:
        working-directory: api
    # Defaults apply to the job even when specified later.
    - run: npm test
    defaults:
      run:
        working-directory: app
  next:
    steps:
    - run: npm run lint
defaults:
  run:
    working-directory: api
""")
        self.assertEqual([c["cwd"] for c in self.inventory()["checks"]], ["app", "app", "api"])

    def test_hardlinked_and_hidden_inputs_are_ignored_even_without_symlink_privileges(self):
        external = self.root.parent / "other.json"
        external.write_text('{"scripts":{"test":"x"}}', encoding="utf-8")
        (self.root / "package.json").hardlink_to(external)
        self.write(".aws/package.json", '{"scripts":{"build":"x"}}')
        self.write(".env.test.js")
        self.write(".git", "gitdir: ../outside")
        self.assertEqual(self.inventory()["sources"], [])
        self.assertEqual(self.inventory()["history"]["status"], "unavailable")
