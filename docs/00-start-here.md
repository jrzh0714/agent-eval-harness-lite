# Start Here — Agent Eval Harness Lite
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

Lite is a deterministic-first, local-first evaluation harness: 10 synthetic bookstore cases (Fern & Folio Books), 7 deterministic check categories, 1 Faithfulness judge rubric (advisory), JSONL traces, threshold CI gate. Python 3.11+, standard library only, no telemetry, no hosted dashboard.

Reading path (progressive disclosure): 1) [5-minute quickstart](01-quickstart.md) 2) [Case catalogue](03-case-catalogue.md) 3) [Architecture](02-architecture.md) 4) [Agent integration](04-agent-integration.md) 5) [CI](07-ci-integration.md). Experimental material: [fault recovery](06-fault-recovery-tutorial.md), [agentest interop](05-agentest-interoperability.md) — labelled experimental, not in v0.1.0.

Honest limits: pattern checks catch known wordings only; judge scores never change pass/fail; passing 10 cases does not prove safety on real traffic.
