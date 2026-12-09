"""Compare a versioned team profile with the configuration observed in each repository.

Entry: deployment_report
Tests: tests/test_projects.py
"""

import re
from pathlib import Path

from .errors import OgkError
from .hosts import host_controls
from .profile_changes import export_answers
from .records import Catalog, Profile
from .shell import shell_word
from .storage import canonical_sha256, read_json

RECORD = "onboarding-profile.json"
# "norms" describes decisions to make during setup, and "replace_default_packs" is an import instruction.
PORTABLE_FIELDS = frozenset({
    "ask_every_rule", "boards", "conventions", "guard", "host", "packs", "patterns",
    "people_decisions", "personal_data", "required_boards", "required_rules", "research",
    "resolutions", "roles", "sector", "stack", "tools",
})


def _sha(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) else None


def _receipt(state: Path) -> tuple[str, str | None, str | None]:
    path = state / RECORD
    try:
        if path.resolve() != path:
            return "unreadable", None, None
        record = read_json(path)
    except FileNotFoundError:
        return "missing", None, None
    except (OSError, ValueError, RuntimeError):
        return "unreadable", None, None
    profile_sha = _sha(record.get("profile_sha256"))
    source = record.get("source")
    source_sha = _sha(source.get("sha256")) if isinstance(source, dict) else None
    if record.get("schema_version") != 1 or not profile_sha or (source is not None and not source_sha):
        return "unreadable", None, None
    return "recorded", profile_sha, source_sha


def deployment_report(root: Path, state: Path, profile: Profile, catalog: Catalog, team: dict) -> dict:
    """Read the deployment receipt, current profile and host checks. Export only identifiers and verdicts."""
    receipt, recorded_profile, imported_team = _receipt(state)
    profile_path = state / "project.json"
    try:
        current = canonical_sha256(read_json(profile_path)) if profile_path.resolve() == profile_path else None
    except (OSError, ValueError, RuntimeError):
        current = None
    portable, _ = export_answers(profile, catalog)
    # Profile export omits these settings when they loosen protection.
    portable["guard"] = profile.get("guard", "off")
    portable["research"] = profile.get("research", "local-only")
    portable["host"] = profile.get("host", "other")
    differences = [name for name in sorted(team["answers"].keys() & PORTABLE_FIELDS)
                   if portable.get(name) != team["answers"][name]]
    controls: list[dict] | None
    try:
        controls = [{"id": item["id"], "status": item["status"]} for item in host_controls(root, profile)]
    except (OSError, OgkError):
        controls = None
    return {
        "expected_team_sha256": team["sha256"],
        "imported_team_sha256": imported_team,
        "team_status": "unknown" if imported_team is None else "current" if imported_team == team["sha256"] else "different",
        "onboarding_receipt": receipt,
        "deployed_profile_sha256": recorded_profile,
        "current_profile_sha256": current,
        "profile_status": "unknown" if current is None or recorded_profile is None
        else "current" if current == recorded_profile else "changed",
        "differences": [{"field": name, "source": ".openguildkit/project.json"} for name in differences],
        "controls": controls,
    }


def deployment_lines(report: dict, folder: str, expected_file: str) -> list[str]:
    """The fingerprints and the diagnostic command printed for a person reading the inventory."""
    def short(key: str) -> str:
        value = report[key]
        return value[:12] if value else "unknown"

    command = f"openguildkit --project {shell_word(folder)}"
    controls = report["controls"]
    control_status = (", ".join(f"{item['id']}={item['status']}" for item in controls)
                      if controls is not None else "unreadable")
    lines = [
        f"    Team profile {shell_word(expected_file)}: expected {short('expected_team_sha256')}, "
        f"imported {short('imported_team_sha256')} ({report['team_status']}).",
        f"    Project profile: deployed {short('deployed_profile_sha256')}, "
        f"current {short('current_profile_sha256')} ({report['profile_status']}).",
        "    Host controls: " + control_status,
    ]
    if report["differences"]:
        names = ", ".join(item["field"] for item in report["differences"])
        lines.append(f"    Settings differing from the team file in .openguildkit/project.json: {names}.")
    lines.append(f"    Host diagnosis: {command} host check")
    return lines
