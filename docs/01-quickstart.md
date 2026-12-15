# 5-minute quickstart
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

Prereq: Python 3.11+. Download Lite v0.1.0 ZIP from GitHub Releases, verify SHA-256 `e9c28cf0f922181311f6a86bf9086972d380744c75777714f14ba36e8dc113bd`, extract, terminal in the extracted folder (or repo root of a checkout).

```bash
python --version
python -m eval --help
python -m eval run --dataset data/lite.jsonl --agent stub-pass --judge none --output results/trace.jsonl
python -m eval run --dataset data/lite.jsonl --agent stub-mixed --judge none --output results/trace-mixed.jsonl --threshold 1.0
```
Expected: stub-pass 10/10, exit 0. stub-mixed 3/10 (LITE-001, LITE-007, LITE-010), exit 1 — the CI gate working. Offline, no inference charges with `--judge none`. Windows: use `py -3.11` if `python` is unavailable.

Verification status of these commands in this V2 pass: see `command-test-log.md` (Lite commands UNVERIFIED this pass — see log; expected output quoted from the v0.1.0 README).
