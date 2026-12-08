"""Write the CLI reference: every command of the CLI with its options and their help, read from its parser.

Run `python scripts/cli_reference.py` after adding or changing a command or an option, or `--check` to fail when a
page is out of date. The script reads only the parser and opens no network.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from openguildkit.cli import command_parser  # noqa: E402 INTENTIONAL(#499): runs from a checkout, after sys.path is set above
from openguildkit.completion_cli import reference_pages  # noqa: E402 INTENTIONAL(#499): runs from a checkout, after sys.path is set above

OUTPUT = ROOT / "docs" / "cli.md"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail when the page is out of date instead of writing it.")
    parser.add_argument("--page", type=Path, default=OUTPUT, help="The index path, with command pages in its sibling cli folder.")
    args = parser.parse_args(argv)
    pages = reference_pages(command_parser())
    index = pages.pop("cli.md")
    outputs = {args.page: index, **{args.page.parent / name: text for name, text in pages.items()}}
    if args.check:
        stale = [page for page, text in outputs.items()
                 if not page.is_file() or page.read_text(encoding="utf-8") != text]
        for page in stale:
            print(f"{page} is out of date: run python scripts/cli_reference.py", file=sys.stderr)
        obsolete = sorted(set((args.page.parent / "cli").glob("*.md")) - outputs.keys())
        for page in obsolete:
            print(f"{page} no longer corresponds to a command: remove the obsolete page", file=sys.stderr)
        return int(bool(stale or obsolete))
    for page, text in outputs.items():
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
