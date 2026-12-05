# Browsbot

<p align="center"><img src="browsbot.png" width="120" alt="Browsbot robot icon"></p>

**Scrape, search and crawl any website with AI – on your own Windows PC.**

Browsbot turns websites into clean Markdown and structured data, answers questions about them with sources, and plugs into **Claude Desktop** as a set of tools. It runs locally: no cloud account, no subscription, and the developer receives none of your data.

![Browsbot search with AI answer and sources](docs/browsbot_search.png)

## Features

| Feature | What it does |
|---|---|
| **Scrape** | Turn any web page into clean Markdown (menus, ads and clutter removed) |
| **Search** | Search the web, open the top results, get an AI answer with numbered sources |
| **Ask** | Ask a question about one page; the answer uses only that page |
| **Extract** | List the fields you want (name, price, rating…) and get JSON back |
| **Map** | Find every page of a site from its sitemap and links |
| **Crawl** | Read a section of a site into Markdown files, page by page |
| **Actions** | Click, type, scroll, wait and take screenshots, then scrape the result |
| **Batch** | Read a long list of links at once |

- JavaScript-heavy pages are rendered with the **Microsoft Edge** (or Google Chrome) already on your PC.
- **Your AI, your choice:** use your own Groq, Google Gemini or Cerebras key (free tiers available). If one runs out, Browsbot switches to the next automatically. Scrape, Map, Crawl and Actions work with no AI key at all.
- **Add to Claude:** one click lets Claude Desktop use Browsbot's tools (MCP).
- **Local REST API** on `http://127.0.0.1:8000` (docs at `/docs`) for your own scripts.

## Download

- **Microsoft Store:** coming soon (in certification).
- **Direct download:** get `Browsbot-1.0.0-windows-x64.zip` from [Releases](../../releases), unzip it anywhere, and run `Browsbot.exe`.
  Keep `Browsbot.exe` and the `_internal` folder together. Windows may show *"Windows protected your PC"* because the zip build is not code-signed – click **More info → Run anyway**.

**Requirements:** Windows 10 (1809+) or Windows 11, 64-bit · internet · Microsoft Edge or Google Chrome · optional: an AI key, Claude Desktop.

## Quick start

1. Open **Browsbot** and click **Start server** – your browser opens `http://127.0.0.1:8501`.
2. On the first-run screen, add at least one AI key (optional), click **Generate Browsbot key**, and create your web app login.
3. Use the tabs: Scrape, Ask, Extract, Search, Map, Crawl, Actions.
4. Optional: quit Claude Desktop, click **Add to Claude**, reopen Claude and ask *"Use Browsbot to scrape quotes.toscrape.com"*.

Forgot your login? Click **Reset login** in the Browsbot window – your keys are kept.

## Privacy and security

- Keys are stored in **Windows Credential Manager**, never in plain files; the login password only as a scrypt hash.
- The web app and API listen on **127.0.0.1 only** and are protected by your login / Browsbot key.
- Browsbot refuses local files and private network addresses (routers, other PCs).
- Results are saved in `Documents\Browsbot`; **Clear temporary files** removes them.
- Privacy policy: https://sasiconce.github.io/Browsbot/privacy.html

## Run from source

```powershell
git clone https://github.com/sasiconce/Browsbot.git
cd Browsbot
py -3.13 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python browsbot_main.py          # opens the Browsbot window
```

Other entry points: `python browsbot_main.py --webapp`, `--api`, `--mcp`.

### Build the app yourself

| Script | Output |
|---|---|
| `build_exe.bat` | `release\Browsbot\Browsbot.exe` (PyInstaller, no keys packed) |
| `make_msix.bat` | `release\Browsbot_1.0.0.0_x64.msix` (Microsoft Store package, needs the Windows SDK) |
| `test_msix.bat` | Installs the MSIX build locally for testing (needs Developer Mode) |
| `make_installer.bat` | `release\Browsbot-Setup-1.0.0.exe` (Inno Setup installer) |

## Built with

Python · LangChain · Groq · Google Gemini · Playwright · FastAPI · Streamlit · MCP · PyInstaller

## Responsible use

Please follow each website's terms of use and `robots.txt`. Browsbot's crawler reads `robots.txt`.

## License

[MIT](LICENSE) © 2026 Sasikumar Rajendran
