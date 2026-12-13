"""Detection of CMake and Meson builds, and of C and C++ only where the build files name them."""

import tempfile
import unittest
from pathlib import Path

from openguildkit.detect import detect_stack


class NativeBuildDetectionTests(unittest.TestCase):
    """Issue #647: a CMakeLists.txt or a meson.build gave no component, so no C or C++ pattern could match."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def write(self, relative: str, content: str = "") -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def stacks(self) -> dict[str, list[str]]:
        return {component["path"]: component["stack"] for component in detect_stack(self.root)["components"]}

    def test_issue_722_detects_godot_and_its_scripts(self):
        """Issue #722: Godot was absent from the detected stack."""
        self.write("game/project.godot", 'config_version=5\n[application]\nconfig/name="Fixture"\n')
        self.write("game/scripts/player.gd", "extends Node\n")
        self.write("game/package.json", '{"dependencies":{"react":"^19.0.0"}}')
        self.write("other/project.godot", 'config_version=5\n[application]\nconfig/name="Other"\n')
        self.write("assets/example.gd", "extends Node\n")
        stacks = self.stacks()
        self.assertIn("Godot", stacks["game"])
        self.assertIn("GDScript", stacks["game"])
        self.assertTrue(any(technology.startswith("React") for technology in stacks["game"]))
        self.assertEqual(stacks["other"], ["Godot"])
        self.assertNotIn("assets", stacks)

    def test_cmake_gives_its_minimum_version_and_the_languages_its_project_declares(self):
        self.write("cxx/CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\nproject(app VERSION 1.2 LANGUAGES CXX)\n")
        self.write("c/CMakeLists.txt", "cmake_minimum_required(VERSION 3.15...3.28)\nproject(tool C)\n")
        self.write("both/CMakeLists.txt", 'PROJECT("lib" LANGUAGES C CXX DESCRIPTION "A library")\n')
        self.write("none/CMakeLists.txt", "project(docs LANGUAGES NONE)\n")
        stacks = self.stacks()
        self.assertEqual(stacks["cxx"], ["C++", "CMake 3.20"])
        self.assertEqual(stacks["c"], ["C", "CMake 3.15"])
        self.assertEqual(stacks["both"], ["C", "C++", "CMake"])
        self.assertEqual(stacks["none"], ["CMake"])

    def test_a_project_without_languages_is_cmake_alone_until_its_sources_or_standard_name_one(self):
        # project() without languages enables C and C++ by default: that says nothing about the code.
        self.write("bare/CMakeLists.txt", "project(app VERSION 1.0)\n")
        self.write("sources-c/CMakeLists.txt", "project(app)\nadd_executable(app main.c util.c)\n")
        self.write("sources-cpp/CMakeLists.txt", "project(app)\nadd_library(core src/a.cc src/b.cpp)\n")
        self.write("glob/CMakeLists.txt", "project(app)\nfile(GLOB SOURCES src/*.cxx)\n")
        self.write("standard-c/CMakeLists.txt", "project(app)\nset(CMAKE_C_STANDARD 11)\n")
        self.write("standard-cpp/CMakeLists.txt", "project(app)\ntarget_compile_features(app PRIVATE cxx_std_20)\n")
        self.write("enabled/CMakeLists.txt", "project(app NONE)\nenable_language(CXX)\n")
        self.write("other/CMakeLists.txt", "project(app LANGUAGES Fortran)\nset(FILES config.cmake setup.cfg)\n")
        stacks = self.stacks()
        self.assertEqual(stacks["bare"], ["CMake"])
        self.assertEqual(stacks["sources-c"], ["C", "CMake"])
        self.assertEqual(stacks["sources-cpp"], ["C++", "CMake"])
        self.assertEqual(stacks["glob"], ["C++", "CMake"])
        self.assertEqual(stacks["standard-c"], ["C", "CMake"])
        self.assertEqual(stacks["standard-cpp"], ["C++", "CMake"])
        self.assertEqual(stacks["enabled"], ["C++", "CMake"])
        self.assertEqual(stacks["other"], ["CMake"])

    def test_a_commented_line_names_no_language(self):
        self.write("CMakeLists.txt", "project(app)\n# project(app LANGUAGES CXX)\n#[[ add_executable(app main.c) ]]\n")
        self.write("lib/meson.build", "project('lib')\n# add_languages('cpp')\n")
        stacks = self.stacks()
        self.assertEqual(stacks["."], ["CMake"])
        self.assertEqual(stacks["lib"], ["Meson"])

    def test_meson_gives_its_required_version_and_the_languages_of_its_project(self):
        self.write("c/meson.build", "project('tool', 'c', meson_version: '>=1.1.0', version: '0.3')\n")
        self.write("both/meson.build", "project('lib', ['c', 'cpp'], default_options: ['warning_level=3'])\n")
        self.write("standard/meson.build", "project('app', default_options: ['cpp_std=c++17'])\n")
        self.write("added/meson.build", "project('app', 'c')\nadd_languages('cpp', required: false)\n")
        self.write("sources/meson.build", "project('app')\nexecutable('app', files('main.cc'))\n")
        stacks = self.stacks()
        self.assertEqual(stacks["c"], ["C", "Meson >=1.1.0"])
        self.assertEqual(stacks["both"], ["C", "C++", "Meson"])
        self.assertEqual(stacks["standard"], ["C++", "Meson"])
        self.assertEqual(stacks["added"], ["C", "C++", "Meson"])
        self.assertEqual(stacks["sources"], ["C++", "Meson"])

    def test_the_build_files_of_subfolders_belong_to_the_build_of_the_folder_above(self):
        self.write("CMakeLists.txt", "cmake_minimum_required(VERSION 3.25)\nproject(app C)\nadd_subdirectory(src)\n")
        self.write("src/CMakeLists.txt", "add_library(core core.c)\nadd_subdirectory(cxx)\n")
        self.write("src/cxx/CMakeLists.txt", "add_library(bridge bridge.cpp)\n")
        self.write("3rdparty/zlib/CMakeLists.txt", "cmake_minimum_required(VERSION 2.8)\nproject(zlib C)\n")
        self.write("native/meson.build", "project('native', 'c', meson_version: '>=1.0')\nsubdir('tests')\n")
        self.write("native/tests/meson.build", "test('unit', executable('unit', 'unit.cpp'))\n")
        stacks = self.stacks()
        self.assertEqual(sorted(stacks), [".", "native"])
        self.assertEqual(stacks["."], ["C", "C++", "CMake 3.25"])
        self.assertEqual(stacks["native"], ["C", "C++", "Meson >=1.0"])

    def test_third_party_and_build_trees_are_not_read(self):
        self.write("CMakeLists.txt", "project(app C)\n")
        self.write("vendor/json/CMakeLists.txt", "project(json LANGUAGES CXX)\n")
        self.write("build/_deps/gtest-src/CMakeLists.txt", "project(googletest CXX)\n")
        # An out-of-source build tree that CMake wrote under another name holds the sources it fetched.
        self.write("cmake-build-debug/CMakeCache.txt", "CMAKE_BUILD_TYPE:STRING=Debug\n")
        self.write("cmake-build-debug/_deps/gtest-src/CMakeLists.txt", "project(googletest CXX)\n")
        # Meson keeps the projects it fetches in subprojects, next to the meson.build that uses them.
        self.write("tool/meson.build", "project('tool', 'c')\n")
        self.write("tool/subprojects/gtest/meson.build", "project('gtest', 'cpp')\n")
        stacks = self.stacks()
        self.assertEqual(stacks, {".": ["C", "CMake"], "tool": ["C", "Meson"]})

    def test_an_in_source_build_keeps_its_project(self):
        self.write("CMakeLists.txt", "project(app LANGUAGES CXX)\n")
        self.write("CMakeCache.txt", "CMAKE_BUILD_TYPE:STRING=Debug\n")
        self.write("src/CMakeLists.txt", "add_executable(app main.cpp)\n")
        self.assertEqual(self.stacks(), {".": ["C++", "CMake"]})

    def test_the_evidence_names_the_build_file_of_each_technology(self):
        self.write("CMakeLists.txt", "project(app)\n")
        self.write("src/CMakeLists.txt", "add_executable(app main.cpp)\n")
        evidence = {item["name"]: item["evidence"] for item in detect_stack(self.root)["components"][0]["evidence"]}
        self.assertEqual(evidence, {"CMake": "CMakeLists.txt", "C++": "src/CMakeLists.txt"})


if __name__ == "__main__":
    unittest.main()
