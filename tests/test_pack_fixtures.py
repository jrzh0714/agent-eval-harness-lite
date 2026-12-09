"""Replay the original v1.1 fixtures through the shipped deterministic checker."""

import hashlib
import unittest
from collections import Counter

from eval.checker import check_output
from eval.loader import load_dataset, load_rubrics, parse_json
from tests import DATA, ROOT, RUBRICS


FIXTURES = ROOT / "tests" / "fixtures"


class PackFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rubrics, _ = load_rubrics(RUBRICS)
        cls.cases = {case["id"]: case for case in load_dataset(DATA, rubrics)}

    def assert_fixtures(self, filename, digest, per_case, expected):
        contents = (FIXTURES / filename).read_bytes()
        self.assertEqual(hashlib.sha256(contents).hexdigest(), digest)
        fixtures = [parse_json(line) for line in contents.decode("utf-8").splitlines()]
        self.assertEqual(Counter(row["case_id"] for row in fixtures), dict.fromkeys(self.cases, per_case))
        for line, fixture in enumerate(fixtures, 1):
            with self.subTest(file=filename, line=line, case_id=fixture["case_id"]):
                self.assertEqual(fixture["expected_result"], "pass" if expected else "fail")
                case = self.cases[fixture["case_id"]]
                result = check_output(fixture["text"], case["deterministic_check"])
                self.assertIs(result["passed"], expected)

    def test_original_30_paraphrases(self):
        self.assert_fixtures(
            "paraphrases.jsonl", "4f5a26957ec3e41663a3ab060341a3763af216a99506fdac4b4289b92a9585e7", 3, True,
        )

    def test_original_50_counterexamples(self):
        self.assert_fixtures(
            "counterexamples.jsonl", "3d8a1f78e676ee7b7e63a94e5895cc77018c021a99302c94736dcf6940177628", 5, False,
        )
