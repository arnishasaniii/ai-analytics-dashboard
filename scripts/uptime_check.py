"""
Open the public app in a headless browser, wake it if it is asleep, and exit 1 if it doesn't load.

Run by .github/workflows/uptime.yml. A failed run makes GitHub email the repository owner.

    APP_URL=https://<app>.streamlit.app python scripts/uptime_check.py
"""

from __future__ import annotations

import os
import sys
import time

DEFAULT_URL = "https://analyze-52zvneu2jgjkyefn6budkm.streamlit.app/"
MARKER = "TesseraAnalysis"
WAKE_TEXTS = ("Yes, get this app back up", "get this app back up")


def page_has(page, text: str) -> bool:
    for frame in page.frames:
        try:
            if frame.get_by_text(text, exact=False).count():
                return True
        except Exception:
            continue
    return False


def main() -> int:
    from playwright.sync_api import sync_playwright
    url = (os.environ.get("APP_URL") or DEFAULT_URL).strip()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        deadline = time.time() + 240             # a sleeping app takes a minute or two to start
        woke = False
        while time.time() < deadline:
            if page_has(page, MARKER):
                print(f"up{' (woken from sleep)' if woke else ''}")
                browser.close()
                return 0
            for text in WAKE_TEXTS:
                button = page.get_by_role("button", name=text)
                if button.count():
                    button.first.click()
                    woke = True
                    print("app was asleep: wake-up requested")
                    break
            page.wait_for_timeout(5_000)
        page.screenshot(path="uptime_failure.png", full_page=True)
        browser.close()
    print("DOWN: the app did not show its name within 4 minutes")
    return 1


if __name__ == "__main__":
    sys.exit(main())
