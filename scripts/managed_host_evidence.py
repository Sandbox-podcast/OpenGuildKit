"""Report local evidence for the Claude Code managed-hooks setting (#735)."""

import argparse
import json
from pathlib import Path

CONTROL = "allowManagedHooksOnly"


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def inspect(path):
    """Read only the caller's projection of one setting, without reporting the raw input."""
    if path is None:
        return {"status": "not-provided"}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
    except FileNotFoundError:
        return {"status": "missing-file"}
    except OSError:
        return {"status": "unreadable"}
    except (ValueError, RecursionError):
        return {"status": "invalid"}
    if not isinstance(data, dict):
        return {"status": "invalid"}
    if data.keys() - {CONTROL}:
        return {"status": "outside-scope"}
    if CONTROL not in data:
        return {"status": "absent"}
    if not isinstance(data[CONTROL], bool):
        return {"status": "invalid"}
    return {"status": "read", "value": data[CONTROL]}


def evidence(host, os_name, version, generated, local):
    """Distinguish a generated value, a local read and any observed host execution."""
    supported = host == "claude-code"
    outside = {"status": "outside-scope"}
    return {
        "host": host, "os": os_name, "version": version, "control": CONTROL,
        "generated": inspect(generated) if supported else outside,
        "local_read": inspect(local) if supported else outside,
        "runtime": {"status": "unknown"},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, help="Name of the host the supplied evidence concerns")
    parser.add_argument("--os", required=True, help="Operating system of the workstation described by the evidence")
    parser.add_argument("--version", required=True, help="Version of the host described by the evidence")
    parser.add_argument("--generated", type=Path, help="Optional JSON projection of the generated value")
    parser.add_argument("--local", type=Path, help="Optional JSON projection from a local readback")
    args = parser.parse_args()
    print(json.dumps(evidence(args.host, args.os, args.version, args.generated, args.local), indent=2))


if __name__ == "__main__":
    main()
