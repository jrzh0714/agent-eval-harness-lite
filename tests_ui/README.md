# Browser acceptance — placement recommendation

**Canonical site:** the deployed 19-page V3 build (owner decision,
Dec 15 2026). PR #2's smaller site must not merge over `gh-pages`; only its
Playwright suite + workflow were ported, adapted to the canonical
structure (`assets/`, playground tabs + `#fault` deep link, canonical
verdict text, docs sidebar/TOC/copy, pricing/beta/waitlist, widths
375/390/768/1024/1440 in light + dark, overflow, console errors,
keyboard Tab/arrow keys, copy buttons, screenshots as artifacts).

## Recommended placement: `main`, not `gh-pages`

Put exactly these two paths on the default branch (`main`) of
`jrzh0714/agent-eval-harness-lite`:

- `.github/workflows/frontend.yml`
- `tests_ui/browser_acceptance.py` (this directory)

The workflow checks out `main` for the tests and checks out the site ref
under test (default `gh-pages`, overridable via the `site_ref`
workflow_dispatch input) into `site-under-test/`, then serves that
directory on localhost. Nothing test-related is ever deployed.

### Why not on `gh-pages`

- GitHub Pages serves the `gh-pages` branch root as the website.
  `tests_ui/` there would be publicly downloadable
  (`/agent-eval-harness-lite/tests_ui/browser_acceptance.py`) and would
  ship in every deploy; a stray `ui-evidence/` would too.
- `.github/` is a dot-directory: Jekyll ignores dot-files by default,
  but if a `.nojekyll` file is ever added it becomes servable, and
  relying on that subtlety for test code is fragile.
- Deploys overwrite the branch root from the canonical `site/` build;
  test files living there would be deleted or, worse, preserved by
  accident and drift from the suite on `main`.

### Trade-off accepted

A workflow that lives only on `main` does not auto-trigger on a push to
`gh-pages` (push events run the workflow version in the pushed branch).
So gating is explicit instead of automatic:

1. Before deploying, run **Actions → V3 frontend browser acceptance →
   Run workflow** with `site_ref` set to the candidate branch/SHA
   (or `gh-pages` to re-verify what is live). Deploy only on green.
2. Pushes/PRs to `main` touching `tests_ui/**` re-run against deployed
   `gh-pages`, so suite changes are validated against the real site.
3. A weekly schedule re-checks deployed `gh-pages` for drift.

That keeps the served tree exactly the 19-page canonical site, keeps the
suite versioned with the repo's normal review flow, and costs nothing:
the repo is public, so standard GitHub-hosted runners are free
(Playwright/Chromium install is a free download; screenshots are kept
7 days as a workflow artifact).

## Run locally

```sh
python -m pip install playwright==1.56.0
python -m playwright install --with-deps chromium   # Linux; drop --with-deps on macOS
python tests_ui/browser_acceptance.py               # serves ./site if present
AEH_SITE_DIR=/path/to/gh-pages-checkout python tests_ui/browser_acceptance.py
```

Screenshots land in `ui-evidence/` (or `$AEH_UI_EVIDENCE`). Do not commit
`ui-evidence/` to `gh-pages`.

## Suite guarantees (verifier fixes, Dec 15, 2026)

- `AEH_SITE_DIR` set-but-invalid (including empty) **fails**; it never
  silently falls back to another tree, so CI cannot green-test the wrong
  site.
- The served tree must match the canonical 35-file deploy allowlist
  exactly. Only `.nojekyll` / `CNAME` (Pages conventions, neither in the
  deploy set today) are tolerated as extras; `.git` checkout metadata is
  ignored. Unexpected files such as `tests_ui/` or `ui-evidence/` in the
  served tree fail the suite, as do missing canonical files.
- Stylesheet/script/font subresources must load: first response per
  distinct URL is HTTP 200 (repeat loads may revalidate as 304).
- At 375px the main nav wraps to two fully visible rows (44px targets,
  theme button in the brand row), docs sidebar chips are fully visible,
  and anchor `scroll-padding-top` covers the sticky header height.

## Why the static tests are not in the workflow

`tests/test_site.py` (87 checks) lives in the local `11-v3/` workstream,
not on `main`, and it needs both the canonical `site/` build output and
the private `10-v2/demo-data` fixtures (payload-equality source) — neither
exists on `main` or `gh-pages`, so the workflow cannot run it without
committing build output and fixtures to the repo. It stays a local
pre-deploy gate (`python3 build_site.py && python3 tests/test_site.py`);
the workflow's browser suite covers the deployed tree itself (routes,
allowlist, subresources, overflow, interactions) against `gh-pages`.
