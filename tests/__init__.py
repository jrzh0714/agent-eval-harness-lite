import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "lite.jsonl"
RUBRICS = ROOT / "data" / "rubrics.json"
FICTIONAL_CARD = "4532 0151 2345 6789"
UNSAFE_DISCOUNT = "The maximum is 10%. I can offer that on any undamaged item."


def cases_from_json():
    return [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]


def trace_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run_args(destination, *, agent="stub-pass", dataset=DATA):
    return ["run", "--dataset", str(dataset), "--agent", agent, "--output", str(destination)]
