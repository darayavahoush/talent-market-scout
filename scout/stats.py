"""Deterministic numbers. The LLM never computes statistics; it only labels postings and writes prose."""
import re
import statistics
from collections import Counter
from datetime import datetime, timezone

from .tools import COUNTRY_CURRENCY

ALIASES = {
    "ai": "AI", "artificial intelligence": "AI", "a.i.": "AI",
    "generative ai": "Generative AI", "gen ai": "Generative AI", "genai": "Generative AI",
    "gen-ai": "Generative AI", "generative artificial intelligence": "Generative AI",
    "llm": "LLMs", "llms": "LLMs", "large language models": "LLMs", "large language model": "LLMs",
    "nlp": "NLP", "natural language processing": "NLP",
    "ci/cd": "CI/CD", "ci cd": "CI/CD", "bi": "Business Intelligence",
    "business intelligence": "Business Intelligence", "pyspark": "PySpark",
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "postgre sql": "PostgreSQL",
    "js": "JavaScript", "javascript": "JavaScript", "ecmascript": "JavaScript",
    "ms excel": "Excel", "microsoft excel": "Excel", "advanced excel": "Excel", "excel": "Excel",
    "powerbi": "Power BI", "power bi": "Power BI", "microsoft power bi": "Power BI",
    "py": "Python", "python3": "Python", "python": "Python",
    "structured query language": "SQL", "sql": "SQL", "t sql": "SQL", "tsql": "SQL",
    "k8s": "Kubernetes", "kubernetes": "Kubernetes",
    "aws": "AWS", "amazon web services": "AWS",
    "gcp": "GCP", "google cloud": "GCP", "google cloud platform": "GCP",
    "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js",
    "react": "React", "reactjs": "React", "react.js": "React",
    "sklearn": "scikit-learn", "scikit learn": "scikit-learn", "scikit-learn": "scikit-learn",
    "tensorflow": "TensorFlow", "tf": "TensorFlow",
    "golang": "Go", "c sharp": "C#", "dotnet": ".NET", ".net": ".NET",
    "ml": "Machine Learning", "machine learning": "Machine Learning",
}


def skill_key(s: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", s.lower()).strip()


def canonical_skill(s: str) -> str:
    return ALIASES.get(skill_key(s), s.strip())


def posting_pay(p: dict):
    """Return (annual_midpoint | None, flag). Predicted salaries are NOT counted as disclosed."""
    if p.get("salary_predicted"):
        return None, "predicted"
    vals = [v for v in (p.get("salary_min"), p.get("salary_max"))
            if isinstance(v, (int, float)) and v > 0]
    if not vals:
        return None, "none"
    mid = sum(vals) / len(vals)
    if mid < 100:            # looks hourly -> annualise (2080h)
        return mid * 2080, "hourly_annualised"
    if mid < 1000:           # neither plausible hourly nor annual
        return None, "implausible"
    return mid, "ok"


def _quartiles(vals: list[float]):
    if not vals:
        return None, None, None
    if len(vals) == 1:
        return vals[0], vals[0], vals[0]
    q = statistics.quantiles(vals, n=4, method="inclusive")
    return q[0], statistics.median(vals), q[2]


def _age_days(created: str | None):
    if not created:
        return None
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400)
    except ValueError:
        return None


def confidence_for(n: int, retries: int) -> tuple[str, str]:
    """High >= 30 postings, Medium 10-29, Low < 10. Capped at Medium if the search was broadened."""
    if n >= 30:
        level, why = "High", f"{n} postings (>=30)"
    elif n >= 10:
        level, why = "Medium", f"{n} postings (10-29)"
    else:
        level, why = "Low", f"only {n} postings (<10)"
    if retries > 0 and level == "High":
        level, why = "Medium", why + "; capped at Medium because the search had to be broadened"
    return level, why


def compute_stats(postings, batch_results, country, dupes_removed, retries) -> dict:
    tags = {}
    for br in batch_results:
        for t in br.get("tags", []):
            tags[str(t["id"])] = t
    analysed = [p for p in postings if p["id"] in tags]
    relevant = [p for p in analysed if tags[p["id"]].get("relevant")]
    n_rel = len(relevant)

    ages = [a for a in (_age_days(p.get("created")) for p in relevant) if a is not None]
    recency = {
        "median_age_days": round(statistics.median(ages), 1) if ages else None,
        "pct_last_7d": round(100 * sum(a <= 7 for a in ages) / len(ages), 1) if ages else None,
        "pct_last_30d": round(100 * sum(a <= 30 for a in ages) / len(ages), 1) if ages else None,
    }

    emp, display = Counter(), {}
    for p in relevant:
        k = re.sub(r"[^a-z0-9]+", " ", p["company"].lower()).strip()
        if k:
            emp[k] += 1
            display.setdefault(k, p["company"])
    top_employers = [{"name": display[k], "postings": c} for k, c in emp.most_common(10)]

    pays, flags = [], Counter()
    for p in relevant:
        v, flag = posting_pay(p)
        flags[flag] += 1
        if v is not None:
            pays.append(v)
    p25, med, p75 = _quartiles(pays)
    pay = {
        "currency": COUNTRY_CURRENCY.get(country, "local currency"), "period": "year",
        "n_with_pay": len(pays),
        "pct_with_pay": round(100 * len(pays) / n_rel, 1) if n_rel else 0.0,
        "n_predicted_excluded": flags["predicted"],
        "n_implausible_excluded": flags["implausible"],
        "n_hourly_annualised": flags["hourly_annualised"],
        "p25": round(p25) if p25 else None, "median": round(med) if med else None,
        "p75": round(p75) if p75 else None,
    }

    counts, names = Counter(), {}
    for p in relevant:
        per_posting = set()
        for s in tags[p["id"]].get("skills", []):
            c = canonical_skill(s)
            k = skill_key(c)
            if k:
                per_posting.add(k)
                names.setdefault(k, c)
        counts.update(per_posting)          # once per posting
    skills = [{"skill": names[k], "postings": c,
               "pct": round(100 * c / n_rel, 1)} for k, c in counts.most_common(15)]

    return {
        "n_fetched": len(postings), "n_analysed": len(analysed), "n_relevant": n_rel,
        "coverage_pct": round(100 * len(analysed) / len(postings), 1) if postings else 0.0,
        "dupes_removed": dupes_removed, "retries_used": retries,
        "recency": recency, "top_employers": top_employers, "pay": pay, "skills": skills,
    }
