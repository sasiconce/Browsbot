# settings.py - Browsbot Phase 2: save and read settings securely
#
# Where settings live:
#   1. Windows Credential Manager (encrypted for your Windows user)   <- preferred
#   2. the .env file                                                   <- fallback (old setup)
#
# The web app login password is NEVER saved as readable text.
# Only a scrambled "hash" is stored, which can check a password but not reveal it.

import hashlib
import hmac
import os
import secrets

import keyring
from dotenv import load_dotenv
from keyring.errors import PasswordDeleteError

SERVICE = "Browsbot"   # the name you will see in Windows Credential Manager

AI_KEYS = {
    "GROQ_API_KEY": "Groq API key",
    "GOOGLE_API_KEY": "Gemini API key",
    "CEREBRAS_API_KEY": "Cerebras API key",
}
OTHER_SETTINGS = ["BROWSBOT_API_KEY", "BROWSBOT_APP_USER", "BROWSBOT_APP_PASSWORD_HASH"]
ALL_SETTINGS = list(AI_KEYS) + OTHER_SETTINGS


# ---------- Basic save / read / remove ----------

def stored_in_vault(name):
    try:
        return bool(keyring.get_password(SERVICE, name))
    except Exception:
        return False


def get(name):
    """Credential Manager first, then .env / environment."""
    try:
        value = keyring.get_password(SERVICE, name)
    except Exception:
        value = None
    return value or os.getenv(name) or ""


def save(name, value):
    value = (value or "").strip()
    if value:
        keyring.set_password(SERVICE, name, value)
    else:
        remove(name)


def remove(name):
    try:
        keyring.delete_password(SERVICE, name)
    except PasswordDeleteError:
        pass  # it was not saved: nothing to remove


# ---------- Login password (stored only as a hash) ----------

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def check_user(username):
    right = get("BROWSBOT_APP_USER")
    return bool(right) and hmac.compare_digest(username.encode(), right.encode())


def check_password(password):
    stored = get("BROWSBOT_APP_PASSWORD_HASH")
    if stored.startswith("scrypt$"):
        _, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
        return hmac.compare_digest(digest.hex(), digest_hex)
    # Old setup (before Phase 2): plain password in .env
    legacy = os.getenv("BROWSBOT_APP_PASSWORD", "")
    return bool(legacy) and hmac.compare_digest(password.encode(), legacy.encode())


def set_login(username, password):
    save("BROWSBOT_APP_USER", username)
    save("BROWSBOT_APP_PASSWORD_HASH", hash_password(password))


# ---------- Browsbot API key ----------

def generate_browsbot_key():
    key = "bb-" + secrets.token_urlsafe(24)
    save("BROWSBOT_API_KEY", key)
    return key


# ---------- Status checks ----------

def has_ai_key():
    return any(get(name) for name in AI_KEYS)


def has_login():
    has_password = get("BROWSBOT_APP_PASSWORD_HASH") or os.getenv("BROWSBOT_APP_PASSWORD")
    return bool(get("BROWSBOT_APP_USER")) and bool(has_password)


def is_setup_done():
    return has_ai_key() and has_login()


def status():
    load_dotenv()
    result = {}
    for name in ALL_SETTINGS:
        if stored_in_vault(name):
            result[name] = "Credential Manager"
        elif os.getenv(name):
            result[name] = ".env"
        else:
            result[name] = "not set"
    if os.getenv("BROWSBOT_APP_PASSWORD") and result["BROWSBOT_APP_PASSWORD_HASH"] == "not set":
        result["BROWSBOT_APP_PASSWORD_HASH"] = ".env (plain password, old setup)"
    return result


# ---------- Used by the rest of Browsbot ----------

def load_into_env():
    """Put saved keys into this program's environment, so every Browsbot part
    (and the Groq / Gemini libraries) can use them. Credential Manager wins over .env."""
    load_dotenv()
    for name in list(AI_KEYS) + ["BROWSBOT_API_KEY", "BROWSBOT_APP_USER"]:
        value = get(name)
        if value:
            os.environ[name] = value


def import_from_env():
    """One-time move: copy settings from .env into Credential Manager."""
    load_dotenv()
    moved = []
    for name in list(AI_KEYS) + ["BROWSBOT_API_KEY", "BROWSBOT_APP_USER"]:
        value = os.getenv(name)
        if value and not stored_in_vault(name):
            save(name, value)
            moved.append(name)
    password = os.getenv("BROWSBOT_APP_PASSWORD")
    if password and not stored_in_vault("BROWSBOT_APP_PASSWORD_HASH"):
        save("BROWSBOT_APP_PASSWORD_HASH", hash_password(password))
        moved.append("BROWSBOT_APP_PASSWORD (saved as a hash)")
    return moved


if __name__ == "__main__":
    # Show where each setting lives (never shows the values)
    for name, where in status().items():
        print(f"{name:28} {where}")
