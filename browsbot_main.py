# browsbot_main.py - Browsbot Phase 5, Step A2: ONE starting point for the whole app
#
# Browsbot.exe (or: python browsbot_main.py) decides which part to run:
#   (nothing)   the launcher window + tray icon
#   --webapp    the web app   (http://127.0.0.1:8501)
#   --api       the API       (http://127.0.0.1:8000)
#   --mcp       the Claude Desktop connection (MCP tools)
#   --cleanup   (uninstaller) remove from Claude; add --forget to also delete keys + login
#
# The launcher and "Add to Claude" start the other parts through this same file,
# so after Step A3 everything runs as Browsbot.exe.

import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True when running as Browsbot.exe

# Where Browsbot's program files are (inside the exe bundle, or the browsbot folder)
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

APP_PORT = 8501
API_PORT = 8000
ROLES = ("webapp", "api", "mcp")


def role_command(role):
    """The command that starts one part of Browsbot (used by the launcher and Add to Claude)."""
    if FROZEN:
        exe = sys.executable
        if "\\windowsapps\\" in exe.lower():
            # Store (MSIX) version: start parts through the "browsbot.exe" alias (Claude cannot run files inside WindowsApps)
            alias = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WindowsApps", "browsbot.exe")
            if os.path.exists(alias):
                exe = alias
        return [exe, f"--{role}"]
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe":  # servers use python.exe (no window is shown anyway)
        python = python.with_name("python.exe")
    return [str(python), str(APP_DIR / "browsbot_main.py"), f"--{role}"]


def run_launcher():
    import launcher
    launcher.Launcher().run()


def run_webapp():
    from streamlit.web import cli as streamlit_cli
    sys.argv = ["streamlit", "run", str(APP_DIR / "app.py"),
                "--server.port", str(APP_PORT), "--server.address", "127.0.0.1",
                "--server.headless", "true", "--browser.gatherUsageStats", "false",
                "--global.developmentMode", "false",
                "--client.toolbarMode", "minimal"]  # hide Deploy and the developer menu
    sys.exit(streamlit_cli.main())


def run_api():
    import uvicorn
    from api import app
    uvicorn.run(app, host="127.0.0.1", port=API_PORT)


def run_mcp():
    import mcp_server
    mcp_server.mcp.run()  # stdio: Claude Desktop talks to this process directly


def fix_streams(role):
    """Browsbot.exe has no console window, so Python may start without stdin/stdout/stderr.
    Reconnect them to the pipes we were given (Claude uses these for --mcp), else to a log file."""
    for fd, name, mode in ((0, "stdin", "r"), (1, "stdout", "w"), (2, "stderr", "w")):
        if getattr(sys, name) is not None:
            continue
        try:
            setattr(sys, name, open(fd, mode, encoding="utf-8", closefd=False))
        except OSError:
            if name == "stdin":
                setattr(sys, name, open(os.devnull, "r", encoding="utf-8"))
            else:
                from paths import LOG_DIR
                setattr(sys, name, open(LOG_DIR / f"{role}.log", "a", encoding="utf-8"))


def run_cleanup(forget):
    # Used by the uninstaller: take Browsbot out of Claude Desktop, and (if asked) forget keys + login
    try:
        import claude_connect
        if claude_connect.is_added():
            claude_connect.remove_from_claude()
    except Exception:
        pass
    if forget:
        import settings
        for name in list(settings.AI_KEYS) + list(settings.OTHER_SETTINGS):
            try:
                settings.remove(name)
            except Exception:
                pass


def main():
    os.chdir(APP_DIR)
    if str(APP_DIR) not in sys.path:
        sys.path.insert(0, str(APP_DIR))

    args = [a.lower() for a in sys.argv[1:]]
    if "--cleanup" in args:  # uninstaller only
        fix_streams("cleanup")
        run_cleanup(forget="--forget" in args)
        return
    role = next((r for r in ROLES if f"--{r}" in args), "launcher")
    fix_streams(role)
    {"launcher": run_launcher, "webapp": run_webapp, "api": run_api, "mcp": run_mcp}[role]()


if __name__ == "__main__":
    main()
