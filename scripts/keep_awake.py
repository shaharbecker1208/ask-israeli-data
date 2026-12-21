"""Visit the hosted app so Streamlit Community Cloud doesn't put it to sleep.

Free apps sleep after about 12 hours without visitors. A plain HTTP request doesn't count,
because the app only starts working once a browser opens its websocket, so this opens the
page in a headless browser. If the app is already asleep, it clicks the wake-up button.

    python scripts/keep_awake.py https://ask-israeli-data.streamlit.app/
"""

import sys

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

WAKE_BUTTON = "Yes, get this app back up!"


def main(url: str) -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(5_000)

        button = page.get_by_role("button", name=WAKE_BUTTON)
        if button.count():
            print("App was asleep: waking it up.")
            button.click()

        # The app itself runs in an iframe on streamlit.app; wait until it has rendered.
        try:
            page.frame_locator("iframe").first.locator(".st-key-nav").wait_for(timeout=180_000)
            print("App is up.")
            status = 0
        except PlaywrightTimeout:
            print("App did not finish loading in time.")
            status = 1
        browser.close()
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
