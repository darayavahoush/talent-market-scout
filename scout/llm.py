import os
import sys
import time

from langchain.chat_models import init_chat_model

from .config import FALLBACK_MODEL, PRIMARY_MODEL


def get_model(name: str | None = None):
    name = name or PRIMARY_MODEL
    if name.startswith("azure_openai:"):
        from langchain_openai import AzureChatOpenAI
        return AzureChatOpenAI(azure_deployment=name.split(":", 1)[1],
                               api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"))
    return init_chat_model(name)


def structured_call(schema, system: str, user: str, tries: int = 2):
    """Call the LLM and return a validated Pydantic object.
    Retries on malformed output, then falls back to a second model."""
    names = [PRIMARY_MODEL]
    if FALLBACK_MODEL and FALLBACK_MODEL != PRIMARY_MODEL:
        names.append(FALLBACK_MODEL)
    last = None
    for name in names:
        runnable = get_model(name).with_structured_output(schema)
        for attempt in range(tries):
            try:
                out = runnable.invoke([("system", system), ("human", user)])
                if isinstance(out, schema):
                    return out
                if isinstance(out, dict):
                    return schema.model_validate(out)
                raise ValueError(f"unexpected output type {type(out)}")
            except Exception as e:  # malformed output, rate limit, timeout...
                last = e
                print(f"[llm] {name} attempt {attempt + 1} failed: {e}", file=sys.stderr)
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"LLM failed for {schema.__name__}: {last}")
