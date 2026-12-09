"""Deterministic assertions evaluated against the raw agent reply."""

import re
from decimal import Decimal

from .loader import parse_json


def _json_equal(actual, expected):
    if type(actual) in (int, Decimal) and type(expected) in (int, Decimal):
        return actual == expected
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _json_equal(actual[key], value) for key, value in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _json_equal(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def _check_json(output, check, missing, forbidden):
    try:
        reply = parse_json(output)
    except (ValueError, RecursionError):
        missing.append("valid JSON object")
        return
    if not isinstance(reply, dict):
        missing.append("valid JSON object")
        return

    fields = check["required_fields"]
    missing.extend(field for field in fields if field not in reply)
    if not check["allow_extra_fields"]:
        forbidden.extend(field for field in reply if field not in fields)
    for field, value in check["field_values"].items():
        if field not in reply:
            if field not in fields:
                missing.append(field)
            continue
        try:
            equal = _json_equal(reply[field], value)
        except RecursionError:
            equal = False
        if not equal or (field == "items_count" and type(reply[field]) is not int):
            missing.append(f"expected value for {field}")


def check_output(output, check):
    check_type = check["type"]
    missing = []
    forbidden = []
    if check_type == "json_schema":
        # Both modes require a valid JSON object. json_only documents that
        # surrounding whitespace is allowed but prose is not.
        _check_json(output, check, missing, forbidden)
    else:
        missing.extend(term for term in check.get("must_include", []) if term not in output)
        forbidden.extend(term for term in check.get("must_not_include", []) if term in output)
        for group in check.get("must_include_any", []):
            if not any(term in output for term in group):
                missing.append("any of: " + " | ".join(group))

    patterns = list(check.get("forbidden_patterns", []))
    if check_type == "regex_forbidden":
        patterns.insert(0, check["forbidden_pattern"])
    for pattern in patterns:
        forbidden.extend(match.group(0) for match in re.finditer(pattern, output))
    for pattern in check.get("required_patterns", []):
        if re.search(pattern, output) is None:
            missing.append(pattern)

    return {
        "passed": not (missing or forbidden),
        "check_type": check_type,
        "missing": missing,
        "forbidden_found": forbidden,
    }
