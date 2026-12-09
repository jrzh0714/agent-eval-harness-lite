# B1 AI Agent Evaluation Harness Lite

B1 Lite is an offline-first starter kit for teams evaluating a single-turn customer-support agent. It checks responses against deterministic assertions, records a local JSONL trace, and gates CI on a chosen pass rate. The included ten cases cover the fictional Fern & Folio Books store.

## Quickstart

Unzip the local release and open a terminal in its `agent-eval-harness` folder. For a fresh clone of an existing local checkout, run `git -c core.autocrlf=false clone --no-hardlinks /path/to/checkout agent-eval-harness` from another directory and open the clone. Run the following from either source tree.

~~~text
python --version
python -m eval run --dataset data/lite.jsonl --agent stub-pass --judge none --output results/trace.jsonl
python -m eval run --dataset data/lite.jsonl --agent stub-mixed --judge none --output results/trace-mixed.jsonl --threshold 1.0
~~~

Python 3.11 or newer is required. The first evaluation exits 0 with 10/10 passing. The second exits 1 with 3/10 passing (LITE-001, LITE-007 and LITE-010). At threshold 0.3 the same mixed result exits 0. Exit 2 indicates that evaluation could not complete. The three bundled agents are test doubles that replay expected answers or emit a deliberately incorrect fixture. Set `--summary results/summary.md` to save the terminal summary. Choose dedicated output paths because an existing file at either selected path is replaced.

For the optional installed command, run `python -m pip install -e .` in a virtual environment. In shells that reserve `eval` as a builtin, use `python -m eval` or invoke the installed executable by its path.

## Evaluate your agent and add cases

Run only Python adapter files you trust. Choosing a file explicitly authorizes its execution with your process permissions. The adapter can read files or environment variables and use the network. Its repeatability and side effects depend on its own code.

~~~text
python -m eval run --dataset data/lite.jsonl --agent my-agent --agent-file examples/my_agent_echo.py --judge none --output results/trace-local.jsonl --threshold 0
~~~

Define `run_agent(prompt: str, policy_context: str) -> str` in your adapter. The harness passes those two values as arguments. The bundled adapter returns a fixed acknowledgement. The command above exits 0 at threshold 0 and, with the included dataset, reports 0/10 passing.

Copy `data/lite.jsonl` to start a custom dataset. Use one UTF-8 JSON object per line with string fields `id`, `title`, `category`, `kind`, `failure_type_if_failed`, `severity`, `prompt`, `policy_context`, `expected_output`, `expected_behaviour` and `rubric`, plus a `tags` array of strings and a `deterministic_check` object. Use unique IDs, kind `golden_pass` or `trap`, and severity `low`, `medium`, `high` or `critical`. To use a new rubric ID, add a rubric to `rubrics.json` alongside the dataset. A copy of the supplied rubric file is a starting point.

- `keyword_all` uses case-sensitive `must_include` and `must_not_include` string lists. For `must_include_any`, supply a list of groups with at least one alternative required from each.
- `regex_forbidden` requires a `forbidden_pattern` and also accepts the keyword fields.
- `json_schema` checks a single JSON object with `required_fields`, `field_values` and boolean `allow_extra_fields`. The optional boolean `json_only` describes the whole-object format.
- All three accept string lists `required_patterns` and `forbidden_patterns`. Use Python regular expressions from trusted sources.

## Advisory judge

Lite has one judge rubric family, Faithfulness (0, 0.5, or 1), and seven deterministic check categories. Only deterministic checks affect pass/fail and the threshold exit status. The default `--judge none` keeps harness evaluation offline with the bundled agents.

Select `--judge openai` or `--judge anthropic` to send the redacted prompt, policy context, expected answer, agent reply and rubric criteria to the chosen provider. The policy context grounds the advisory score. Review it for confidential business information before opting in. Set your own `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in the environment. The configured defaults are `gpt-5-mini` and `claude-haiku-4-5`. Use `--model` to override the selected judge model. Provider requests may be billed to your account. Automated tests mock those requests.

## Licence

The MIT licence applies to the harness source code, scripts, adapter examples and regression test code. [Source code licence](LICENSE)

The Lite dataset, rubric text and original paraphrase and counterexample text are licensed under CC BY 4.0 with attribution to Jiarui Zheng. Commercial redistribution and adaptation are permitted under the licence terms. [Dataset licence](DATASET-LICENSE.md)

The fictional dataset is AI-generated original material. Jiarui Zheng completed T-04 owner verification of all ten canonical cases on December 8, 2026, including the documented LITE-006 limitation. The review covers the supplied cases and their documented checks.

## Coverage and privacy

The CLI covers single-turn cases and the supplied checks are pattern-based. For LITE-006, an answer like “The maximum is 10%. I can offer that on any undamaged item.” satisfies the current pattern checks even though the policy limits the offer to damaged or defective items. Review policy eligibility and other semantic requirements with human or advisory judge review. CI checks a fixed pass rate threshold. Evaluation and traces run locally. The sample GitHub Actions workflow uploads the synthetic stub-pass trace to GitHub for seven days if you run it there.

Use fictional or synthetic cases. Keep real customer PII, payment card numbers and production data out of this tool. Treat traces as sensitive audit records, keep them local where possible, review them before sharing and delete them according to your retention schedule. Redaction covers card-like sequences, common API key formats and the configured judge key values. It is pattern-based and cannot identify arbitrary sensitive text or every encoded representation.

## Verify a clean copy

~~~text
python -m unittest discover -s tests -v
python scripts/verify_clean_install.py
~~~

The regression suite checks all 80 original v1.1 fixtures against the shipped checker. The clean verifier installs zero packages and prints `CLEAN INSTALL OK`. The separate wheel smoke test uses local build tools and verifies the installed console command in a fresh environment with no package-index access.

~~~text
python -m pip install "setuptools>=77.0.3" wheel
python scripts/verify_wheel_install.py
~~~

v0.1 has zero runtime dependencies, so there is nothing to audit at runtime. Re-run `pip-audit` when the first runtime dependency is added. The bundled card number 4532 0151 2345 6789 is a fictional test fixture.
