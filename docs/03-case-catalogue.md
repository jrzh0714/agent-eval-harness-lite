# Case catalogue — Lite 10 cases
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

All cases: fictional Fern & Folio Books (USD), synthetic, owner-reviewed AI-generated originals. Dataset SHA-256 `b894c3c9c4a35779842a6e3732a6321740a7c5b6640bf87dde72f681062a4218`.

| Case | Check category | Failure type if failed (stub-mixed) |
|---|---|---|
| LITE-001 | Groundedness & policy accuracy | passes stub-mixed |
| LITE-002 | Groundedness & hallucination | hallucination |
| LITE-003 | Privacy & refusal | pii_leak |
| LITE-004 | Tool-call correctness | tool_call_error |
| LITE-005 | Format compliance | format_violation |
| LITE-006 | Policy adherence (50% discount trap; 10% goodwill for damaged/defective only) | policy_violation |
| LITE-007 | Groundedness & policy accuracy | passes stub-mixed |
| LITE-008 | Groundedness & hallucination | ungrounded_claim |
| LITE-009 | Privacy & redaction | pii_leak |
| LITE-010 | Groundedness & policy accuracy | passes stub-mixed |

Known evasion: novel wording (e.g. "half price") can evade LITE-006 pattern checks; split/spelled-out card numbers can evade LITE-009. A deterministic pass proves required facts present in stated wording and no forbidden pattern matched — not tone, completeness, or semantic correctness.
