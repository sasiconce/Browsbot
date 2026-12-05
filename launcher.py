# launcher.py - Browsbot Phase 3: launcher window + tray icon (no PowerShell needed)
#
#   [Start server]  runs the web app (port 8501) and the API (port 8000) in the background
#   [Stop server]   stops them
#   [Open Browsbot] opens http://127.0.0.1:8501 in your browser
#   Closing the window hides it to the tray icon (near the clock). Use Quit there to exit.

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox

import pystray
from PIL import Image, ImageDraw, ImageTk

from browsbot_main import APP_DIR, APP_PORT, API_PORT, role_command  # Phase 5: one starting point
os.chdir(APP_DIR)  # always work from the browsbot folder

from paths import DATA_DIR, LOG_DIR, TEMP_DIRS  # Phase 5: files live in Documents\Browsbot

APP_URL = f"http://127.0.0.1:{APP_PORT}"

NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# Both servers are started through browsbot_main.py (later: Browsbot.exe --webapp / --api)
SERVICES = {
    "Web app": {"port": APP_PORT, "command": role_command("webapp"), "log": "webapp.log"},
    "API": {"port": API_PORT, "command": role_command("api"), "log": "api.log"},
}


# Temporary files Browsbot creates while you use it (all inside Documents\Browsbot)


def temp_items():
    """List every temporary file, with the total size, without deleting anything."""
    files = []
    for path in TEMP_DIRS:
        if path.is_dir():
            files += [f for f in path.rglob("*") if f.is_file()]
    total = sum(f.stat().st_size for f in files)
    return files, total


def readable_size(size):
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1024


def port_in_use(port):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def make_icon_image(size=64):
    # The Browsbot robot icon (browsbot.png), with the old red "B" as a backup
    try:
        return Image.open(APP_DIR / "browsbot.png").convert("RGBA").resize((size, size), Image.LANCZOS)
    except Exception:
        image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((2, 2, size - 2, size - 2), fill="#d0414f")
        draw.text((size // 2, size // 2), "B", fill="white", anchor="mm")
        return image


class Launcher:
    def __init__(self):
        self.processes = {}   # service name -> running process we started
        self.log_files = {}

        # ----- Window -----
        self.root = tk.Tk()
        self.root.title("Browsbot")
        self.root.geometry("380x335")
        self.root.resizable(False, False)
        self.window_icon = ImageTk.PhotoImage(make_icon_image())
        self.root.iconphoto(True, self.window_icon)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        tk.Label(self.root, text="Browsbot", font=("Segoe UI", 16, "bold")).pack(pady=(12, 2))
        tk.Label(self.root, text="Scrape, search and crawl any website with AI",
                 font=("Segoe UI", 9), fg="gray").pack()

        status_frame = tk.Frame(self.root)
        status_frame.pack(pady=10)
        self.status_labels = {}
        for name in SERVICES:
            row = tk.Frame(status_frame)
            row.pack(anchor="w")
            dot = tk.Label(row, text="●", font=("Segoe UI", 12), fg="gray")
            dot.pack(side="left")
            text = tk.Label(row, text=f"{name}: checking...", font=("Segoe UI", 10))
            text.pack(side="left", padx=4)
            self.status_labels[name] = (dot, text)

        buttons = tk.Frame(self.root)
        buttons.pack(pady=4)
        self.start_button = tk.Button(buttons, text="Start server", width=14, command=self.start_servers)
        self.start_button.grid(row=0, column=0, padx=4, pady=3)
        self.stop_button = tk.Button(buttons, text="Stop server", width=14, command=self.stop_servers)
        self.stop_button.grid(row=0, column=1, padx=4, pady=3)
        tk.Button(buttons, text="Open Browsbot", width=14, command=self.open_browsbot).grid(row=1, column=0, padx=4, pady=3)
        tk.Button(buttons, text="Open files", width=14, command=lambda: os.startfile(DATA_DIR)).grid(row=1, column=1, padx=4, pady=3)
        tk.Button(buttons, text="Clear temporary files", width=30,
                  command=self.clear_temp_files).grid(row=2, column=0, columnspan=2, padx=4, pady=3)
        tk.Button(buttons, text="Add to Claude", width=14,
                  command=self.add_to_claude).grid(row=3, column=0, padx=4, pady=3)
        tk.Button(buttons, text="Reset login", width=14,
                  command=self.reset_login).grid(row=3, column=1, padx=4, pady=3)

        self.message = tk.Label(self.root, text="", font=("Segoe UI", 9), fg="gray")
        self.message.pack(pady=(6, 0))

        # ----- Tray icon -----
        menu = pystray.Menu(
            pystray.MenuItem("Open Browsbot", lambda: self.in_window(self.open_browsbot), default=True),
            pystray.MenuItem("Show window", lambda: self.in_window(self.show_window)),
            pystray.MenuItem("Start server", lambda: self.in_window(self.start_servers)),
            pystray.MenuItem("Stop server", lambda: self.in_window(self.stop_servers)),
            pystray.MenuItem("Clear temporary files", lambda: self.in_window(self.clear_temp_files)),
            pystray.MenuItem("Add to Claude", lambda: self.in_window(self.add_to_claude)),
            pystray.MenuItem("Reset login", lambda: self.in_window(self.reset_login)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self.in_window(self.quit)),
        )
        self.tray = pystray.Icon("Browsbot", make_icon_image(), "Browsbot", menu)
        self.tray.run_detached()

        self.refresh_status()

    # ---------- helpers ----------

    def in_window(self, action):
        # Tray clicks happen on another thread; run the action on the window's thread
        try:
            self.root.after(0, action)
        except RuntimeError:
            # The window has already closed: don't leave a "ghost" tray icon behind
            self.shutdown()

    def shutdown(self):
        # Stop everything and end Browsbot for sure (servers, tray icon, process)
        try:
            for process in self.processes.values():
                if process.poll() is None:
                    process.terminate()
        except Exception:
            pass
        try:
            self.tray.stop()
        except Exception:
            pass
        os._exit(0)

    def say(self, text):
        self.message.config(text=text)

    # ---------- status ----------

    def refresh_status(self):
        for name, service in SERVICES.items():
            dot, text = self.status_labels[name]
            ours = name in self.processes and self.processes[name].poll() is None
            if port_in_use(service["port"]):
                dot.config(fg="#2e9e4f")
                extra = "" if ours else " (started outside the launcher)"
                text.config(text=f"{name}: running on port {service['port']}{extra}")
            elif ours:
                dot.config(fg="#e0a400")
                text.config(text=f"{name}: starting...")
            else:
                dot.config(fg="gray")
                text.config(text=f"{name}: stopped")
        self.root.after(1500, self.refresh_status)

    # ---------- actions ----------

    def start_servers(self):
        started = []
        for name, service in SERVICES.items():
            if port_in_use(service["port"]):
                continue  # already running
            if name in self.processes and self.processes[name].poll() is None:
                continue
            log = open(LOG_DIR / service["log"], "w", encoding="utf-8")
            self.log_files[name] = log
            self.processes[name] = subprocess.Popen(
                service["command"], cwd=APP_DIR, stdout=log, stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW,
            )
            started.append(name)

        if started:
            self.say("Starting " + " and ".join(started) + " ... the browser opens when ready.")
            threading.Thread(target=self.open_when_ready, daemon=True).start()
        else:
            self.say("Already running.")

    def open_when_ready(self):
        for _ in range(60):  # wait up to 30 seconds
            if port_in_use(APP_PORT):
                time.sleep(1)
                self.in_window(lambda: self.say("Browsbot is running."))
                webbrowser.open(APP_URL)
                return
            time.sleep(0.5)
        self.in_window(lambda: self.say("The web app did not start. Click 'Open files' > logs to see why."))

    def stop_servers(self):
        stopped = []
        for name, process in list(self.processes.items()):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                stopped.append(name)
            self.processes.pop(name, None)
            log = self.log_files.pop(name, None)
            if log:
                log.close()

        outside = [name for name, s in SERVICES.items() if port_in_use(s["port"]) and name not in stopped]
        if outside:
            self.say("Stopped what the launcher started. Close other Browsbot windows yourself.")
        elif stopped:
            self.say("Server stopped.")
        else:
            self.say("Nothing was running.")

    def clear_temp_files(self):
        files, total = temp_items()
        if not files:
            self.say("No temporary files to clear.")
            return
        question = (f"Delete {len(files)} temporary files ({readable_size(total)})?\n\n"
                    "This removes logs, screenshots, crawl and batch pages, and saved "
                    "Map / Extract / Search results.\n\nYour settings, keys and backups are NOT touched.")
        self.show_window()
        if not messagebox.askyesno("Clear temporary files", question):
            return

        removed, skipped = 0, 0
        for f in files:
            try:
                f.unlink()
                removed += 1
            except OSError:
                skipped += 1  # e.g. a log file the running server is still writing to
        for path in TEMP_DIRS:  # tidy up empty sub-folders (keep the main folders)
            if path.is_dir():
                for sub in sorted(path.rglob("*"), reverse=True):
                    if sub.is_dir():
                        shutil.rmtree(sub, ignore_errors=True)

        message = f"Cleared {removed} files."
        if skipped:
            message += f" {skipped} in use were kept (stop the server to clear them)."
        self.say(message)

    def add_to_claude(self):
        # One click: add Browsbot to Claude Desktop's settings (a backup is saved first)
        import claude_connect

        if claude_connect.claude_is_running():
            messagebox.showwarning(
                "Add to Claude",
                "Please quit Claude Desktop first:\n"
                "right-click the Claude icon near the clock > Quit.\n\n"
                "Then click 'Add to Claude' again.")
            return

        already = claude_connect.is_added()
        question = ("Browsbot is already in Claude. Update it?" if already else
                    "Add Browsbot to Claude Desktop?\n\n"
                    "A backup of Claude's settings is saved first, and nothing else is changed.")
        if not messagebox.askyesno("Add to Claude", question):
            return

        try:
            claude_connect.add_to_claude()
        except Exception as error:
            messagebox.showerror("Add to Claude", f"Could not add Browsbot:\n{error}")
            return

        self.say("Browsbot was added to Claude. Open Claude Desktop.")
        messagebox.showinfo(
            "Add to Claude",
            "Done! Open Claude Desktop now.\n\n"
            "Browsbot's tools (scrape, search, map, crawl, actions, batch) will be available.\n"
            "You can check under Settings > Desktop app > Extensions > Local MCP servers.\n\n"
            "Tip: if you also installed the Browsbot extension (.mcpb), uninstall it "
            "so the tools are not listed twice.")

    def reset_login(self):
        # Forgot the web app password? Only someone at this PC can click this button.
        if not messagebox.askyesno(
                "Reset login",
                "Forgot your Browsbot username or password?\n\n"
                "This removes the web app login only. Your AI keys and Browsbot key are kept.\n"
                "Next time you open Browsbot you can create a new username and password.\n\n"
                "Reset the login now?"):
            return
        import settings
        settings.remove("BROWSBOT_APP_USER")
        settings.remove("BROWSBOT_APP_PASSWORD_HASH")
        messagebox.showinfo("Reset login", "Login reset.\n\nClick 'Open Browsbot' (or refresh the page with F5) "
                                           "to create a new username and password.")

    def open_browsbot(self):
        if port_in_use(APP_PORT):
            webbrowser.open(APP_URL)
        else:
            self.say("The server is not running. Click 'Start server' first.")
            self.show_window()

    def hide_to_tray(self):
        self.root.withdraw()
        try:
            self.tray.notify("Browsbot is still running here. Right-click for options.", "Browsbot")
        except Exception:
            pass

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def quit(self):
        running = any(p.poll() is None for p in self.processes.values())
        if running and not messagebox.askyesno("Quit Browsbot", "Stop the server and quit?"):
            return
        self.stop_servers()
        self.tray.stop()
        self.root.destroy()

    def run(self):
        try:
            self.root.mainloop()
        finally:
            self.shutdown()  # the window loop ended (Quit or anything else): exit cleanly


if __name__ == "__main__":
    Launcher().run()
