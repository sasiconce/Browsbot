# actions.py - Browsbot Step 13: do browser actions (click, type, scroll...) then scrape

import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from scraper import HEADERS, html_to_markdown  # reuse Step 6 pieces
from browser import launch_browser  # Phase 5: uses Edge/Chrome already on the PC
from safety import check_url, guard_page  # security: public http(s) addresses only

from paths import SCREENSHOT_DIR  # Phase 5: Documents\Browsbot\screenshots
ACTION_TIMEOUT_MS = 10000  # give each action up to 10 seconds


def parse_actions(text):
    # "click:text=Next; wait:2; screenshot" -> [("click", "text=Next"), ("wait", "2"), ("screenshot", "")]
    actions = []
    for part in text.split(";"):
        part = part.strip()
        if part:
            name, _, value = part.partition(":")
            actions.append((name.strip().lower(), value.strip()))
    return actions


def run_actions(page, actions):
    screenshots = []
    for number, (name, value) in enumerate(actions, start=1):
        print(f"  action {number}: {name} {value}")
        try:
            if name == "wait":
                page.wait_for_timeout(float(value or 1) * 1000)

            elif name == "click":
                page.click(value, timeout=ACTION_TIMEOUT_MS)
                page.wait_for_timeout(1500)  # let the new content load

            elif name == "type":
                selector, _, words = value.partition("|")
                page.fill(selector, words, timeout=ACTION_TIMEOUT_MS)

            elif name == "press":
                page.keyboard.press(value or "Enter")
                page.wait_for_timeout(1500)

            elif name == "scroll":
                for _ in range(int(value or 1)):
                    page.mouse.wheel(0, 3000)   # scroll down
                    page.wait_for_timeout(1000)  # let more items load

            elif name == "screenshot":
                SCREENSHOT_DIR.mkdir(exist_ok=True)
                path = SCREENSHOT_DIR / f"shot_{datetime.now():%Y%m%d_%H%M%S}_{number}.png"
                page.screenshot(path=str(path), full_page=True)
                screenshots.append(path)
                print(f"     saved {path}")

            else:
                print(f"     unknown action '{name}', skipped")

        except PlaywrightTimeout:
            print("     could not do this in time (element not found?), continuing")
    return screenshots


def scrape_with_actions(url, actions_text, show_browser=False):
    actions = parse_actions(actions_text)
    check_url(url)  # SECURITY: refuse file://, localhost and private network addresses

    with sync_playwright() as p:
        browser = launch_browser(
            p,
            headless=not show_browser,           # --show opens a visible window
            slow_mo=400 if show_browser else 0,  # slow down so you can watch
        )
        page = browser.new_page(
            user_agent=HEADERS["User-Agent"],
            viewport={"width": 1366, "height": 900},
        )
        guard_page(page)  # SECURITY: clicks/redirects can't reach private addresses either
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
        except PlaywrightTimeout:
            pass  # use whatever has loaded

        screenshots = run_actions(page, actions)
        final_url = page.url
        html = page.content()
        browser.close()

    title, text = html_to_markdown(html)
    return title, text, final_url, screenshots


def main():
    args = [a for a in sys.argv[1:] if a != "--show"]
    show_browser = "--show" in sys.argv

    url = args[0] if len(args) > 0 else input("Enter a URL: ").strip()
    actions_text = args[1] if len(args) > 1 else input("Actions (separated by ;): ")

    print(f"\nOpening {url} ...")
    title, text, final_url, screenshots = scrape_with_actions(url, actions_text, show_browser)

    print(f"\nFINAL URL: {final_url}")
    print(f"TITLE: {title}\n")
    print(text[:1500])
    print(f"\n--- Total length: {len(text)} characters ---")
    if screenshots:
        print("Screenshots:", ", ".join(str(s) for s in screenshots))


if __name__ == "__main__":
    main()