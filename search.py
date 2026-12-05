# search.py - Browsbot Step 11: search the web, scrape the results, answer with sources

import json
import os
import re
import sys

from dotenv import load_dotenv
from ddgs import DDGS
from langchain_core.prompts import ChatPromptTemplate
from llm import get_llm, provider_names  # shared brain: Groq -> Gemini -> Cerebras

from browser import scrape_auto as scrape  # smart scraper: fast first, browser if needed

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
DEFAULT_RESULTS = 5
CHARS_PER_PAGE = 4000   # text per page for the AI (Groq free tier allows ~8K tokens per minute)

prompt = ChatPromptTemplate.from_messages([
    ("system",
     "You are Browsbot. Answer the question using ONLY the numbered sources below.\n"
     "- After each fact, cite its source number in square brackets, like [1] or [2][3].\n"
     "- Use ONLY that citation style. Never use other formats such as 【1†L1-L7】.\n"
     "- If the sources don't contain the answer, say so.\n"
     "- Keep the answer clear and concise.\n\n"
     "SOURCES:\n{sources}"),
    ("human", "{question}"),
])


def web_search(query, max_results):
    # Free web search through the ddgs library (no API key needed).
    # The search engines sometimes answer too slowly and ddgs reports "No results found":
    # then try once more, waiting a bit longer, before giving up.
    try:
        return DDGS().text(query, max_results=max_results)
    except Exception as first_error:
        try:
            return DDGS(timeout=12).text(query, max_results=max_results)
        except Exception:
            raise first_error


def search_and_scrape(query, max_results=DEFAULT_RESULTS):
    print(f"\nSearching the web for: {query}\n")
    results = web_search(query, max_results)

    pages = []
    for number, result in enumerate(results, start=1):
        url = result.get("href", "")
        search_title = result.get("title", "")
        snippet = result.get("body", "")
        print(f"  [{number}] {search_title}\n      {url}")

        try:
            title, text = scrape(url)
        except Exception as error:
            print(f"      could not open the page ({error.__class__.__name__}), using the search snippet")
            title, text = search_title, snippet

        pages.append({
            "number": number,
            "title": title or search_title,
            "url": url,
            "snippet": snippet,
            "content": text[:CHARS_PER_PAGE],
        })
    return pages


def answer(question, pages):
    sources = "\n\n".join(
        f"[{page['number']}] {page['title']}\nURL: {page['url']}\n{page['content']}"
        for page in pages
    )
    chain = prompt | get_llm()
    text = chain.invoke({"sources": sources, "question": question}).text
    # Some models (like gpt-oss) still write 【1†L1-L7】 - turn those into [1]
    return re.sub(r"【\s*(\d+)[^】]*】", r"[\1]", text)


def main():
    query = sys.argv[1] if len(sys.argv) > 1 else input("Search for: ").strip()
    max_results = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_RESULTS

    pages = search_and_scrape(query, max_results)
    if not pages:
        print("No search results found. Try different words.")
        return

    from paths import RESULTS_DIR  # Phase 5: Documents\Browsbot\results
    results_file = RESULTS_DIR / "search_results.json"
    with open(results_file, "w", encoding="utf-8") as file:
        json.dump(pages, file, indent=2, ensure_ascii=False)
    print(f"\nSearch results saved to {results_file}")

    if not provider_names():
        print("No AI key in .env, so skipping the AI answer.")
        return

    print("\nAsking the AI to write an answer from these sources ...\n")
    print("ANSWER:\n" + answer(query, pages))

    print("\nSOURCES:")
    for page in pages:
        print(f"  [{page['number']}] {page['title']} - {page['url']}")


if __name__ == "__main__":
    main()