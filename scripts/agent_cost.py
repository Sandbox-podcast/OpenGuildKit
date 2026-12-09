"""Summarise a local Claude Code session without printing its text.

    python scripts/agent_cost.py TRANSCRIPT.jsonl | SESSION_FOLDER [--json]

Reads JSONL transcripts offline. A file is read alone. A session folder adds the
files of `subagents/*.jsonl` to its main transcript (`*.jsonl` inside the folder,
or `FOLDER.jsonl` beside it, the layout Claude Code writes). Prints totals only:
input tokens, cache read, cache creation, output tokens, turns, subagents (the
number of subagent files), command wait, lines skipped, a cost from the rates
named below and one line per file. It does not call a network, it does not
measure a live session, and it prints no prompt and no tool result.

A message is counted once however many lines it fills (the last line holds its
final usage). Each model is priced at its own rate; a model with no rate is named
and counted apart, without a price. The wait is the time between a tool call and
its result, parallel calls included.

    python scripts/agent_cost.py SESSION_FOLDER --task .openguildkit/tasks/ID.json

adds the four measures of that task (#599): its cost when it is closed, the passes
run again, the insufficient-evidence verdicts its record keeps, and the prompts of
the person beyond the acts only a person makes. docs/testing/agent-measures.md
gives the protocol that compares two commits on the same task.
"""

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

# USD per million tokens: input, output, cache read, cache creation. The rate of a model is the one of the
# first prefix its name starts with. These are the prices this script applies, not a measurement and not a bill;
# the one below is the rate the script applied to every model before, and was not read from a price page
# (to verify). Add a line per model to price it.
RATES = {
    "claude-sonnet": (3.0, 15.0, 0.30, 3.75),
}

_USAGE = (
    "input_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
    "output_tokens",
)


def _usage(item: dict) -> dict:
    message = item.get("message")
    if isinstance(message, dict) and isinstance(message.get("usage"), dict):
        return message["usage"]
    usage = item.get("usage")
    return usage if isinstance(usage, dict) else {}


def _time(item: dict) -> datetime | None:
    try:
        when = datetime.fromisoformat(item["timestamp"])
    except (KeyError, TypeError, ValueError):
        return None
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _number(value) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _read(path: Path) -> dict:
    """One transcript: tokens by model (once per message), turns, wait and unreadable lines."""
    messages = {}  # message id -> (model, usage); the last line of a message wins
    calls = {}  # tool call id -> time of the line that made it
    report = {"models": {}, "turns": 0, "command_wait_seconds": 0.0, "skipped_lines": 0}
    for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            item = None
        if not isinstance(item, dict):
            report["skipped_lines"] += 1
            continue
        message = item.get("message") if isinstance(item.get("message"), dict) else {}
        usage = _usage(item)
        if item.get("type") == "assistant" or message.get("role") == "assistant" or usage:
            model = message.get("model")
            messages[message.get("id") or f"line {number}"] = (model if isinstance(model, str) else "unknown", usage)
        when = _time(item)
        content = message.get("content") if isinstance(message.get("content"), list) else []
        for piece in content:
            if not isinstance(piece, dict):
                continue
            if piece.get("type") == "tool_use" and isinstance(piece.get("id"), str):
                calls.setdefault(piece["id"], when)
            elif piece.get("type") == "tool_result" and calls.get(piece.get("tool_use_id")) and when:
                report["command_wait_seconds"] += max(0.0, (when - calls.pop(piece["tool_use_id"])).total_seconds())
    report["turns"] = len(messages)
    for model, usage in messages.values():
        totals = report["models"].setdefault(model, dict.fromkeys(_USAGE, 0))
        for name in _USAGE:
            totals[name] += _number(usage.get(name))
    return report


def _cost(tokens: dict, model: str, rates: dict) -> float | None:
    """The cost of a model's tokens, or None when no rate names the model."""
    for prefix, (price_in, price_out, price_read, price_creation) in rates.items():
        if model.startswith(prefix):
            return (
                tokens["input_tokens"] * price_in
                + tokens["output_tokens"] * price_out
                + tokens["cache_read_input_tokens"] * price_read
                + tokens["cache_creation_input_tokens"] * price_creation
            ) / 1_000_000
    return None


def _transcripts(path: Path) -> tuple[list[Path], list[Path]]:
    """The main transcripts and the subagent transcripts of a file or of a session folder."""
    if path.is_file():
        return [path], []
    if not path.is_dir():
        raise ValueError(f"{path} is neither a transcript nor a session folder")
    main = sorted(path.glob("*.jsonl"))
    beside = path.with_name(path.name + ".jsonl")
    if beside.is_file():
        main.append(beside)
    subagents = sorted((path / "subagents").glob("*.jsonl"))
    if not main and not subagents:
        raise ValueError(f"{path} holds no transcript")
    return main, subagents


def summarise(path: Path, rates: dict = RATES) -> dict:
    """Totals for a transcript or a session folder. The result holds numbers and model names only."""
    main, subagents = _transcripts(path)
    report = dict.fromkeys(_USAGE, 0)
    report.update(turns=0, subagents=len(subagents), command_wait_seconds=0.0, skipped_lines=0, cost_usd=0.0,
                  models={}, unpriced_models=[], files={})
    for file in (*main, *subagents):
        one = _read(file)
        name = file.name if file in main else f"subagents/{file.name}"
        total = {"turns": one["turns"], "command_wait_seconds": one["command_wait_seconds"], "cost_usd": 0.0,
                 **dict.fromkeys(_USAGE, 0)}
        for model, tokens in one["models"].items():
            cost = _cost(tokens, model, rates)
            kept = report["models"].setdefault(model, {**dict.fromkeys(_USAGE, 0), "cost_usd": None})
            for key in _USAGE:
                kept[key] += tokens[key]
                total[key] += tokens[key]
                report[key] += tokens[key]
            if cost is not None:
                kept["cost_usd"] = (kept["cost_usd"] or 0.0) + cost
                total["cost_usd"] += cost
                report["cost_usd"] += cost
        report["files"][name] = total
        report["command_wait_seconds"] += one["command_wait_seconds"]
        report["skipped_lines"] += one["skipped_lines"]
        if file in main:
            report["turns"] += one["turns"]
    report["unpriced_models"] = sorted(
        model for model, kept in report["models"].items()
        if kept["cost_usd"] is None and any(kept[key] for key in _USAGE)
    )
    return report


# A shell command that consults the task again or starts one board's pass, as an agent writes it.
_TASK_CALL = re.compile(r"\bopenguildkit(?:\s+--project\s+\S+)?\s+task\s+(pass|consult)\s+([\w.-]+)(?:\s+(?!-)([\w.-]+))?")
# What task pass prints for a submitted pass without --again: a copy for reading, no new start.
_ALREADY_SUBMITTED = "pass is already submitted"
# User lines without an `origin` that carry what a command printed or what the host adds, not what the person typed.
_PRINTED = ("<local-command-stdout>", "<local-command-stderr>", "<bash-stdout>", "<bash-stderr>", "<task-notification>",
            "<system-reminder>")
_CLOSED = ("done", "done-with-reservations")
_RESOLUTIONS = ("blocker_resolutions", "verification_blocker_resolutions")


def _items(path: Path):
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            yield item


def _pieces(item: dict) -> list[dict]:
    message = item.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [piece for piece in content if isinstance(piece, dict)] if isinstance(content, list) else []


def _text(content) -> str:
    if isinstance(content, str):
        return content
    blocks = content if isinstance(content, list) else []
    return "\n".join(block["text"] for block in blocks if isinstance(block, dict) and isinstance(block.get("text"), str))


def _typed(item: dict) -> bool:
    """A line the person typed: a prompt, a slash command or an interruption, not a tool result or a note. Recent
    Claude Code versions name who wrote a line in `origin`; an older line is judged by its source and its text."""
    if item.get("type") != "user" or any(item.get(flag) for flag in ("isMeta", "isSidechain", "isCompactSummary")):
        return False
    pieces = _pieces(item)
    if not pieces or any(piece.get("type") == "tool_result" for piece in pieces):
        return False
    if isinstance(item.get("origin"), dict):
        return item["origin"].get("kind") == "human"
    text = _text([piece for piece in pieces if piece.get("type") == "text"]).lstrip()
    return item.get("promptSource") != "system" and not text.startswith(_PRINTED)


def _passes_redone(files: list[Path], task_id: str) -> int:
    """Per board, each `task pass TASK BOARD` after the first of its consultation, unless the CLI only printed a
    submitted pass: a pass redone with --again, after a refused entry or after an agent that stopped."""
    calls: list[tuple[str, object, str, str, str | None]] = []
    printed: dict[object, str] = {}
    for file in files:
        for item in _items(file):
            for piece in _pieces(item):
                command = piece.get("input", {}).get("command") if isinstance(piece.get("input"), dict) else None
                if piece.get("type") == "tool_use" and isinstance(command, str):
                    calls += [(str(item.get("timestamp", "")), piece.get("id"), match[1], match[2], match[3])
                              for match in _TASK_CALL.finditer(command)]
                elif piece.get("type") == "tool_result":
                    printed[piece.get("tool_use_id")] = _text(piece.get("content"))
    redone, started = 0, set[str]()
    for _when, call, action, task, board in sorted(calls, key=lambda call: call[0]):
        if task != task_id:
            continue
        if action == "consult":
            started = set[str]()
        elif board and _ALREADY_SUBMITTED not in printed.get(call, ""):
            redone += board in started
            started.add(board)
    return redone


def _rounds(record: dict) -> list[dict]:
    rounds = record.get("rounds")
    return [item for item in (*(rounds if isinstance(rounds, list) else []), record) if isinstance(item, dict)]


def _entries(round_: dict, current: bool) -> list[dict]:
    """The board entries a round keeps, without the passes it kept from the round before."""
    review = round_.get("review") if isinstance(round_.get("review"), dict) else None
    if review is None and current:
        passes = round_.get("passes", {}).get("boards", {}) if isinstance(round_.get("passes"), dict) else {}
        return [state["entry"] for state in passes.values() if isinstance(state, dict) and state.get("status") == "done"
                and not state.get("kept_from") and isinstance(state.get("entry"), dict)]
    kept = set((review or {}).get("kept") or [])
    return [entry for entry in (review or {}).get("boards", []) if isinstance(entry, dict) and entry.get("id") not in kept]


def _person_acts(record: dict) -> int:
    """The acts only a person makes, in every round: a decision, an approval withdrawn, a blocker cleared or waived,
    and an authorization. A withdrawal is counted once, though the current decision repeats it."""
    acts = len(record.get("authorizations") or [])
    for round_ in _rounds(record):
        decision = round_.get("decision")
        acts += isinstance(decision, dict) and not decision.get("withdraws")
        acts += isinstance(round_.get("revoked"), dict)
        acts += sum(len(round_[field]) for field in _RESOLUTIONS if isinstance(round_.get(field), dict))
    return acts


def task_measures(path: Path, record_path: Path, report: dict) -> dict:
    """The four measures of one task, from its record and the session's transcripts (report is summarise's)."""
    record = json.loads(record_path.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or not isinstance(record.get("id"), str):
        raise ValueError(f"{record_path} is not a task record")
    main, subagents = _transcripts(path)
    rounds = _rounds(record)
    verdicts = [entry.get("challenge", {}).get("verdict") for index, round_ in enumerate(rounds)
                for entry in _entries(round_, index == len(rounds) - 1) if isinstance(entry.get("challenge"), dict)]
    closed = record.get("status") in _CLOSED
    prompts = max(0, sum(_typed(item) for file in main for item in _items(file)) - 1)  # The first is the request.
    acts = _person_acts(record)
    return {
        "id": record["id"], "status": record.get("status"), "closed": closed,
        "cost_per_closed_task_usd": report["cost_usd"] if closed and not report["unpriced_models"] else None,
        "passes_redone": _passes_redone([*main, *subagents], record["id"]),
        "insufficient_evidence_verdicts": verdicts.count("insufficient-evidence"),
        "person_prompts": prompts, "person_acts": acts, "interventions_outside_acts": max(0, prompts - acts),
    }


def _print_task(measures: dict) -> None:
    cost = measures["cost_per_closed_task_usd"]
    why = "the task is not closed" if not measures["closed"] else "a model has no rate"
    print(f"task: {measures['id']} ({measures['status']})")
    print(f"cost_per_closed_task_usd: {cost:.8f}" if cost is not None else f"cost_per_closed_task_usd: none ({why})")
    print(f"passes_redone: {measures['passes_redone']}")
    print(f"insufficient_evidence_verdicts: {measures['insufficient_evidence_verdicts']}")
    print(f"interventions_outside_acts: {measures['interventions_outside_acts']} (person prompts after the first: "
          f"{measures['person_prompts']}, person acts: {measures['person_acts']})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print token and cost totals for a local transcript or session.")
    parser.add_argument("path", type=Path, help="a transcript, or a session folder with its subagents/ folder")
    parser.add_argument("--json", action="store_true", help="print the whole report as JSON")
    parser.add_argument("--task", type=Path, metavar="RECORD",
                        help="a task record (.openguildkit/tasks/ID.json): add its four measures")
    args = parser.parse_args(argv)
    try:
        report = summarise(args.path)
        if args.task:
            report["task"] = task_measures(args.path, args.task, report)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for name in (*_USAGE, "turns", "subagents"):
        print(f"{name}: {report[name]}")
    print(f"command_wait_seconds: {report['command_wait_seconds']:.3f}")
    print(f"skipped_lines: {report['skipped_lines']}")
    print(f"cost_usd: {report['cost_usd']:.8f}")
    for model in report["unpriced_models"]:
        print(f"unpriced_model: {model}")
    if len(report["files"]) > 1:
        for name, total in report["files"].items():
            print(f"file {name}: turns {total['turns']}, output_tokens {total['output_tokens']}, "
                  f"cost_usd {total['cost_usd']:.8f}")
    if "task" in report:
        _print_task(report["task"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
