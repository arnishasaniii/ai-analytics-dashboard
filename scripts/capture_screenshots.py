"""
Refresh the README/website screenshots and demo GIF from a running local app.

    streamlit run app.py --server.port 8765          # in one terminal (no APP_PASSWORD set)
    python scripts/capture_screenshots.py shots      # uses the installed Microsoft Edge
Then copy the images you want into docs/img/.
"""
import sys
import time
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
URL = "http://localhost:8765"
frames = []


def settle(page, seconds=6):
    page.wait_for_timeout(seconds * 1000)


def snap(page, name=None, frame=True, full=False):
    png = page.screenshot(full_page=full)
    if name:
        (OUT / f"{name}.png").write_bytes(png)
    if frame:
        frames.append(Image.open(BytesIO(png)).convert("RGB"))


def click_text(page, text, nth=0):
    page.get_by_role("button", name=text).nth(nth).click()


def run(scheme: str, gif: bool):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, color_scheme=scheme,
                                  device_scale_factor=1)
        page = ctx.new_page()
        page.goto(URL)
        settle(page, 8)
        snap(page, f"landing_{scheme}", frame=gif)
        click_text(page, "Open demo", 1)                     # e-commerce sample
        settle(page, 8)
        snap(page, None, frame=gif)
        if page.get_by_role("button", name="Build dashboard").count():
            page.get_by_role("button", name="Build dashboard").click()
            settle(page, 10)
        if page.get_by_role("button", name="Got it").count():
            page.get_by_role("button", name="Got it").click()
            settle(page, 4)
        snap(page, f"overview_{scheme}", frame=gif)
        page.mouse.wheel(0, 700)
        settle(page, 2)
        snap(page, f"findings_{scheme}", frame=gif)
        page.mouse.wheel(0, -2000)
        page.get_by_role("tab", name="Compare").click()
        settle(page, 8)
        snap(page, f"compare_{scheme}", frame=gif)
        page.get_by_role("tab", name="Bought together").click()
        settle(page, 8)
        snap(page, f"basket_{scheme}", frame=gif)
        if scheme == "light":
            page.get_by_role("tab", name="Ask your data").click()
            settle(page, 6)
            page.get_by_role("button", name="Top 5 products by revenue").click()
            settle(page, 18)
            snap(page, "ask_light", frame=gif)
        browser.close()


run("light", gif=True)
run("dark", gif=False)

small = [f.resize((960, 600), Image.LANCZOS) for f in frames]
small[0].save(OUT / "demo.gif", save_all=True, append_images=small[1:], duration=[1800] * len(small),
              loop=0, optimize=True)
print("saved:", sorted(p.name for p in OUT.iterdir()))
