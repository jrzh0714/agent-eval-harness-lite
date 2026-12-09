"""Run cases in dataset order and collect structured trace records."""

from datetime import UTC, datetime
from itertools import count
from time import perf_counter_ns

from .agents import reply_for
from .checker import check_output


_run_numbers = count(1)


def run_cases(cases, *, dataset, agent, adapter, judge, rubrics, family, seed):
    now = datetime.now(UTC)
    run_id = f"eval-{now:%Y%m%d}-{next(_run_numbers):04d}"
    records = []
    for case in cases:
        start = perf_counter_ns()
        output = reply_for(agent, case, adapter)
        deterministic = check_output(output, case["deterministic_check"])
        judge_result = None
        if judge is not None:
            judge_result = judge.score(case, output, rubrics[case["rubric"]], family)
        records.append({
            "run_id": run_id,
            "timestamp": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "seed": seed,
            "dataset": dataset.as_posix(),
            "agent": agent,
            "judge": "none" if judge is None else judge.provider,
            "model": None if judge is None else judge.model,
            "case_id": case["id"],
            "category": case["category"],
            "kind": case["kind"],
            "failure_type_if_failed": case["failure_type_if_failed"],
            "severity": case["severity"],
            "rubric": case["rubric"],
            "agent_output": output,
            "deterministic": deterministic,
            "judge_result": judge_result,
            "duration_ms": (perf_counter_ns() - start) // 1_000_000,
        })
    return records
