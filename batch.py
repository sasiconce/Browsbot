# batch.py - Browsbot Step 14: scrape many URLs at the same time

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from browser import smart_scrape  # Step 12: fast first, browser if needed

DEFAULT_WORKERS = 5          # how many pages to scrape at the same time
from paths import BATCH_DIR  # Phase 5: Documents\Browsbot\batch_output

OUT_DIR = BATCH_DIR


def read_urls(args):
    # Accept text files (one URL per line) and/or URLs typed directly
    urls = []
    for arg in args:
        path = Path(arg)
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("http"):
                    urls.append(line.strip())
        elif arg.startswith("http"):
            urls.append(arg)
    return list(dict.fromkeys(urls))  # remove duplicates, keep the order


def safe_name(url):
    # https://books.toscrape.com/catalogue/x -> books-toscrape-com-catalogue-x
    name = re.sub(r"^https?://", "", url)
    name = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower()
    return name[:100] or "page"


def scrape_one(url):
    # Runs inside a worker. Never crashes: returns an error instead.
    started = time.time()
    try:
        title, text, method = smart_scrape(url)
        return {"url": url, "ok": True, "title": title, "method": method,
                "characters": len(text), "seconds": round(time.time() - started, 1),
                "text": text}
    except Exception as error:
        return {"url": url, "ok": False,
                "error": f"{error.__class__.__name__}: {error}"[:200],
                "seconds": round(time.time() - started, 1)}


def batch(urls, workers=DEFAULT_WORKERS):
    OUT_DIR.mkdir(exist_ok=True)
    results = []

    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(scrape_one, url) for url in urls]

        for done, job in enumerate(as_completed(jobs), start=1):
            result = job.result()
            if result["ok"]:
                filename = f"{safe_name(result['url'])}.md"
                text = result.pop("text")
                (OUT_DIR / filename).write_text(
                    f"# {result['title']}\n\nSource: {result['url']}\n\n{text}\n", encoding="utf-8"
                )
                result["file"] = filename
                print(f"[{done}/{len(urls)}] OK   {result['url']}  "
                      f"({result['characters']:,} chars, {result['method']}, {result['seconds']}s)")
            else:
                print(f"[{done}/{len(urls)}] FAIL {result['url']}  {result['error']}")
            results.append(result)

    (OUT_DIR / "results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return results


def main():
    args = sys.argv[1:]
    workers, limit = DEFAULT_WORKERS, None

    # Optional settings: --workers 5   --limit 20
    if "--workers" in args:
        i = args.index("--workers")
        workers = int(args[i + 1])
        del args[i:i + 2]
    if "--limit" in args:
        i = args.index("--limit")
        limit = int(args[i + 1])
        del args[i:i + 2]

    if not args:
        args = [input("URL list file (or URLs separated by spaces): ").strip()]
        args = args[0].split()

    urls = read_urls(args)
    if limit:
        urls = urls[:limit]
    if not urls:
        print("No URLs found. Give a .txt file with one URL per line, or URLs starting with http.")
        return

    print(f"Scraping {len(urls)} URLs with {workers} workers ...\n")
    started = time.time()
    results = batch(urls, workers)

    ok = sum(1 for r in results if r["ok"])
    print(f"\nDone: {ok} OK, {len(results) - ok} failed, in {time.time() - started:.1f} seconds")
    print(f"Saved to folder: {OUT_DIR.resolve()}")


if __name__ == "__main__":
    main()