# ask.py - Browsbot Step 7: scrape a page, then ask Gemini questions about it

import os
import sys

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from llm import get_llm, provider_names  # shared brain: Groq -> Gemini -> Cerebras

from browser import scrape_auto as scrape  # smart scraper: fast first, browser if needed

# Load GOOGLE_API_KEY (and optional GEMINI_MODEL) from the .env file
load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
MAX_CHARS = 20000  # limit page text sent to the AI (Groq free tier allows ~8K tokens per minute)

# Instructions for Gemini: answer only from the page we scraped
prompt = ChatPromptTemplate.from_messages([
    ("system",
     "You are Browsbot. Answer the user's question using ONLY the web page content below. "
     "If the answer is not on the page, reply: 'I could not find that on this page.'\n\n"
     "PAGE TITLE: {title}\n"
     "PAGE URL: {url}\n\n"
     "PAGE CONTENT:\n{content}"),
    ("human", "{question}"),
])


def main():
    if not provider_names():
        print("ERROR: no AI key found. Add GROQ_API_KEY or GOOGLE_API_KEY to .env")
        return

    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a URL: ").strip()

    print(f"\nScraping {url} ...")
    title, content = scrape(url)
    print(f"Got '{title}' ({len(content)} characters)")

    llm = get_llm()
    chain = prompt | llm  # LangChain: fill the prompt, then send it to the AI brain

    print("AI brains (in order):", ", ".join(provider_names()))
    print("Ask questions about this page. Type 'exit' to quit.\n")

    while True:
        question = input("You: ").strip()
        if question.lower() in ("exit", "quit", ""):
            break
        try:
            answer = chain.invoke({
                "title": title,
                "url": url,
                "content": content[:MAX_CHARS],
                "question": question,
            })
            print(f"\nBrowsbot: {answer.text}\n")
        except Exception as error:
            print(f"\nERROR: {error}\n")


if __name__ == "__main__":
    main()