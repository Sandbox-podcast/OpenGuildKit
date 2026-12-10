"""Keeps .openguildkit/onboarding-profile.json: the fingerprint of the profile in force, the team profile it came from
and the time from the first draft to the first passing check, which the fleet view reads (#622).

Onboarding writes it; every later write of project.json by the CLI (profile commands, the page's profile editor)
moves the fingerprint and keeps the rest, so the record names what runs, not what was first approved; profile import
names the team profile it now follows (#629).

Entry: RECORD_FILE, read_record, write_record, follow_profile, record_source, record_first_check, deployed_profile.
Tests: tests/test_onboarding_record.py, tests/test_onboarding.py, tests/test_team_inventory.py.
"""

from pathlib import Path

from .clock import real_timestamp
from .lock import package_version
from .records import Profile
from .storage import canonical_sha256, read_json, write_json

RECORD_FILE = "onboarding-profile.json"


def read_record(state: Path) -> dict | None:
    """The record, or None when the project was not onboarded or the file leaves the project through a link."""
    path = state / RECORD_FILE
    if not path.is_file() or path.resolve() != path:
        return None
    value = read_json(path)
    return value if isinstance(value, dict) else None


def write_record(state: Path, profile: Profile, source: dict | None) -> None:
    write_json(state / RECORD_FILE, {"schema_version": 1, "profile_sha256": canonical_sha256(profile), "source": source})


def follow_profile(state: Path, profile: Profile) -> None:
    """After the CLI writes project.json: the record names the new profile and keeps its source and first check."""
    record = read_record(state)
    if record is not None:
        write_json(state / RECORD_FILE, {**record, "profile_sha256": canonical_sha256(profile)})


def record_source(state: Path, profile: Profile, source: dict) -> None:
    """After profile import: the record names the profile in force and the team profile it now follows. A project set
    up without onboarding gets its first record here."""
    record = read_record(state) or {"schema_version": 1}
    write_json(state / RECORD_FILE, {**record, "profile_sha256": canonical_sha256(profile), "source": source})


def record_first_check(state: Path, seconds: int, host: str) -> None:
    """The first passing check after onboarding, once: how long it took from the first draft, on which host and
    version, for the recipe of docs/onboarding.md."""
    record = read_record(state)
    if record is not None and "first_check" not in record:
        write_json(state / RECORD_FILE, {**record, "first_check": {"seconds": seconds, "host": host, "at": real_timestamp(),
                                                                   "openguildkit": package_version()}})


def deployed_profile(state: Path) -> tuple[str | None, dict | None]:
    """The fingerprint of project.json as it is, and the record with `current`: whether it still names that profile."""
    path = state / "project.json"
    live = canonical_sha256(read_json(path)) if path.is_file() else None
    record = read_record(state)
    return live, None if record is None else {**record, "current": record.get("profile_sha256") == live}
