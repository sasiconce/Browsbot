# mcp_server.py - Browsbot Step 17: let Claude Desktop use Browsbot as tools (MCP)

import asyncio
import contextlib
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Always work from the browsbot folder (so .env, crawl_output and screenshots are found)
os.chdir(Path(__file__).resolve().parent)

from mcp.server.fastmcp import FastMCP

# Our Browsbot tools from Steps 9-14
import actions as actions_tool
import batch as batch_tool
import browser
import crawler
import mapper
import search as search_tool

mcp = FastMCP("Browsbot")

MAX_RETURN_CHARS = 40000  # keep each reply to Claude a sensible size


# ---------- Helpers ----------

def quiet(work, *args):
    # Our tools print progress messages. In MCP, the normal output channel is the
    # private line to Claude, so we send those prints to the error channel instead.
    with contextlib.redirect_stdout(sys.stderr):
        return work(*args)


async def run(work, *args):
    # Run slow work (downloads, Playwright) in a background thread
    return await asyncio.to_thread(quiet, work, *args)


def trim(text, limit=MAX_RETURN_CHARS):
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n\n[... cut: {len(text) - limit:,} more characters]"


# ---------- Tools Claude can use ----------

@mcp.tool()
async def browsbot_scrape(url: str) -> str:
    """Scrape one web page and return its main content as clean Markdown.
    Works on JavaScript-heavy pages too (uses a hidden browser when needed)."""
    title, text, method = await run(browser.smart_scrape, url)
    return f"# {title}\nSource: {url}\nMethod: {method}\n\n{trim(text)}"


@mcp.tool()
async def browsbot_search(query: str, limit: int = 5) -> str:
    """Search the web, open the top results and return their content with URLs.
    Use this to research current information. limit = number of results (1-8)."""
    limit = max(1, min(limit, 8))
    pages = await run(search_tool.search_and_scrape, query, limit)
    if not pages:
        return "No results found."
    per_page = MAX_RETURN_CHARS // len(pages)
    return "\n\n---\n\n".join(
        f"[{p['number']}] {p['title']}\nURL: {p['url']}\n\n{trim(p['content'], per_page)}"
        for p in pages
    )


@mcp.tool()
async def browsbot_map(url: str, search: str = "") -> str:
    """List page URLs on a website (from its sitemap or by following links).
    Optional 'search' keeps only URLs containing that word."""
    links, source = await run(mapper.map_site, url, search or None)
    shown = "\n".join(links[:500])
    extra = f"\n... and {len(links) - 500} more" if len(links) > 500 else ""
    return f"Found {len(links)} URLs (source: {source}).\n{shown}{extra}"


@mcp.tool()
async def browsbot_crawl(url: str, max_pages: int = 10, include: str = "") -> str:
    """Crawl a website and return the Markdown of each page (up to 25 pages).
    Optional 'include' keeps only URLs containing that text, for example '/blog'."""
    max_pages = max(1, min(max_pages, 25))
    saved, out_dir = await run(crawler.crawl, url, max_pages, include or None)
    if not saved:
        return "No pages could be crawled."
    per_page = MAX_RETURN_CHARS // len(saved)
    parts = [trim((out_dir / page["file"]).read_text(encoding="utf-8"), per_page) for page in saved]
    return f"Crawled {len(saved)} pages.\n\n" + "\n\n---\n\n".join(parts)


@mcp.tool()
async def browsbot_actions(url: str, actions: str) -> str:
    """Open a page in a hidden browser, do actions, then return the page as Markdown.
    Separate actions with ';'. Available: wait:2 | click:text=Next or click:<css selector> |
    type:<css selector>|<text> | press:Enter | scroll:3 | screenshot"""
    title, text, final_url, shots = await run(actions_tool.scrape_with_actions, url, actions)
    shot_text = ""
    if shots:
        shot_text = "\nScreenshots saved: " + ", ".join(str(Path(s).resolve()) for s in shots)
    return f"# {title}\nFinal URL: {final_url}{shot_text}\n\n{trim(text)}"


@mcp.tool()
async def browsbot_batch(urls: list[str]) -> str:
    """Scrape several URLs at the same time (up to 20) and return each page's Markdown."""
    urls = urls[:20]

    def work():
        with ThreadPoolExecutor(max_workers=5) as pool:
            return list(pool.map(batch_tool.scrape_one, urls))

    results = await run(work)
    per_page = MAX_RETURN_CHARS // max(len(results), 1)
    parts = []
    for r in results:
        if r["ok"]:
            parts.append(f"# {r['title']}\nSource: {r['url']}\n\n{trim(r['text'], per_page)}")
        else:
            parts.append(f"FAILED: {r['url']} ({r['error']})")
    return "\n\n---\n\n".join(parts)


if __name__ == "__main__":
    mcp.run()  # stdio: Claude Desktop starts this file and talks to it directly