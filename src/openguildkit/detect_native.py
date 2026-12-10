"""Proposes C and C++ from a CMakeLists.txt or a meson.build, with the build tool, the declared language standard and the
folders of the same build.

A language comes from what the build file declares: the languages of CMake's `project()` and `enable_language()`, or of
Meson's `project()` and `add_languages()`. A file that declares none names C++ or C only through a standard setting or
a source file of that language; CMake's default of C and C++ together is not taken, so a C++ project is not also called
C. Build files under a folder of third-party code (third_party, external, subprojects...) are not read.

Entry: native_components, native_root, NATIVE_BUILD_FILES
Tests: tests/test_go_c_cpp.py
"""

import re
from pathlib import Path

from . import lazy_re
from .detect_manifest import DetectedComponent, read_manifest_text
from .stack_versions import declared_version

NATIVE_BUILD_FILES = frozenset({"CMakeLists.txt", "meson.build"})
# The folders where C and C++ projects keep the code of others: a vendored library's build file says nothing of the
# project's own languages.
VENDORED = frozenset({"third_party", "third-party", "thirdparty", "3rdparty", "external", "extern", "deps", "_deps",
                      "subprojects"})
_CMAKE_LANGUAGES = {"C": "C", "CXX": "C++"}
_MESON_LANGUAGES = {"c": "C", "cpp": "C++"}
_CMAKE_KEYWORDS = {"VERSION", "DESCRIPTION", "HOMEPAGE_URL", "LANGUAGES"}
_CMAKE_COMMENT = lazy_re.compile(r"#\[(=*)\[.*?\]\1\]|#[^\n]*", re.DOTALL)
_CMAKE_MINIMUM = lazy_re.compile(r"(?i)\bcmake_minimum_required\s*\(\s*VERSION\s+(\d+(?:\.\d+){0,2})")
_CXX_STANDARD = lazy_re.compile(r"(?i)\bCMAKE_CXX_STANDARD\s+\"?(\d+)\b|\bcxx_std_(\d+)\b|\bcpp_std=(?:c|gnu|vc)\+\+(\d+)")
_C_STANDARD = lazy_re.compile(r"(?i)\bCMAKE_C_STANDARD\s+\"?(\d+)\b|\bc_std_(\d+)\b|\bc_std=(?:c|gnu)(\d+)")
_CXX_SOURCE = lazy_re.compile(r"(?i)\.(?:cpp|cc|cxx|c\+\+)\b|\bCMAKE_CXX_STANDARD\b|\bcxx_std_\d|\bcpp_std=")
_C_SOURCE = lazy_re.compile(r"\.c\b(?!\+)|\bCMAKE_C_STANDARD\b|\bc_std_\d|\bc_std=")
_MESON_VERSION = lazy_re.compile(r"""\bmeson_version\s*:\s*'([^'\n]*)'""")


def _call_bodies(text: str, name: str) -> list[str]:
    """The text between the parentheses of each call of name, nested brackets and quoted strings included."""
    bodies = []
    for found in re.finditer(rf"(?i)(?<![\w.]){name}\s*\(", text):
        depth, start, quote = 1, found.end(), ""
        for index in range(start, len(text)):
            character = text[index]
            if quote:
                quote = "" if character == quote else quote
            elif character in "\"'":
                quote = character
            elif character in "([":
                depth += 1
            elif character in ")]":
                depth -= 1
                if depth == 0:
                    bodies.append(text[start:index])
                    break
    return bodies


def _cmake_languages(text: str) -> set[str]:
    """The languages project() and enable_language() declare: after LANGUAGES, or every word after the project name in
    the short form that has no keyword."""
    declared: list[str] = []
    for body in _call_bodies(text, "project")[:1]:
        words = [word.strip('"') for word in re.findall(r'"[^"]*"|[^\s"]+', body)][1:]
        if "LANGUAGES" in words:
            for word in words[words.index("LANGUAGES") + 1:]:
                if word in _CMAKE_KEYWORDS:
                    break
                declared.append(word)
        elif not _CMAKE_KEYWORDS & set(words):
            declared += words
    for body in _call_bodies(text, "enable_language"):
        declared += body.split()
    return {_CMAKE_LANGUAGES[word] for word in declared if word in _CMAKE_LANGUAGES}


def _meson_languages(text: str) -> set[str]:
    """The quoted languages before the first keyword argument of project(), after its name, and of add_languages()."""
    declared: list[str] = []
    for body in _call_bodies(text, "project")[:1]:
        declared += re.findall(r"'([^'\n]*)'", re.split(r"\b\w+\s*:", body, maxsplit=1)[0])[1:]
    for body in _call_bodies(text, "add_languages"):
        declared += re.findall(r"'([^'\n]*)'", re.split(r"\b\w+\s*:", body, maxsplit=1)[0])
    return {_MESON_LANGUAGES[word.lower()] for word in declared if word.lower() in _MESON_LANGUAGES}


def _standard(pattern, text: str) -> str | None:
    found = pattern.search(text)
    return next((group for group in found.groups() if group), None) if found else None


def native_components(component: DetectedComponent, path: Path, label: str) -> None:
    """CMake or Meson, and C and C++ with the standard the file sets, from one build file outside third-party code."""
    if VENDORED & {part.lower() for part in label.split("/")[:-1]}:
        return
    text = read_manifest_text(path) or ""
    if path.name == "CMakeLists.txt":
        text = _CMAKE_COMMENT.sub("", text)
        minimum = _CMAKE_MINIMUM.search(text)
        component.add("CMake", minimum.group(1) if minimum else None, label)
        languages = _cmake_languages(text)
    else:
        text = re.sub(r"#[^\n]*", "", text)
        meson = _MESON_VERSION.search(text)
        component.add("Meson", declared_version(meson.group(1)) if meson else None, label)
        languages = _meson_languages(text)
    if not languages:
        languages = {name for name, pattern in (("C++", _CXX_SOURCE), ("C", _C_SOURCE)) if pattern.search(text)}
    if "C++" in languages:
        component.add("C++", _standard(_CXX_STANDARD, text), label)
    if "C" in languages:
        component.add("C", _standard(_C_STANDARD, text), label)


def native_root(directory: Path, relative: str, files: list[str], folders: list[str],
                roots: dict[Path, tuple[str, str]]) -> str:
    """The component of a folder: that of the closest folder above whose build of the same tool reaches it, when the
    folder holds a CMakeLists.txt or a meson.build of its own, else relative.

    A CMakeLists.txt below another CMakeLists.txt is a part of that build (add_subdirectory), and a meson.build below
    another meson.build too (subdir); a build of the other tool starts a component of its own. roots maps each folder
    below a build file to the component and the build file of that build; the walk visits a folder before its
    subfolders, so this call passes the mapping on to the subfolders, except those of third-party code.
    """
    inherited = roots.get(directory)
    build = next((name for name in sorted(NATIVE_BUILD_FILES) if name in files), None)
    if inherited is None and build is None:
        return relative
    if inherited is not None and build in (None, inherited[1]):
        anchor, result = inherited, inherited[0] if build else relative
    else:
        anchor, result = (relative, build or ""), relative
    roots.update((directory / name, anchor) for name in folders if name.lower() not in VENDORED)
    return result
