"""The recommendations the page makes during use, and what the project keeps of the person's answer (#666).

A recommendation has an id such as `tool:jira`. The page keeps one state per id in the preferences of the project
(`suggestions` in `.openguildkit/work/ui-prefs.json`): "dismissed" hides it for good; "later:N" hides it until more
than N tasks give the same reason. Nothing here turns a setting on: the setting keeps its own preview and authorisation.

Entry: suggestions_problem
Tests: tests/test_onboarding.py
"""

import re

MAX_SUGGESTIONS = 40
MAX_ID_LENGTH = 80
STATE = re.compile(r"dismissed|later:\d{1,4}")


def suggestions_problem(value) -> str | None:
    """Why this value is not the map of recommendations the page keeps, or None when it is."""
    fits = isinstance(value, dict) and len(value) <= MAX_SUGGESTIONS and all(
        isinstance(key, str) and 0 < len(key) <= MAX_ID_LENGTH and key.isprintable()
        and isinstance(state, str) and STATE.fullmatch(state) for key, state in value.items())
    return None if fits else "suggestions must map recommendation ids to dismissed or later:N."
