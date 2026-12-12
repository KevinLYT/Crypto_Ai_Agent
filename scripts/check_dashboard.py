"""Optional browser smoke test. Run python -m scripts.check_dashboard with Playwright and Chrome."""

import json
import os
import socket
from pathlib import Path
from threading import Thread
from time import sleep

import uvicorn
from playwright.sync_api import sync_playwright


def check(url: str):
    out = Path("reports")
    out.mkdir(exist_ok=True)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="reduce")
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.goto(url)
        page.wait_for_selector("#rows tr", timeout=5000)
        assert page.locator("#count").inner_text() == "62"
        page.screenshot(path=out / "desktop.png", full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=out / "mobile.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_viewport_size({"width": 1280, "height": 800})
        page.locator("#asset").select_option("USDC")
        assert "-929" in page.locator("#net").inner_text()
        page.locator("#signals button").first.click()
        assert page.locator("#rows tr").count() == 7
        page.locator("#activeFilter").click()
        page.locator("#direction").select_option("Sent")
        page.locator("#next").click()
        assert "9" in page.locator("#pageLabel").inner_text()
        page.locator("#filter").fill("unknown-address")
        assert page.locator("#empty").is_visible()
        page.locator("#agentBtn").click()
        assert "offline" in page.locator("#agentNote").inner_text()
        page.keyboard.press("Escape")
        with page.expect_download() as result:
            page.locator("#export").click()
        assert len(json.loads(result.value.path().read_text())["transactions"]) == 62
        page.locator("#new").click()
        page.locator("#example").click()
        assert len(page.locator("#address").input_value()) == 42
        page.get_by_text("Import JSON").click()
        page.locator("#submit").click()
        page.wait_for_selector("#analyzeDialog", state="hidden", timeout=5000)
        assert page.locator("#count").inner_text() == "1"
        assert "2.45" in page.locator("#inflow").inner_text()
        assert not errors, errors
        browser.close()
    print("Dashboard checks passed. Screenshots in reports/.")


def main():
    os.environ["OPENAI_API_KEY"] = ""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("app.main:app", log_level="warning", access_log=False))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                sleep(0.05)
            check(f"http://127.0.0.1:{sock.getsockname()[1]}")
        finally:
            server.should_exit = True
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
