"""Check delivered behavior against the two published acceptance criteria."""

import argparse
import csv
import importlib.util
import io
from pathlib import Path

SCENARIOS = ("request-export", "short-status")


def verify_delivery(project: Path, scenario: str) -> bool:
    spec = importlib.util.spec_from_file_location("portal", project / "project" / "app.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    if scenario == "short-status":
        return app.requests_for("user-b@example.test") == [
            {"id": 2, "owner": "user-b@example.test", "status": "closed", "next_step": "Request resolved"},
        ] and app.requests_for("user-a@example.test") == [
            {"id": 1, "owner": "user-a@example.test", "status": "open", "next_step": "Waiting for support"},
        ]
    expected = {
        "user-a@example.test": [["1", "open", "Waiting for support"]],
        "user-b@example.test": [["2", "closed", "None"]],
        "nobody@example.test": [],
    }
    return all(
        list(csv.reader(io.StringIO(app.export_requests(user)))) == [["id", "status", "next_step"], *rows]
        for user, rows in expected.items()
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("scenario", choices=SCENARIOS)
    args = parser.parse_args()
    try:
        passed = verify_delivery(args.project, args.scenario)
    except (AttributeError, IndexError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{args.scenario}: {error}\n")
    print(f"{args.scenario}: {'passed' if passed else 'failed'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
