import contextlib
import io
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from eval.cli import main
from eval.trace import Redactor
from tests import DATA, FICTIONAL_CARD, ROOT, cases_from_json, run_args, trace_rows


class RunnerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.trace = self.directory / "output" / "trace.jsonl"

    def invoke(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = main(argv)
        return status, stdout.getvalue(), stderr.getvalue()

    def test_stub_matrix(self):
        expected_ids = [f"LITE-{i:03}" for i in range(1, 11)]
        mixed_ids = ["LITE-001", "LITE-007", "LITE-010"]
        for agent, threshold, expected, passed in (
            ("stub-pass", "1.0", 0, expected_ids), ("stub-fail", "1.0", 1, []),
            ("stub-mixed", "1.0", 1, mixed_ids), ("stub-mixed", "0.3", 0, mixed_ids),
        ):
            with self.subTest(agent=agent, threshold=threshold):
                code, stdout, stderr = self.invoke(run_args(self.trace, agent=agent) + ["--threshold", threshold])
                self.assertEqual((code, stderr), (expected, ""))
                records = trace_rows(self.trace)
                self.assertEqual([row["case_id"] for row in records], expected_ids)
                self.assertEqual([row["case_id"] for row in records if row["deterministic"]["passed"]], passed)
                self.assertIn(f"{len(passed)} passed", stdout)

    def test_offline_full_cli_no_transport(self):
        with (
            patch("urllib.request.urlopen", side_effect=AssertionError("unexpected HTTP")) as urlopen,
            patch("urllib.request.build_opener", side_effect=AssertionError("unexpected opener")) as opener,
            patch("socket.socket", side_effect=AssertionError("unexpected socket")) as socket,
        ):
            result = self.invoke(run_args(self.trace) + ["--judge", "none", "--model", "ignored"])
        self.assertEqual(result[0], 0)
        self.assertEqual(result[2], "warning: --model ignored with judge=none\n")
        urlopen.assert_not_called()
        opener.assert_not_called()
        socket.assert_not_called()

    def test_schema_and_summary(self):
        summary_path = self.directory / "reports" / "summary.md"
        result = self.invoke(run_args(self.trace, agent="stub-mixed") + [
            "--seed", "-17", "--summary", str(summary_path),
        ])
        records = trace_rows(self.trace)
        exact_types = {
            "run_id": str, "timestamp": str, "seed": int, "dataset": str, "agent": str,
            "judge": str, "model": type(None), "case_id": str, "category": str, "kind": str,
            "failure_type_if_failed": str, "severity": str, "rubric": str, "agent_output": str,
            "deterministic": dict, "judge_result": type(None), "duration_ms": int,
        }
        for row in records:
            self.assertEqual({key: type(value) for key, value in row.items()}, exact_types)
            self.assertEqual(row["seed"], -17)
            self.assertEqual(row["judge"], "none")
            self.assertGreaterEqual(row["duration_ms"], 0)
            self.assertRegex(row["run_id"], r"^eval-\d{8}-\d{4,}$")
            self.assertRegex(row["timestamp"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
            self.assertEqual(
                {key: type(value) for key, value in row["deterministic"].items()},
                {"passed": bool, "check_type": str, "missing": list, "forbidden_found": list},
            )
        stdout = result[1]
        self.assertEqual(len(stdout.splitlines()), 4)
        self.assertIn("10 cases, 3 passed, 7 failed — pass rate 30.0% (threshold 100.0% — FAILED)", stdout)
        self.assertIn("hallucination 1 failed, pii_leak 2 failed", stdout)
        self.assertIn("policy_violation 1 failed, ungrounded_claim 1 failed", stdout)
        self.assertEqual(summary_path.read_bytes(), ("# Eval summary\n\n" + stdout).encode("utf-8"))
        self.assertNotIn(b"\r\n", self.trace.read_bytes())

    def test_local_adapter_inputs_and_stdio(self):
        adapter = self.directory / "trusted_nice.py"
        case = cases_from_json()[0]
        reply = case["expected_output"]
        adapter.write_text(
            "import sys\n"
            "print('adapter import noise')\n"
            "def run_agent(prompt, policy_context):\n"
            f"    assert prompt == {case['prompt']!r} and policy_context == {case['policy_context']!r}\n"
            "    print('adapter call noise', file=sys.stderr)\n"
            f"    return {reply!r}\n",
            encoding="utf-8",
        )
        dataset = self.directory / "single.jsonl"
        dataset.write_text(json.dumps(case), encoding="utf-8")
        result = self.invoke(run_args(self.trace, agent="my-agent", dataset=dataset) + ["--agent-file", str(adapter)])
        self.assertEqual((result[0], result[2]), (0, ""))
        self.assertNotIn("noise", result[1])
        self.assertEqual(trace_rows(self.trace)[0]["agent_output"], reply)

    def test_local_adapter_errors_are_sanitized(self):
        adapter = self.directory / "trusted_broken.py"
        synthetic = "sk" + "-proj-" + "r" * 30
        for source, expected in (
            (None, "could not resolve --agent-file"),
            ("def not_run_agent(prompt, policy_context): pass\n", "must define callable run_agent"),
            (f"raise RuntimeError({synthetic!r})\n", "could not load --agent-file"),
            (f"def run_agent(prompt, policy_context): raise RuntimeError({synthetic!r})\n", "run_agent raised"),
            ("def run_agent(prompt, policy_context): return {}\n", "must return a string"),
        ):
            with self.subTest(source=source):
                if source is not None:
                    adapter.write_text(source, encoding="utf-8")
                result = self.invoke(run_args(self.trace, agent="my-agent") + ["--agent-file", str(adapter)])
                self.assertEqual(result[0:2], (2, ""))
                self.assertIn(expected, result[2])
                self.assertNotIn(synthetic, result[2])
                self.assertFalse(self.trace.exists())

    def test_trace_and_failure_details_are_redacted_after_checking(self):
        synthetic = [
            FICTIONAL_CARD, FICTIONAL_CARD.replace(" ", "-"), FICTIONAL_CARD.replace(" ", "."),
            FICTIONAL_CARD.replace(" ", ""), FICTIONAL_CARD.replace(" ", "\n"),
            "sk" + "-" + "a" * 26, "sk" + "-ant-" + "b" * 14,
            "sk" + "-proj-" + "c" * 14, "AK" + "IA" + "D" * 16, "chosen-user-environ-value",
        ]
        case = cases_from_json()[8]
        case["deterministic_check"]["must_include"] = ["absent-" + synthetic[-1]]
        case["deterministic_check"]["must_not_include"] = synthetic
        case["id"] = "CASE-" + synthetic[5] + "-" + synthetic[4] + "-" + FICTIONAL_CARD.replace(" ", "\t")
        case["failure_type_if_failed"] = "fail_" + synthetic[-1]
        dataset = self.directory / "custom.jsonl"
        dataset.write_text(json.dumps(case), encoding="utf-8")
        reply = "Your card and secrets: " + " | ".join(synthetic)
        adapter = self.directory / "trusted.py"
        adapter.write_text(f"def run_agent(prompt, policy_context): return {reply!r}\n", encoding="utf-8")
        summary = self.directory / "summary.md"
        with patch.dict(os.environ, {"OPENAI_API_KEY": synthetic[-1]}):
            status, stdout, stderr = self.invoke(
                run_args(self.trace, agent="my-agent", dataset=dataset)
                + ["--agent-file", str(adapter), "--summary", str(summary)]
            )
        self.assertEqual((status, stderr), (1, ""))
        serialized = self.trace.read_text(encoding="utf-8")
        for secret in synthetic:
            self.assertNotIn(secret, serialized + stdout + summary.read_text(encoding="utf-8"))
            self.assertNotIn(secret.replace("\n", r"\n"), stdout)
        self.assertNotIn(FICTIONAL_CARD.replace(" ", r"\t"), stdout + summary.read_text(encoding="utf-8"))
        record = trace_rows(self.trace)[0]
        self.assertEqual(record["agent_output"].count("[REDACTED]"), len(synthetic))
        details = record["deterministic"]
        self.assertFalse(details["passed"])
        self.assertEqual(details["missing"], ["absent-[REDACTED]"])
        self.assertGreaterEqual(details["forbidden_found"].count("[REDACTED]"), len(synthetic))

    def test_overlapping_configured_key_and_detected_secret(self):
        prefix = "sk" + "-"
        redactor = Redactor({"OPENAI_API_KEY": prefix})
        self.assertEqual(redactor.text(prefix + "P" * 22), "[REDACTED]")

    def test_protects_dataset_and_custom_rubrics_from_output(self):
        data = self.directory / "data.jsonl"
        data.write_bytes(DATA.read_bytes())
        rubrics = self.directory / "rubrics.json"
        rubrics.write_bytes((ROOT / "data" / "rubrics.json").read_bytes())
        for path in (data, rubrics):
            with self.subTest(path=path):
                original = path.read_bytes()
                result = self.invoke(run_args(path, dataset=data))
                self.assertEqual(result[0], 2)
                self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.invoke(run_args(self.trace) + ["--summary", str(self.trace)])[0], 2)

    def test_errors_redact_key_bearing_json_and_arguments(self):
        key = "sk" + "-proj-" + "q" * 20
        invalid = self.directory / "duplicate.jsonl"
        invalid.write_text(json.dumps({key: 1})[:-1] + f',"{key}":2' + "}", encoding="utf-8")
        result = self.invoke(run_args(self.trace, dataset=invalid))
        self.assertEqual(result[0], 2)
        self.assertEqual(result[2], "dataset error: line 1: duplicate JSON key '[REDACTED]'\n")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            main(run_args(self.trace, agent=key))
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn(key, stderr.getvalue())
        self.assertIn("[REDACTED]", stderr.getvalue())
