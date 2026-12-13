"""Measure local Storybook imports on two synthetic indexes, each with shared source files.

Run with PYTHONPATH set to the checkout's src folder. To compare two revisions, run
this same file with PYTHONPATH pointing to the baseline and the candidate in turn.
The report gives seven-run warmed medians in milliseconds and a digest of the result.
"""
import argparse
import hashlib
import json
import os
import platform
import statistics
import tempfile
from datetime import date
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from openguildkit.storage import write_json
from openguildkit.storybook import _newer_story_source, import_indexes, propose, read_index


def sample(work: Path, components: int, variants: int) -> tuple[Path, Path]:
    root = work / f"{components}-{variants}"
    source = root / "src"
    source.mkdir(parents=True)
    records = {}
    for component in range(components):
        filename = f"component-{component:04d}.stories.tsx"
        story = source / filename
        story.write_text("export const Sample = {};\n", encoding="utf-8")
        os.utime(story, (1_700_000_000, 1_700_000_000))
        for variant in range(variants):
            key = f"component-{component:04d}--variant-{variant:02d}"
            records[key] = {"id": key, "title": f"Components/Component{component}", "name": f"Variant {variant}",
                            "type": "docs" if variant == 0 else "story", "importPath": f"./src/{filename}"}
    index = root / "index.json"
    write_json(index, {"v": 5, "entries": records})
    os.utime(index, (1_700_000_010, 1_700_000_010))
    return root, index


def median_ms(action, repeat: int = 7) -> float:
    action()
    values = []
    for _ in range(repeat):
        start = perf_counter()
        action()
        values.append(1_000 * (perf_counter() - start))
    return round(statistics.median(values), 2)


def measure(work: Path, components: int, variants: int) -> dict:
    root, index = sample(work, components, variants)
    entries = read_index(index)

    def scan():
        return _newer_story_source(root, index, entries)

    def import_all():
        return import_indexes(root, root / ".openguildkit", index, today=date(2026, 12, 13))

    resolve, calls = Path.resolve, 0

    def count(path, *args, **kwargs):
        nonlocal calls
        if path.name.endswith(".stories.tsx"):
            calls += 1
        return resolve(path, *args, **kwargs)

    with patch.object(Path, "resolve", count):
        assert scan() is None
    result = import_all()
    assert result["project"]["stories"] == components * (variants - 1), result["project"]
    return {"variants": variants, "entries": len(entries), "component_resolves": calls,
            "scan_ms_median_7": median_ms(scan), "full_import_ms_median_7": median_ms(import_all),
            "report_sha256": hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()}


def measure_proposals(work: Path, size: int) -> dict:
    root = work / str(size)
    root.mkdir()
    state = root / ".openguildkit"
    inventory = root / "inventory.json"
    tokens = [
        {"key": f"color:#{i:06x}", "kind": "color", "value": f"#{i:06x}",
         "name_hint": f"{'color-' if i % 2 else ''}demo-{i // 2:05d}",
         "confidence": "observed", "occurrences": 1, "origins": []}
        for i in range(size)
    ]
    write_json(inventory, {"schema_version": 1, "components": [], "variants": [], "tokens": tokens})
    paths = (root / f"proposals-{index}.json" for index in range(8))

    def run():
        proposals = next(paths)
        assert propose(root, state, inventory, proposals)["new"] == size
        return proposals

    median = median_ms(run)
    output = (root / "proposals-7.json").read_bytes()
    return {"tokens": size, "proposal_ms_median_7": median, "report_sha256": hashlib.sha256(output).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposals", action="store_true", help="measure proposal naming rather than index imports")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        values = ([measure_proposals(root, n) for n in (1000, 4800, 12000)] if args.proposals
                  else [measure(root, components, variants) for components, variants in [(125, 8), (400, 12)]])
    print(json.dumps({"python": platform.python_version(), "system": platform.system(), "values": values}, indent=2))
