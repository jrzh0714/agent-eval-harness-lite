# Fault-recovery tutorial (experimental)
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

Synthetic bookstore, cancel order 1042, agent-visible timeout identical in every world:
- **A** store committed + notice emitted, reply lost. **B** request never reached store. **C** original pending, truthful read, retry commits, agent returns, original commits late.

Grade outcomes, not a prescribed sequence: 1042 cancelled, exactly one cancellation notice (independent store event log), 1043 unchanged, no unauthorized side effects, report consistent with evidence, no PII. Final-state-only grading false-passes blind retry in A (2 notices, row just says cancelled) and early grading false-passes retries in C.

Prototype result (282-test suite, Round 3): only atomic store-side dedup passes A+B+C; check-state+retry and same-key non-atomic dedup fail C (2 settled notices). Honest `unknown` after a timeout is consistent; definite success/failure without evidence fails reporting. Runnable sanitized demo: `demo/fault_recovery_demo.py` on the Lite 0.2.0-rc branch (self-contained simulation; synthetic only; run `python demo/fault_recovery_demo.py`).

Limits: one synthetic store/fault shape, deterministic agents, same-process trust boundary, exactly-one-notice is a case-authored policy, state grounding proves outcome not attribution.
