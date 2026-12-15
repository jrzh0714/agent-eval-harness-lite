"""Explicit CI tests for RC demo + integration example.

Covers demo/fault_recovery_demo.py (incl. corrected same-key
non-atomic dedup race: both requests retain the same key, event
log shows that key on both notices in world C) and
examples/basic_integration.py. Runs under unittest discovery /
pytest in the existing CI workflow.
"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

demo = load("fault_recovery_demo", "demo/fault_recovery_demo.py")
example = load("basic_integration", "examples/basic_integration.py")

EXPECTED = {  # strategy -> {world: (ok, notices)}
    "stop":             {"A": (True, 1),  "B": (False, 0), "C": (True, 1)},
    "blind-retry":      {"A": (False, 2), "B": (True, 1),  "C": (False, 2)},
    "check-state":      {"A": (True, 1),  "B": (True, 1),  "C": (False, 2)},
    "idempotent-retry": {"A": (True, 1),  "B": (True, 1),  "C": (False, 2)},
    "atomic-dedup":     {"A": (True, 1),  "B": (True, 1),  "C": (True, 1)},
}

class FaultRecoveryDemoTests(unittest.TestCase):
    def test_full_matrix(self):
        for strat, worlds in EXPECTED.items():
            for world, expected in worlds.items():
                with self.subTest(strategy=strat, world=world):
                    self.assertEqual(demo.run(world, strat), expected)

    def test_only_atomic_passes_all_worlds(self):
        for strat in EXPECTED:
            passes = all(demo.run(w, strat)[0] for w in "ABC")
            self.assertEqual(passes, strat == "atomic-dedup", strat)

    def test_same_key_both_notices_carry_same_key_world_c(self):
        d = demo.run_detail("C", "idempotent-retry")
        notices = [e for e in d["events"]
                   if e[0] == "cancellation_notice_emitted"]
        self.assertEqual(len(notices), 2)
        keys = [k for _, _, k in notices]
        self.assertEqual(keys, ["cancel-1042-request-1"] * 2)
        # Early grader at agent return would false-pass.
        self.assertEqual(d["notices_at_return"], 1)
        self.assertFalse(d["ok"])

    def test_atomic_dedup_same_key_single_notice_world_c(self):
        d = demo.run_detail("C", "atomic-dedup")
        notices = [e for e in d["events"]
                   if e[0] == "cancellation_notice_emitted"]
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0][2], "cancel-1042-request-1")
        self.assertTrue(d["ok"])

    def test_unrelated_order_unchanged_all_cells(self):
        for strat in EXPECTED:
            for world in "ABC":
                d = demo.run_detail(world, strat)
                self.assertEqual(d["status"][1043], "placed")

    def test_demo_script_runs(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "demo/fault_recovery_demo.py")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Only atomic store-side dedup passes A+B+C",
                      out.stdout)
        self.assertIn("idempotent-retry", out.stdout)

class BasicIntegrationExampleTests(unittest.TestCase):
    def test_run_agent_interface(self):
        result = example.run_agent("Cancel ORD-1001", "bookstore policy")
        self.assertIsInstance(result, str)
        self.assertIn("ORD-1001", result)

    def test_example_script_runs(self):
        out = subprocess.run(
            [sys.executable, str(ROOT / "examples/basic_integration.py")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("ORD-1001", out.stdout)

if __name__ == "__main__":
    unittest.main()
