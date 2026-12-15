"""scripts/agent_cost.py: the local transcript total of an agent session, by model and by day."""

import io
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests.support import load_script

agent_cost = load_script(Path(__file__).resolve().parents[1] / "scripts" / "agent_cost.py")


def _assistant(message_id, model, usage, *, when="2026-11-24T10:00:00.000Z", pieces=None):
    """One transcript line the way Claude Code writes it: one line per content block of a message."""
    return {"type": "assistant", "timestamp": when, "message": {
        "id": message_id, "role": "assistant", "model": model,
        "content": pieces or [{"type": "text", "text": "x"}],
        "usage": {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0,
                  "cache_creation_input_tokens": 0, **usage},
    }}


def _write_lines(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")


class AgentCostTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_totals_leave_the_transcript_text_out(self):
        secret = "secret-transcript-phrase"
        lines = [
            {"type": "assistant", "message": {
                "id": "msg_1", "role": "assistant", "model": "claude-sonnet-x",
                "content": [{"type": "text", "text": secret}],
                "usage": {"input_tokens": 100, "output_tokens": 40, "cache_read_input_tokens": 10,
                          "cache_creation_input_tokens": 5},
            }},
            _assistant("msg_2", "claude-sonnet-x", {"input_tokens": 20, "output_tokens": 8},
                       pieces=[{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}]),
            {"type": "user", "timestamp": "2026-11-24T10:00:02.500Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_1", "content": secret},
            ]}},
        ]
        path = self.root / "transcript.jsonl"
        _write_lines(path, lines)
        report = agent_cost.summarise(path, rates={"claude-sonnet": (3.0, 15.0, 0.30, 3.75)})
        self.assertEqual(report["input_tokens"], 120)
        self.assertEqual(report["output_tokens"], 48)
        self.assertEqual(report["cache_read_input_tokens"], 10)
        self.assertEqual(report["cache_creation_input_tokens"], 5)
        self.assertEqual(report["turns"], 2)
        self.assertEqual(report["subagents"], 0)
        self.assertEqual(report["command_wait_seconds"], 2.5)
        expected = (120 * 3.0 + 48 * 15.0 + 10 * 0.30 + 5 * 3.75) / 1_000_000
        self.assertEqual(report["cost_usd"], expected)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(agent_cost.main([str(path)]), 0)
        text = buffer.getvalue()
        self.assertNotIn(secret, text)
        self.assertIn("input_tokens: 120", text)
        self.assertIn("cost_usd:", text)

    def test_issue_485_a_message_written_on_three_lines_counts_once(self):
        """Issue #485: a message that fills three lines of the transcript is counted three times."""
        usage = {"input_tokens": 100, "output_tokens": 40, "cache_read_input_tokens": 10,
                 "cache_creation_input_tokens": 5}
        once = self.root / "once.jsonl"
        three = self.root / "three.jsonl"
        _write_lines(once, [_assistant("msg_1", "claude-sonnet-x", usage)])
        pieces = [[{"type": "thinking", "thinking": "a"}], [{"type": "text", "text": "b"}],
                  [{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}]]
        _write_lines(three, [_assistant("msg_1", "claude-sonnet-x", usage, pieces=piece) for piece in pieces])
        names = (*agent_cost._USAGE, "turns", "cost_usd")
        baseline = agent_cost.summarise(once)
        reported = agent_cost.summarise(three)
        self.assertEqual({name: reported[name] for name in names}, {name: baseline[name] for name in names})
        self.assertEqual(agent_cost.summarise(three)["turns"], 1)
        # The last line of a message holds its final usage.
        _write_lines(three, [_assistant("msg_1", "claude-sonnet-x", {**usage, "output_tokens": 3}),
                             _assistant("msg_1", "claude-sonnet-x", usage)])
        self.assertEqual(agent_cost.summarise(three)["output_tokens"], 40)

    def test_splitting_a_message_does_not_change_its_cost_or_turn_count(self):
        """Issue #485: each line of a split message was counted as a new message."""
        path = self.root / "parts.jsonl"
        model = "claude-sonnet-x"
        rates = {"claude-sonnet": (3.0, 15.0, 0.30, 3.75)}
        for turns in (1, 2, 5):
            for parts in (1, 2, 3, 7, 16):
                with self.subTest(turns=turns, parts=parts):
                    _write_lines(path, [_assistant(f"message-{turn}", model, {"input_tokens": turn, "output_tokens": part})
                                        for turn in range(1, turns + 1) for part in range(1, parts + 1)])
                    report = agent_cost.summarise(path, rates=rates)
                    inputs, outputs = turns * (turns + 1) // 2, turns * parts
                    self.assertEqual((report["turns"], report["input_tokens"], report["output_tokens"]), (turns, inputs, outputs))
                    self.assertAlmostEqual(report["cost_usd"], (inputs * 3 + outputs * 15) / 1_000_000)

    def test_interleaved_fragments_charge_each_messages_final_usage(self):
        """Issue #760: arbitrary interleavings of split messages must not bill intermediate readings."""
        fields = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
        prices = {"model-a": (1, 7, 3, 5), "model-b": (11, 13, 17, 19)}
        path = self.root / "interleaved.jsonl"
        for seed in range(32):
            rng = random.Random(seed)
            with self.subTest(seed=seed):
                finals = []
                fragments = []
                for index in range(rng.randrange(2, 9)):
                    message_id = f"msg-{index}"
                    prefix = "model-a" if index % 2 == 0 else "model-b"
                    model = f"{prefix}-v1"
                    final = tuple(rng.randrange(200) for _ in fields)
                    finals.append((model, final))
                    # Larger preliminary readings ensure taking maxima in place of the last record fails too.
                    provisional = [tuple(n + rng.randrange(1, 20) for n in final) for _ in range(rng.randrange(1, 6))]
                    fragments.append([_assistant(message_id, model, dict(zip(fields, values, strict=True)))
                                      for values in reversed([*provisional, final])])

                lines = []
                pending = list(fragments)
                while pending:
                    stream = rng.choice(pending)
                    lines.append(stream.pop())
                    if not stream:
                        pending.remove(stream)
                _write_lines(path, lines)

                report = agent_cost.summarise(path, rates=prices)
                totals = dict(zip(fields, map(sum, zip(*(counts for _, counts in finals), strict=True)), strict=True))
                price = sum(sum(n * rate for n, rate in zip(counts, prices[model.removesuffix("-v1")], strict=True))
                            for model, counts in finals)
                self.assertEqual(len(finals), report["turns"])
                self.assertEqual(totals, {field: report[field] for field in fields})
                self.assertAlmostEqual(price / 1_000_000, report["cost_usd"])
                self.assertEqual([], report["unpriced_models"])
                self.assertEqual(0, report["skipped_lines"])

    def test_issue_485_a_session_folder_adds_the_subagent_files(self):
        """Issue #485: the files of subagents/*.jsonl are not read, so `subagents` stays 0."""
        usage = {"input_tokens": 10, "output_tokens": 4}
        for layout in ("sibling", "inside"):
            with self.subTest(layout=layout):
                session = self.root / layout / "session-1"
                main = session.parent / "session-1.jsonl" if layout == "sibling" else session / "main.jsonl"
                _write_lines(main, [_assistant("msg_1", "claude-sonnet-x", usage)])
                _write_lines(session / "subagents" / "agent-a.jsonl", [_assistant("msg_2", "claude-sonnet-x", usage)])
                _write_lines(session / "subagents" / "agent-b.jsonl", [
                    _assistant("msg_3", "claude-sonnet-x", usage), _assistant("msg_4", "claude-sonnet-x", usage)])
                (session / "subagents" / "agent-a.meta.json").write_text("{}", encoding="utf-8")
                report = agent_cost.summarise(session)
                self.assertEqual(report["input_tokens"], 40)
                self.assertEqual(report["turns"], 1)
                self.assertEqual(report["subagents"], 2)
                self.assertEqual(len(report["files"]), 3)
                self.assertEqual(report["files"]["subagents/agent-b.jsonl"]["turns"], 2)
        with self.assertRaises(ValueError):
            agent_cost.summarise(self.root / "absent")

    def test_issue_485_each_model_has_its_rate_and_a_model_without_rate_is_named(self):
        """Issue #485: one rate applies whatever model a line names."""
        rates = {"model-a": (1.0, 2.0, 0.0, 0.0), "model-b": (10.0, 20.0, 0.0, 0.0)}
        path = self.root / "transcript.jsonl"
        _write_lines(path, [
            _assistant("msg_1", "model-a-1", {"input_tokens": 1_000_000}),
            _assistant("msg_2", "model-b-2", {"input_tokens": 1_000_000, "output_tokens": 1_000_000}),
            _assistant("msg_3", "model-c", {"input_tokens": 500}),
            _assistant("msg_4", "<synthetic>", {}),
        ])
        report = agent_cost.summarise(path, rates=rates)
        self.assertEqual(report["cost_usd"], 1.0 + 10.0 + 20.0)
        self.assertEqual(report["unpriced_models"], ["model-c"])
        self.assertEqual(report["models"]["model-a-1"]["cost_usd"], 1.0)
        self.assertIsNone(report["models"]["model-c"]["cost_usd"])
        self.assertEqual(report["input_tokens"], 2_000_500)

    def test_issue_485_the_wait_is_the_gap_between_a_tool_call_and_its_result(self):
        """Issue #485: command_wait_seconds reads a duration_ms that no transcript holds and stays 0."""
        path = self.root / "transcript.jsonl"
        call = [{"type": "tool_use", "id": "toolu_1", "name": "Bash", "input": {}}]
        _write_lines(path, [
            _assistant("msg_1", "model-a", {}, when="2026-11-24T10:00:00.000Z", pieces=call),
            {"type": "user", "timestamp": "2026-11-24T10:00:03.250Z", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"},
                {"type": "tool_result", "tool_use_id": "toolu_unknown", "content": "ok"}]}},
        ])
        self.assertEqual(agent_cost.summarise(path)["command_wait_seconds"], 3.25)

    def test_issue_485_an_unreadable_line_is_skipped_and_counted(self):
        """Issue #485: one line that is not an object refuses the whole transcript."""
        secret = "secret-transcript-phrase"
        path = self.root / "transcript.jsonl"
        _write_lines(path, [_assistant("msg_1", "model-a", {"input_tokens": 7})])
        with path.open("a", encoding="utf-8") as handle:
            handle.write(secret + "\n[1, 2]\n")
        report = agent_cost.summarise(path)
        self.assertEqual(report["skipped_lines"], 2)
        self.assertEqual(report["input_tokens"], 7)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(agent_cost.main([str(path), "--json"]), 0)
        printed = json.loads(buffer.getvalue())
        self.assertEqual(printed["skipped_lines"], 2)
        self.assertNotIn(secret, buffer.getvalue())


TASK = "request-export-run"


def _call(number, command, *, usage=None):
    """An assistant line that runs one shell command, at second `number` of the session."""
    return _assistant(f"msg_{number}", "claude-sonnet-x", usage or {}, when=f"2026-12-09T10:00:{number:02d}.000Z",
                      pieces=[{"type": "tool_use", "id": f"toolu_{number}", "name": "Bash",
                               "input": {"command": command}}])


def _result(number, text):
    return {"type": "user", "timestamp": f"2026-12-09T10:00:{number:02d}.500Z", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": f"toolu_{number}", "content": [{"type": "text", "text": text}]}]}}


def _prompt(number, content, **flags):
    return {"type": "user", "timestamp": f"2026-12-09T10:00:{number:02d}.000Z", **flags,
            "message": {"role": "user", "content": content}}


def _entry(board, verdict):
    return {"id": board, "challenge": {"verdict": verdict}}


class TaskMeasureTests(unittest.TestCase):
    """Issue #599: the four measures of a task, before and after a change of what the agent reads (#600)."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def measure(self, lines, record, subagent_lines=()):
        session = self.root / "session-1"
        session.mkdir(exist_ok=True)
        _write_lines(self.root / "session-1.jsonl", lines)
        if subagent_lines:
            _write_lines(session / "subagents" / "agent-a.jsonl", subagent_lines)
        path = self.root / f"{TASK}.json"
        path.write_text(json.dumps({"id": TASK, **record}), encoding="utf-8")
        rates = {"claude-sonnet": (3.0, 15.0, 0.30, 3.75)}
        report = agent_cost.summarise(session, rates=rates)
        return session, path, report, agent_cost.task_measures(session, path, report)

    def test_issue_599_a_closed_task_gives_its_cost_redone_passes_weak_verdicts_and_interventions(self):
        """Issue #599: nothing measured a task as a whole, so the change of #600 could not be compared on request-export:
        cost per closed task, passes redone, insufficient-evidence verdicts, interventions outside the person's acts."""
        secret = "secret-prompt-phrase"
        lines = [
            _prompt(1, f"Let customers export their requests as a CSV file. {secret}"),
            _call(2, f"openguildkit task consult {TASK} --answers a.json", usage={"input_tokens": 1000, "output_tokens": 200}),
            _result(2, "consulting"),
            _call(3, f"openguildkit task pass {TASK} security --mode sequential"), _result(3, "brief"),
            _call(4, f"openguildkit --project . task pass {TASK} product --mode sequential"), _result(4, "brief"),
            # A copy for reading of a submitted pass starts nothing.
            _call(5, f"openguildkit task pass {TASK} security"),
            _result(5, f"brief\nThe security pass is already submitted; to redo it on purpose, run openguildkit task "
                       f"pass {TASK} security --again."),
            _call(6, f"openguildkit task pass {TASK} security --again"), _result(6, "brief"),
            _call(7, f"python -m openguildkit task pass {TASK} qa && openguildkit task pass other-task qa"),
            _result(7, "brief"),
            _call(8, f"openguildkit task pass {TASK} qa --mode subagent"), _result(8, "brief"),
            _prompt(9, f"Why did you stop? Continue. {secret}"),
            _prompt(10, "Caveat: the messages below were generated by the user.", isMeta=True),
            _prompt(11, "<command-name>/effort</command-name>\n<command-args>high</command-args>"),
            _prompt(12, "<local-command-stdout>Set effort level to high</local-command-stdout>"),
            _prompt(13, "I cleared security:1.", origin={"kind": "human"}),
            _prompt(14, [{"type": "text", "text": "Approved."}]),
            _prompt(15, "A side chain line.", isSidechain=True),
            # Claude Code names who wrote a line: a background task that ends is not the person.
            _prompt(15, "<task-notification>done</task-notification>", promptSource="system",
                    origin={"kind": "task-notification", "producer": "session-task"}),
            _prompt(15, "A reminder the host adds.", promptSource="system"),
            _prompt(15, "<system-reminder>A session ended.</system-reminder>"),
            # A new consultation starts the passes over: its first product pass is not redone.
            _call(16, f"openguildkit task consult {TASK} --answers a.json"), _result(16, "consulting"),
            _call(17, f"openguildkit task pass {TASK} product"), _result(17, "brief"),
        ]
        subagent = [_prompt(1, "Review this pass."),
                    _assistant("msg_s1", "claude-sonnet-x", {"input_tokens": 500, "output_tokens": 100})]
        record = {"status": "done", "rounds": [],
                  "review": {"boards": [_entry("security", "block"), _entry("product", "proceed"),
                                        _entry("qa", "insufficient-evidence"), _entry("legal", "insufficient-evidence")]},
                  "decision": {"outcome": "approved", "by": "AM", "reason": "Scope agreed", "at": "2026-12-09T10:00:14+00:00"},
                  "blocker_resolutions": {"security:1": {"kind": "cleared", "by": "AM"}}}
        session, path, report, measures = self.measure(lines, record, subagent)
        # (1500 input x 3 + 300 output x 15) / 1,000,000
        self.assertAlmostEqual(report["cost_usd"], 0.009)
        self.assertAlmostEqual(measures.pop("cost_per_closed_task_usd"), 0.009)
        self.assertEqual(measures, {
            "id": TASK, "status": "done", "closed": True,
            # security --again (6) and qa run again (8); not the copy for reading (5), the other task (7) or the
            # product pass of the new consultation (17).
            "passes_redone": 2,
            "insufficient_evidence_verdicts": 2,
            # Prompts 9, 11, 13 and 14 after the request; the approval and the clearance are the person's two acts.
            "person_prompts": 4, "person_acts": 2, "interventions_outside_acts": 2,
        })
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(agent_cost.main([str(session), "--task", str(path)]), 0)
        text = buffer.getvalue()
        self.assertNotIn(secret, text)
        for line in ("cost_per_closed_task_usd: 0.00900000", "passes_redone: 2", "insufficient_evidence_verdicts: 2",
                     "interventions_outside_acts: 2 (person prompts after the first: 4, person acts: 2)"):
            self.assertIn(line, text)
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(agent_cost.main([str(session), "--task", str(path), "--json"]), 0)
        self.assertEqual(json.loads(buffer.getvalue())["task"]["passes_redone"], 2)

    def test_issue_599_rounds_kept_passes_and_an_open_task_are_counted_once(self):
        """Issue #599: a task consulted again keeps its earlier rounds and the passes they share; an open task has no
        cost per closed task."""
        lines = [_prompt(1, "Export requests as CSV."), _call(2, f"openguildkit task pass {TASK} security")]
        record = {
            "status": "consulting",
            "rounds": [{"review": {"boards": [_entry("security", "insufficient-evidence"), _entry("product", "proceed")]},
                        "decision": {"outcome": "approved", "by": "AM", "reason": "r", "at": "2026-12-09T09:00:00+00:00"},
                        "revoked": {"by": "AM", "reason": "r", "at": "2026-12-09T09:30:00+00:00"},
                        "blocker_resolutions": {"legal:1": {"kind": "waived", "by": "AM"}}}],
            "passes": {"consultation_id": "c2", "boards": {
                "security": {"status": "done", "entry": _entry("security", "insufficient-evidence"), "attempts": 1},
                "product": {"status": "done", "entry": _entry("product", "insufficient-evidence"), "kept_from": "c1"},
                "qa": {"status": "started", "attempts": 1}}},
            "authorizations": [{"action": "external-api", "target": "x", "decision": "allow", "by": "AM", "reason": "r"}],
        }
        _session, _path, _report, measures = self.measure(lines, record)
        self.assertEqual(measures["closed"], False)
        self.assertIsNone(measures["cost_per_closed_task_usd"])
        # The security entry of the first round and the one of this consultation; the kept product pass is not
        # counted. (The product entry of the first round said proceed.)
        self.assertEqual(measures["insufficient_evidence_verdicts"], 2)
        # The approval, its withdrawal, the waiver and the authorization.
        self.assertEqual(measures["person_acts"], 4)
        self.assertEqual((measures["person_prompts"], measures["interventions_outside_acts"]), (0, 0))
        # The withdrawal also stands as the current decision, which names the approval it withdraws: counted once.
        record["status"], record["decision"] = "changes-requested", {
            "outcome": "changes-requested", "by": "AM", "reason": "Approval withdrawn: r",
            "at": "2026-12-09T09:30:00+00:00", "withdraws": "2026-12-09T09:00:00+00:00"}
        self.assertEqual(self.measure(lines, record)[3]["person_acts"], 4)


if __name__ == "__main__":
    unittest.main()
