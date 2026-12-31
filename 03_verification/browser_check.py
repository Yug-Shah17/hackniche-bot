"""Run from the bot root with PYTHONPATH=. and Playwright installed."""

import os
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

import server


def exercise(browser, url):
    desk = browser.new_page(viewport={"width": 1366, "height": 900})
    phone = browser.new_page(viewport={"width": 375, "height": 800}, is_mobile=True)
    errors = []
    for page in (desk, phone):
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(url)
        page.locator("#topics button").first.wait_for()
        if server.PREVIEW:
            expect(page.locator("h1")).to_have_text("HackNiche 5.0")
            expect(page.locator(".banner")).to_contain_text("4.0 sample data")
            page.click("#sources")
            expect(page.locator("#archive")).to_contain_text("No 5.0 details")
            page.click("#close")
        else:
            expect(page.locator(".banner")).to_contain_text("Historical demo")
        expect(page.locator("footer")).to_contain_text("MiniLM running on device")
        expect(page.locator("footer")).to_contain_text("No live messages")
        page.click("#labOpen")
        page.locator("#samples button").first.click()
        expect(page.locator(".pair section").first).to_contain_text(
            "Send to organizers"
        )
        expect(page.locator(".pair section").last).to_contain_text("Team size")
        expect(page.locator("#comparison meter")).to_have_count(2)
        assert page.evaluate(
            "document.querySelector('#lab').scrollWidth <= document.querySelector('#lab').clientWidth"
        )
        if os.getenv("RELAY_SCREENSHOTS"):
            page.screenshot(path=f"/tmp/relay-lab-{page.viewport_size['width']}.png")
        page.fill("#probe", "What if there are five of us?")
        page.press("#probe", "Enter")
        expect(page.locator(".pair section").last).to_contain_text("outside")
        page.click("#restart")
        page.fill("#probe", "Walk me through the signup process")
        page.press("#probe", "Enter")
        answer = page.locator(".pair section").last
        expect(answer).to_contain_text("team admin")
        expect(
            answer.locator('a[href="https://hackniche4-0.devfolio.co/"]')
        ).to_have_count(1)
        page.click("#labClose")
        expect(page.locator("#chat .msg")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("#team")
        expect(page.locator("#results .line")).to_have_count(81)
        page.fill("#search", "Jainam")
        expect(page.locator("#results .line a")).to_have_attribute(
            "href", "https://linkedin.com/in/jainamm-gala"
        )
        page.click("#dismiss")

    if server.PREVIEW:
        phone.fill("#question", "when is HackNiche5.0?")
        phone.press("#question", "Enter")
        expect(phone.locator(".msg").last).to_contain_text("5.0 dates are unconfirmed")
    phone.select_option("#person", "Dev")
    for question, fragment in [
        ("Do I need a partner to compete?", "2–4"),
        ("What if there are five of us?", "outside"),
        ("when does the round 1 hapen.", "10:30 am"),
        ("are u sure u dont have access to the dates ??", "25 March, 7:00 pm"),
        ("and round 2?", "26 March, 1:30 pm"),
        ("When did registration open?", "24 February"),
        ("Who is allowed to sign up?", "undergraduate"),
        ("Team me 5 members allowed hain?", "2–4"),
        ("Who were the sponsores?", "Vartul"),
        ("what are the steps to register", "team admin"),
        ("On Unstop?", "couldn’t verify Unstop"),
        ("why not Devfolio?", "free on Devfolio"),
        ("Who heads development at GDG?", "Jainam Gala"),
    ]:
        phone.fill("#question", question)
        phone.press("#question", "Enter")
        expect(phone.locator(".msg").last).to_contain_text(fragment)
        expect(phone.locator(".msg").last.locator("a").last).to_be_visible()
        if fragment == "team admin":
            expect(
                phone.locator(".msg").last.locator(
                    'a[href^="https://guide.devfolio.co/"]'
                )
            ).to_have_count(1)
            if server.PREVIEW:
                expect(phone.locator(".msg").last).to_contain_text(
                    "5.0 demo uses Devfolio"
                )
                if os.getenv("RELAY_SCREENSHOTS"):
                    phone.screenshot(path="/tmp/relay-preview-reg.png")
    # The preview also asks for the event dates, citing the schedule directly.
    direct = ["Devfolio · Schedule ↗"] if server.PREVIEW else []
    expect(
        phone.locator('#chat a[href="https://hackniche4-0.devfolio.co/schedule"]')
    ).to_have_text(direct + ["Devfolio schedule ↗"] * 3)
    expect(desk.locator("article")).to_have_count(0)
    phone.fill("#question", "BUY NOW https://spam.invalid FREE CASH")
    phone.press("#question", "Enter")
    expect(phone.locator(".msg").last).to_contain_text("filtered")
    expect(desk.locator("#tabs button").last).to_contain_text("Filtered 1")
    expect(desk.locator("#toast")).to_be_empty()
    expect(desk.locator("article")).to_have_count(0)
    phone.fill("#question", "Who are the winning teams?")
    phone.press("#question", "Enter")
    expect(desk.locator("#toast")).to_contain_text("New question")
    expect(desk.locator("article")).to_have_count(1)
    desk.get_by_role("button", name="Claim question").click()
    expect(phone.locator("article")).to_contain_text("Claimed by Mira")
    expect(phone.locator("article input")).to_have_count(0)
    desk.fill("article input", "I will check the result sheet.")
    desk.press("article input", "Enter")
    expect(phone.locator("#chat .msg").filter(has_text="result sheet")).to_have_count(1)
    expect(phone.locator(".msg").last).to_contain_text("Mira")
    phone.get_by_role("button", name="Resolved").click()
    expect(phone.locator("article .reply")).to_have_text(
        "I will check the result sheet."
    )
    desk.fill("#question", "Whose intellectual property is the finished product?")
    desk.press("#question", "Enter")
    expect(desk.locator(".msg").last).to_contain_text("ownership")
    desk.locator(".msg").last.locator("summary").click()
    expect(desk.locator(".msg").last.locator(".reason")).to_contain_text(
        "Semantic match"
    )
    desk.locator(".challenge").click()
    expect(desk.locator("article").first).to_contain_text("Whose intellectual property")
    expect(desk.locator(".challenge")).to_have_count(0)
    desk.locator("article .filter").click()
    expect(desk.locator("#tabs button").last).to_contain_text("Filtered 2")
    expect(desk.locator("article")).to_have_count(0)
    desk.get_by_role("button", name="Filtered").click()
    expect(desk.locator("article")).to_have_count(2)
    expect(desk.locator("article p").first).to_be_hidden()
    desk.locator("article summary").first.click()
    expect(desk.locator("article p").first).to_be_visible()
    expect(desk.locator("article a")).to_have_count(0)
    desk.get_by_role("button", name="Restore to Open").first.click()
    expect(desk.locator("article").first).to_contain_text("Whose intellectual property")
    for report, fragment in [
        ("Someone is asking me for my OTP", "flagged"),
        ("Someone is harassing me", "added this update"),
    ]:
        phone.fill("#question", report)
        phone.press("#question", "Enter")
        expect(phone.locator(".msg").last).to_contain_text(fragment)
    expect(desk.locator("article").first).to_contain_text("Safety report")
    expect(desk.locator("article")).to_have_count(2)
    desk.locator(".updates summary").click()
    expect(desk.locator(".updates")).to_contain_text("harassing me")
    phone.get_by_role("button", name="Filtered").click()
    expect(phone.locator("article summary")).to_be_visible()
    assert phone.evaluate(
        "document.querySelector('#tabs').scrollWidth <= document.querySelector('#tabs').clientWidth"
    )
    if os.getenv("RELAY_SCREENSHOTS") and server.PREVIEW:
        desk.screenshot(path="/tmp/relay-triage.png")
        phone.screenshot(path="/tmp/relay-triage-mobile.png")
    assert not errors, errors
    phone.close()
    desk.close()


def pitch(browser, url):
    phone = browser.new_page(viewport={"width": 375, "height": 800}, is_mobile=True)
    desk = browser.new_page(viewport={"width": 1366, "height": 900})
    for page in (phone, desk):
        page.goto(url)
        expect(page.locator("h1")).to_have_text("HackNiche 5.0")

    def ask(text, expected):
        phone.fill("#question", text)
        phone.press("#question", "Enter")
        expect(phone.locator(".msg").last).to_contain_text(expected)

    ask("Team size", "2–4")
    expect(phone.locator(".msg").last.locator("a").last).to_have_attribute(
        "href", "https://hackniche4-0.devfolio.co/"
    )
    ask("What about five?", "outside")
    ask("Buy now free cash", "filtered")
    expect(desk.locator("#tabs button").last).to_contain_text("Filtered 1")
    expect(desk.locator("#toast")).to_be_empty()
    desk.get_by_role("button", name="Filtered").click()
    expect(desk.locator("article")).to_contain_text("Possible solicitation")
    ask("Someone asked for my OTP", "flagged")
    expect(desk.locator("#toast")).to_contain_text("Safety report")
    desk.locator("#tabs button").first.click()
    expect(desk.locator("article")).to_have_count(1)
    desk.get_by_role("button", name="Claim question").click()
    reply = "I’ve flagged this for review."
    desk.fill("article input", reply)
    desk.press("article input", "Enter")
    expect(phone.locator(".msg").filter(has_text=reply)).to_have_count(1)
    expect(phone.locator(".msg").last).to_contain_text("Mira")
    ask("Can teammates be from different colleges?", "demo organizers")
    desk.get_by_role("button", name="Claim question").click()
    desk.fill("article input", "Private case reply")
    desk.press("article input", "Enter")
    expect(phone.locator(".msg").last).to_contain_text("Private case reply")
    desk.get_by_role("button", name="Resolved").click()
    desk.get_by_role("button", name="Create demo FAQ").click()
    expect(desk.locator("#publicAnswer")).to_have_value("")
    desk.fill("#publicAnswer", "Demo policy for mixed teams")
    desk.get_by_role("button", name="Approve for reuse").click()
    expect(desk.locator(".publicCopy")).to_contain_text("Demo policy")
    ask("Can students from different colleges be teammates?", "Demo policy")
    expect(phone.locator(".msg").last).to_contain_text("Approved by Mira")
    expect(phone.locator(".msg").last).not_to_contain_text("Private case reply")
    phone.get_by_role("button", name="Resolved").click()
    phone.get_by_role("button", name="Withdraw FAQ").click()
    expect(phone.locator(".publicCopy")).to_have_count(0)
    ask("Can students from different colleges be teammates?", "demo organizers")
    phone.close()
    desk.close()


if __name__ == "__main__":
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(server, "DB", Path(tmp) / "check.sqlite"),
        sync_playwright() as pw,
    ):
        server.initialize()
        with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            try:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                exercise(browser, f"http://127.0.0.1:{http.server_port}")
                with (
                    patch.object(server, "PREVIEW", True),
                    patch.object(server, "DB", Path(tmp) / "preview.sqlite"),
                ):
                    server.initialize()
                    exercise(browser, f"http://127.0.0.1:{http.server_port}")
                with (
                    patch.object(server, "PREVIEW", True),
                    patch.object(server, "DB", Path(tmp) / "pitch.sqlite"),
                ):
                    server.initialize()
                    pitch(browser, f"http://127.0.0.1:{http.server_port}")
                browser.close()
            finally:
                http.shutdown()
    print("Desktop and mobile checks passed")
