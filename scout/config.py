import os

from dotenv import load_dotenv

load_dotenv()

PRIMARY_MODEL = os.getenv("LLM_MODEL", "anthropic:claude-haiku-5-5")
FALLBACK_MODEL = os.getenv("FALLBACK_LLM_MODEL", "anthropic:claude-sonnet-5-5")

BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))        # postings per LLM analysis call
MAX_POSTINGS = int(os.getenv("MAX_POSTINGS", "300"))   # hard cap on postings analysed
DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY", "us")

MAX_BROADEN_RETRIES = 2    # spec: broaden at most twice
MAX_CLARIFY_ROUNDS = 2     # stops the clarify loop on vague answers
