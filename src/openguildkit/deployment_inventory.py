"""Compare a versioned team profile with the configuration observed in each repository, simulate a new version of it
and find the proof of its deployment; only the owners the team file names read that inventory (#629).

Entry: read_team_profile, require_owner, deployment_report, aligned_profile, simulation
Tests: tests/test_projects.py, tests/test_team_inventory.py
"""

import re
from pathlib import Path

from . import org_policy
from .errors import OgkError
from .hosts import host_controls
from .lock import read_lock
from .profile_changes import export_answers, weakening_changes
from .project import validate_profile
from .project_setup import TEAM_ONLY_ANSWERS, setup_profile
from .records import Catalog, Profile, as_dict
from .shell import shell_word
from .storage import canonical_sha256, read_json

RECORD = "onboarding-profile.json"
# "norms" describes decisions to make during setup, and "replace_default_packs" is an import instruction.
PORTABLE_FIELDS = frozenset({
    "ask_every_rule", "boards", "conventions", "guard", "host", "packs", "patterns",
    "people_decisions", "personal_data", "required_boards", "required_rules", "research",
    "resolutions", "roles", "sector", "stack", "tools",
})
# The field of the team file that names who reads and exports the team inventory: nobody when it is absent.
OWNERS = "inventory_owners"
# The change profile import records in the profile history, followed by the file name and the fingerprint's start.
IMPORT_CHANGE = "import team profile"


def read_team_profile(path: Path) -> dict:
    """The team file (a profile export), its fingerprint and the owners of its inventory."""
    answers = read_json(path)
    owners = answers.get(OWNERS, [])
    if not isinstance(owners, list) or not all(isinstance(owner, str) and owner.strip() for owner in owners):
        raise OgkError("OGK-PROJECT-086", f'{OWNERS} in {path.name} must be a list of initials or team handles, such as '
                                          '["CM", "platform-team"].')
    return {"file": path.name, "path": path.as_posix(), "sha256": canonical_sha256(answers), "answers": answers,
            "owners": [owner.strip() for owner in owners]}


def require_owner(team: dict, reader: str | None) -> str:
    """Only an owner the team file names reads or exports its inventory; a file that names none is read by nobody."""
    name = team["file"]
    if not team["owners"]:
        raise OgkError("OGK-PROJECT-087", f'{name} names no owner of the team inventory, so nobody reads it. Add "{OWNERS}": '
                                          f'["INITIALS"] to the team file, then record that version in each repository '
                                          f"with openguildkit profile import {shell_word(name)} --by INITIALS --reason WHY.")
    if reader is None or not reader.strip():
        raise OgkError("OGK-PROJECT-088", f"The team inventory of {name} is read by the owners it names: add --as INITIALS.")
    if reader.strip().casefold() not in {owner.casefold() for owner in team["owners"]}:
        raise OgkError("OGK-PROJECT-089", f"{reader.strip()} is not among the {OWNERS} of {name}: only they read or export "
                                          "the team inventory. Ask one of them to add you to the team file.")
    return reader.strip()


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


def _differences(profile: Profile, catalog: Catalog, answers: dict) -> list[str]:
    """The portable fields the team file names whose value differs from this profile's, as profile export gives them."""
    portable, _ = export_answers(profile, catalog)
    # Profile export omits these settings when they loosen protection.
    portable["guard"] = profile.get("guard", "off")
    portable["research"] = profile.get("research", "local-only")
    portable["host"] = profile.get("host", "other")
    return [name for name in sorted(answers.keys() & PORTABLE_FIELDS) if portable.get(name) != answers[name]]


def _proof(profile: Profile, team: dict, imported: str | None) -> dict | None:
    """What shows this repository took the team file: the profile change of profile import, with who and the day, or
    the onboarding record of a repository set up from it."""
    for record in reversed(profile.get("changes", [])):
        change = record.get("change") if isinstance(record, dict) else None
        if isinstance(change, str) and change.startswith(IMPORT_CHANGE) and change.endswith(" " + team["sha256"][:12]):
            return {"via": "profile import", "by": record.get("by"), "on": record.get("on")}
    return {"via": "onboarding", "by": None, "on": None} if imported == team["sha256"] else None


def deployment_report(root: Path, state: Path, profile: Profile, catalog: Catalog, team: dict) -> dict:
    """Read the deployment receipt, current profile and host checks. Export only identifiers and verdicts."""
    receipt, recorded_profile, imported_team = _receipt(state)
    profile_path = state / "project.json"
    try:
        current = canonical_sha256(read_json(profile_path)) if profile_path.resolve() == profile_path else None
    except (OSError, ValueError, RuntimeError):
        current = None
    differences = _differences(profile, catalog, team["answers"])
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
        "proof": _proof(profile, team, imported_team),
    }


def aligned_profile(root: Path, state: Path, profile: Profile, catalog: Catalog, team: dict) -> tuple[Profile, list[str]]:
    """The profile this repository runs once it takes the team file, and the fields that change: each portable field
    the file names takes the value setup gives it here (setup_profile, with this repository's name, components and
    checks); every other setting and the history stay as they are."""
    from .setup_plan import setup_questions  # Only a simulation or an import reads the repository's setup questions.

    answers = {key: value for key, value in team["answers"].items() if key not in TEAM_ONLY_ANSWERS}
    changed = _differences(profile, catalog, answers)
    if not changed:
        return profile, []
    own, _ = export_answers(profile, catalog)
    facts = {"name": profile["name"], "checks": profile.get("checks", []),
             **({"components": profile["components"]} if profile.get("components") else {})}
    built = as_dict(setup_profile({**own, **answers, **facts}, catalog, setup_questions(root, state, catalog)[0])[0])
    aligned = {key: value for key, value in profile.items() if key not in changed}
    aligned.update({key: built[key] for key in changed if key in built})
    return validate_profile(aligned, catalog), changed


def simulation(root: Path, state: Path, profile: Profile, catalog: Catalog, team: dict, folder: str) -> dict:
    """What profile import of the team file would change in this repository and what of it weakens a protection, in
    the words of the profile commands; nothing is written. A refusal (a norm left unanswered, the organization
    policy) is named with its code."""
    command = (f"openguildkit --project {shell_word(folder)} profile import {shell_word(team['path'])} "
               "--by INITIALS --reason WHY")
    try:
        aligned, changed = aligned_profile(root, state, profile, catalog, team)
        org_policy.refuse_lowering(profile, aligned, catalog, read_lock(state), state)
    except OgkError as error:
        return {"changes": None, "weakens": None, "refused": {"code": error.code, "message": str(error)}, "apply": command}
    weakens = [text for text, _ in weakening_changes(profile, aligned, catalog)]
    return {"changes": changed, "weakens": weakens, "refused": None, "apply": command}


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
        f"    Team profile {shell_word(expected_file)}: expected {short('expected_team_sha256')}, imported {short('imported_team_sha256')} ({report['team_status']}).",
        f"    Project profile: deployed {short('deployed_profile_sha256')}, current {short('current_profile_sha256')} ({report['profile_status']}).",
        "    Host controls: " + control_status,
    ]
    if report["differences"]:
        names = ", ".join(item["field"] for item in report["differences"])
        lines.append(f"    Settings differing from the team file in .openguildkit/project.json: {names}.")
    proof = report["proof"]
    if proof is not None:
        lines.append(f"    Deployed by profile import, by {proof['by']} on {proof['on']}." if proof["via"] == "profile import"
                     else "    Deployed by onboarding from this team file.")
    lines.append(f"    Host diagnosis: {command} host check")
    return lines


def simulation_lines(simulated: dict | None) -> list[str]:
    """What applying the team file would do here, for a person reading --simulate; nothing without it."""
    if simulated is None:
        return []
    if simulated["refused"] is not None:
        return [f"    Simulation refused [{simulated['refused']['code']}]: {simulated['refused']['message']}"]
    if not simulated["changes"]:
        return ["    Simulation: nothing changes; profile import records this version as deployed: " + simulated["apply"]]
    lines = [f"    Simulation: changes {', '.join(simulated['changes'])}."]
    if simulated["weakens"]:
        lines.append(f"    Weakens, so a person confirms it at a terminal: {'; '.join(simulated['weakens'])}.")
    lines.append(f"    Apply: {simulated['apply']}")
    return lines
