"""Give Claude Code one chance to fix a failed checkout check before ending its turn."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    if os.environ.get("CLAUDE_CODE_REMOTE") != "true" and os.environ.get("OGK_CLAUDE_STOP_CHECK") != "1":
        return 0

    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict) or type(event.get("stop_hook_active")) is not bool:
            raise ValueError("expected a Stop event with a boolean stop_hook_active")
    except ValueError as error:
        print(f"OpenGuildKit Stop hook: {error}", file=sys.stderr)
        return 1

    try:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_checkout.py")],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"OpenGuildKit Stop hook could not run the checkout checks: {error}", file=sys.stderr)
        return 1

    if result.returncode == 0:
        return 0
    if event["stop_hook_active"]:
        print("Checkout checks still fail. Report the failure before ending this turn.", file=sys.stderr)
        return 1
    print("Run python scripts/check_checkout.py to reproduce these failures before stopping.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
