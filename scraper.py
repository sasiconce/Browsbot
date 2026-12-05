# scraper.py - Browsbot: download a web page and turn it into clean Markdown

import re
import sys

import requests
from urllib.parse import urljoin

from safety import MAX_DOWNLOAD_BYTES, MAX_REDIRECTS, UnsafeURLError, check_url
from bs4 import BeautifulSoup
from markdownify import markdownify

# Some websites block requests that don't look like a browser, so we send a browser-like name
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Browsbot/0.1"
}

# Parts of a page that are clutter, not content
JUNK_TAGS = ["script", "style", "noscript", "nav", "footer", "header",
             "aside", "form", "iframe", "svg", "button"]


def download(url):
    # Download a page safely and fix its text encoding if the site doesn't say it
    # SECURITY: every address (and every redirect) is checked; pages over 10 MB are refused
    for _ in range(MAX_REDIRECTS + 1):
        check_url(url)
        response = requests.get(url, headers=HEADERS, timeout=20,
                                allow_redirects=False, stream=True)
        if response.is_redirect:
            url = urljoin(url, response.headers.get("Location", ""))
            response.close()
            continue
        break
    else:
        raise UnsafeURLError("Too many redirects")

    response.raise_for_status()  # stop with an error if the site says 404, 403, etc.

    data = bytearray()
    for chunk in response.iter_content(64 * 1024):
        data.extend(chunk)
        if len(data) > MAX_DOWNLOAD_BYTES:
            response.close()
            raise UnsafeURLError("The page is bigger than 10 MB")
    response._content = bytes(data)          # let response.text work as normal
    response._content_consumed = True

    content_type = response.headers.get("Content-Type", "").lower()
    if "charset" not in content_type:
        response.encoding = response.apparent_encoding
    return response


def html_to_markdown(html):
    # Turn raw HTML into (title, clean Markdown text)
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else "(no title)"

    for tag in soup(JUNK_TAGS):
        tag.decompose()

    # Use <article> only if the page has exactly ONE; list pages keep the whole body
    main = soup.find("main")
    if main is None:
        articles = soup.find_all("article")
        main = articles[0] if len(articles) == 1 else (soup.body or soup)

    text = markdownify(str(main), heading_style="ATX")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return title, text


def scrape(url):
    # Download + convert in one go (used by ask.py and extract.py)
    return html_to_markdown(download(url).text)


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a URL: ").strip()

    title, text = scrape(url)

    print(f"TITLE: {title}\n")
    print(text[:2000])  # show only the first 2000 characters for now
    print(f"\n--- Total length: {len(text)} characters ---")