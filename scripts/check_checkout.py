"""Run the catalog checks shared by pull request CI and Claude Code."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    ("catalog", "--json"),
    ("references",),
    ("patterns",),
    ("brains", "--check"),
)


def main() -> int:
    failed = []
    for args in CHECKS:
        result = subprocess.run(
            [sys.executable, "-m", "openguildkit", *args],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            check=False,
        )
        label = " ".join(args)
        if result.returncode:
            failed.append(label)
            print(f"{label} exited with {result.returncode}", file=sys.stderr)
    if failed:
        print(f"Checkout checks failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("Checkout checks passed: catalog, references, patterns, brains.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
