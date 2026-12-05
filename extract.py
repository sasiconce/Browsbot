# extract.py - Browsbot Step 8: pull structured fields from a page as JSON

import json
import os
import sys
from typing import Optional

from dotenv import load_dotenv
from pydantic import Field, create_model
from langchain_core.prompts import ChatPromptTemplate
from llm import get_llm, provider_names  # shared brain: Groq -> Gemini -> Cerebras

from browser import scrape_auto as scrape  # smart scraper: fast first, browser if needed

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
MAX_CHARS = 20000  # Groq free tier allows ~8K tokens per minute

prompt = ChatPromptTemplate.from_messages([
    ("system",
     "You are Browsbot's data extractor. Extract the requested fields from the web page below.\n"
     "- If the page lists several items (products, jobs, articles), return one entry per item.\n"
     "- If the page is about one thing, return a single entry.\n"
     "- Use null for any field that is not on the page. Never invent values.\n\n"
     "PAGE TITLE: {title}\n"
     "PAGE URL: {url}\n\n"
     "PAGE CONTENT:\n{content}"),
    ("human", "Extract these fields: {fields}"),
])


def clean_field_names(text):
    # "Title, Price, In Stock" -> ["title", "price", "in_stock"]
    names = [part.strip().lower().replace(" ", "_") for part in text.split(",")]
    return [name for name in names if name]


def build_schema(field_names):
    # Build the answer template on the fly from the fields the user asked for
    item_fields = {
        name: (Optional[str], Field(default=None, description=f"The {name} as shown on the page"))
        for name in field_names
    }
    Item = create_model("Item", **item_fields)
    return create_model(
        "ExtractionResult",
        items=(list[Item], Field(description="One entry per item found on the page")),
    )


def extract(url, field_names):
    title, content = scrape(url)
    Schema = build_schema(field_names)

    llm = get_llm(schema=Schema)  # every brain in the chain must fill this exact template
    chain = prompt | llm

    result = chain.invoke({
        "title": title,
        "url": url,
        "content": content[:MAX_CHARS],
        "fields": ", ".join(field_names),
    })
    return result.model_dump()


def main():
    if not provider_names():
        print("ERROR: no AI key found. Add GROQ_API_KEY or GOOGLE_API_KEY to .env")
        return

    url = sys.argv[1] if len(sys.argv) > 1 else input("Enter a URL: ").strip()
    fields_text = sys.argv[2] if len(sys.argv) > 2 else input("Fields (comma separated): ")
    field_names = clean_field_names(fields_text)

    print(f"\nExtracting {field_names} from {url} ...\n")
    data = extract(url, field_names)

    output = json.dumps(data, indent=2, ensure_ascii=False)
    print(output)

    from paths import RESULTS_DIR  # Phase 5: Documents\Browsbot\results
    output_file = RESULTS_DIR / "output.json"
    with open(output_file, "w", encoding="utf-8") as file:
        file.write(output)
    print(f"\nFound {len(data['items'])} item(s). Saved to {output_file}")


if __name__ == "__main__":
    main()