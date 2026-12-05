# mapper.py - Browsbot Step 9: list all page URLs on a website

import gzip
import io
import sys
import xml.etree.ElementTree as ET
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse, urlunparse

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS, download  # reuse Step 6 pieces (download is the safe downloader)
from safety import MAX_DOWNLOAD_BYTES

# FIX 1: skip many more file types (archives, installers, documents, media, fonts)
SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".txt", ".chm",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".xz", ".bz2",
    ".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".iso", ".apk",
    ".mp4", ".mp3", ".wav", ".avi", ".mov", ".webm",
    ".css", ".js", ".json", ".xml", ".woff", ".woff2", ".ttf", ".eot",
)
# FIX 3: skip account pages
SKIP_WORDS = ("login", "logout", "signin", "sign-in", "signup", "sign-up", "register")

MAX_SITEMAPS = 20     # how many sitemap files to read at most
MAX_LINK_PAGES = 30   # how many pages to open when the site has no sitemap
MAX_URLS = 5000       # stop collecting after this many URLs


def fetch(url):
    # Download a URL safely; return None instead of crashing if it fails or is unsafe
    try:
        return download(url)  # SECURITY: checks every address and redirect, 10 MB limit
    except Exception:
        return None


def base_host(url):
    # "www.example.com" and "example.com" count as the same site
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def clean_url(url, start_url):
    # FIX 2: write every URL of the same site the same way, so duplicates disappear
    url, _ = urldefrag(url)  # remove "#section" parts
    parsed = urlparse(url)

    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path[:-1]     # "/about/" and "/about" are the same page

    scheme, netloc = parsed.scheme, parsed.netloc.lower()
    if base_host(url) == base_host(start_url):
        start = urlparse(start_url)
        scheme, netloc = start.scheme, start.netloc.lower()  # use the same http(s)/www as the start URL

    return urlunparse((scheme, netloc, path, "", parsed.query, ""))


def is_page(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    path = parsed.path.lower()
    if path.endswith(SKIP_EXTENSIONS):
        return False
    text = (path + "?" + parsed.query).lower()
    return not any(word in text for word in SKIP_WORDS)


# ---------- Part 1: sitemaps ----------

def find_sitemaps(start_url):
    parsed = urlparse(start_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    sitemaps = []
    robots = fetch(origin + "/robots.txt")
    if robots:
        for line in robots.text.splitlines():
            if line.lower().startswith("sitemap:"):
                sitemaps.append(line.split(":", 1)[1].strip())

    return sitemaps or [origin + "/sitemap.xml"]


def read_sitemaps(sitemap_urls):
    found = set()
    queue = deque(sitemap_urls)
    opened = 0

    while queue and opened < MAX_SITEMAPS and len(found) < MAX_URLS:
        sitemap_url = queue.popleft()
        response = fetch(sitemap_url)
        opened += 1
        if not response:
            continue

        data = response.content
        if sitemap_url.endswith(".gz"):
            try:
                # SECURITY: read at most 10 MB, so a tiny 'zip bomb' can't fill the memory
                with gzip.GzipFile(fileobj=io.BytesIO(data)) as packed:
                    data = packed.read(MAX_DOWNLOAD_BYTES)
            except OSError:
                pass

        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            continue  # not a real sitemap

        locations = [el.text.strip() for el in root.iter()
                     if el.tag.endswith("loc") and el.text]

        if root.tag.endswith("sitemapindex"):
            queue.extend(locations)   # a sitemap that lists more sitemaps
        else:
            found.update(locations)   # a sitemap that lists pages

    return found


# ---------- Part 2: follow links ----------

def discover_links(start_url, max_pages):
    site = base_host(start_url)
    first = clean_url(start_url, start_url)
    found = {first}
    queue = deque([first])
    visited = set()

    while queue and len(visited) < max_pages and len(found) < MAX_URLS:
        page_url = queue.popleft()
        if page_url in visited:
            continue
        visited.add(page_url)
        print(f"  scanning page {len(visited)}/{max_pages}: {page_url}")

        response = fetch(page_url)
        if not response or "html" not in response.headers.get("Content-Type", ""):
            continue

        soup = BeautifulSoup(response.text, "html.parser")
        for link in soup.find_all("a", href=True):
            url = clean_url(urljoin(response.url, link["href"]), start_url)
            if is_page(url) and base_host(url) == site and url not in found:
                found.add(url)
                queue.append(url)

    return found


# ---------- Put it together ----------

def map_site(start_url, search=None):
    site = base_host(start_url)

    print("Looking for a sitemap ...")
    urls = {clean_url(u, start_url) for u in read_sitemaps(find_sitemaps(start_url))}
    urls = {u for u in urls if is_page(u) and base_host(u) == site}

    if urls:
        source = "sitemap + home page links"
        print(f"Sitemap found with {len(urls)} pages. Adding home page links ...")
        urls |= discover_links(start_url, max_pages=1)
    else:
        source = "following links"
        print("No sitemap found. Following links instead ...")
        urls = discover_links(start_url, max_pages=MAX_LINK_PAGES)

    if search:
        urls = {u for u in urls if search.lower() in u.lower()}

    return sorted(urls)[:MAX_URLS], source


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a website URL: ").strip()
    search = sys.argv[2] if len(sys.argv) > 2 else None

    urls, source = map_site(url, search)

    print(f"\nFound {len(urls)} URLs (source: {source})"
          + (f", filtered by '{search}'" if search else ""))
    for u in urls[:50]:
        print("  " + u)
    if len(urls) > 50:
        print(f"  ... and {len(urls) - 50} more")

    from paths import RESULTS_DIR  # Phase 5: Documents\Browsbot\results
    map_file = RESULTS_DIR / "map.txt"
    with open(map_file, "w", encoding="utf-8") as file:
        file.write("\n".join(urls))
    print(f"\nFull list saved to {map_file}")


if __name__ == "__main__":
    main()