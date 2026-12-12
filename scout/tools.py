"""Adzuna jobs API exposed as a LangChain tool + helpers."""
import os
import re
import time

import requests
from langchain_core.tools import tool

ADZUNA_COUNTRIES = {"gb", "us", "at", "au", "be", "br", "ca", "ch", "de", "es", "fr",
                    "in", "it", "mx", "nl", "nz", "pl", "sg", "za"}
COUNTRY_CURRENCY = {"in": "INR", "us": "USD", "gb": "GBP", "au": "AUD", "ca": "CAD",
                    "de": "EUR", "fr": "EUR", "es": "EUR", "it": "EUR", "nl": "EUR",
                    "at": "EUR", "be": "EUR", "pl": "PLN", "sg": "SGD", "za": "ZAR",
                    "br": "BRL", "mx": "MXN", "nz": "NZD", "ch": "CHF"}
BASE = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
PER_PAGE = 50


def _strip(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def _get(url: str, params: dict, tries: int = 4) -> dict:
    """GET with exponential backoff on 429 / 5xx / timeouts."""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=20)
            if r.status_code == 429 or r.status_code >= 500:
                wait = float(r.headers.get("Retry-After", 2 ** i))
                last = f"HTTP {r.status_code}"
                time.sleep(min(wait, 20))
                continue
            r.raise_for_status()
            return r.json()
        except (requests.Timeout, requests.ConnectionError) as e:
            last = str(e)
            time.sleep(2 ** i)
    raise RuntimeError(f"Adzuna request failed after {tries} tries: {last}")


def _normalise(r: dict) -> dict:
    return {
        "id": str(r.get("id")),
        "title": _strip(r.get("title", "")),
        "company": _strip((r.get("company") or {}).get("display_name", "")),
        "location": _strip((r.get("location") or {}).get("display_name", "")),
        "created": r.get("created"),
        "salary_min": r.get("salary_min"),
        "salary_max": r.get("salary_max"),
        "salary_predicted": str(r.get("salary_is_predicted", "0")) == "1",
        "description": _strip(r.get("description", ""))[:600],  # Adzuna returns a snippet only
        "url": r.get("redirect_url"),
    }


@tool
def search_jobs(what: str, country: str, where: str = "", max_days_old: int = 30,
                max_results: int = 100) -> dict:
    """Search real job postings on the Adzuna API.

    Args:
        what: job title keywords, e.g. "data analyst".
        country: lowercase 2-letter Adzuna market code, e.g. "in", "us", "gb".
        where: city or region. Empty string searches the whole country.
        max_days_old: only postings newer than this many days.
        max_results: maximum postings to return (50 per page).
    Returns a dict with postings, the total available, and an error string if the call failed.
    """
    country = (country or "").lower()
    if country not in ADZUNA_COUNTRIES:
        return {"postings": [], "total_available": 0, "error": f"unsupported country '{country}'"}
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        return {"postings": [], "total_available": 0, "error": "ADZUNA_APP_ID / ADZUNA_APP_KEY not set"}

    postings, total, error = [], 0, None
    pages = max(1, -(-int(max_results) // PER_PAGE))
    for page in range(1, pages + 1):
        params = {"app_id": app_id, "app_key": app_key, "results_per_page": PER_PAGE,
                  "what": what, "max_days_old": max_days_old, "sort_by": "date",
                  "content-type": "application/json"}
        if where:
            params["where"] = where
        try:
            data = _get(BASE.format(country=country, page=page), params)
        except Exception as e:
            error = str(e)
            break
        total = data.get("count", total)
        results = data.get("results", [])
        postings.extend(_normalise(r) for r in results)
        if len(results) < PER_PAGE:
            break
    return {"postings": postings[:max_results], "total_available": total, "error": error}


def _key(p: dict) -> tuple:
    n = lambda s: re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
    return (n(p["title"]), n(p["company"]), n(p["location"]))


def dedupe_postings(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Merge `new` into `existing`, dropping duplicates by id or (title, company, location)."""
    ids = {p["id"] for p in existing}
    keys = {_key(p) for p in existing}
    merged, removed = list(existing), 0
    for p in new:
        k = _key(p)
        if p["id"] in ids or k in keys:
            removed += 1
            continue
        ids.add(p["id"])
        keys.add(k)
        merged.append(p)
    return merged, removed
