# crawler.py - Browsbot Step 10: crawl a website and save every page as Markdown

import hashlib
import json
import re
import sys
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup

from scraper import download, html_to_markdown                      # Step 6
from paths import CRAWL_DIR                                         # Phase 5: Documents\Browsbot
from safety import check_url                                         # security fix
from mapper import base_host, clean_url, is_page, find_sitemaps, read_sitemaps  # Step 9

DEFAULT_MAX_PAGES = 20
DELAY_SECONDS = 0.5   # pause between pages so we don't overload the website
BOT_NAME = "Browsbot"


def load_robots(start_url):
    # Read the site's robots.txt rules (which pages bots may visit)
    parsed = urlparse(start_url)
    robots = RobotFileParser()
    robots.set_url(f"{parsed.scheme}://{parsed.netloc}/robots.txt")
    try:
        robots.read()
        return robots
    except Exception:
        return None  # no robots.txt or couldn't read it: treat everything as allowed


def slug(url):
    # Make a safe file name from a URL: /about/help -> about-help
    path = urlparse(url).path.strip("/") or "home"
    name = re.sub(r"[^A-Za-z0-9]+", "-", path).strip("-").lower()
    return name[:80] or "page"


def crawl(start_url, max_pages=DEFAULT_MAX_PAGES, include=None):
    check_url(start_url)  # SECURITY: refuse file://, localhost and private network addresses
    site = base_host(start_url)
    start = clean_url(start_url, start_url)

    # SECURITY: keep only safe characters in the folder name, so it can't escape crawl_output
    folder = re.sub(r"[^a-z0-9.-]", "_", site).strip(".") or "site"
    out_dir = CRAWL_DIR / folder
    out_dir.mkdir(parents=True, exist_ok=True)

    robots = load_robots(start_url)

    def allowed(url):
        if not is_page(url) or base_host(url) != site:
            return False
        if include and url != start and include.lower() not in url.lower():
            return False
        if robots and not robots.can_fetch(BOT_NAME, url):
            return False
        return True

    # Queue of pages to visit: the start page first, then sitemap pages
    queue = deque([start])
    seen = {start}

    print("Checking sitemap ...")
    for url in sorted(read_sitemaps(find_sitemaps(start_url))):
        url = clean_url(url, start_url)
        if url not in seen and allowed(url):
            seen.add(url)
            queue.append(url)

    saved = []
    content_fingerprints = set()

    while queue and len(saved) < max_pages:
        url = queue.popleft()
        if not allowed(url):
            continue

        print(f"[{len(saved) + 1}/{max_pages}] {url}")
        try:
            response = download(url)
        except Exception as error:
            print(f"   skipped: {error}")
            continue

        if "html" not in response.headers.get("Content-Type", ""):
            print("   skipped: not a web page")
            continue

        # 1. Find new links on this page and add them to the queue
        soup = BeautifulSoup(response.text, "html.parser")
        for link in soup.find_all("a", href=True):
            new_url = clean_url(urljoin(response.url, link["href"]), start_url)
            if new_url not in seen and allowed(new_url):
                seen.add(new_url)
                queue.append(new_url)

        # 2. Convert to Markdown
        title, text = html_to_markdown(response.text)

        # 3. Skip pages with exactly the same content as one already saved
        fingerprint = hashlib.md5(text.encode("utf-8")).hexdigest()
        if fingerprint in content_fingerprints:
            print("   skipped: same content as a page already saved")
            continue
        content_fingerprints.add(fingerprint)

        # 4. Save it
        filename = f"{len(saved) + 1:03d}_{slug(url)}.md"
        (out_dir / filename).write_text(
            f"# {title}\n\nSource: {url}\n\n{text}\n", encoding="utf-8"
        )
        saved.append({"url": url, "title": title, "file": filename, "characters": len(text)})

        time.sleep(DELAY_SECONDS)

    (out_dir / "index.json").write_text(
        json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return saved, out_dir


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a website URL: ").strip()
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_MAX_PAGES
    include = sys.argv[3] if len(sys.argv) > 3 else None

    saved, out_dir = crawl(url, max_pages, include)

    total = sum(page["characters"] for page in saved)
    print(f"\nCrawled {len(saved)} pages ({total:,} characters)")
    print(f"Saved to folder: {out_dir.resolve()}")


if __name__ == "__main__":
    main()