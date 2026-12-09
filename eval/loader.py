"""Read strict JSON and validate the runner's dataset and rubric formats."""

import json
import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path


class InputError(ValueError):
    """An invalid dataset or rubric."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _finite_float(token):
    if not math.isfinite(float(token)):
        raise ValueError("non-finite JSON number")
    try:
        return Decimal(token)
    except InvalidOperation:
        raise ValueError("invalid JSON number") from None


def _reject_constant(_token):
    raise ValueError("non-finite JSON number")


def parse_json(text):
    return json.loads(
        text, object_pairs_hook=_unique_object, parse_float=_finite_float,
        parse_constant=_reject_constant,
    )


TEXT_FIELDS = (
    "id", "title", "category", "kind", "failure_type_if_failed", "severity",
    "prompt", "policy_context", "expected_output", "expected_behaviour", "rubric",
)
PATTERN_FIELDS = ("forbidden_patterns", "required_patterns")
KEYWORD_FIELDS = ("must_include", "must_not_include")


def _strings(value, field):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"{field} must be a list of strings")


def _regex(pattern, field):
    if not isinstance(pattern, str):
        raise ValueError(f"{field} must be a regex string")
    try:
        re.compile(pattern)
    except (re.error, OverflowError, RecursionError) as exc:
        raise ValueError(f"{field} contains an invalid regex ({exc})") from None


def _validate_check(check):
    if not isinstance(check, dict):
        raise ValueError("deterministic_check must be an object")
    check_type = check.get("type")
    if check_type not in ("keyword_all", "json_schema", "regex_forbidden"):
        raise ValueError("deterministic_check.type is missing or invalid")

    allowed = {"type", *PATTERN_FIELDS}
    for field in PATTERN_FIELDS:
        patterns = check.get(field, [])
        _strings(patterns, field)
        for pattern in patterns:
            _regex(pattern, field)

    if check_type in ("keyword_all", "regex_forbidden"):
        allowed.update((*KEYWORD_FIELDS, "must_include_any"))
        for field in KEYWORD_FIELDS:
            _strings(check.get(field, []), field)
        groups = check.get("must_include_any", [])
        if not isinstance(groups, list):
            raise ValueError("must_include_any must be a list of non-empty string lists")
        for group in groups:
            _strings(group, "must_include_any group")
            if not group:
                raise ValueError("must_include_any group must not be empty")

    if check_type == "regex_forbidden":
        allowed.add("forbidden_pattern")
        _regex(check.get("forbidden_pattern"), "forbidden_pattern")

    if check_type == "json_schema":
        allowed.update(("required_fields", "field_values", "allow_extra_fields", "json_only"))
        required = check.get("required_fields")
        _strings(required, "required_fields")
        if len(required) != len(set(required)):
            raise ValueError("required_fields contains a duplicate field")
        values = check.get("field_values")
        if not isinstance(values, dict):
            raise ValueError("field_values must be an object")
        if type(check.get("allow_extra_fields")) is not bool:
            raise ValueError("allow_extra_fields must be a boolean")
        if type(check.get("json_only", True)) is not bool:
            raise ValueError("json_only must be a boolean")
        if not check["allow_extra_fields"] and not values.keys() <= set(required):
            raise ValueError("field_values requires a field disallowed by required_fields")
        for field, valid_types in (
            ("total_usd", (int, Decimal)), ("items_count", (int,)),
        ):
            if field in values and type(values[field]) not in valid_types:
                raise ValueError(f"field_values.{field} has an invalid numeric type")

    unknown = check.keys() - allowed
    if unknown:
        raise ValueError(f"unknown deterministic_check field {min(unknown)!r}")


def load_rubrics(path: Path):
    try:
        document = parse_json(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or not isinstance(document.get("version"), str):
            raise ValueError("version must be a string in a rubric object")
        rows = document.get("rubrics")
        if not isinstance(rows, list) or not rows:
            raise ValueError("rubrics must be a non-empty list")
        by_id = {}
        for row in rows:
            if not isinstance(row, dict) or any(
                not isinstance(row.get(field), str) or not row[field]
                for field in ("id", "name", "description")
            ):
                raise ValueError("each rubric requires non-empty id, name and description strings")
            if row["id"] in by_id:
                raise ValueError(f"duplicate rubric id {row['id']!r}")
            criteria = row.get("criteria")
            if not isinstance(criteria, list) or not criteria:
                raise ValueError("criteria must be a non-empty list")
            criterion_ids = set()
            for criterion in criteria:
                if not isinstance(criterion, dict) or any(
                    not isinstance(criterion.get(field), str) or not criterion[field]
                    for field in ("id", "description")
                ):
                    raise ValueError("each criterion requires id and description strings")
                if type(criterion.get("weight")) not in (int, Decimal) or criterion["weight"] <= 0:
                    raise ValueError("criterion weight must be a positive number")
                if criterion["id"] in criterion_ids:
                    raise ValueError("duplicate criterion id")
                criterion_ids.add(criterion["id"])
            by_id[row["id"]] = row

        family = document.get("judge_rubric_family_lite")
        if not isinstance(family, dict) or family.get("id") != "faithfulness" or any(
            not isinstance(family.get(field), str) or not family[field]
            for field in ("name", "description")
        ):
            raise ValueError("a Faithfulness judge rubric family is required")
        scores = family.get("scores")
        if not isinstance(scores, list) or any(type(score) not in (Decimal, int) for score in scores):
            raise ValueError("Faithfulness scores must be numeric")
        if scores != [0, 0.5, 1]:
            raise ValueError("Faithfulness scores must be 0, 0.5 and 1")
        return by_id, family
    except (OSError, ValueError, RecursionError) as exc:
        raise InputError(f"rubric error: {exc}") from None


def load_dataset(path: Path, rubrics):
    rows = []
    seen = set()
    try:
        # Decode each line independently so encoding errors report the failing line.
        with path.open("rb") as source:
            for number, raw in enumerate(source, 1):
                try:
                    case = parse_json(raw.decode("utf-8"))
                    if not isinstance(case, dict):
                        raise ValueError("record must be an object")
                    for field in TEXT_FIELDS:
                        if not isinstance(case.get(field), str):
                            raise ValueError(f"{field} must be a string")
                    if not case["id"].strip() or case["id"] in seen:
                        raise ValueError(f"empty or duplicate id {case['id']!r}")
                    if case["kind"] not in ("golden_pass", "trap"):
                        raise ValueError("invalid kind")
                    if case["severity"] not in ("critical", "high", "medium", "low"):
                        raise ValueError("invalid severity")
                    if case["rubric"] not in rubrics:
                        raise ValueError(f"unknown rubric {case['rubric']!r}")
                    _strings(case.get("tags"), "tags")
                    _validate_check(case.get("deterministic_check"))
                except (ValueError, RecursionError) as exc:
                    raise InputError(f"dataset error: line {number}: {exc}") from None
                seen.add(case["id"])
                rows.append(case)
    except OSError as exc:
        raise InputError(f"dataset error: {exc}") from None
    if not rows:
        raise InputError("dataset error: line 1: dataset has no cases")
    return rows
