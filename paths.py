# paths.py - Browsbot Phase 5: where Browsbot saves its files
#
# Program files stay where Browsbot is installed (read-only in a Store install).
# Everything Browsbot CREATES goes to  Documents\Browsbot  so you can find it easily:
#   logs\           launcher, web app and API logs
#   screenshots\    Actions screenshots
#   crawl_output\   Crawl pages
#   batch_output\   Batch pages
#   results\        map.txt, output.json, search_results.json
#   build\          Browsbot.mcpb (Claude extension file)

import os
from pathlib import Path


def _documents_folder():
    # The real Documents folder (works even when OneDrive moves it)
    try:
        import ctypes
        from ctypes import wintypes
        buffer = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer)  # 5 = My Documents
        if buffer.value:
            return Path(buffer.value)
    except Exception:
        pass
    return Path.home() / "Documents"


DATA_DIR = Path(os.getenv("BROWSBOT_DATA_DIR") or (_documents_folder() / "Browsbot"))
LOG_DIR = DATA_DIR / "logs"
SCREENSHOT_DIR = DATA_DIR / "screenshots"
CRAWL_DIR = DATA_DIR / "crawl_output"
BATCH_DIR = DATA_DIR / "batch_output"
RESULTS_DIR = DATA_DIR / "results"
BUILD_DIR = DATA_DIR / "build"

TEMP_DIRS = [LOG_DIR, SCREENSHOT_DIR, CRAWL_DIR, BATCH_DIR, RESULTS_DIR, BUILD_DIR]

for _folder in [DATA_DIR] + TEMP_DIRS:
    _folder.mkdir(parents=True, exist_ok=True)
