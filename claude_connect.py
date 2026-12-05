# claude_connect.py - Browsbot: add Browsbot to Claude Desktop with one click
#
# What it does when you click "Add to Claude" in the launcher:
#   1. finds Claude Desktop's settings file (claude_desktop_config.json)
#   2. saves a backup copy next to it
#   3. adds (or updates) only the "browsbot" entry under "mcpServers"
#   Everything else in Claude's settings is left exactly as it was.

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
SERVER_NAME = "browsbot"
CONFIG_NAME = "claude_desktop_config.json"


def config_candidates():
    appdata = Path(os.environ.get("APPDATA", ""))
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    paths = [appdata / "Claude" / CONFIG_NAME]                                    # normal install
    paths += sorted(local.glob(f"Claude-Data/*/{CONFIG_NAME}"))                     # newer installs
    paths += sorted(local.glob(f"Packages/Claude_*/LocalCache/Roaming/Claude/{CONFIG_NAME}"))  # Store install
    return paths


def find_configs():
    existing = [p for p in config_candidates() if p.is_file()]
    if existing:
        return existing
    # Claude is installed but has no settings file yet: create it in Claude's folder
    return [p for p in config_candidates() if p.parent.is_dir()][:1]


def claude_is_running():
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq claude.exe", "/NH"],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return "claude.exe" in result.stdout.lower()
    except Exception:
        return False


def server_entry():
    # Claude starts Browsbot's tools through browsbot_main.py (later: Browsbot.exe --mcp)
    from browsbot_main import role_command
    command = role_command("mcp")
    return {"command": command[0], "args": command[1:]}


def _update(change):
    configs = find_configs()
    if not configs:
        raise RuntimeError("Claude Desktop's settings were not found.\n"
                           "Install Claude Desktop and open it once, then try again.")
    changed = []
    for path in configs:
        data = {}
        if path.is_file() and path.stat().st_size:
            data = json.loads(path.read_text(encoding="utf-8-sig"))  # a broken file stops here: nothing is changed
            stamp = time.strftime("%Y%m%d-%H%M%S")
            shutil.copy2(path, path.with_name(f"claude_desktop_config.backup-{stamp}.json"))
        change(data)
        temp = path.with_name(CONFIG_NAME + ".tmp")
        temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)  # swap in the new file in one step
        changed.append(path)
    return changed


def add_to_claude():
    return _update(lambda data: data.setdefault("mcpServers", {}).__setitem__(SERVER_NAME, server_entry()))


def remove_from_claude():
    return _update(lambda data: data.get("mcpServers", {}).pop(SERVER_NAME, None))


def is_added():
    for path in find_configs():
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if SERVER_NAME in data.get("mcpServers", {}):
                return True
        except Exception:
            pass
    return False


if __name__ == "__main__":
    for p in find_configs():
        print("Claude settings file:", p)
    print("Browsbot added:", is_added())
    print("Claude Desktop running:", claude_is_running())
