# browsbot.spec - Browsbot Phase 5, Steps A3-A4: recipe for building Browsbot.exe (PyInstaller)
#
# SAFETY: only the files named in APP_FILES are packed. Keys (Windows Credential Manager),
# .env files, logs, backups, results and Documents\Browsbot are NEVER included.

from PyInstaller.utils.hooks import collect_all, collect_data_files, copy_metadata

APP_FILES = [
    "actions.py", "api.py", "app.py", "ask.py", "batch.py", "browser.py", "browsbot_main.py",
    "claude_connect.py", "crawler.py", "extract.py", "launcher.py", "llm.py", "mapper.py",
    "mcp_server.py", "paths.py", "safety.py", "scraper.py", "search.py", "settings.py",
]

datas = [(name, ".") for name in APP_FILES]          # app.py must exist as a file for the web app
datas += [("browsbot.ico", "."), ("browsbot.png", "."), (".streamlit/config.toml", ".streamlit")]
binaries = []
hiddenimports = [name[:-3] for name in APP_FILES] + [
    "langchain_groq", "langchain_google_genai",        # the AI brains (loaded only when needed)
    "keyring.backends.Windows", "win32ctypes.pywin32.win32cred",
    "pystray._win32", "uvicorn.logging", "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto", "uvicorn.protocols.websockets.auto", "uvicorn.lifespan.on",
]

# Libraries that carry extra files (web pages, drivers, metadata) PyInstaller can't find alone
for package in ["streamlit", "playwright", "langchain_core", "langchain_groq",
                "langchain_google_genai", "ddgs", "primp", "mcp", "keyring", "win32ctypes",
                "altair"]:
    try:
        d, b, h = collect_all(package, on_error="ignore")
    except Exception as error:  # a library that can't be fully scanned: take its files + metadata only
        print(f"[Browsbot] {package}: full scan failed ({error}); packing its files only")
        d, b, h = [], [], [package]
        try:
            d = collect_data_files(package) + copy_metadata(package)
        except Exception as error2:
            print(f"[Browsbot] {package}: skipped ({error2})")
    datas += d
    binaries += b
    hiddenimports += h

# Browser tab: show "Browsbot" and the robot icon from the first second (instead of "Streamlit")
import os
import re
import streamlit
from PIL import Image
STATIC = os.path.join(os.path.dirname(streamlit.__file__), "static")
BRAND_DIR = os.path.join(workpath, "brand")
os.makedirs(BRAND_DIR, exist_ok=True)
with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as page:
    html = re.sub(r"<title>.*?</title>", "<title>Browsbot</title>", page.read())
with open(os.path.join(BRAND_DIR, "index.html"), "w", encoding="utf-8") as page:
    page.write(html)
Image.open("browsbot.png").convert("RGBA").resize((64, 64)).save(os.path.join(BRAND_DIR, "favicon.png"))
datas = [entry for entry in datas
         if not (os.path.basename(entry[0]) in ("index.html", "favicon.png")
                 and os.path.normpath(entry[1]) == os.path.normpath("streamlit/static"))]
datas += [(os.path.join(BRAND_DIR, "index.html"), "streamlit/static"),
          (os.path.join(BRAND_DIR, "favicon.png"), "streamlit/static")]

# Phase 5 size cut: NO Chromium inside Browsbot - it uses the Edge/Chrome already on the PC.
# (The venv may still hold a downloaded Chromium from Step A4; make sure it is never packed.)
SKIP = (".local-browsers", "pydeck")
datas = [entry for entry in datas if not any(part in entry[0] or part in entry[1] for part in SKIP)]
binaries = [entry for entry in binaries if not any(part in entry[0] or part in entry[1] for part in SKIP)]

a = Analysis(
    ["browsbot_main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest", "IPython", "matplotlib", "notebook", "pydeck"],  # pydeck = map charts (unused)
    noarchive=False,
    module_collection_mode={"ddgs": "py"},  # Search fix: ddgs finds its engines as real files
)
# PyInstaller's own Playwright hook may still add the Chromium download from Step A4: remove it here
a.datas = [entry for entry in a.datas if not any(part in entry[0] for part in SKIP)]
a.binaries = [entry for entry in a.binaries if not any(part in entry[0] for part in SKIP)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Browsbot",
    icon="browsbot.ico",
    version="version_info.txt",
    console=False,      # no black window
    upx=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="Browsbot", upx=False)
