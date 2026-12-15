# Architecture
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

![Architecture](architecture.svg)

Dataset (JSONL cases: prompt, policy context, expected facts, failure type) → runner → agent adapter (`run_agent(prompt, policy_context) -> str`, or built-in stubs) → deterministic checker (must-include / must-not-include / patterns) → optional advisory Faithfulness judge (opt-in, your key, your provider) → JSONL trace (pattern-redacted, local) → threshold gate (pass rate ≥ threshold → exit 0, else 1; no baseline comparison in v0.1.0).

Experimental layer (not in v0.1.0): instrumented tool registry captures calls/args/state independently of agent claims; provenance (`instrumented` vs `agent_claimed` vs none); missing evidence fails explicitly; outcome assertions over an independent store event log; temporal grading (agent-return vs settled snapshots). See fault-recovery tutorial.
