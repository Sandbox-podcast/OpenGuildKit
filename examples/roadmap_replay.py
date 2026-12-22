"""Offline reference calculations for the CSV roadmap rehearsal. Never grants rights."""

from collections import Counter
from hashlib import sha256
from pathlib import Path


def progress(features, finished, revision):
    def count(tasks):
        return {"tasks": sorted(tasks), "done": len(tasks & finished), "total": len(tasks)}

    versions = {}
    for version, tasks in features.values():
        versions.setdefault(version, set()).update(tasks)
    return {"revision": revision, "global": count(set().union(*versions.values())),
            "versions": {key: count(tasks) for key, tasks in versions.items()}}


def available(plan, finished):
    return sorted(t["id"] for t in plan["tasks"] if t["id"] not in finished and set(t["after"]) <= finished)


def observe(events, connected):
    """One run, cumulative counters, monotonic server sequence. Missing detail stays unknown."""
    by_sequence = {}
    for event in events:
        if by_sequence.setdefault(event["seq"], event) != event:
            raise ValueError("Conflicting event at the same sequence")
    last = by_sequence[max(by_sequence)]
    return {**last, "contact": "online" if connected else "unknown"}


def partition(checks, excluded):
    active, deferred = [], []
    for check in checks:
        key = (check["source"], check["cwd"], check["command"])
        (deferred if key in excluded else active).append(check)
    return active, deferred


def readiness(check, host, application, connected, shared):
    return {"harness": check, "host": host, "application": application,
            "shared": shared if connected else None}


class Reservations:
    """Sequential trace only. Time and authenticated principal come from the fixture."""

    def __init__(self):
        self.requests = {}
        self.current = {}

    def reserve(self, task, principal, request, now, duration):
        key = task, principal, request
        if key in self.requests:
            return "expired" if now >= self.requests[key] else "held"
        current = self.current.get(task)
        if current and self.requests[current] > now:
            return "busy"
        self.current[task] = key
        self.requests[key] = now + duration
        return "held"


def reviewers(attempts, eligible):
    return {person for person, kind, role in attempts if kind == "human" and (person, role) in eligible}


def portfolio(repositories, visible):
    tasks, runs = set(), {}
    for repo in visible:
        for task, run, cost in repositories[repo]:
            tasks.add(task)
            if run in runs and runs[run] != cost:
                raise ValueError("Conflicting cost")
            runs[run] = cost
    return {"tasks": sorted(tasks), "runs": sorted(runs),
            "cost": None if None in runs.values() else sum(runs.values())}


def missing_testers(required, responses):
    unique = set(responses)
    return Counter(required) - Counter(platform for platform, tester in unique)


def benchmark(base, candidate, min_accuracy, max_memory):
    if base["protocol"] != candidate["protocol"]:
        return {"comparable": False}
    failures = []
    if candidate["accuracy"] < min_accuracy:
        failures.append("accuracy")
    if candidate["memory"] > max_memory:
        failures.append("memory")
    return {"comparable": True, "percent": 100 * (candidate["rate"] - base["rate"]) / base["rate"],
            "blocked": failures}


def stale(manifest, approved):
    """Dependencies are stable IDs. Invalidate descendants even if file names stay fixed."""
    changed = {key for key, (digest, parents) in manifest.items()
               if not digest or approved.get(key) != (digest, parents) or not set(parents) <= manifest.keys()}
    while True:
        affected = {key for key, (_, parents) in manifest.items() if changed.intersection(parents)}
        if affected <= changed:
            return changed
        changed.update(affected)


def matches(path: Path, expected: str) -> bool:
    try:
        with path.open("rb") as stream:
            digest = sha256()
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
            return digest.hexdigest() == expected
    except OSError:
        return False
