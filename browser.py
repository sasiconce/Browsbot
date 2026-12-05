# browser.py - Browsbot Step 12: scrape JavaScript pages with a real (hidden) browser

import sys

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from scraper import HEADERS, html_to_markdown, scrape  # reuse Step 6 pieces
from safety import check_url, guard_page  # security: public http(s) addresses only

MIN_TEXT_CHARS = 300   # if the fast scraper gets less text than this, use the browser


def launch_browser(p, **options):
    """Start a hidden browser using what is already on this PC (Phase 5: keeps Browsbot small).
    Tries Microsoft Edge first (built into Windows 10/11), then Google Chrome,
    then Playwright's own Chromium if it was downloaded."""
    errors = []
    for channel in ("msedge", "chrome", None):
        try:
            if channel:
                return p.chromium.launch(channel=channel, **options)
            return p.chromium.launch(**options)
        except Exception as error:
            errors.append(f"{channel or 'chromium'}: {str(error).splitlines()[0]}")
    raise RuntimeError("No browser found for Browsbot. Please install Microsoft Edge or Google Chrome.\n"
                       + "\n".join(errors))


def render(url, wait_ms=1500, timeout_ms=30000):
    # Open the page in a hidden browser (Edge or Chrome), let JavaScript run, return the finished HTML
    check_url(url)  # SECURITY: refuse file://, localhost and private network addresses
    with sync_playwright() as p:
        browser = launch_browser(p, headless=True)  # Edge/Chrome, hidden (no window on screen)
        page = browser.new_page(user_agent=HEADERS["User-Agent"])
        guard_page(page)  # SECURITY: block requests the page makes to private addresses
        try:
            # "networkidle" = wait until the page stops loading new data
            page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        except PlaywrightTimeout:
            pass  # some sites never go fully quiet; use whatever has loaded
        page.wait_for_timeout(wait_ms)  # small extra wait for late content
        html = page.content()
        browser.close()
    return html


def browser_scrape(url):
    return html_to_markdown(render(url))


def smart_scrape(url):
    # Try the fast way first; switch to the browser only if needed
    check_url(url)  # SECURITY: unsafe addresses fail here, before either method runs
    try:
        title, text = scrape(url)
        if len(text) >= MIN_TEXT_CHARS:
            return title, text, "fast (requests)"
    except Exception:
        pass  # blocked or failed: the browser might still work

    title, text = browser_scrape(url)
    return title, text, "browser (Playwright)"


def scrape_auto(url):
    # Same as smart_scrape, but returns only (title, text) like scraper.scrape
    title, text, _method = smart_scrape(url)
    return title, text

if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a URL: ").strip()

    title, text, method = smart_scrape(url)

    print(f"METHOD: {method}")
    print(f"TITLE: {title}\n")
    print(text[:2000])
    print(f"\n--- Total length: {len(text)} characters ---")

