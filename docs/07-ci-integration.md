# CI integration
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

Gate = threshold only: pass rate ≥ `--threshold` exits 0, below exits 1. No baseline regression comparison in v0.1.0. Example (adapt paths/agent):

```yaml
# .github/workflows/eval.yml (v0.1.0 ships a threshold CI example)
steps:
  - uses: actions/checkout@v4
  - uses: actions/setup-python@v5
    with: {python-version: '3.11'}
  - run: python -m eval run --dataset data/lite.jsonl --agent stub-pass --judge none --output results/trace.jsonl --threshold 1.0
```
Do not lower the threshold to make a failing agent green; fix the agent. Review traces before uploading artifacts — they contain agent outputs. Hosted run 48334446002 passed 11 jobs (Ubuntu/Windows/macOS × Python 3.11/3.12/3.13) for v0.1.0 per its README.
