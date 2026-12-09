"""The record of the deployed profile, kept in step with every profile change and read by the fleet view (#622)."""

import json
import tempfile
import unittest
from pathlib import Path

from openguildkit.storage import canonical_sha256
from tests.support import run_cli


class ProfileRecordTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.state = self.root / ".openguildkit"

    def onboarding(self, *args, **options):
        return json.loads(run_cli(self.root, "onboarding", *args, "--json", **options).stdout)

    def onboarded(self):
        team = self.root.parent / f"{self.root.name}-team-profile.json"
        team.write_text(json.dumps({"name": "Support portal", "personal_data": "no", "host": "opencode"}),
                        encoding="utf-8")
        self.addCleanup(team.unlink)
        source = self.onboarding("--import", team, "--revision", "0")["draft"]["source"]
        self.onboarding("--apply", self.onboarding("--preview")["confirm"])
        return source

    def record(self):
        return json.loads((self.state / "onboarding-profile.json").read_text(encoding="utf-8"))

    def live(self):
        return canonical_sha256(json.loads((self.state / "project.json").read_text(encoding="utf-8")))

    def test_issue_622_a_profile_change_after_onboarding_moves_the_recorded_fingerprint_and_keeps_the_team_source(self):
        """Issue #622: after profile set, onboarding-profile.json still named the profile approved at setup."""
        source = self.onboarded()
        self.assertEqual(self.record()["profile_sha256"], self.live())
        run_cli(self.root, "profile", "set", "guard", "enforce", "--by", "LH", "--reason", "Hold the agent")
        self.assertEqual(self.record()["profile_sha256"], self.live())
        self.assertEqual(self.record()["source"], source)
        deployed = self.onboarding()["deployed"]
        self.assertEqual((deployed["profile_sha256"], deployed["record"]["current"]), (self.live(), True))

    def test_issue_622_the_fleet_view_shows_the_profile_in_force_and_the_time_to_the_first_check(self):
        """Issue #622: the time to the first passing check lived only in the draft that Git ignores."""
        source = self.onboarded()
        self.onboarding("--connect")
        self.onboarding("--verify")
        row = json.loads(run_cli(self.root, "projects", str(self.root), "--surfaces", "--json").stdout)["projects"][0]
        deployed = row["onboarding_profile"]
        self.assertEqual((deployed["profile_sha256"], deployed["current"], deployed["source"]), (self.live(), True, source))
        self.assertGreaterEqual(deployed["first_check"]["seconds"], 0)
        self.assertEqual(deployed["first_check"]["host"], "opencode")
        profile = self.state / "project.json"
        profile.write_text(json.dumps({**json.loads(profile.read_text(encoding="utf-8")), "name": "Edited by hand"}),
                           encoding="utf-8")
        row = json.loads(run_cli(self.root, "projects", str(self.root), "--surfaces", "--json").stdout)["projects"][0]
        self.assertFalse(row["onboarding_profile"]["current"])
        self.assertEqual(row["profile_sha256"], self.live())
        text = run_cli(self.root, "projects", str(self.root), "--surfaces").stdout
        self.assertIn(f"profile {self.live()[:12]}", text)
        self.assertIn("first check after", text)


if __name__ == "__main__":
    unittest.main()
