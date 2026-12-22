"""Identify changed scenarios and dependent media from two explicit local manifests.

Entry: impact_report
Tests: tests/test_evidence_impact.py
"""

import re
from graphlib import CycleError, TopologicalSorter

from .errors import OgkError
from .storage import canonical_sha256
from .task_files import validate_task_id


def _impact_node(key: str, node: dict) -> dict:
    validate_task_id(key)
    if not isinstance(node, dict) or node.keys() - {"criterion", "sha256", "depends", "ticket", "location"}:
        raise OgkError("OGK-EVIDENCE-009", f"Check fields for {key}. Use criterion or sha256 and optional depends, ticket and location.")
    if ("criterion" in node) == ("sha256" in node):
        raise OgkError("OGK-EVIDENCE-010", f"Give {key} exactly one of criterion or sha256.")
    for field in ("criterion", "sha256", "ticket", "location"):
        if field in node and (not isinstance(node[field], str) or not node[field].strip()):
            raise OgkError("OGK-EVIDENCE-011", f"Supply a nonempty string for {key}.{field}.")
    deps = node.get("depends", [])
    if not isinstance(deps, list) or not all(isinstance(dep, str) for dep in deps):
        raise OgkError("OGK-EVIDENCE-012", f"Supply {key}.depends as a list of IDs.")
    if "sha256" in node:
        if not re.fullmatch("[0-9a-fA-F]{64}", node["sha256"]):
            raise OgkError("OGK-EVIDENCE-013", f"Supply the SHA-256 of {key} as 64 hexadecimal digits.")
        node = {**node, "sha256": node["sha256"].lower()}
    return {**node, "depends": sorted(set(deps))}


def _impact_graph(manifest: dict) -> dict:
    if manifest.keys() != {"items"} or not isinstance(manifest["items"], dict):
        raise OgkError("OGK-EVIDENCE-014", "Supply items keyed by stable ID.")
    nodes = {key: _impact_node(key, value) for key, value in sorted(manifest["items"].items())}
    graph = {}
    for key, node in nodes.items():
        missing = set(node["depends"]) - nodes.keys()
        if missing:
            raise OgkError("OGK-EVIDENCE-015", f"Unknown dependency of {key}: {min(missing)}.")
        graph[key] = node["depends"]
    try:
        return {key: nodes[key] for key in TopologicalSorter(graph).static_order()}
    except CycleError as error:
        raise OgkError("OGK-EVIDENCE-016", "Circular dependency: " + " -> ".join(error.args[1])) from None


def impact_report(previous: dict, current: dict) -> dict:
    """Compare content separately from location. Never infer approval from unchanged bytes."""
    before, after = _impact_graph(previous), _impact_graph(current)
    rows = {}
    review: set[str] = set()
    for key, node in after.items():
        old = before.get(key, {})
        changes = {field: {"before": old.get(field), "after": node.get(field)}
                   for field in ("criterion", "sha256", "depends") if old.get(field) != node.get(field)}
        affected = sorted(review.intersection(node["depends"]))
        if changes or affected:
            review.add(key)
        rows[key] = {"new": key not in before, "changes": changes, "affected_by": affected,
                     "ticket": node.get("ticket", old.get("ticket")),
                     "moved": bool(old) and old.get("location") != node.get("location")}
    return {"previous": canonical_sha256(before), "current": canonical_sha256(after),
            "items": rows, "review": sorted(review), "unchanged_content": sorted(after.keys() - review),
            "removed": sorted(before.keys() - after.keys())}
