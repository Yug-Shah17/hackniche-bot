"""Independent browser replay against the real read-only dashboard."""

import os
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import orchestration as flow
import server


def replay(browser, url):
    page = browser.new_page(viewport={"width": 1366, "height": 940})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url + "/ops")
    expect(page.locator("#sync")).to_contain_text("Updated")
    expect(page.locator("#detail")).to_contain_text("Orchestration")
    expect(page.locator("#jobs")).to_contain_text("No assignments")
    page.locator("#stage-T2a").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#detail")).to_contain_text("Evidence & baseline")
    page.route(
        "**/ops.json", lambda route: route.fulfill(status=503, body="offline"), times=1
    )
    page.locator("#refresh").click()
    expect(page.locator("#sync")).to_contain_text("Refresh failed")
    with flow.database() as db:
        db.execute(
            "INSERT INTO jobs(task,label,model,skill,started,state) VALUES('OPS','Example <script>','gemma-4-31b-it','execute-task',1,'Running')"
        )
    page.locator("#refresh").click()
    expect(page.locator("#jobs")).to_contain_text("Example <script>")
    expect(page.locator("#jobs")).to_contain_text("Interrupted")
    assert page.locator("#jobs script").count() == 0
    expect(page.locator("#detail")).to_contain_text("Evidence & baseline")
    for width in [1366, 801, 800, 390, 320]:
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
        if width <= 800:
            assert page.locator(".banner").evaluate(
                """banner => {
                  const art = getComputedStyle(banner).backgroundSize.split(" ")[1];
                  const space = banner.getBoundingClientRect().bottom -
                    banner.querySelector("p").getBoundingClientRect().bottom;
                  return art.endsWith("px") && space >= parseFloat(art);
                }"""
            ), width
        page.locator("#stage-OPS").click()
        expect(page.locator("#detail")).to_contain_text("Required checks")
        if width in (1366, 320) and os.getenv("OPS_SHOTS"):
            page.screenshot(
                path=f"{os.environ['OPS_SHOTS']}/{width}.png", full_page=True
            )
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(flow, "STORE", Path(tmp)),
        sync_playwright() as pw,
        server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http,
    ):
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            browser = pw.chromium.launch(
                executable_path=os.getenv("CHROMIUM_PATH")
                or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            )
            replay(browser, f"http://127.0.0.1:{http.server_port}")
            browser.close()
        finally:
            http.shutdown()
    print("Passed dashboard detail, recovery, activity and reflow checks.")
