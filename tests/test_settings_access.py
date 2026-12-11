"""docs/settings-access.md stays true: the commands it inventories exist, and the settings list of the web interface
names the destinations the page documents."""

import re
import unittest
from pathlib import Path

from openguildkit.profile_edits import LIST_FIELDS, SET_FIELDS

REPO = Path(__file__).resolve().parents[1]
PAGE = (REPO / "docs" / "settings-access.md").read_text(encoding="utf-8")
SETTINGS = (REPO / "web" / "src" / "project" / "settings.ts").read_text(encoding="utf-8")


class SettingsAccessPageTests(unittest.TestCase):
    def test_every_profile_field_the_inventory_names_is_one_the_command_accepts(self):
        """Issue #665: the inventory said `profile set` changes fields the parser does not know."""
        row = next(line for line in PAGE.splitlines() if line.startswith("| Modify a setting"))
        named_set = re.search(r"`profile set` \(([^)]*)\)", row).group(1).split(", ")
        named_list = re.search(r"`profile add` and `remove` \(([^)]*)\)", row).group(1).split(", ")
        self.assertEqual(sorted(named_set), sorted(SET_FIELDS))
        self.assertEqual(sorted(named_list), sorted(LIST_FIELDS))

    def test_the_destinations_of_the_page_are_the_rows_of_the_list(self):
        """Issue #665: a link to #/blueprint/reglages/<id> must find its row."""
        documented = set(re.search(r"The ids are (.*?)\.\n", PAGE).group(1).replace(" and ", ", ").replace("`", "").split(", "))
        coded = set(re.findall(r"^    id: '([a-z_]+)',$", SETTINGS, re.MULTILINE))
        self.assertEqual(documented, coded)


if __name__ == "__main__":
    unittest.main()
