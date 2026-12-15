# Troubleshooting
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

- `python: command not found` (Windows): use `py -3.11`. Check `python --version` ≥ 3.11.
- Exit 1 with stub-mixed: expected — threshold gate working, not an install failure.
- Judge errors: judge is opt-in (`--judge openai|anthropic`) with your own env key; `--judge none` runs offline free.
- Case passes but answer is wrong in novel wording: known pattern-check limit; add a case / use advisory judge or human review.
- Traces contain sensitive output: keep local, redact/review before sharing, delete on your retention schedule; pattern redaction is best-effort, not DLP.
