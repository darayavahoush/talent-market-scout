import os
import sys

from dotenv import load_dotenv

PROVIDER_KEYS = {
    "anthropic": ["ANTHROPIC_API_KEY"],
    "openai": ["OPENAI_API_KEY"],
    "google_genai": ["GOOGLE_API_KEY"],
    "azure_openai": ["AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT"],
}


def check():
    load_dotenv()
    model = os.getenv("LLM_MODEL", "anthropic:claude-haiku-5-5")
    need = PROVIDER_KEYS.get(model.split(":")[0], []) + ["ADZUNA_APP_ID", "ADZUNA_APP_KEY"]
    missing = [k for k in need if not os.getenv(k)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)}")
