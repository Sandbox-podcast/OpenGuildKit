"""Machine checks in the bundled catalog: which rules carry one, why the others need a person, and task verify."""

import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from openguildkit.catalog import CatalogError, load_catalog, validate_entry
from openguildkit.patterns import is_stack_pattern
from openguildkit.rule_checks import evaluate_check
from openguildkit.storage import write_json
from tests.support import CapturedCli

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "request-status"
TASK = "request-status"
# The regulation packs whose every rule carries a machine check or the reason only a person can verify it.
REGULATIONS = ("gdpr", "dora", "nis2", "iso-27001", "pci-dss", "eu-ai-act", "cyber-resilience-act",
               "european-accessibility-act")
# Regulation packs without a machine check: every rule names a record, a contract, a legal assessment or a
# behaviour that shows only in a running system, so its `manual` field says why a person verifies it.
PERSON_ONLY = {"gdpr", "dora", "eu-ai-act", "european-accessibility-act"}
# Stack packs without a machine check, with the reason: their rules are about behaviour under test, a running
# system or a judgement, and no literal text or field of a file says whether the rule is met.
STACK_EXCEPTIONS = {
    "api-design": "the contract and the status codes are judged against the behaviour of each endpoint",
    "go-database": "context, transactions and cleanup show in integration tests, not in a literal text",
    "kubernetes-gitops": "drift, pruning and recovery show in the controller's preview of a test environment",
    "mobile-accessibility": "labels, text sizes and targets are checked with VoiceOver, TalkBack and the scanners",
    "mobile-store-release": "store answers, rollouts and signing live in App Store Connect and Play Console",
    "playwright": "locators, isolation and flakiness are judged on the test code and the CI report",
    "postgresql": "constraints, migrations and query plans are judged on representative data",
    "pytest": "fixture scope and parameterization are judged on the tests themselves",
    "python": "style, typing and packaging run through the project's own formatter, type checker and build",
    "react-native": "secrets, token storage and deep links are judged on what each value holds, not on a literal text",
    "spring-boot": "settings, transaction boundaries and HTTP tests are judged in the application context",
    "terraform-kubernetes": "plans, state access and probes are reviewed in the infrastructure tools",
}


def pack(rules, pack_id="team-rules"):
    return {"id": pack_id, "title": "Team rules", "version": "1.0.0", "description": "Rules of the team.",
            "sources": [], "rules": rules}


def stack_packs(catalog):
    return sorted({pack_id for pattern in catalog["patterns"].values() if is_stack_pattern(pattern)
                   for pack_id in pattern["packs"]})


class ManualReasonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def test_a_rule_names_why_only_a_person_can_verify_it_or_carries_a_check(self):
        # OGK-CATALOG-031
        validate_entry("packs", pack([{"id": "a", "instruction": "Ask the owner.", "verification": "Link it.",
                                        "manual": "The register lives outside the repository."}]))
        check = {"kind": "file-exists", "paths": ["SECURITY.md"]}
        with self.assertRaisesRegex(CatalogError, "manual"):
            validate_entry("packs", pack([{"id": "a", "check": check, "manual": "A person reads it."}]))
        for reason in ("", "Two\nlines", 3):
            with self.subTest(reason=reason), self.assertRaises(CatalogError):
                validate_entry("packs", pack([{"id": "a", "instruction": "Do it.", "verification": "Look.",
                                                "manual": reason}]))

    def test_every_regulation_rule_has_a_check_or_the_reason_a_person_verifies_it(self):
        for pack_id in REGULATIONS:
            for rule in self.catalog["packs"][pack_id]["rules"]:
                with self.subTest(pack=pack_id, rule=rule["id"]):
                    self.assertNotEqual("check" in rule, "manual" in rule)
            machine = [rule["id"] for rule in self.catalog["packs"][pack_id]["rules"] if "check" in rule]
            with self.subTest(pack=pack_id):
                self.assertEqual(not machine, pack_id in PERSON_ONLY, machine)

    def test_each_stack_pack_has_a_text_or_field_check_or_a_stated_exception(self):
        for pack_id in stack_packs(self.catalog):
            kinds = {rule["check"]["kind"] for rule in self.catalog["packs"][pack_id]["rules"] if "check" in rule}
            with self.subTest(pack=pack_id):
                if pack_id in STACK_EXCEPTIONS:
                    self.assertEqual(kinds, set(), "remove the exception: the pack has a check now")
                else:
                    self.assertTrue(kinds & {"text", "field"}, kinds)
        self.assertLessEqual(set(STACK_EXCEPTIONS), set(stack_packs(self.catalog)))
        for name in ("django", "express", "typescript", "fastapi", "nextjs"):
            self.assertNotIn(name, STACK_EXCEPTIONS)

    def test_the_catalog_keeps_at_least_twenty_machine_checks(self):
        checks = [f"{pack_id}/{rule['id']}" for pack_id, record in self.catalog["packs"].items()
                  for rule in record["rules"] if "check" in rule]
        self.assertGreaterEqual(len(checks), 20, checks)

    def test_owasp_asvs_names_identified_requirements_of_edition_5_0(self):
        record = self.catalog["packs"]["owasp-asvs"]
        text = " ".join(rule["instruction"] for rule in record["rules"])
        for chapter, requirements in (("V6 Authentication", ("6.2.1", "6.3.1")),
                                      ("V8 Authorization", ("8.2.1", "8.2.2", "8.3.1")),
                                      ("V2 Validation and Business Logic", ("2.2.1", "2.2.2"))):
            with self.subTest(chapter=chapter):
                self.assertIn(f"ASVS 5.0 chapter {chapter}", text)
                for requirement in requirements:
                    self.assertIn(requirement, text)
        urls = [source["url"] for source in record["sources"]]
        self.assertIn("https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md", urls)


class StackCheckTests(unittest.TestCase):
    """Each stack check passes on a file that meets its rule and fails on one that does not."""

    CASES = {
        "typescript": ("tsconfig.json", '{"compilerOptions": {"strict": true}}', '{"compilerOptions": {"strict": false}}'),
        "django": ("shop/forms.py", 'fields = ["name", "email"]', 'fields = "__all__"'),
        "express": ("package.json", '{"engines": {"node": ">=22"}}', '{"name": "api"}'),
        "fastapi": ("app/main.py", "app = FastAPI(lifespan=lifespan)", '@app.on_event("startup")'),
        "nextjs": ("next.config.js", "module.exports = {}", "module.exports = {typescript: {ignoreBuildErrors: true}}"),
        "react": ("eslint.config.js", "rules: {'react-hooks/rules-of-hooks': 'error'}",
                  "rules: {'react-hooks/rules-of-hooks': 'off'}"),
        "vue": ("web/package.json", '{"scripts": {"type-check": "vue-tsc --noEmit"}}', '{"name": "web"}'),
        "angular": ("tsconfig.json", '{"angularCompilerOptions": {"strictTemplates": true}}',
                    '{"angularCompilerOptions": {"strictTemplates": false}}'),
        "rails": (".gitignore", "/config/master.key\n", "/tmp\n"),
        "laravel": ("app/Models/User.php", "protected $fillable = ['name'];", "protected $guarded = [];"),
        "symfony": (".env.prod", "APP_DEBUG=0\n", "APP_DEBUG=1\n"),
        "symfony-security": (".gitignore", "/.env.local\n", "/var/\n"),
        "container-images": ("Dockerfile", "FROM python:3.13-slim@sha256:abc", "FROM python:latest"),
        "gitlab-ci-security": (".gitlab-ci.yml", "image: node:22.11", "image: node:latest"),
        "github-actions-security": (".github/workflows/ci.yml", "permissions:\n  contents: read", "on: push"),
        "aws-iam": ("infra/main.tf", 'resource "aws_iam_role" "app" {}', 'resource "aws_iam_access_key" "ci" {}'),
        "android-app": ("app/src/main/AndroidManifest.xml", "<application />",
                        '<application android:usesCleartextTraffic="true" />'),
        "ios-app": ("App/Info.plist", "<dict></dict>", "<key>NSAllowsArbitraryLoads</key><true/>"),
        "kotlin-service": ("build.gradle.kts", "kotlin { compilerOptions { allWarningsAsErrors.set(true) } }",
                           "kotlin { jvmToolchain(21) }"),
        "ktor-server": ("src/main/kotlin/App.kt", 'install(CORS) { allowHost("app.example.test") }',
                        "install(CORS) { anyHost() }"),
        "aspnet-core": ("appsettings.json", '{"ConnectionStrings": {"Db": "Host=db"}}',
                        '{"ConnectionStrings": {"Db": "Host=db;Password=example"}}'),
        "pci-dss": (".pre-commit-config.yaml", "- repo: https://github.com/gitleaks/gitleaks", "repos: []"),
        "chaosfolk-e2e": (".github/workflows/ci.yml", "      - run: chaosfolk regression run", "      - run: npm test"),
        "rust-cargo": ("Cargo.toml", '[package]\nname = "svc"\nrust-version = "1.82"\n', '[package]\nname = "svc"\n'),
        "rust-dependencies": (".github/workflows/ci.yml", "      - run: cargo build --locked", "      - run: cargo build"),
        "go": (".github/workflows/ci.yml", "      - run: go vet ./...\n", "      - run: go build ./...\n"),
        "go-dependencies": (".github/workflows/ci.yml", "      - run: govulncheck ./...\n", "      - run: go build ./...\n"),
        "c-cpp-build": ("CMakeLists.txt", "set(CMAKE_C_STANDARD 11)\n", "project(tool C)\n"),
        "svelte": ("package.json", '{"devDependencies": {"svelte-check": "^4.0.0"}}', '{"name": "web"}'),
        "sveltekit": ("svelte.config.js", "kit: { csp: { mode: 'auto' } }",
                      "kit: { csrf: { checkOrigin: false } }"),
        "expo": (".gitignore", "node_modules/\n.env*.local\n", "node_modules/\n"),
        "flutter": ("analysis_options.yaml", "include: package:flutter_lints/flutter.yaml\n", "linter:\n  rules: []\n"),
        "dbt": ("dbt_project.yml", "name: shop\nrequire-dbt-version: \">=1.10.0,<3.0.0\"\n", "name: shop\n"),
        "apache-airflow": ("tests/test_dags.py", "from airflow.dag_processing.dagbag import DagBag\n",
                           "def test_nothing():\n    pass\n"),
        "elixir-mix": (".github/workflows/ci.yml", "      - run: mix format --check-formatted\n",
                       "      - run: mix test\n"),
        "phoenix": ("lib/shop_web/router.ex", "pipeline :browser do\n  plug :protect_from_forgery\nend\n",
                    "pipeline :browser do\n  plug :fetch_session\nend\n"),
        "agentic-application-security": (".mcp.json", '{"mcpServers": {"docs": {"command": "npx", "args": ["-y", "docs-mcp@1.4.2"]}}}',
                                         '{"mcpServers": {"docs": {"command": "npx", "args": ["-y", "docs-mcp@latest"]}}}'),
    }

    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def test_each_stack_check_passes_and_fails_on_a_test_project(self):
        covered = set()
        for pack_id, (path, good, bad) in self.CASES.items():
            checks = [rule for rule in self.catalog["packs"][pack_id]["rules"] if "check" in rule]
            self.assertTrue(checks, pack_id)
            for content, expected in ((good, "passed"), (bad, "failed")):
                with self.subTest(pack=pack_id, expected=expected), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    (root / path).parent.mkdir(parents=True, exist_ok=True)
                    (root / path).write_text(content, encoding="utf-8")
                    outcomes = {evaluate_check(root, rule["check"])["status"] for rule in checks}
                    self.assertIn(expected, outcomes)
            covered.add(pack_id)
        expected = set(stack_packs(self.catalog)) - set(STACK_EXCEPTIONS)
        self.assertEqual(expected - covered, set())

    def test_issue_637_each_check_observes_its_own_witness(self):
        """Issue #637: a passing check in a pack must not stand in for another rule of that pack."""
        # Five independent signals, but six verdicts: NIS2 and the CRA share the disclosure policy.
        signals = (
            ("docs/SECURITY.md", "Report an issue to team@example.test.", None,
             ("nis2/publish-vulnerability-handling", "cyber-resilience-act/publish-disclosure-policy")),
            (".github/dependabot.yml", "version: 2\nupdates: []\n", None, ("iso-27001/annex-a-dependency-updates",)),
            ("service/gradle.lockfile", "empty=\n", None, ("kotlin-service/lock-resolved-dependency-versions",)),
            ("lib/shop_web/router.ex", "plug :protect_from_forgery\nplug :put_secure_browser_headers\n",
             "plug :protect_from_forgery\n", ("phoenix/keep-secure-browser-headers",)),
            ("config/runtime.exs", 'config :shop, url: System.get_env("SHOP_URL")', "import Config",
             ("phoenix/load-secrets-at-runtime",)),
        )
        checks = {f"{pack_id}/{rule['id']}": rule["check"] for pack_id, pack in self.catalog["packs"].items()
                  for rule in pack["rules"] if "check" in rule}
        for enabled in product((False, True), repeat=len(signals)):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory() as folder:
                root, expected = Path(folder), {}
                for active, (path, good, bad, ids) in zip(enabled, signals, strict=True):
                    content = good if active else bad
                    if content is not None:
                        (root / path).parent.mkdir(parents=True, exist_ok=True)
                        (root / path).write_text(content, encoding="utf-8")
                    expected.update(dict.fromkeys(ids, "passed" if active else "failed"))
                for name, status in expected.items():
                    result = evaluate_check(root, checks[name])
                    self.assertEqual(result["status"], status, (name, result))
                    self.assertTrue(result["evidence"], name)

    def test_the_kotlin_source_checks_read_the_main_sources_of_every_module_and_skip_the_tests(self):
        checks = {f"{pack_id}/{rule['id']}": rule["check"] for pack_id in ("kotlin-service", "ktor-server")
                  for rule in self.catalog["packs"][pack_id]["rules"] if "check" in rule}
        cases = {
            "kotlin-service/scope-coroutines-to-a-lifecycle": "GlobalScope.launch { poll() }",
            "ktor-server/harden-session-cookies": "cookie<Session>(\"s\", SessionStorageMemory())",
            "ktor-server/restrict-cors-origins": "install(CORS) { anyHost() }",
        }
        for rule, content in cases.items():
            for path, expected in (("src/main/kotlin/App.kt", "failed"), ("server/api/src/main/kotlin/a/b/App.kt", "failed"),
                                   ("src/test/kotlin/AppTest.kt", "passed"), ("src/main/resources/app.conf", "passed")):
                with self.subTest(rule=rule, path=path), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    (root / path).parent.mkdir(parents=True, exist_ok=True)
                    (root / path).write_text(content, encoding="utf-8")
                    self.assertEqual(evaluate_check(root, checks[rule])["status"], expected)

    def test_the_gradle_checks_find_the_build_files_of_the_root_and_of_a_module(self):
        pack = self.catalog["packs"]["kotlin-service"]
        checks = {rule["id"]: rule["check"] for rule in pack["rules"] if "check" in rule}
        for path in ("build.gradle.kts", "server/build.gradle", "buildSrc/src/main/kotlin/conventions.gradle.kts",
                     "build-logic/conventions/src/main/kotlin/Conventions.kt"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text("compilerOptions { allWarningsAsErrors = true }", encoding="utf-8")
                self.assertEqual(evaluate_check(root, checks["treat-warnings-as-errors"])["status"], "passed")
        for present in ("gradle/libs.versions.toml", "services/api/gradle/libs.versions.toml"):
            with self.subTest(path=present), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / present).parent.mkdir(parents=True)
                (root / present).write_text("[versions]\n", encoding="utf-8")
                self.assertEqual(evaluate_check(root, checks["declare-versions-in-a-catalog"])["status"], "passed")
        with tempfile.TemporaryDirectory() as directory:
            for rule in ("declare-versions-in-a-catalog", "lock-resolved-dependency-versions"):
                self.assertEqual(evaluate_check(Path(directory), checks[rule])["status"], "failed")


class AgentNativePackTests(unittest.TestCase):
    """Issue #521: the agent-native-engineering pack had a machine check on 1 rule of 8, and the `size` kind served no rule."""

    CHECKED = ["budget-agent-instructions", "offer-a-targeted-check", "keep-a-repository-map",
               "keep-oversight-out-of-agent-reach", "keep-a-fix-ledger", "brief-subagents-with-a-contract"]
    CONFORMING = {
        "AGENTS.md": "# Working here\n\nRun `python scripts/check_fast.py`.\n",
        "CLAUDE.md": "@AGENTS.md\n",
        "scripts/check_fast.py": "print('ok')\n",
        "docs/agents/map.json": '{"modules": []}',
        ".github/CODEOWNERS": "* @owner\n/.github/workflows/ @owner\n",
        "docs/agents/fixes.jsonl": "",
        ".claude/agents/reviewer.md": "Read the diff named in the brief, then stop and return the verdict.\n",
    }

    @classmethod
    def setUpClass(cls):
        cls.pack = load_catalog()["packs"]["agent-native-engineering"]
        cls.checks = {rule["id"]: rule["check"] for rule in cls.pack["rules"] if "check" in rule}

    def outcomes(self, root):
        return {rule_id: evaluate_check(root, check)["status"] for rule_id, check in self.checks.items()}

    def test_six_rules_carry_a_check_and_each_other_rule_says_why_a_person_verifies_it(self):
        self.assertEqual(sorted(self.checks), sorted(self.CHECKED))
        for rule in self.pack["rules"]:
            with self.subTest(rule=rule["id"]):
                self.assertNotEqual("check" in rule, "manual" in rule)
        self.assertEqual(self.pack["version"], "1.2.0")
        self.assertIn("size", {check["kind"] for check in self.checks.values()})

    def test_a_conforming_project_passes_and_an_agents_file_over_8000_bytes_fails_its_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, content in self.CONFORMING.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(content, encoding="utf-8")
            self.assertEqual(set(self.outcomes(root).values()), {"passed"}, self.outcomes(root))
            (root / "AGENTS.md").write_text("x" * 8001, encoding="utf-8")
            outcomes = self.outcomes(root)
            self.assertEqual(outcomes.pop("budget-agent-instructions"), "failed")
            self.assertEqual(set(outcomes.values()), {"passed"})
            self.assertIn("AGENTS.md is 8001 bytes, above 8000",
                          evaluate_check(root, self.checks["budget-agent-instructions"])["evidence"])
            (root / "AGENTS.md").write_text("x" * 8000, encoding="utf-8")
            self.assertEqual(self.outcomes(root)["budget-agent-instructions"], "passed")

    def test_a_bare_project_fails_what_a_file_can_settle(self):
        with tempfile.TemporaryDirectory() as directory:
            outcomes = self.outcomes(Path(directory))
        self.assertEqual({rule for rule, status in outcomes.items() if status == "passed"},
                         {"budget-agent-instructions"})

    def test_issue_521_an_agent_file_without_a_stop_condition_fails_the_brief_contract(self):
        """Issue #521: brief-subagents-with-a-contract had no machine check."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".claude" / "agents").mkdir(parents=True)
            (root / ".claude" / "agents" / "reviewer.md").write_text("Stop after the diff.\n", encoding="utf-8")
            check = self.checks["brief-subagents-with-a-contract"]
            self.assertEqual(evaluate_check(root, check)["status"], "passed")
            (root / ".claude" / "agents" / "writer.md").write_text("Write the page.\n", encoding="utf-8")
            failed = evaluate_check(root, check)
            self.assertEqual(failed["status"], "failed")
            self.assertIn(".claude/agents/writer.md", failed["evidence"])

    def test_this_repository_meets_the_checks_of_the_pack(self):
        self.assertEqual(set(self.outcomes(Path(__file__).resolve().parents[1]).values()), {"passed"})


class PackCheckCases:
    """Each machine check of the packs in CHECKED passes on the GOOD repository, which meets its rule, and fails on
    the BAD one, which does not; a rule that needs a person to judge it carries no check (JUDGED)."""

    GOOD: dict[str, str] = {}
    BAD: dict[str, str] = {}
    CHECKED: dict[str, list[str]] = {}
    JUDGED: dict[str, list[str]] = {}

    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def outcomes(self, files):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, content in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(content, encoding="utf-8")
            return {f"{pack_id}/{rule['id']}": evaluate_check(root, rule["check"])["status"]
                    for pack_id in self.CHECKED for rule in self.catalog["packs"][pack_id]["rules"] if "check" in rule}

    def test_the_rules_with_a_check_are_the_ones_a_file_can_settle(self):
        for pack_id in self.CHECKED:
            rules = self.catalog["packs"][pack_id]["rules"]
            with self.subTest(pack=pack_id):
                self.assertEqual([rule["id"] for rule in rules if "check" in rule], self.CHECKED[pack_id])
                self.assertEqual([rule["id"] for rule in rules if "check" not in rule], self.JUDGED[pack_id])

    def test_every_check_passes_on_a_repository_that_meets_its_rule(self):
        outcomes = self.outcomes(self.GOOD)
        self.assertEqual({status for status in outcomes.values()}, {"passed"}, outcomes)

    def test_every_check_fails_on_a_repository_that_does_not(self):
        outcomes = self.outcomes(self.BAD)
        self.assertEqual({status for status in outcomes.values()}, {"failed"}, outcomes)


class RustCheckTests(PackCheckCases, unittest.TestCase):
    """The checks of the two Rust packs."""

    GOOD = {
        "Cargo.toml": '[workspace]\nmembers = ["crates/*"]\n\n[workspace.package]\nrust-version = "1.82"\n\n'
                      '[workspace.lints.rust]\nunsafe_code = "forbid"\n\n'
                      '[workspace.lints.clippy]\nunwrap_used = "deny"\nexpect_used = "deny"\n',
        "Cargo.lock": "# This file is automatically @generated by Cargo.\nversion = 4\n",
        ".github/workflows/ci.yml": "jobs:\n  check:\n    env:\n      CARGO_BUILD_WARNINGS: deny\n    steps:\n"
                                    "      - run: cargo fmt --all -- --check\n      - run: cargo clippy --locked\n"
                                    "      - run: cargo audit\n",
    }
    BAD = {
        "Cargo.toml": '[package]\nname = "svc"\nedition = "2021"\n',
        ".github/workflows/ci.yml": "jobs:\n  check:\n    steps:\n      - run: cargo build\n      - run: cargo test\n",
    }
    CHECKED = {"rust-cargo": ["declare-rust-version", "refuse-warnings-in-ci", "check-formatting", "bound-unsafe-code",
                              "deny-panicking-lints-in-services"],
               "rust-dependencies": ["commit-cargo-lock", "build-with-locked", "audit-advisories"]}
    JUDGED = {"rust-cargo": ["document-unsafe-code", "return-errors-on-the-request-path"],
              "rust-dependencies": ["restrict-dependency-sources", "check-crate-licences"]}

    def test_a_formatting_job_that_rewrites_files_does_not_count_as_a_check(self):
        outcomes = self.outcomes({".github/workflows/ci.yml": "      - run: cargo fmt --all\n"})
        self.assertEqual(outcomes["rust-cargo/check-formatting"], "failed")


class GoCheckTests(PackCheckCases, unittest.TestCase):
    """Issues #642 and #643: a Go module got no rule on its Go version, tests, vet, gofmt, races, go.sum or
    vulnerabilities; each check of the two Go packs passes on a repository that meets its rule and fails on one that
    does not."""

    GOOD = {
        "go.mod": "module example.test/orders\n\ngo 1.23\n",
        ".gitignore": "/bin/\n",
        ".github/workflows/ci.yml": "jobs:\n  test:\n    steps:\n      - uses: actions/setup-go@v5\n        with:\n"
                                    "          go-version-file: go.mod\n      - run: test -z \"$(gofmt -l .)\"\n"
                                    "      - run: go vet ./...\n      - run: go test -race ./...\n"
                                    "      - run: govulncheck ./...\n",
    }
    BAD = {
        "go.mod": "module example.test/orders\n\ngo 1.23\n",
        ".gitignore": "/bin/\ngo.sum\n",
        ".github/workflows/ci.yml": "jobs:\n  build:\n    steps:\n      - uses: actions/setup-go@v5\n        with:\n"
                                    "          go-version: stable\n      - run: go build ./...\n",
    }
    CHECKED = {"go": ["run-the-declared-go-version", "block-on-failing-tests", "run-go-vet", "check-gofmt",
                      "run-the-race-detector"],
               "go-dependencies": ["commit-go-sum", "scan-go-vulnerabilities"]}
    JUDGED = {"go": ["return-errors-on-the-request-path"],
              "go-dependencies": ["justify-replace-and-exclude", "check-module-licences"]}

    def test_a_formatting_job_that_rewrites_files_does_not_count_as_a_check(self):
        outcomes = self.outcomes({".github/workflows/ci.yml": "      - run: gofmt -w .\n      - run: go fmt ./...\n"})
        self.assertEqual(outcomes["go/check-gofmt"], "failed")

    def test_a_gitlab_job_names_its_go_version_in_its_image(self):
        pinned = self.outcomes({".gitlab-ci.yml": "image: golang:1.23\ntest:\n  script:\n    - go test ./...\n"})
        latest = self.outcomes({".gitlab-ci.yml": "image: golang:latest\ntest:\n  script:\n    - go test ./...\n"})
        self.assertEqual(pinned["go/run-the-declared-go-version"], "passed")
        self.assertEqual(latest["go/run-the-declared-go-version"], "failed")


class CCppCheckTests(PackCheckCases, unittest.TestCase):
    """Issue #646: a C or C++ project got no rule on warnings, sanitizers or its language standard; each check of the
    c-cpp-build pack passes on a build that meets its rule, with CMake, Meson or MSVC, and fails on one that does not."""

    GOOD = {
        "CMakeLists.txt": "cmake_minimum_required(VERSION 3.24)\nproject(app LANGUAGES C)\nset(CMAKE_C_STANDARD 11)\n"
                          "set(CMAKE_C_STANDARD_REQUIRED ON)\nset(CMAKE_COMPILE_WARNING_AS_ERROR ON)\n",
        ".github/workflows/ci.yml": "      - run: cmake -S . -B build -DCMAKE_C_FLAGS=\"-fsanitize=address,undefined "
                                    "-fno-sanitize-recover=all\"\n      - run: ctest --test-dir build\n",
    }
    BAD = {
        "CMakeLists.txt": "project(app C)\nadd_compile_options(-Wall -Wextra)\n",
        ".github/workflows/ci.yml": "      - run: cmake -S . -B build && cmake --build build\n",
    }
    CHECKED = {"c-cpp-build": ["refuse-new-warnings", "run-sanitizers-on-the-tests", "record-the-language-standard"]}
    JUDGED = {"c-cpp-build": ["build-from-the-repository", "avoid-undefined-behaviour", "declare-third-party-code"]}

    def test_meson_and_msvc_builds_meet_the_checks_with_their_own_options(self):
        meson = self.outcomes({"meson.build": "project('app', 'cpp', default_options: ['cpp_std=c++20', 'werror=true', "
                                              "'b_sanitize=address,undefined'])\n"})
        msvc = self.outcomes({"CMakePresets.json": '{"configurePresets": [{"cacheVariables": {"CMAKE_CXX_STANDARD": "20", '
                                                   '"CMAKE_CXX_FLAGS": "/W4 /WX /fsanitize=address"}}]}'})
        self.assertEqual(set(meson.values()), {"passed"}, meson)
        self.assertEqual(set(msvc.values()), {"passed"}, msvc)

class DemoProjectTests(CapturedCli, unittest.TestCase):
    cli_output = "stdout"

    """On a demonstration project, task verify runs the machine checks of each active regulation pack."""

    PATTERNS = ["gdpr-personal-data", "dora-financial-entity", "nis2-essential-entity", "iso-27001-isms",
                "pci-dss-cardholder-data", "eu-ai-act-system", "cyber-resilience-act-product",
                "european-accessibility-act", "django", "node-express"]
    FILES = {
        "SECURITY.md": "Report vulnerabilities to security@example.test.",
        ".github/dependabot.yml": "version: 2\nupdates: []\n",
        ".github/workflows/ci.yml": "permissions:\n  contents: read\njobs:\n  scan:\n    steps:\n"
                                    "      - uses: gitleaks/gitleaks-action@v2\n      - run: syft . -o cyclonedx-json\n",
        "shop/forms.py": 'fields = ["name"]\n',
        "package.json": '{"name": "shop", "engines": {"node": ">=22"}}',
    }

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.catalog = load_catalog()

    def test_task_verify_runs_a_machine_check_of_each_active_regulation_pack(self):
        for name, content in self.FILES.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(content, encoding="utf-8")
        write_json(self.root / "profile.json", {"personal_data": "no", "name": "Shop", "stack": ["Python", "Django", "Express"], "packs": [],
                                                 "patterns": self.PATTERNS, "ask_every_rule": True, "checks": []})
        self.run_cli("init", "--answers", self.root / "profile.json")
        self.run_cli("task", "new", "--file", EXAMPLE / "brief.md", "--id", TASK)
        answers = {**json.loads((EXAMPLE / "answers.json").read_text(encoding="utf-8")), "data": "personal"}
        write_json(self.root / "answers.json", answers)
        self.run_cli("task", "consult", TASK, "--answers", self.root / "answers.json")
        template = json.loads(self.run_cli("task", "template", TASK))
        review = {"consultation_id": template["consultation_id"],
                  **json.loads((EXAMPLE / "review.json").read_text(encoding="utf-8"))}
        review["boards"] = [entry for entry in review["boards"] if entry["id"] in {b["id"] for b in template["boards"]}]
        write_json(self.root / "review.json", review)
        self.run_cli("task", "review", TASK, "--file", self.root / "review.json")
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value=TASK):
            self.run_cli("task", "decide", TASK, "--approve", "--by", "Camille Martin", "--reason", "Agreed")
        self.run_cli("task", "verify", TASK)
        recorded = {item["check"]: item for item in json.loads(self.run_cli("task", "show", TASK, "--json"))["result"]["checks"]}
        for pack_id in REGULATIONS:
            machine = [f"rule:{pack_id}/{rule['id']}" for rule in self.catalog["packs"][pack_id]["rules"]
                       if "check" in rule]
            with self.subTest(pack=pack_id):
                if pack_id in PERSON_ONLY:
                    self.assertEqual(machine, [])
                    continue
                self.assertTrue(machine)
                for check_id in machine:
                    self.assertEqual(recorded[check_id]["status"], "passed", recorded[check_id])
                    self.assertTrue(recorded[check_id]["evidence"])
        for check_id in ("rule:django/list-form-fields-explicitly", "rule:express/declare-node-engines"):
            self.assertEqual(recorded[check_id]["status"], "passed", recorded[check_id])


if __name__ == "__main__":
    unittest.main()
