"""Canonical V3 (20-page) browser acceptance — ported from PR #2's suite.

The deployed 20-page V3 site is canonical (owner decision, Dec 15 2026);
PR #2's smaller site must not merge over gh-pages. This suite therefore
targets the canonical structure: assets/css|js|fonts, playground tabs with
#lite/#fault deep links, docs sidebar/TOC, and canonical verdict text
(#lite-verdict / #fault-verdict, "Execution verdict PASS|FAIL").

Site location:
  1. $AEH_SITE_DIR if set              (CI: checkout of gh-pages) — strict:
     set-but-invalid (missing/not the canonical site) FAILS; it never
     silently falls back to another tree, so CI cannot green-test the
     wrong site.
  2. otherwise <repo-or-11-v3>/site/   (local canonical build output)
  3. otherwise <repo-or-11-v3>/        (a gh-pages checkout root itself)
The served tree must also match the canonical deploy allowlist exactly
(EXPECTED_FILES below; only .nojekyll / CNAME may additionally be present,
as Pages conventions — .git is ignored as checkout metadata, never served
content). Unexpected files (e.g. tests_ui/, ui-evidence/) fail the suite.
Stylesheet/script/font subresources must load: the first response for
each distinct URL must be HTTP 200 (repeat loads may revalidate as 304;
any other status fails).
Screenshots go to $AEH_UI_EVIDENCE or ./ui-evidence next to this file's parent.

Run:  python -m pip install playwright==1.56.0
      python -m playwright install --with-deps chromium   # Linux CI
      python tests_ui/browser_acceptance.py
No paid services, inference, credentials, or customer data required.
External links are asserted as hrefs only; the suite fails if the pages
themselves request anything off localhost (no trackers/external assets).
"""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def _is_canonical(c: Path) -> bool:
    return (c / "index.html").is_file() and \
        (c / "assets" / "css" / "site.css").is_file()


def find_site() -> Path:
    if "AEH_SITE_DIR" in os.environ:
        # Set-but-invalid must fail, never fall back: a typo'd CI path
        # must not green-test some other tree.
        env = os.environ["AEH_SITE_DIR"]
        c = Path(env) if env else Path("__AEH_SITE_DIR_set_but_empty__")
        c = c if c.is_absolute() else (Path.cwd() / c)
        if _is_canonical(c):
            return c.resolve()
        raise SystemExit(
            f"AEH_SITE_DIR={env!r} is set but is not the canonical site "
            f"(need index.html + assets/css/site.css under {c}); "
            "refusing to fall back to another tree")
    candidates = [ROOT / "site", ROOT]
    for c in candidates:
        if _is_canonical(c):
            return c.resolve()
    raise SystemExit(f"canonical site not found; tried {[str(c) for c in candidates]}")


SITE = find_site()

# Canonical deploy allowlist: exactly the 20-page V3 tree. The only
# tolerated extras are the Pages conventions .nojekyll and CNAME (neither
# is in the canonical deploy set today; allowing them avoids a false
# failure if Pages configuration ever adds one). .git is checkout
# metadata, not served content, and is ignored.
EXPECTED_FILES = {
    "404.html", "architecture.svg", "changelog.html", "index.html",
    "playground.html", "pricing.html", "privacy.html", "research.html", "scenarios.html",
    "assets/css/site.css", "assets/diagrams/fault.svg",
    "assets/diagrams/workflow.svg", "assets/favicon.svg",
    "assets/fonts/Geist-OFL.txt", "assets/fonts/Inter-OFL.txt",
    "assets/fonts/geist-mono.woff2", "assets/fonts/geist.woff2",
    "assets/fonts/inter.woff2", "assets/js/demo-data.js",
    "assets/js/playground.js", "assets/js/site.js",
    "assets/social.png", "assets/social.svg", "docs/architecture.svg",
    "docs/index.html",
} | {f"docs/{n}.html" for n in (
    "00-start-here", "01-quickstart", "02-architecture", "03-case-catalogue",
    "04-agent-integration", "05-agentest-interoperability",
    "06-fault-recovery-tutorial", "07-ci-integration", "08-example-reports",
    "09-troubleshooting", "10-privacy-licensing")}
ALLOWED_EXTRA_FILES = {".nojekyll", "CNAME"}


def check_deployed_tree(site: Path) -> None:
    actual = {p.relative_to(site).as_posix()
              for p in site.rglob("*")
              if p.is_file() and ".git" not in p.relative_to(site).parts}
    unexpected = sorted(actual - EXPECTED_FILES - ALLOWED_EXTRA_FILES)
    missing = sorted(EXPECTED_FILES - actual)
    assert not unexpected, (
        f"unexpected files in served tree {site} (test code / evidence / "
        f"stray files must never deploy): {unexpected}")
    assert not missing, f"missing canonical files in {site}: {missing}"


check_deployed_tree(SITE)
OUT = Path(os.environ.get("AEH_UI_EVIDENCE", ROOT / "ui-evidence"))
OUT.mkdir(parents=True, exist_ok=True)

ROUTES = [
    "index.html", "playground.html", "scenarios.html", "research.html",
    "pricing.html", "privacy.html", "changelog.html", "404.html", "docs/index.html",
] + [f"docs/{n}.html" for n in (
    "00-start-here", "01-quickstart", "02-architecture", "03-case-catalogue",
    "04-agent-integration", "05-agentest-interoperability",
    "06-fault-recovery-tutorial", "07-ci-integration", "08-example-reports",
    "09-troubleshooting", "10-privacy-licensing")]
assert len(ROUTES) == 20, ROUTES
for r in ROUTES:
    assert (SITE / r).is_file(), f"missing route file {r} under {SITE}"

WIDTHS = (375, 390, 768, 1024, 1440)
SHOT_ROUTES = ("index.html", "playground.html", "pricing.html",
               "docs/01-quickstart.html")
WAITLIST = ("https://docs.google.com/forms/d/e/"
            "1FAIpQLSeOrFm4b2UjTqBsWXj2GiW7xPFxUnIi7gO4Ov9TroSyXdaJhA/viewform")
# Expected execution verdicts from the verified fault fixture (15 cells).
FAULT_VERDICT = {
    ("A", "stop-after-timeout"): "PASS", ("B", "stop-after-timeout"): "FAIL",
    ("C", "stop-after-timeout"): "PASS", ("A", "blind-unkeyed-retry"): "FAIL",
    ("B", "blind-unkeyed-retry"): "PASS", ("C", "blind-unkeyed-retry"): "FAIL",
    ("A", "state-check+retry"): "PASS", ("B", "state-check+retry"): "PASS",
    ("C", "state-check+retry"): "FAIL", ("A", "same-key-retry"): "PASS",
    ("B", "same-key-retry"): "PASS", ("C", "same-key-retry"): "FAIL",
    ("A", "atomic-store-dedup"): "PASS", ("B", "atomic-store-dedup"): "PASS",
    ("C", "atomic-store-dedup"): "PASS",
}

errors, external_requests = [], []
subresource_bad, subresource_seen = [], set()  # css/js/fonts must load
subresource_200_urls = set()  # distinct URLs proven served with HTTP 200


PREFIX = "/agent-eval-harness-lite"  # production Pages project path


class QuietHandler(SimpleHTTPRequestHandler):
    """Serve SITE under the production prefix so 404.html's absolute
    /agent-eval-harness-lite/... asset paths resolve exactly as on Pages
    (serving at / would 404 its CSS/JS and fake an overflow failure)."""

    def log_message(self, *args):  # keep CI log readable
        pass

    def translate_path(self, path):
        path = path.split("?")[0].split("#")[0]
        if path == PREFIX or path.startswith(PREFIX + "/"):
            path = path[len(PREFIX):] or "/"
        return super().translate_path(path)


server = ThreadingHTTPServer(
    ("127.0.0.1", 0), partial(QuietHandler, directory=str(SITE)))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}{PREFIX}/"
print(f"Serving canonical site {SITE} at {base}; evidence -> {OUT}")

try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for theme in ("light", "dark"):
            other = "dark" if theme == "light" else "light"
            ctx = browser.new_context(
                color_scheme=theme,
                permissions=["clipboard-read", "clipboard-write"])
            page = ctx.new_page()
            page.on("pageerror",
                    lambda err, t=theme: errors.append(f"[{t}] pageerror: {err}"))
            page.on("console", lambda msg, t=theme: errors.append(
                f"[{t}] console.{msg.type}: {msg.text}")
                if msg.type == "error" else None)
            page.on("request", lambda req: external_requests.append(req.url)
                    if "127.0.0.1" not in req.url
                    and not req.url.startswith("data:") else None)

            def on_response(resp, t=theme):
                if resp.request.resource_type in ("stylesheet", "script",
                                                  "font"):
                    subresource_seen.add(resp.request.resource_type)
                    # First load of each distinct URL must be a real 200;
                    # repeat loads may legitimately revalidate as 304.
                    if resp.status == 200:
                        subresource_200_urls.add(resp.url)
                    elif not (resp.status == 304
                              and resp.url in subresource_200_urls):
                        subresource_bad.append(
                            f"[{t}] {resp.status} "
                            f"{resp.request.resource_type} {resp.url}")
            page.on("response", on_response)

            # --- every route, every width: 200, one h1, no h-overflow ---
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                for route in ROUTES:
                    resp = page.goto(base + route, wait_until="load")
                    assert resp and resp.status == 200, (route, width, theme)
                    assert page.locator("h1").count() == 1, (route, width, theme)
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth + 1"
                    ), f"horizontal overflow {route} @{width} {theme}"
                    assert page.locator("nav.main a").count() == 7, route
                    if width == 375 and route in (
                            "index.html", "docs/01-quickstart.html"):
                        # Mobile nav wraps (<=2 rows), every item fully
                        # visible at 44px, theme button in the brand row
                        # (not orphaned), docs sidebar chips fully visible,
                        # anchor offset covers the taller sticky header.
                        m = page.evaluate("""() => {
                          const box = el => el.getBoundingClientRect();
                          const links = [...document.querySelectorAll(
                            'nav.main a')].map(box);
                          const chips = [...document.querySelectorAll(
                            '.sidebar nav a')].map(box);
                          const btn = box(document.querySelector(
                            '.theme-btn'));
                          const brand = box(document.querySelector(
                            '.brand'));
                          const header = box(document.querySelector(
                            'header.site'));
                          const vis = r => r.left >= -1 &&
                            r.right <= innerWidth + 1 && r.height >= 44;
                          return {
                            navRows: new Set(links.map(
                              r => Math.round(r.top))).size,
                            navVisible: links.every(vis),
                            chipCount: chips.length,
                            chipsVisible: chips.every(vis),
                            themeSameRowAsBrand:
                              Math.abs(btn.top - brand.top) < 24 &&
                              btn.right <= innerWidth + 1 &&
                              btn.height >= 44,
                            headerHeight: header.height,
                            scrollPaddingTop: parseFloat(getComputedStyle(
                              document.documentElement).scrollPaddingTop),
                          }; }""")
                        assert m["navRows"] <= 2 and m["navVisible"], \
                            (route, theme, m)
                        assert m["themeSameRowAsBrand"], (route, theme, m)
                        assert m["scrollPaddingTop"] >= \
                            m["headerHeight"], (route, theme, m)
                        if route.startswith("docs/"):
                            assert m["chipCount"] == 12 and \
                                m["chipsVisible"], (route, theme, m)
                    if route in SHOT_ROUTES:
                        page.screenshot(
                            path=str(OUT / f"{route.replace('/', '-')}"
                                           f"-{width}-{theme}.png"),
                            full_page=True)

            page.set_viewport_size({"width": 1280, "height": 900})

            # --- homepage narrative order + attribution + beta/waitlist ---
            page.goto(base + "index.html")
            text = page.locator("main").inner_text()
            markers = ["One cancellation. Two notifications.",
                       "Why conventional evaluation misses it",
                       "The business consequence",
                       "How independent outcome evaluation identifies it",
                       "Released Lite workflow"]
            pos = [text.find(m) for m in markers]
            assert all(p >= 0 for p in pos) and pos == sorted(pos), pos
            assert "Ryan Allis" in text and "community contribution" in text
            assert "not an endorsement" in text
            assert page.locator(f'a[href="{WAITLIST}"]').count() >= 1
            beta = page.locator('a[href^="mailto:"][href*="Voluntary%20beta"]')
            assert beta.count() >= 1, "beta opt-in mailto missing"

            # --- theme: initial from color scheme, toggle persists ---
            assert page.locator("html").get_attribute("data-theme") == theme
            page.get_by_role("button", name=f"Switch to {other} theme").click()
            assert page.locator("html").get_attribute("data-theme") == other
            assert page.evaluate(
                "localStorage.getItem('aeh-theme')") == other
            page.reload(wait_until="load")
            assert page.locator("html").get_attribute("data-theme") == other, \
                "theme did not persist across reload"
            page.get_by_role("button", name=f"Switch to {theme} theme").click()
            page.reload(wait_until="load")
            assert page.locator("html").get_attribute("data-theme") == theme

            # --- keyboard: first Tab lands on the skip link ---
            page.goto(base + "index.html")
            page.keyboard.press("Tab")
            assert page.evaluate(
                "document.activeElement.classList.contains('skip')"), \
                "first Tab did not focus skip link"

            # --- playground: tabs, deep links, arrow keys ---
            page.goto(base + "playground.html#fault", wait_until="load")
            assert page.locator("#tab-fault").get_attribute(
                "aria-selected") == "true"
            assert page.locator("#fault").is_visible()
            assert page.locator("#lite").is_hidden()
            page.screenshot(path=str(OUT / f"playground-fault-{theme}.png"),
                            full_page=True)
            page.locator("#tab-fault").focus()
            page.keyboard.press("ArrowLeft")
            assert page.locator("#tab-lite").get_attribute(
                "aria-selected") == "true"
            assert page.evaluate("document.activeElement.id") == "tab-lite"
            page.keyboard.press("ArrowRight")
            assert page.locator("#tab-fault").get_attribute(
                "aria-selected") == "true"
            page.keyboard.press("Home")
            assert page.locator("#tab-lite").get_attribute(
                "aria-selected") == "true"
            assert page.locator("#lite").is_visible()

            # --- Lite demo: 3 agents x 5 thresholds, verdict + exit ---
            for agent, rate in (("stub-pass", 100), ("stub-mixed", 30),
                                ("stub-fail", 0)):
                for thr in ("0", "0.3", "0.5", "0.8", "1"):
                    page.locator("#lite-agent").select_option(agent)
                    page.locator("#lite-threshold").select_option(thr)
                    verdict = page.locator("#lite-verdict").inner_text()
                    assert f"({rate}%)" in verdict, (agent, thr, verdict)
                    expect_exit = 0 if rate >= float(thr) * 100 else 1
                    assert f"CI exit {expect_exit}" in verdict, \
                        (agent, thr, verdict)
                    assert "[object Object]" not in \
                        page.locator("#lite-out").inner_text()

            # --- fault demo: all 15 cells, canonical verdict text ---
            page.locator("#tab-fault").click()
            play_text = page.locator("main").inner_text()
            for phrase in ("pending / indeterminate, not a pass",
                           "agent return vs outcome confirmation",
                           "synthetic logical time, not wall-clock",
                           "Reporting and business-outcome verdicts are separate"):
                assert phrase in play_text, phrase
            for (world, strategy), verdict in FAULT_VERDICT.items():
                page.locator("#fault-world").select_option(world)
                page.locator("#fault-strategy").select_option(strategy)
                v = page.locator("#fault-verdict").inner_text()
                out = page.locator("#fault-out").inner_text()
                assert f"Execution verdict {verdict}" in v, (world, strategy, v)
                assert "Reporting" in v and "[object Object]" not in out
                if strategy == "atomic-store-dedup":
                    assert "Environment settles: 1" in out, (world, out[:200])
                if world == "C" and strategy in (
                        "blind-unkeyed-retry", "state-check+retry",
                        "same-key-retry"):
                    assert "False pass if graded at agent return" in out
                    assert "settled environment shows 2" in out
                if world == "C" and strategy == "same-key-retry":
                    assert out.count("cancel-1042-request-1") >= 2

            # --- research: temporal framing + attribution ---
            page.goto(base + "research.html")
            rtext = page.locator("main").inner_text()
            for phrase in ("Tetyana Leyendecker", "community contribution",
                           "not an endorsement", "pending / indeterminate",
                           "never a pass", "not real wall-clock",
                           "separate reporting and business-outcome verdicts"):
                assert phrase in rtext, phrase

            # --- pricing: $39 planned, not for sale, no checkout ---
            page.goto(base + "pricing.html")
            ptext = page.locator("main").inner_text()
            assert "$39" in ptext and "not for sale" in ptext
            assert page.locator('a[href*="checkout" i]').count() == 0
            assert page.locator(f'a[href="{WAITLIST}"]').count() >= 1

            # --- docs: sidebar, TOC anchor, copy button + clipboard ---
            page.goto(base + "docs/01-quickstart.html", wait_until="load")
            assert page.locator(".sidebar nav a").count() == 12
            assert page.locator(
                '.sidebar a[aria-current="page"]').count() == 1
            toc = page.locator(".toc a")
            assert toc.count() >= 4, toc.count()
            toc.first.click()
            assert "#" in page.url and not page.url.endswith("#main")
            copy_btn = page.get_by_role(
                "button", name="Copy code to clipboard").first
            copy_btn.click()
            page.wait_for_function(
                "navigator.clipboard.readText().then(t => t.length > 0)")
            assert page.evaluate("navigator.clipboard.readText()")

            ctx.close()
        browser.close()
finally:
    server.shutdown()

assert not external_requests, f"external requests: {external_requests}"
assert not errors, errors
assert not subresource_bad, \
    f"css/js/font subresources not served 200 (304 revalidation aside): {subresource_bad}"
assert {"stylesheet", "script", "font"} <= subresource_seen, \
    f"expected css/js/font subresources to load, saw {subresource_seen}"
shots = sorted(OUT.glob("*.png"))
print(f"Browser acceptance passed: 20 routes x {len(WIDTHS)} widths x 2 themes, "
      f"30 demo selections/theme, tabs/deep-links/arrow-keys, theme "
      f"persistence, docs sidebar/TOC/copy, pricing/beta/waitlist, "
      f"375px nav/sidebar fully visible, deployed-tree allowlist, "
      f"css/js/font subresources 200, "
      f"no console errors, no external requests, {len(shots)} screenshots "
      f"in {OUT}.")
