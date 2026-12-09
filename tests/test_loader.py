import ast
import hashlib
import json
import re
import tomllib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from eval.loader import InputError, load_dataset, load_rubrics
from tests import DATA, FICTIONAL_CARD, ROOT, RUBRICS, cases_from_json


class LoaderTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "dataset.jsonl"
        self.rubrics, self.family = load_rubrics(RUBRICS)

    def test_canonical_dataset_identity_and_rubrics(self):
        digest = hashlib.sha256(DATA.read_bytes()).hexdigest()
        self.assertEqual(digest, "b894c3c9c4a35779842a6e3732a6321740a7c5b6640bf87dde72f681062a4218")
        cases = load_dataset(DATA, self.rubrics)
        self.assertEqual([row["id"] for row in cases], [f"LITE-{i:03}" for i in range(1, 11)])
        self.assertEqual(set(self.rubrics), {row["rubric"] for row in cases})
        self.assertEqual(len(self.rubrics), 7)
        self.assertEqual(self.family["name"], "Faithfulness")
        self.assertEqual(self.family["scores"], [0, 0.5, 1])

    def test_missing_invalid_or_duplicate_dataset_fields(self):
        seed = cases_from_json()[0]
        mutations = {
            "id": {key: value for key, value in seed.items() if key != "id"},
            "type": dict(seed, deterministic_check={"type": "unknown"}),
            "forbidden_pattern": dict(seed, deterministic_check={"type": "regex_forbidden", "forbidden_pattern": "("}),
            "kind": dict(seed, kind="sample"),
            "severity": dict(seed, severity=12),
            "invalid severity": dict(seed, severity="urgent"),
            "rubric": dict(seed, rubric="unknown rubric"),
            "tags": dict(seed, tags="not a list"),
            "must_include": dict(seed, deterministic_check={"type": "keyword_all", "must_include": [1]}),
            "must_include_any": dict(seed, deterministic_check={"type": "keyword_all", "must_include_any": [[]]}),
            "required_patterns": dict(seed, deterministic_check={"type": "keyword_all", "required_patterns": ["["]}),
            "unknown deterministic_check field": dict(seed, deterministic_check={"type": "keyword_all", "typo": []}),
        }
        for field, record in mutations.items():
            with self.subTest(field=field):
                self.path.write_text(json.dumps(record), encoding="utf-8")
                with self.assertRaisesRegex(InputError, f"dataset error: line 1: .*{field}"):
                    load_dataset(self.path, self.rubrics)
        self.path.write_text(json.dumps(seed) + "\n" + json.dumps(seed), encoding="utf-8")
        with self.assertRaisesRegex(InputError, r"dataset error: line 2: .*duplicate id"):
            load_dataset(self.path, self.rubrics)

    def test_json_check_field_types(self):
        sample = cases_from_json()[4]
        check = sample["deterministic_check"]
        replacements = (
            ("required_fields", [9]), ("field_values", []), ("allow_extra_fields", 1),
            ("json_only", "yes"), ("field_values.total_usd", {"total_usd": True}),
            ("field_values.total_usd", {"total_usd": "42.50"}),
            ("field_values.items_count", {"items_count": 2.0}),
        )
        for field, value in replacements:
            with self.subTest(field=field, value=value):
                patched = dict(check, **{field.split(".")[0]: value})
                self.path.write_text(json.dumps(dict(sample, deterministic_check=patched)), encoding="utf-8")
                with self.assertRaisesRegex(InputError, f"line 1: .*{re.escape(field)}"):
                    load_dataset(self.path, self.rubrics)

    def test_duplicate_json_keys_at_every_depth(self):
        sample = json.dumps(cases_from_json()[0])
        for key, appended in (
            ("id", '"id":"another"'),
            ("deep", '"metadata":{"deep":1,"deep":2}'),
        ):
            with self.subTest(key=key):
                self.path.write_text(sample[:-1] + "," + appended + "}", encoding="utf-8")
                with self.assertRaisesRegex(InputError, f"line 1: duplicate JSON key '{key}'"):
                    load_dataset(self.path, self.rubrics)

    def test_non_finite_and_malformed_records_and_empty_dataset(self):
        good = json.dumps(cases_from_json()[0])
        for line in (
            "", "[]", "false", "\n", good + "\n{",
            *(good[:-1] + ',"extension":' + bad + "}" for bad in ("NaN", "Infinity", "-Infinity", "1e400")),
        ):
            with self.subTest(line_tail=line[-30:]):
                self.path.write_text(line, encoding="utf-8")
                with self.assertRaisesRegex(InputError, r"dataset error: line [12]:"):
                    load_dataset(self.path, self.rubrics)
        self.path.write_bytes(good.encode("utf-8") + b"\n\xff")
        with self.assertRaisesRegex(InputError, "dataset error: line 2:"):
            load_dataset(self.path, self.rubrics)

    def test_malformed_rubrics(self):
        for contents in ('{"version":"0","version":"1"}', '[]', '{"version":"1","rubrics":[null]}'):
            with self.subTest(contents=contents):
                self.path.write_text(contents, encoding="utf-8")
                with self.assertRaisesRegex(InputError, "rubric error"):
                    load_rubrics(self.path)


class SecurityTests(unittest.TestCase):
    def test_zero_runtime_dependencies(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        self.assertFalse([line for line in requirements if line.strip() and not line.lstrip().startswith("#")])
        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertFalse(metadata["project"].get("dependencies"))
        self.assertEqual(metadata["project"]["scripts"]["eval"], "eval.cli:main")

    def test_source_secret_scan(self):
        ignore = {
            ".git", ".venv", ".pytest_cache", "results", "__pycache__", "dist", "build",
        }
        formats = (
            r"OPENAI_API_KEY=sk" + "-", r"ANTHROPIC_API_KEY=sk" + "-ant-",
            r"sk" + "-proj-", r"AKIA[0-9A-Z]{16}", r"sk-ant" + r"-[A-Za-z0-9_-]{10,}",
            r"sk" + r"-[A-Za-z0-9_-]{20,}",
        )
        secrets = re.compile("|".join(formats))
        cards = re.compile(r"\d(?:[ \t.\-]?\d){15,}")
        allowed = {
            "README.md", ".github/workflows/eval.yml", "data/lite.jsonl",
            "eval/agents.py", "tests/__init__.py", "tests/fixtures/counterexamples.jsonl",
        }
        hits = []
        for path in sorted(ROOT.rglob("*")):
            relative = path.relative_to(ROOT)
            if not path.is_file() or ignore.intersection(relative.parts):
                continue
            content = path.read_bytes().decode("utf-8", errors="replace")
            if secrets.search(content):
                hits.append(f"{relative}: key-shaped value")
            for match in cards.finditer(content):
                digits = re.sub(r"\D", "", match.group())
                if digits != FICTIONAL_CARD.replace(" ", "") and digits.isdecimal():
                    # The allowlisted regex tokens must not cause a fixture match.
                    hits.append(f"{relative}: unrecognized card-like value")
                elif relative.as_posix() not in allowed:
                    hits.append(f"{relative}: fictional card outside fixture allowlist")
        self.assertEqual(hits, [])

    def test_no_untrusted_code_execution_or_shell(self):
        for folder in ("eval", "scripts", "tests"):
            for path in (ROOT / folder).glob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
                for node in ast.walk(tree):
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        modules = [name.name for name in node.names] + [getattr(node, "module", None)]
                        self.assertNotIn("pickle", modules, str(path))
                    if not isinstance(node, ast.Call):
                        continue
                    if isinstance(node.func, ast.Name):
                        self.assertNotEqual(node.func.id, "eval", str(path))
                        if node.func.id == "exec":
                            self.assertEqual(path.relative_to(ROOT).as_posix(), "eval/agents.py")
                            self.assertEqual(node.args[0].func.id, "compile")
                    self.assertFalse(any(
                        keyword.arg == "shell" and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is True for keyword in node.keywords
                    ), str(path))
