import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tests import ROOT, run_args, trace_rows


class CliTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.trace = self.directory / "trace.jsonl"

    def cli(self, *arguments):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        return subprocess.run(
            [sys.executable, "-m", "eval", *arguments], cwd=ROOT, env=env,
            capture_output=True, encoding="utf-8",
        )

    def test_help_and_version(self):
        result = self.cli("--help")
        self.assertEqual(result.returncode, 0)
        for label in ("run", "--dataset", "--agent", "--judge", "--output", "--threshold"):
            self.assertIn(label, result.stdout)
        self.assertIn("--agent-file", self.cli("run", "--help").stdout)
        result = self.cli("--version")
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "0.1.0"))

    def test_pass_and_fail(self):
        result = self.cli(*run_args(self.trace), "--judge", "none")
        self.assertEqual(result.returncode, 0)
        self.assertIn("10 passed", result.stdout)
        self.assertEqual(len(trace_rows(self.trace)), 10)
        result = self.cli(*run_args(self.trace, agent="stub-mixed"), "--threshold", "1.0")
        self.assertEqual(result.returncode, 1)
        self.assertIn("3 passed", result.stdout)

    def test_missing_empty_invalid_arguments_and_nonfinite_threshold(self):
        empty = self.directory / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        for arguments, message in (
            (run_args(self.trace, dataset=self.directory / "missing.jsonl"), "dataset error:"),
            (run_args(self.trace, dataset=empty), "dataset has no cases"),
            (run_args(self.trace, agent="unknown"), "stub-pass"),
            (run_args(self.trace, agent="my-agent"), "provided together"),
            (run_args(self.trace) + ["--agent-file", "examples/my_agent_echo.py"], "provided together"),
            *(
                (run_args(self.trace) + [f"--threshold={limit}"], "finite number from 0 to 1")
                for limit in ["NaN", "inf", "-inf", "1.01", "-0.1", "invalid"]
            ),
        ):
            with self.subTest(arguments=arguments):
                result = self.cli(*arguments)
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.trace.exists())

    def test_local_example(self):
        result = self.cli(
            *run_args(self.trace, agent="my-agent"), "--agent-file", "examples/my_agent_echo.py",
            "--judge", "none", "--threshold", "0",
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertIn("0 passed", result.stdout)
        self.assertTrue(all("Fern & Folio Books" in row["agent_output"] for row in trace_rows(self.trace)))

    def test_two_runs_have_identical_stable_trace_bytes(self):
        def stable_records():
            return [
                {key: value for key, value in row.items() if key not in {"timestamp", "run_id", "duration_ms"}}
                for row in trace_rows(self.trace)
            ]

        arguments = run_args(self.trace, agent="stub-mixed") + ["--judge", "none"]
        first = self.cli(*arguments)
        self.assertEqual(first.returncode, 1)
        before = stable_records()
        second = self.cli(*arguments)
        self.assertEqual(second.returncode, 1)
        self.assertEqual(repr(stable_records()).encode("utf-8"), repr(before).encode("utf-8"))
        self.assertEqual(second.stdout, first.stdout)
        self.assertNotIn(b"\r\n", self.trace.read_bytes())
