"""V3 browser acceptance. Run from checkout: python -m pip install playwright; python -m playwright install chromium; python tests_ui/browser_acceptance.py.
No paid services, inference, credentials, or customer data required.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
import os
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ui-evidence"
OUT.mkdir(exist_ok=True)
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/"
routes = ["index.html","playground.html","scenarios.html","research.html","pricing.html","changelog.html", "docs/index.html"] + [str(p.relative_to(ROOT)).replace(os.sep,"/") for p in sorted((ROOT/"docs").glob("[0-9]*.html"))]
errors=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for theme in ("light","dark"):
        ctx=browser.new_context(color_scheme=theme, permissions=["clipboard-read","clipboard-write"])
        page=ctx.new_page()
        page.on("pageerror", lambda err: errors.append(str(err)))
        for width in (375,390,768,1024,1440):
            page.set_viewport_size({"width":width,"height":900})
            for route in routes:
                response=page.goto(base+route,wait_until="load")
                assert response.status==200, route
                assert page.locator("h1").count()==1, route
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (route,width,theme)
                if route in ("index.html","playground.html","docs/01-quickstart.html"):
                    page.screenshot(path=str(OUT/f"{route.replace('/','-')}-{width}-{theme}.png"),full_page=True)
        page.goto(base+"index.html")
        page.get_by_role("button",name="Switch to "+("dark" if theme=="light" else "light")+" theme").click()
        page.reload()
        assert page.locator("html").get_attribute("data-theme")==("dark" if theme=="light" else "light")
        page.get_by_role("link",name="Playground",exact=True).click()
        for agent,rate in (("stub-pass",100),("stub-mixed",30),("stub-fail",0)):
            for threshold in ("0","0.3","0.5","0.8","1"):
                page.locator("#lite-agent").select_option(agent)
                page.locator("#lite-threshold").select_option(threshold)
                out=page.locator("#lite-out")
                assert f"{rate}%" in out.inner_text()
                assert f"CI exit {0 if rate>=float(threshold)*100 else 1}" in out.inner_text()
        for world in ("A","B","C"):
            page.locator("#fault-world").select_option(world)
            for strategy in ("stop-after-timeout","blind-unkeyed-retry","state-check+retry","same-key-retry","atomic-store-dedup"):
                page.locator("#fault-strategy").select_option(strategy)
                out=page.locator("#fault-out").inner_text()
                assert "Overall:" in out and "[object Object]" not in out
                if strategy=="atomic-store-dedup":
                    assert "Overall: PASS" in out and "Notices at return 1 → settled 1" in out
                if world=="C" and strategy in ("blind-unkeyed-retry","state-check+retry","same-key-retry"):
                    assert "Overall: FAIL" in out and "Notices at return 1 → settled 2" in out
        page.goto(base+"docs/01-quickstart.html")
        page.get_by_role("button",name="Copy code").first.click()
        assert page.evaluate("navigator.clipboard.readText()")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement !== document.body")
        ctx.close()
    browser.close()
server.shutdown()
assert not errors, errors
print("Browser acceptance passed: 18 routes (or discovered docs), 5 viewports, 2 themes, 30 demo selections per theme, clipboard and theme persistence.")
