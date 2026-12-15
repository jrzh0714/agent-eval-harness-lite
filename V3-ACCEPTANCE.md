# V3 acceptance status
- Base production Pages commit: 35063527744151c19aaf9816d2acfe8b05a0bceb. Rollback: revert the future deployment commit on gh-pages (do not alter release tags).
- Reference audit: public page content and AgentRadar globals.css, SiteHeader.tsx, ItemCard.tsx and layout.tsx reviewed; actual reference viewport captures pending.
- Existing replay data preserved byte-for-byte from V2.
- Mock DOM exercise: 15 Lite and 15 fault selections passed; this is NOT a real browser run.
- Internal relative file paths checked. Remote link availability, before/after visuals, Lighthouse, real browser and independent visual acceptance pending.
- Static architecture chosen to retain GitHub Pages hosting. Font stack uses installed fonts and fallbacks; no external font fetch.
- No changes to main, the RC branch, the private Individual repo, existing release assets, price, or payment status.
- Run browser acceptance with the instructions in tests_ui/browser_acceptance.py.
- Do not merge to gh-pages until actual browser evidence and independent visual review are accepted.
