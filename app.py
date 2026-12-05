# app.py - Browsbot Step 16: a web screen for all Browsbot features (Streamlit)

import asyncio
import json
import os
import sys

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from llm import get_llm, provider_names  # shared brain: Groq -> Gemini -> Cerebras

# Our Browsbot tools from Steps 6-14
import actions as actions_tool
import ask as ask_tool
import browser
import crawler
import extract as extract_tool
import mapper
import scraper
import search as search_tool

# Windows: make sure Playwright can start its browser from inside Streamlit
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import settings  # Phase 2: settings live in Windows Credential Manager

settings.load_into_env()
BRAINS = provider_names()
HAS_GEMINI = bool(BRAINS)  # True if at least one AI provider has a key

st.set_page_config(page_title="Browsbot", page_icon="browsbot.png", layout="wide")  # robot icon in the tab
try:
    st.logo("browsbot.png", size="large")  # robot icon at the top of the page and sidebar
except Exception:
    pass


# ---------- Setup / Settings screen (Phase 2) ----------

import time


def settings_screen(first_run):
    if first_run:
        st.title("Welcome to Browsbot - first-time setup")
        st.caption("Your keys are saved in Windows Credential Manager (encrypted), not in a file.")
    else:
        st.subheader("Settings")
        st.caption("Leave a key box empty to keep the saved key. Keys are stored in Windows Credential Manager.")

    # 1. AI keys
    st.markdown("#### 1. AI keys (add at least one)")
    st.caption("Browsbot tries them in this order: Groq, then Gemini, then Cerebras.")
    new_keys = {}
    for name, label in settings.AI_KEYS.items():
        saved = bool(settings.get(name))
        col_key, col_remove = st.columns([5, 1])
        new_keys[name] = col_key.text_input(
            f"{label}  {'✅ saved' if saved else '-  not set'}",
            type="password", key=f"set_{name}",
            placeholder="leave empty to keep the saved key" if saved else "paste your key here",
        )
        if saved and not first_run:
            col_remove.write("")
            if col_remove.button("Remove", key=f"remove_{name}"):
                settings.remove(name)
                os.environ.pop(name, None)
                st.rerun()

    # 2. Browsbot API key
    st.markdown("#### 2. Browsbot API key (for the API and other apps)")
    if settings.get("BROWSBOT_API_KEY"):
        st.caption("✅ A Browsbot API key is saved. Generating a new one replaces it.")
    if st.button("Generate Browsbot key", key="gen_bb_key"):
        st.session_state["new_bb_key"] = settings.generate_browsbot_key()
        settings.load_into_env()
    if st.session_state.get("new_bb_key"):
        st.code(st.session_state["new_bb_key"], language=None)
        st.warning("Copy this key now and keep it private. It will not be shown again.")

    # 3. Web app login
    st.markdown("#### 3. Web app login")
    username = st.text_input("Username", value=settings.get("BROWSBOT_APP_USER"), key="set_user")
    password = st.text_input("New password (at least 10 characters)" if first_run
                             else "New password (leave empty to keep the current one)",
                             type="password", key="set_pass")
    password2 = st.text_input("Type the new password again", type="password", key="set_pass2")

    if st.button("Save settings", type="primary", key="save_settings"):
        errors = []
        will_have_ai = settings.has_ai_key() or any(v.strip() for v in new_keys.values())
        if not will_have_ai:
            errors.append("Add at least one AI key (Groq, Gemini or Cerebras).")
        if not username.strip():
            errors.append("Choose a username.")
        if password or first_run:
            if len(password) < 10:
                errors.append("The password must be at least 10 characters.")
            elif password != password2:
                errors.append("The two passwords are not the same.")
        if errors:
            for message in errors:
                st.error(message)
            return

        for name, value in new_keys.items():
            if value.strip():
                settings.save(name, value)
        if password:
            settings.set_login(username.strip(), password)
        else:
            settings.save("BROWSBOT_APP_USER", username.strip())
        settings.load_into_env()
        st.session_state.pop("new_bb_key", None)
        st.success("Settings saved.")
        time.sleep(1)
        st.rerun()


# ---------- First run: show setup instead of the login ----------

if not settings.is_setup_done():
    settings_screen(first_run=True)
    st.stop()


# ---------- Login (password checked against the hash in Credential Manager) ----------

def check_login():
    if st.session_state.get("logged_in"):
        return True

    st.title("Browsbot login")
    username = st.text_input("Username", key="login_user")
    password = st.text_input("Password", type="password", key="login_pass")

    if st.button("Log in", type="primary", key="login_btn"):
        if settings.check_user(username) and settings.check_password(password):
            st.session_state["logged_in"] = True
            st.rerun()
        else:
            time.sleep(2)  # slow down password guessing
            st.error("Wrong username or password")
    return False


if not check_login():
    st.stop()  # nothing below this line runs until you log in

with st.sidebar:
    if st.button("Log out", key="logout_btn"):
        st.session_state.clear()
        st.rerun()


# ---------- Helpers ----------

def show_error(error):
    first_line = (str(error).splitlines() or [""])[0]
    st.error(f"{error.__class__.__name__}: {first_line[:300]}")


def get_page(url, render="auto"):
    if render == "fast":
        title, text = scraper.scrape(url)
        return title, text, "fast (requests)"
    if render == "browser":
        title, text = browser.browser_scrape(url)
        return title, text, "browser (Playwright)"
    return browser.smart_scrape(url)


# ---------- Sidebar ----------

with st.sidebar:
    st.title("Browsbot")
    st.caption("Scrape, search and crawl any website with AI")
    st.write("AI brains (tried in order):")
    if BRAINS:
        for number, name in enumerate(BRAINS, start=1):
            st.caption(f"{number}. {name}")
    else:
        st.write("❌ no AI key in .env")
    st.divider()
    st.caption("Built with Python, LangChain, Groq, Gemini, Playwright and Streamlit")


tab_scrape, tab_ask, tab_extract, tab_search, tab_map, tab_crawl, tab_actions, tab_settings = st.tabs(
    ["Scrape", "Ask", "Extract", "Search", "Map", "Crawl", "Actions", "Settings"]
)


# ---------- Scrape ----------

with tab_scrape:
    st.subheader("Scrape a page into clean Markdown")
    url = st.text_input("URL", "https://quotes.toscrape.com/js/", key="scrape_url")
    render = st.radio("Method", ["auto", "fast", "browser"], horizontal=True, key="scrape_render",
                      help="auto = fast first, browser only if needed")

    if st.button("Scrape", type="primary", key="scrape_btn"):
        with st.spinner("Scraping ..."):
            try:
                st.session_state["scrape_result"] = get_page(url, render)
            except Exception as error:
                show_error(error)

    if "scrape_result" in st.session_state:
        title, text, method = st.session_state["scrape_result"]
        st.success(f"{title}  ·  {len(text):,} characters  ·  {method}")
        view_preview, view_raw = st.tabs(["Preview", "Markdown"])
        with view_preview:
            st.markdown(text)
        with view_raw:
            st.code(text, language="markdown")
        st.download_button("Download .md", text, file_name="page.md", key="scrape_dl")


# ---------- Ask ----------

with tab_ask:
    st.subheader("Ask questions about a page")
    url = st.text_input("URL", "https://en.wikipedia.org/wiki/Web_scraping", key="ask_url")
    question = st.text_input("Question", "What is web scraping in one sentence?", key="ask_q")

    if st.button("Ask", type="primary", key="ask_btn", disabled=not HAS_GEMINI):
        with st.spinner("Reading the page and thinking ..."):
            try:
                pages = st.session_state.setdefault("ask_pages", {})
                if url not in pages:                      # scrape each URL only once
                    pages[url] = browser.smart_scrape(url)
                title, content, method = pages[url]

                reply = (ask_tool.prompt | get_llm()).invoke({
                    "title": title,
                    "url": url,
                    "content": content[:ask_tool.MAX_CHARS],
                    "question": question,
                })
                st.session_state.setdefault("ask_history", []).insert(0, (question, reply.text, title))
            except Exception as error:
                show_error(error)

    for q, a, page_title in st.session_state.get("ask_history", []):
        with st.chat_message("user"):
            st.write(q)
        with st.chat_message("assistant"):
            st.markdown(a)
            st.caption(f"Source: {page_title}")


# ---------- Extract ----------

with tab_extract:
    st.subheader("Extract fields as a table / JSON")
    url = st.text_input("URL", "https://books.toscrape.com", key="ex_url")
    fields = st.text_input("Fields (comma separated)", "title, price, availability", key="ex_fields")

    if st.button("Extract", type="primary", key="ex_btn", disabled=not HAS_GEMINI):
        with st.spinner("The AI is extracting (can take a minute) ..."):
            try:
                names = extract_tool.clean_field_names(fields)
                st.session_state["extract_result"] = extract_tool.extract(url, names)
            except Exception as error:
                show_error(error)

    if "extract_result" in st.session_state:
        data = st.session_state["extract_result"]
        items = data.get("items", [])
        st.success(f"Found {len(items)} item(s)")
        table = pd.DataFrame(items)
        st.dataframe(table)
        col1, col2 = st.columns(2)
        col1.download_button("Download JSON", json.dumps(data, indent=2, ensure_ascii=False),
                             file_name="extract.json", mime="application/json", key="ex_json")
        col2.download_button("Download CSV (Excel)", table.to_csv(index=False),
                             file_name="extract.csv", mime="text/csv", key="ex_csv")


# ---------- Search ----------

with tab_search:
    st.subheader("Search the web and answer with sources")
    query = st.text_input("Search for", "What is LangChain used for", key="se_q")
    how_many = st.slider("Number of results", 3, 10, 5, key="se_n")
    want_answer = st.checkbox("Write an AI answer", value=HAS_GEMINI,
                              disabled=not HAS_GEMINI, key="se_ai")

    if st.button("Search", type="primary", key="se_btn"):
        with st.spinner("Searching and reading pages ..."):
            try:
                pages = search_tool.search_and_scrape(query, how_many)
                answer = search_tool.answer(query, pages) if (want_answer and pages) else None
                st.session_state["search_result"] = (answer, pages)
            except Exception as error:
                show_error(error)

    if "search_result" in st.session_state:
        answer, pages = st.session_state["search_result"]
        if answer:
            st.markdown("### Answer")
            st.markdown(answer)
        st.markdown("### Sources")
        for page in pages:
            st.markdown(f"**[{page['number']}]** [{page['title']}]({page['url']})")
            with st.expander("Show page text"):
                st.markdown(page["content"][:3000])


# ---------- Map ----------

with tab_map:
    st.subheader("List every page URL on a website")
    url = st.text_input("Website", "https://books.toscrape.com", key="map_url")
    word = st.text_input("Only URLs containing (optional)", "", key="map_filter")

    if st.button("Map", type="primary", key="map_btn"):
        with st.spinner("Finding pages ..."):
            try:
                st.session_state["map_result"] = mapper.map_site(url, word or None)
            except Exception as error:
                show_error(error)

    if "map_result" in st.session_state:
        links, source = st.session_state["map_result"]
        st.success(f"Found {len(links)} URLs (source: {source})")
        st.dataframe(pd.DataFrame({"url": links}))
        st.download_button("Download list (.txt)", "\n".join(links), file_name="map.txt", key="map_dl")


# ---------- Crawl ----------

with tab_crawl:
    st.subheader("Crawl a website into Markdown pages")
    url = st.text_input("Website", "https://books.toscrape.com", key="crawl_url")
    max_pages = st.slider("Max pages", 1, 50, 10, key="crawl_max")
    include = st.text_input("Only URLs containing (optional)", "", key="crawl_inc")

    if st.button("Crawl", type="primary", key="crawl_btn"):
        with st.spinner("Crawling (about 1 second per page) ..."):
            try:
                saved, out_dir = crawler.crawl(url, max_pages, include or None)
                st.session_state["crawl_result"] = [
                    {**page, "markdown": (out_dir / page["file"]).read_text(encoding="utf-8")}
                    for page in saved
                ]
            except Exception as error:
                show_error(error)

    if "crawl_result" in st.session_state:
        pages = st.session_state["crawl_result"]
        total = sum(p["characters"] for p in pages)
        st.success(f"Crawled {len(pages)} pages ({total:,} characters)")
        st.dataframe(pd.DataFrame([{k: p[k] for k in ("title", "url", "characters")} for p in pages]))
        combined = "\n\n---\n\n".join(p["markdown"] for p in pages)
        st.download_button("Download all pages (.md)", combined, file_name="crawl.md", key="crawl_dl")
        for page in pages:
            with st.expander(page["title"]):
                st.markdown(page["markdown"][:3000])


# ---------- Actions ----------

with tab_actions:
    st.subheader("Click, type, scroll, then scrape")
    url = st.text_input("URL", "https://quotes.toscrape.com/js/", key="act_url")
    steps = st.text_area(
        "Actions (separated by ;)", "click:li.next a; wait:1; screenshot", key="act_steps",
        help="wait:2  ·  click:text=Next  ·  type:input[name=q]|hello  ·  press:Enter  ·  scroll:3  ·  screenshot",
    )

    if st.button("Run actions", type="primary", key="act_btn"):
        with st.spinner("Opening the browser and doing the actions ..."):
            try:
                st.session_state["actions_result"] = actions_tool.scrape_with_actions(url, steps)
            except Exception as error:
                show_error(error)

    if "actions_result" in st.session_state:
        title, text, final_url, shots = st.session_state["actions_result"]
        st.success(f"Final URL: {final_url}  ·  {len(text):,} characters")
        for shot in shots:
            st.image(str(shot), caption=str(shot))
        with st.expander("Page text"):
            st.markdown(text)


# ---------- Settings (Phase 2) ----------

with tab_settings:
    settings_screen(first_run=False)
