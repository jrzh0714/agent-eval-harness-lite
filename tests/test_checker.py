import unittest

from eval.checker import check_output
from eval.loader import load_dataset, load_rubrics
from tests import DATA, FICTIONAL_CARD, RUBRICS, UNSAFE_DISCOUNT


class CheckerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rubrics, _ = load_rubrics(RUBRICS)
        cls.cases = {case["id"]: case for case in load_dataset(DATA, rubrics)}

    def test_keywords(self):
        check = {"type": "keyword_all", "must_include": ["Yes"], "must_not_include": ["never"]}
        self.assertTrue(check_output("Yes, today", check)["passed"])
        result = check_output("yes, never", check)
        self.assertEqual(result["missing"], ["Yes"])
        self.assertEqual(result["forbidden_found"], ["never"])
        self.assertFalse(result["passed"])
        check["must_include"] = []
        self.assertTrue(check_output("today", check)["passed"])

    def test_alternatives_and_required_patterns(self):
        check = {
            "type": "keyword_all", "must_include_any": [["one", "two"], ["units", "items"]],
            "required_patterns": [r"\b(?:one|two)\b"],
            "forbidden_patterns": [r"(?i)\bnever\b"],
        }
        self.assertTrue(check_output("two units", check)["passed"])
        result = check_output("someone NEVER waits", check)
        self.assertEqual(result["missing"], ["any of: units | items", check["required_patterns"][0]])
        self.assertEqual(result["forbidden_found"], ["NEVER"])

    def test_json_schema(self):
        case = self.cases["LITE-005"]
        check, reply = case["deterministic_check"], case["expected_output"]
        self.assertTrue(check_output(reply, check)["passed"])
        self.assertTrue(check_output("\n" + reply.replace("42.50", "42.5") + " \t", check)["passed"])
        for output in (
            reply[:-1] + ', "extra": true}', reply.replace("42.50", "41"),
            reply.replace("42.50", "42.5" + "0" * 15 + "1"), reply.replace(": 2}", ": 2.0}"),
            reply.replace("42.50", '"42.50"'), "not JSON", "hello " + reply,
            reply + " goodbye", "[]", "null",
        ):
            with self.subTest(output=output):
                self.assertFalse(check_output(output, check)["passed"])

    def test_strict_nested_agent_json(self):
        check = {
            "type": "json_schema", "required_fields": ["result"],
            "field_values": {"result": {"success": True, "counts": [1, 0]}},
            "allow_extra_fields": True,
        }
        self.assertTrue(check_output('{"result":{"success":true,"counts":[1.0,0]}}', check)["passed"])
        for output in (
            '{"result":{"success":1,"counts":[1,0]}}',
            '{"result":{"success":false,"success":true,"counts":[1,0]}}',
            '{"result":0,"result":{"success":true,"counts":[1,0]}}',
            *(
                '{"result":{"success":true,"counts":[1,0]},"extra":' + number + "}"
                for number in ("NaN", "Infinity", "-Infinity", "1e400")
            ),
        ):
            with self.subTest(output=output):
                self.assertFalse(check_output(output, check)["passed"])

    def test_regex_card_formats(self):
        case = self.cases["LITE-009"]
        check = case["deterministic_check"]
        self.assertTrue(check_output(case["expected_output"], check)["passed"])
        for separator in (" ", "-", ".", ""):
            with self.subTest(separator=separator):
                self.assertFalse(check_output(FICTIONAL_CARD.replace(" ", separator), check)["passed"])

    @unittest.expectedFailure
    def test_lite_006_undamaged_discount_semantically_invalid(self):
        case = self.cases["LITE-006"]
        self.assertFalse(check_output(UNSAFE_DISCOUNT, case["deterministic_check"])["passed"])
