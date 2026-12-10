"""Proposes CMake and Meson builds, and C and C++ only where their build files name them.

A CMake project() without languages enables C and C++ by default, so it names neither: the languages come from
project(), enable_language() or add_languages(), a C or C++ standard, or a source file the build lists.

Entry: native_build, native_build_members
Tests: tests/test_detect_native.py
"""

import posixpath
import re
from pathlib import Path

from . import lazy_re
from .detect_manifest import DetectedComponent, read_manifest_text
from .stack_versions import declared_version

CMAKE, MESON = "CMakeLists.txt", "meson.build"
# Meson keeps the projects it fetches (wraps) in this folder next to the meson.build that uses them; a folder that
# holds a CMakeCache.txt without a CMakeLists.txt is a build tree, with the sources CMake fetched into it.
MESON_SUBPROJECTS = "subprojects"
CMAKE_CACHE = "CMakeCache.txt"

_CMAKE_LANGUAGES = {"C": "C", "CXX": "C++"}
_MESON_LANGUAGES = {"c": "C", "cpp": "C++"}
_CMAKE_KEYWORDS = {"VERSION", "COMPAT_VERSION", "SPDX_LICENSE", "DESCRIPTION", "HOMEPAGE_URL", "LANGUAGES"}
_BRACKET_COMMENT = lazy_re.compile(r"#\[(=*)\[.*?\]\1\]", re.DOTALL)
_LINE_COMMENT = lazy_re.compile(r"#.*")
_CMAKE_ARGUMENT = lazy_re.compile(r'"[^"]*"|[^\s"]+')
_CMAKE_MINIMUM = lazy_re.compile(r"(?i)\bcmake_minimum_required\s*\(\s*VERSION\s+(\d+(?:\.\d+){0,3})")
_MESON_VERSION = lazy_re.compile(r"\bmeson_version\s*:\s*'([^'\n]+)'")
# A source file the build lists, by its extension: .c is C, .cc, .cpp, .cxx and .c++ are C++.
_SOURCE = lazy_re.compile(r"[\w$}*-]\.(c\+\+|cpp|cxx|cc|c)(?![\w.+])")
_STANDARDS = {
    "C": lazy_re.compile(r"(?<![A-Za-z])C_STANDARD|\bc_std\b|\bc_std_\d+"),
    "C++": lazy_re.compile(r"(?<![A-Za-z])CXX_STANDARD|\bcpp_std\b|\bcxx_std_\d+"),
}


def _calls(text: str, command: str) -> list[str]:
    """The arguments of each call of command, up to its first closing parenthesis; CMake ignores the case of a name."""
    return re.findall(rf"(?i)\b{command}\s*\(([^)]*)\)", text)


def _cmake_languages(text: str) -> set[str]:
    named = set()
    for arguments in _calls(text, "project"):
        tokens = [token.strip('"') for token in _CMAKE_ARGUMENT.findall(arguments)][1:]
        if "LANGUAGES" in tokens:
            tokens = tokens[tokens.index("LANGUAGES") + 1:]
            tokens = tokens[:next((index for index, token in enumerate(tokens) if token in _CMAKE_KEYWORDS), None)]
        elif _CMAKE_KEYWORDS & set(tokens):
            tokens = []  # The long form without LANGUAGES: the default languages, which say nothing.
        named.update(tokens)
    for arguments in _calls(text, "enable_language"):
        named.update(_CMAKE_ARGUMENT.findall(arguments))
    return {_CMAKE_LANGUAGES[name] for name in named if name in _CMAKE_LANGUAGES}


def _meson_languages(text: str) -> set[str]:
    named = []
    for command, skipped in (("project", 1), ("add_languages", 0)):
        for arguments in _calls(text, command):
            positional = re.split(r"\b\w+\s*:", arguments, maxsplit=1)[0]
            named += re.findall(r"'([^'\n]*)'", positional)[skipped:]
    return {_MESON_LANGUAGES[name] for name in named if name in _MESON_LANGUAGES}


def native_build(component: DetectedComponent, path: Path, label: str) -> None:
    """A CMakeLists.txt or a meson.build: the build system, with the minimum version the top build file declares,
    and C or C++ where the file names them. The file of a subfolder adds its languages, not a version."""
    text = read_manifest_text(path) or ""
    text = _LINE_COMMENT.sub("", _BRACKET_COMMENT.sub("", text))
    top = posixpath.dirname(label) == ("" if component.path == "." else component.path)
    if path.name == CMAKE:
        minimum = _CMAKE_MINIMUM.search(text) if top else None
        component.add("CMake", minimum.group(1) if minimum else None, label)
        languages = _cmake_languages(text)
    else:
        required = _MESON_VERSION.search(text) if top else None
        component.add("Meson", declared_version(required.group(1)) if required else None, label)
        languages = _meson_languages(text)
    languages |= {"C++" if extension != "c" else "C" for extension in _SOURCE.findall(text)}
    languages |= {language for language, pattern in _STANDARDS.items() if pattern.search(text)}
    for language in sorted(languages):
        component.add(language, None, label)


def native_build_members(directory: Path, parts: tuple[str, ...], files: list[str], folders: list[str],
                         roots: dict[tuple[str, tuple[str, ...]], str]) -> dict[Path, str]:
    """The folder of directory's build file when it belongs to the build of a folder above, which add_subdirectory()
    or subdir() reaches; roots keeps the top folder of each build the walk has met, by file name.

    Removes from folders what holds another project's code: Meson's subprojects and a CMake build tree.
    """
    if MESON in files:
        folders[:] = [name for name in folders if name != MESON_SUBPROJECTS]
    if CMAKE_CACHE in files and CMAKE not in files:
        folders[:] = []
    members = {}
    for name in (CMAKE, MESON):
        if name not in files:
            continue
        top = next((roots[name, parts[:depth]] for depth in range(len(parts)) if (name, parts[:depth]) in roots), None)
        if top is None:
            roots[name, parts] = "/".join(parts) or "."
        else:
            members[directory] = top
    return members
