# api.py - Browsbot Step 15: run Browsbot as a web API (like Firecrawl's API)

import asyncio
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Literal, Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from llm import get_llm, provider_names  # shared brain: Groq -> Gemini -> Cerebras

# Our Browsbot tools from Steps 6-14
import actions as actions_tool
import ask as ask_tool
import batch as batch_tool
import browser
import crawler
import extract as extract_tool
import mapper
import scraper
import search as search_tool

# Windows: make sure Playwright can start its browser from inside the server
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import settings  # Phase 2: keys come from Windows Credential Manager (then .env)

settings.load_into_env()
API_KEY = os.getenv("BROWSBOT_API_KEY")

app = FastAPI(
    title="Browsbot API",
    version="0.1",
    description="Browsbot web scraping API: scrape, search, map and crawl websites with AI (Groq and Gemini).",
)

# ---------- API key check ----------

bearer = HTTPBearer(auto_error=False)


def check_key(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer)):
    if not API_KEY:
        raise HTTPException(500, "BROWSBOT_API_KEY is not set in .env")
    if credentials is None or not secrets.compare_digest(credentials.credentials, API_KEY):
        raise HTTPException(401, "Missing or wrong API key")


# All /v1/... endpoints require the key
v1 = APIRouter(prefix="/v1", dependencies=[Depends(check_key)])


def attempt(work):
    # Run a job; turn any error into a short, clean message
    try:
        return work()
    except HTTPException:
        raise
    except Exception as error:
        first_line = (str(error).splitlines() or [""])[0]
        raise HTTPException(400, f"{error.__class__.__name__}: {first_line[:200]}")


# ---------- What each request must contain ----------

class ScrapeRequest(BaseModel):
    url: str
    render: Literal["auto", "fast", "browser"] = "auto"


class MapRequest(BaseModel):
    url: str
    search: Optional[str] = None


class CrawlRequest(BaseModel):
    url: str
    limit: int = Field(10, ge=1, le=50)
    include: Optional[str] = None


class SearchRequest(BaseModel):
    query: str
    limit: int = Field(5, ge=1, le=10)
    answer: bool = True


class ExtractRequest(BaseModel):
    url: str
    fields: list[str]


class AskRequest(BaseModel):
    url: str
    question: str


class ActionsRequest(BaseModel):
    url: str
    actions: str = Field(..., examples=["click:li.next a; wait:1; screenshot"])


class BatchRequest(BaseModel):
    urls: list[str] = Field(..., max_length=100)
    workers: int = Field(5, ge=1, le=10)


# ---------- Endpoints ----------

@app.get("/health")
def health():
    return {"status": "ok", "service": "Browsbot"}


@v1.post("/scrape")
def scrape_endpoint(req: ScrapeRequest):
    def work():
        if req.render == "fast":
            title, text = scraper.scrape(req.url)
            method = "fast (requests)"
        elif req.render == "browser":
            title, text = browser.browser_scrape(req.url)
            method = "browser (Playwright)"
        else:
            title, text, method = browser.smart_scrape(req.url)
        return {"url": req.url, "title": title, "method": method, "markdown": text}

    return {"success": True, "data": attempt(work)}


@v1.post("/map")
def map_endpoint(req: MapRequest):
    links, source = attempt(lambda: mapper.map_site(req.url, req.search))
    return {"success": True, "source": source, "count": len(links), "links": links}


@v1.post("/crawl")
def crawl_endpoint(req: CrawlRequest):
    def work():
        saved, out_dir = crawler.crawl(req.url, req.limit, req.include)
        return [
            {**page, "markdown": (out_dir / page["file"]).read_text(encoding="utf-8")}
            for page in saved
        ]

    pages = attempt(work)
    return {"success": True, "count": len(pages), "data": pages}


@v1.post("/search")
def search_endpoint(req: SearchRequest):
    def work():
        pages = search_tool.search_and_scrape(req.query, req.limit)
        answer = None
        if req.answer and pages and provider_names():
            answer = search_tool.answer(req.query, pages)
        return {"answer": answer, "results": pages}

    return {"success": True, **attempt(work)}


@v1.post("/extract")
def extract_endpoint(req: ExtractRequest):
    def work():
        field_names = extract_tool.clean_field_names(", ".join(req.fields))
        if not field_names:
            raise HTTPException(400, "Give at least one field")
        return extract_tool.extract(req.url, field_names)

    return {"success": True, "data": attempt(work)}


@v1.post("/ask")
def ask_endpoint(req: AskRequest):
    def work():
        title, content, method = browser.smart_scrape(req.url)
        chain = ask_tool.prompt | get_llm()
        reply = chain.invoke({
            "title": title,
            "url": req.url,
            "content": content[:ask_tool.MAX_CHARS],
            "question": req.question,
        })
        return {"url": req.url, "title": title, "method": method, "answer": reply.text}

    return {"success": True, "data": attempt(work)}


@v1.post("/actions")
def actions_endpoint(req: ActionsRequest):
    def work():
        title, text, final_url, shots = actions_tool.scrape_with_actions(req.url, req.actions)
        return {"url": req.url, "final_url": final_url, "title": title,
                "markdown": text, "screenshots": [str(s) for s in shots]}

    return {"success": True, "data": attempt(work)}


@v1.post("/batch")
def batch_endpoint(req: BatchRequest):
    def work():
        with ThreadPoolExecutor(max_workers=req.workers) as pool:
            results = list(pool.map(batch_tool.scrape_one, req.urls))
        for result in results:
            if "text" in result:
                result["markdown"] = result.pop("text")
        return results

    results = attempt(work)
    ok = sum(1 for r in results if r["ok"])
    return {"success": True, "ok": ok, "failed": len(results) - ok, "data": results}


app.include_router(v1)