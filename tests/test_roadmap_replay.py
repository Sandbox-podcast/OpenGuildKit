"""Fictional reference cases for #814, separate from product acceptance."""

import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from examples import roadmap_replay as replay
from openguildkit.task_plan import preview_plan
from tests.test_approval_lifecycle import ApprovalCase


class LocalProject(ApprovalCase):
    def test_local_restart(self):
        """Issue #802: an unattached project can reopen without a server."""
        with patch("socket.socket.connect", side_effect=AssertionError("unexpected network access")):
            self.init()
            self.run_cli("task", "new", "Export CSV", "--id", "orders")
            self.assertIn("orders", self.run_cli("task", "list", "--json")[0])
            self.run_cli("check")


class ReferenceCases(unittest.TestCase):
    def test_versions(self):
        """Issue #789: a shared task counts once across versions."""
        features = {"f1": ("v1", "ab"), "f2": ("v1", "bcd")}
        done = set("ab")
        first = replay.progress(features, done, "r1")
        self.assertEqual(first["versions"]["v1"], dict(tasks=list("abcd"), done=2, total=4))
        features["f1"] = ("v2", "ab")
        moved = replay.progress(features, done, "r2")
        self.assertEqual(moved["versions"]["v1"], dict(tasks=list("bcd"), done=1, total=3))
        self.assertEqual(moved["versions"]["v2"], dict(tasks=list("ab"), done=2, total=2))
        self.assertEqual(first["global"], moved["global"])
        features["f1"] = ("v1", "ab")
        self.assertEqual(first, replay.progress(features, done, "r1"))

    def test_snapshot(self):
        """Issue #794: scope growth must preserve the previous denominator."""
        tasks = set("abcd")
        first = replay.progress({"f": ("v", tasks)}, set("ab"), "r1")
        tasks.add("e")
        second = replay.progress({"f": ("v", tasks)}, set("ab"), "r2")
        self.assertEqual(first["revision"], "r1")
        self.assertEqual(first["global"], dict(tasks=list("abcd"), done=2, total=4))
        self.assertEqual(second["global"], dict(tasks=list("abcde"), done=2, total=5))

    def test_dependencies(self):
        """Issue #790: a late sibling must not block an independent successor."""
        plan = preview_plan(Path(__file__).parent / "fixtures/feature-plan.json", [])
        plan["tasks"].append({"id": "e", "after": ["c"]})
        self.assertEqual(replay.available(plan, set("ac")), ["b", "e"])
        self.assertFalse(plan["authorized"])

    def test_activity(self):
        """Issue #792: out-of-order counters and partial breakdown."""
        event = dict(seq=2, tokens=1000, agents={"a": 600, "b": None}, time=20)
        old = dict(event, seq=1, tokens=700, time=10)
        self.assertEqual(replay.observe([event, old], True), dict(event, contact="online"))

    def test_disconnect(self):
        """Issue #804: reconnecting must not duplicate a cumulative charge."""
        event = dict(seq=1, cost=7, state="running")
        self.assertEqual(replay.observe([event], False), dict(event, contact="unknown"))
        self.assertEqual(replay.observe([event] * 3, True), dict(event, contact="online"))

    def test_inventory(self):
        """Issue #795: a moved command needs a new decision."""
        checks = [dict(source=str(i), cwd=".", command="pytest") for i in range(22)]
        excluded = {(str(i), ".", "pytest") for i in range(17)}
        self.assertEqual(list(map(len, replay.partition(checks, excluded))), [5, 17])
        excluded.remove(("0", ".", "pytest"))
        active, deferred = replay.partition(checks, excluded)
        self.assertEqual((len(active), len(deferred)), (6, 16))
        self.assertIn(checks[0], active)
        self.assertEqual(replay.partition([dict(checks[1], cwd="new")], excluded)[1], [])

    def test_join(self):
        """Issue #796: host readiness cannot establish application readiness."""
        before = replay.readiness(True, True, False, False, "done")
        self.assertIsNone(before["shared"])
        self.assertEqual(replay.readiness(True, True, True, False, "done"), dict(before, application=True))

    def test_lost_reply(self):
        """Issue #798: a stale retry cannot evict the new owner."""
        ledger = replay.Reservations()
        ledger.reserve("csv", "a", "1", 0, 5)
        self.assertEqual(ledger.reserve("csv", "b", "2", 4, 5), "busy")
        self.assertEqual(ledger.reserve("csv", "b", "3", 5, 5), "held")
        self.assertEqual(ledger.reserve("csv", "a", "1", 6, 5), "expired")
        self.assertEqual(ledger.current["csv"], ("csv", "b", "3"))

    def test_quorum(self):
        """Issue #799: count distinct eligible humans."""
        roles = {("a", "review"), ("a", "lead"), ("b", "review")}
        attempts = [("a", "human", "lead"), ("a", "human", "review"), ("b", "agent", "review")]
        self.assertEqual(replay.reviewers(attempts, roles), {"a"})
        attempts.append(("b", "human", "review"))
        self.assertEqual(replay.reviewers(attempts, roles), {"a", "b"})

    def test_visibility(self):
        """Issue #800: filter before aggregating and preserve unknown cost."""
        repos = {"portal": [("csv", "r", 5)]}
        first = replay.portfolio(repos, ["portal"])
        repos["other"] = [("csv", "r", 5), ("button", "s", None)]
        self.assertEqual(first, replay.portfolio(repos, ["portal"]))
        self.assertEqual(replay.portfolio(repos, repos), dict(tasks=["button", "csv"], runs=["r", "s"], cost=None))

    def test_platforms(self):
        """Issue #807: duplicate results cannot fill a Windows slot."""
        responses = [("win", 1), ("win", 1), ("win", 2), ("linux", 3), ("mac-arm", 4)]
        self.assertEqual(replay.missing_testers({"win": 3, "linux": 1, "mac-arm": 1}, responses), {"win": 1})

    def test_protocol(self):
        """Issue #808: a throughput gain cannot cancel two independent failures."""
        base = dict(protocol={"gpu": "a"}, rate=85)
        candidate = dict(protocol={"gpu": "a"}, rate=102, accuracy=90, memory=10)
        prior = replay.benchmark(base, candidate, 95, 8)
        candidate["protocol"] = {"gpu": "b"}
        self.assertEqual(replay.benchmark(base, candidate, 95, 8), {"comparable": False})
        self.assertEqual(prior, dict(comparable=True, percent=20, blocked=["accuracy", "memory"]))

    def test_requirements(self):
        """Issue #809: moving a requirement preserves its stable key."""
        approved = {"generator": ("a", ()), "button": ("b", ())}
        moved = dict(reversed(list(approved.items())))
        self.assertFalse(replay.stale(moved, approved))
        moved["button"] = ("c", ())
        self.assertEqual(replay.stale(moved, approved), {"button"})

    def test_media(self):
        """Issue #810: invalidate both extracts but preserve a separate thumbnail."""
        approved = {"master": ("a", ()), "one": ("b", ("master",)),
                    "two": ("c", ("master",)), "thumbnail": ("d", ())}
        self.assertEqual(replay.stale(dict(approved, master=("e", ())), approved), {"master", "one", "two"})

    def test_build(self):
        """Issue #793: the same commit cannot certify a different package."""
        approved = {"unit": ("commit", ()), "package": ("first", ()), "install": ("log", ("package",))}
        current = dict(approved, package=("second", ()))
        self.assertEqual(replay.stale(current, approved), {"package", "install"})

    def test_channels(self):
        """Issue #811: two channels can serve different bytes for the same version."""
        with tempfile.TemporaryDirectory() as folder:
            files = [Path(folder) / channel for channel in ("a", "b", "missing")]
            files[0].write_bytes(b"release")
            files[1].write_bytes(b"other")
            expected = sha256(b"release").hexdigest()
            self.assertEqual([replay.matches(path, expected) for path in files], [True, False, False])
