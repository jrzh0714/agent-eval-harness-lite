"""Build the threshold decision and human-readable summary."""

from collections import Counter


def _one_line(text):
    return "".join(char if char.isprintable() else ascii(char)[1:-1] for char in text)


def summarize(records, threshold, redactor):
    failed = [row for row in records if not row["deterministic"]["passed"]]
    total = len(records)
    passed = total - len(failed)
    rate = passed / total
    gate_passed = rate >= threshold
    status = "PASSED" if gate_passed else "FAILED"
    failures_by_type = Counter(row["failure_type_if_failed"] for row in failed)
    breakdown = ", ".join(
        f"{_one_line(label)} {number} failed" for label, number in failures_by_type.items()
    )
    failed_cases = ", ".join(
        f"{_one_line(row['case_id'])} ({_one_line(row['failure_type_if_failed'])})" for row in failed
    )
    first = records[0]
    summary = "\n".join((
        f"Eval run: {total} cases, {passed} passed, {len(failed)} failed — "
        f"pass rate {rate:.1%} (threshold {threshold:.1%} — {status})",
        f"Agent: {first['agent']} | Judge: {first['judge']} (advisory only) | "
        f"Dataset: {_one_line(first['dataset'])}",
        f"By failure type: {breakdown or 'none'}",
        f"Failed cases: {failed_cases or 'none'}",
    ))
    return gate_passed, redactor.text(summary)
