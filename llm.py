# llm.py - Browsbot Phase 1: one shared AI "brain" with automatic switching
#
# Order (change it in .env with LLM_ORDER=groq,gemini,cerebras):
#   1. Groq   - openai/gpt-oss-120b, then openai/gpt-oss-20b
#   2. Gemini - gemini-4-hydrogen
#   3. Cerebras (only if CEREBRAS_API_KEY is in .env)
# Providers without a key in .env are skipped automatically.
# If one model fails (daily limit reached, server busy, error), the next one answers.

import os

import settings  # Phase 2: keys come from Windows Credential Manager (then .env)

settings.load_into_env()

DEFAULT_ORDER = "groq,gemini,cerebras"
GROQ_MODELS = [m.strip() for m in os.getenv(
    "GROQ_MODELS", "openai/gpt-oss-120b,openai/gpt-oss-20b").split(",") if m.strip()]
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
CEREBRAS_MODEL = os.getenv("CEREBRAS_MODEL", "gpt-oss-120b")


def _models_for(provider):
    # Return [(name, chat_model), ...] for one provider, or [] if it has no key
    models = []

    if provider == "groq" and os.getenv("GROQ_API_KEY"):
        from langchain_groq import ChatGroq
        for name in GROQ_MODELS:
            models.append((f"groq:{name}", ChatGroq(model=name, max_retries=1)))

    elif provider == "gemini" and os.getenv("GOOGLE_API_KEY"):
        from langchain_google_genai import ChatGoogleGenerativeAI
        models.append((f"gemini:{GEMINI_MODEL}",
                       ChatGoogleGenerativeAI(model=GEMINI_MODEL, thinking_level="low", max_retries=1)))

    elif provider == "cerebras" and os.getenv("CEREBRAS_API_KEY"):
        try:
            from langchain_cerebras import ChatCerebras
        except ImportError:
            return []  # library not installed: skip Cerebras
        models.append((f"cerebras:{CEREBRAS_MODEL}", ChatCerebras(model=CEREBRAS_MODEL, max_retries=1)))

    return models


def available_models():
    order = [p.strip().lower() for p in os.getenv("LLM_ORDER", DEFAULT_ORDER).split(",") if p.strip()]
    models = []
    for provider in order:
        models += _models_for(provider)
    return models


def provider_names():
    # e.g. ['groq:openai/gpt-oss-120b', 'groq:openai/gpt-oss-20b', 'gemini:gemini-4-hydrogen']
    return [name for name, _ in available_models()]


def get_llm(schema=None):
    """The brain every Browsbot feature uses.
    schema=None  -> normal answers (Ask, Search)
    schema=Model -> fills that exact template (Extract)
    If the first model fails, the next one in the list is tried automatically."""
    models = available_models()
    if not models:
        raise RuntimeError("No AI key found. Add GROQ_API_KEY, GOOGLE_API_KEY or CEREBRAS_API_KEY to .env")

    brains = [model.with_structured_output(schema) if schema else model for _, model in models]
    first, backups = brains[0], brains[1:]
    return first.with_fallbacks(backups) if backups else first