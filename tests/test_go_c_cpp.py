"""Go, C and C++ get their stack patterns and packs, and detect reads C and C++ from CMake and Meson build files."""

import tempfile
import unittest
from pathlib import Path

from openguildkit.catalog import load_catalog
from openguildkit.detect import components_for_profile, detect_stack
from openguildkit.project import profile_recommendations, validate_profile
from openguildkit.project_rules import resolved_profile
from openguildkit.rule_checks import evaluate_check


def write(root: Path, relative: str, content: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class NativeDetectionTests(unittest.TestCase):
    """Issue #647: detect names C and C++ from CMakeLists.txt and meson.build, so the c and cpp patterns can match."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def stacks(self):
        return {component["path"]: component["stack"] for component in detect_stack(self.root)["components"]}

    def test_cmake_project_languages_give_c_and_cpp_with_the_standard(self):
        write(self.root, "engine/CMakeLists.txt", "cmake_minimum_required(VERSION 3.20...3.28)\n"
              "# project(old LANGUAGES C)\nproject(engine VERSION 1.2 LANGUAGES CXX DESCRIPTION \"x\")\n"
              "set(CMAKE_CXX_STANDARD 20)\nadd_executable(app main.cpp util.c)\n")
        write(self.root, "codec/CMakeLists.txt", "project(codec C)\nset(CMAKE_C_STANDARD 11)\n")
        write(self.root, "mixed/CMakeLists.txt", "project(mixed)\nenable_language(C)\nenable_language(CXX)\n")
        write(self.root, "library/CMakeLists.txt", "project(lib)\ntarget_compile_features(lib PUBLIC cxx_std_17)\n")
        write(self.root, "bare/CMakeLists.txt", "project(bare)\nadd_custom_target(docs)\n")
        stacks = self.stacks()
        self.assertEqual(stacks["engine"], ["C++ 20", "CMake 3.20"])
        self.assertEqual(stacks["codec"], ["C 11", "CMake"])
        self.assertEqual(stacks["mixed"], ["C", "C++", "CMake"])
        self.assertEqual(stacks["library"], ["C++ 17", "CMake"])
        # CMake's default of C and C++ is not taken: nothing in the file names a language.
        self.assertEqual(stacks["bare"], ["CMake"])

    def test_meson_project_and_add_languages_give_the_languages_and_the_standards(self):
        write(self.root, "tool/meson.build", "project('tool', ['c', 'cpp'], version: '1.0',\n"
              "  default_options: ['c_std=c17', 'cpp_std=c++20'], meson_version: '>=1.1.0')\n")
        write(self.root, "late/meson.build", "project('late', version: '0.1')\nadd_languages('cpp', native: false)\n")
        write(self.root, "plain/meson.build", "# project('x', 'cpp')\nproject('plain', 'c')\n")
        stacks = self.stacks()
        self.assertEqual(stacks["tool"], ["C 17", "C++ 20", "Meson >=1.1.0"])
        self.assertEqual(stacks["late"], ["C++", "Meson"])
        self.assertEqual(stacks["plain"], ["C", "Meson"])

    def test_subdirectories_of_a_build_share_its_component_and_third_party_code_is_not_read(self):
        write(self.root, "CMakeLists.txt", "project(app LANGUAGES CXX)\nadd_subdirectory(src)\n")
        write(self.root, "src/CMakeLists.txt", "add_library(core core.cpp)\n")
        write(self.root, "src/hal/CMakeLists.txt", "add_library(hal hal.c)\n")
        write(self.root, "third_party/zlib/CMakeLists.txt", "project(zlib C)\n")
        write(self.root, "src/external/lua/CMakeLists.txt", "project(lua C)\n")
        write(self.root, "tools/gen/meson.build", "project('gen', 'c')\n")
        write(self.root, "tools/gen/sub/meson.build", "executable('x', 'x.cpp')\n")
        stacks = self.stacks()
        self.assertEqual(stacks, {".": ["C", "C++", "CMake"], "tools/gen": ["C", "C++", "Meson"]})
        evidence = {item["name"]: item["evidence"] for component in detect_stack(self.root)["components"]
                    if component["path"] == "." for item in component["evidence"]}
        self.assertEqual(evidence, {"C": "src/hal/CMakeLists.txt", "C++": "CMakeLists.txt", "CMake": "CMakeLists.txt"})

    def test_a_build_file_feeds_the_c_and_cpp_pattern_recommendations(self):
        write(self.root, "firmware/CMakeLists.txt", "project(fw LANGUAGES C)\n")
        write(self.root, "desktop/meson.build", "project('app', 'cpp')\n")
        components = components_for_profile(detect_stack(self.root))
        plan = profile_recommendations({"name": "Native", "roles": ["engineering"], "components": components},
                                       load_catalog())
        scopes = {pattern["id"]: pattern.get("scopes") for pattern in plan["matched"]}
        self.assertIn("c", scopes)
        self.assertIn("cpp", scopes)


class GoCAndCppPatternTests(unittest.TestCase):
    """Issues #640, #641, #644 and #645: the go, c and cpp patterns match their own language and nothing else."""

    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def matched(self, stack: list[str]) -> set[str]:
        plan = profile_recommendations({"name": "Project", "roles": ["engineering"], "stack": stack}, self.catalog)
        return {pattern["id"] for pattern in plan["matched"]}

    def packs(self, stack: list[str]) -> set[str]:
        return set(resolved_profile(validate_profile({"name": "P", "stack": stack}, self.catalog), self.catalog)["packs"])

    def test_go_matches_go_or_golang_and_keeps_go_postgresql_for_a_database_service(self):
        for stack in (["Go"], ["Go 1.23"], ["golang"]):
            with self.subTest(stack=stack):
                self.assertIn("go", self.matched(stack))
                self.assertNotIn("go-postgresql", self.matched(stack))
        both = self.matched(["Go 1.23", "PostgreSQL 16"])
        self.assertLessEqual({"go", "go-postgresql"}, both)
        self.assertEqual(self.catalog["patterns"]["go"]["packs"], ["go", "go-dependencies"])
        self.assertEqual(self.catalog["patterns"]["go-postgresql"]["packs"], ["api-design", "go-database", "postgresql"])
        self.assertNotIn("go", self.matched(["Rust 1.82"]))

    def test_c_and_cpp_are_separate_patterns_that_share_the_build_pack(self):
        self.assertIn("c", self.matched(["C 11"]))
        self.assertNotIn("cpp", self.matched(["C 11"]))
        for stack in (["C++ 20"], ["cpp"], ["c++"]):
            with self.subTest(stack=stack):
                self.assertIn("cpp", self.matched(stack))
                self.assertNotIn("c", self.matched(stack))
        for stack in (["CMake 3.20"], ["Meson"], ["C#"], ["Objective-C"]):
            with self.subTest(stack=stack):
                self.assertFalse({"c", "cpp"} & self.matched(stack))
        self.assertIn("c-cpp-build", self.packs(["C"]))
        self.assertIn("c-cpp-build", self.packs(["C++"]))

    def test_the_patterns_name_references_that_name_their_packs_back(self):
        references = {"go": {"effective-go", "go-code-review-comments"}, "c": {"cwe"}, "cpp": {"cpp-core-guidelines"}}
        for pattern_id, expected in references.items():
            with self.subTest(pattern=pattern_id):
                self.assertEqual(set(self.catalog["patterns"][pattern_id]["references"]), expected)


class GoAndNativeCheckTests(unittest.TestCase):
    """Issues #642, #643 and #646: each machine check of the three packs passes on a repository that meets its rule
    and fails on one that does not, and a rule that needs a person to judge it carries no check."""

    GOOD = {
        "go.mod": "module example.test/orders\n\ngo 1.23\n",
        "go.sum": "example.test/lib v1.0.0 h1:abc=\n",
        ".github/workflows/ci.yml": "steps:\n  - uses: actions/setup-go@v5\n    with:\n      go-version-file: go.mod\n"
                                    "  - run: test -z \"$(gofmt -l .)\"\n  - run: go vet ./...\n"
                                    "  - run: go test -race ./...\n  - run: govulncheck ./...\n",
        "CMakeLists.txt": "project(app LANGUAGES CXX)\nset(CMAKE_CXX_STANDARD 20)\nset(CMAKE_COMPILE_WARNING_AS_ERROR ON)\n"
                          "add_compile_options(-fsanitize=address,undefined)\n",
    }
    BAD = {
        "go.mod": "module example.test/orders\n\ngo 1.23\n",
        ".github/workflows/ci.yml": "steps:\n  - run: go build ./...\n",
        "Makefile": "app: main.c\n\tcc -o app main.c\n",
    }
    CHECKED = {"go": ["pin-go-toolchain", "block-merge-on-go-test", "run-go-vet-in-ci", "check-gofmt",
                      "run-tests-with-the-race-detector"],
               "go-dependencies": ["commit-go-sum", "scan-with-govulncheck"],
               "c-cpp-build": ["build-through-a-declared-system", "refuse-warnings-in-ci", "run-sanitizers-in-ci",
                               "record-the-language-standard"]}
    JUDGED = {"go": ["return-errors-on-the-request-path"],
              "go-dependencies": ["explain-replace-and-exclude", "check-module-licences"],
              "c-cpp-build": ["avoid-undefined-behaviour", "declare-third-party-code"]}

    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def outcomes(self, files: dict) -> dict:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, content in files.items():
                write(root, name, content)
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
        self.assertEqual(set(outcomes.values()), {"passed"}, outcomes)

    def test_every_check_fails_on_a_repository_that_does_not(self):
        outcomes = self.outcomes(self.BAD)
        self.assertEqual(set(outcomes.values()), {"failed"}, outcomes)

    def test_a_meson_build_meets_the_warning_sanitizer_and_standard_rules(self):
        build = "project('app', 'c', default_options: ['c_std=c17', 'werror=true', 'b_sanitize=address'])\n"
        outcomes = self.outcomes({"meson.build": build})
        for rule in ("build-through-a-declared-system", "refuse-warnings-in-ci", "run-sanitizers-in-ci",
                     "record-the-language-standard"):
            with self.subTest(rule=rule):
                self.assertEqual(outcomes[f"c-cpp-build/{rule}"], "passed")
        self.assertEqual(outcomes["go/check-gofmt"], "failed")
