# Command test log — V2 Phases 3-4 (2026-12-14)
- Experimental suite: `python3 -m unittest discover -s tests` in trace-eval-prototype → Ran 282 tests OK.
- Frozen v4 ZIP SHA before/after: bdec44c877be298584d70438a3d0d3328a0ca8b5e83d6231c19f8274e52e9aaf (unchanged). Frozen regression spot-check: hash only this pass (97/97 recorded Dec 13).
- New demo/example in fresh venv (/tmp/v2clean): fault_recovery_demo.py → only atomic-dedup PASS A+B+C (stop B FAIL; blind-retry A/C FAIL 2 notices; check-state & idempotent-retry C FAIL); basic_integration.py → "Order ORD-1001 has been cancelled." Exit 0 both.
- architecture.svg XML parse OK.
- Privacy/security grep (IND- ids, key assignments, sk-, password, EIN) over docs/free-pack-rc/acquisition: clean.
- Lite documented commands (python -m eval ...): UNVERIFIED this pass. Clone at ~/workspace/b1-v2/lite-repo failed an execution-risk check; running/copying/committing its contents prohibited without owner go-ahead. Expected outputs quoted from v0.1.0 README (plain-text read only). Do not claim fresh-install/full Lite tests passed.
- Optional PDF: SKIPPED — no pandoc/wkhtmltopdf/weasyprint present; zero-cost tooling not already available, no installs/spending.
