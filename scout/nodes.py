import json
import math
import re

from langgraph.types import Send, interrupt

from .config import (BATCH_SIZE, DEFAULT_COUNTRY, MAX_BROADEN_RETRIES, MAX_CLARIFY_ROUNDS,
                     MAX_POSTINGS)
from . import memory
from .llm import get_model, structured_call
from .models import BatchAnalysis, BriefDraft, Insight, MarketBrief, ParsedRequest, SearchPlan
from .prompts import (ANALYSE_SYSTEM, BRIEF_SYSTEM, FETCH_SYSTEM, INTAKE_SYSTEM, PLAN_SYSTEM)
from .state import BatchInput, ScoutState
from .stats import compute_stats, confidence_for
from .tools import ADZUNA_COUNTRIES, COUNTRY_CURRENCY, dedupe_postings, search_jobs

STOP = {"and", "of", "the", "for", "in", "a", "an", "-", "/", "&"}


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9+#.]+", s.lower()) if t not in STOP}


def title_relevant(title: str, variants: list[str], threshold: float) -> bool:
    """Cheap pre-filter before the LLM does the precise relevance tagging."""
    tt = _tokens(title)
    for v in variants:
        vt = _tokens(v)
        if vt and len(vt & tt) / len(vt) >= threshold:
            return True
    return False


# ---------------------------------------------------------------- intake / clarify
def intake(state: ScoutState) -> dict:
    qa, rounds = state.get("qa", []), state.get("clarify_rounds", 0)
    user = f"Request: {state['raw_request']}\n"
    if qa:
        user += "Clarifications so far:\n" + "\n".join(f"Q: {x['question']}\nA: {x['answer']}" for x in qa)
    user += f"\nClarification rounds used: {rounds} (max {MAX_CLARIFY_ROUNDS})."
    try:
        p = structured_call(ParsedRequest, INTAKE_SYSTEM, user)
    except RuntimeError:
        # Graceful degradation: naive "role, location" split
        role, _, loc = state["raw_request"].rpartition(",")
        p = ParsedRequest(role=role.strip() or state["raw_request"], location=loc.strip(),
                          country_code=DEFAULT_COUNTRY, is_clear=True,
                          assumptions=["LLM intake failed; parsed the request naively as 'role, location'."])
    questions = [q for q in p.clarifying_questions[:3] if q.strip()]
    is_clear = p.is_clear or rounds >= MAX_CLARIFY_ROUNDS or not questions
    out = {"parsed": p.model_dump(), "is_clear": is_clear, "questions": [] if is_clear else questions}
    if is_clear:
        notes = [f"Assumption: {a}" for a in p.assumptions]
        if rounds >= MAX_CLARIFY_ROUNDS and not p.is_clear:
            notes.append("Request was still ambiguous after the clarification limit; proceeded with best guesses.")
        out["notes"] = notes
    return out


def clarify(state: ScoutState) -> dict:
    """HUMAN-IN-THE-LOOP pause #1. On resume this node re-runs from the top, so it must
    have no side effects before interrupt()."""
    questions = state["questions"]
    answers = interrupt({"type": "clarify", "questions": questions})
    if isinstance(answers, str):
        answers = [answers]
    qa = [{"question": q, "answer": (answers[i] if i < len(answers) and str(answers[i]).strip()
                                      else "(no answer)")} for i, q in enumerate(questions)]
    return {"qa": qa, "clarify_rounds": state.get("clarify_rounds", 0) + 1}


def route_after_intake(state: ScoutState) -> str:
    return "plan_search" if state.get("is_clear") else "clarify"          # routing decision #1


# ---------------------------------------------------------------- plan
def plan_search(state: ScoutState) -> dict:
    p = state["parsed"]
    cached = memory.recall_plan(p["role"], p["location"])
    if cached:   # self-learning: a plan that worked before, so no planning LLM call
        return {"plan": cached, "retries": 0, "postings": [],
                "notes": ["Memory: reused a search plan learned from an earlier run (skipped 1 LLM call)."]}
    user = json.dumps({k: p.get(k) for k in ("role", "location", "country_code", "seniority",
                                              "remote_preference")})
    plan = structured_call(SearchPlan, PLAN_SYSTEM, user).model_dump()
    plan["country_code"] = (plan.get("country_code") or p["country_code"]).lower()
    notes = []
    if plan["country_code"] not in ADZUNA_COUNTRIES:
        notes.append(f"Country '{plan['country_code']}' not supported by Adzuna; using '{DEFAULT_COUNTRY}'.")
        plan["country_code"] = DEFAULT_COUNTRY
    seen, variants = set(), []
    for v in [p["role"]] + plan["title_variants"]:
        if v.lower() not in seen:
            seen.add(v.lower())
            variants.append(v)
    plan["title_variants"] = variants[:5]
    plan["max_days_old"] = min(max(int(plan["max_days_old"]), 7), 90)
    plan["target_postings"] = min(max(int(plan["target_postings"]), 50), MAX_POSTINGS)
    plan["min_relevant"] = max(5, int(plan["min_relevant"]))
    cur = (p.get("currency") or "").upper()
    local = COUNTRY_CURRENCY.get(plan["country_code"], "")
    if cur and local and cur != local:
        notes.append(f"Requested currency {cur} but pay is reported in {local} (no FX conversion).")
    return {"plan": plan, "retries": 0, "postings": [], "notes": notes}


def route_after_plan(state: ScoutState) -> str:
    return "approve_plan" if state.get("approve_plan") else "fetch"


def approve_plan(state: ScoutState) -> dict:
    """HUMAN-IN-THE-LOOP pause #2 (optional): user approves or edits the search plan."""
    decision = interrupt({"type": "approve_plan", "plan": state["plan"]})
    plan, notes = dict(state["plan"]), []
    if isinstance(decision, dict) and decision.get("title_variants"):
        plan["title_variants"] = [v.strip() for v in decision["title_variants"] if v.strip()][:5]
        notes.append(f"User edited title variants to: {plan['title_variants']}")
        memory.save_plan(state["parsed"]["role"], state["parsed"]["location"], plan)   # learn from the edit
        notes.append("Memory: saved your edited plan for next time.")
    return {"plan": plan, "notes": notes}


# ---------------------------------------------------------------- fetch (tool calling)
def choose_tool_calls(plan: dict, level: int) -> list[dict]:
    """The model decides HOW to call search_jobs (which titles, how wide)."""
    model = get_model().bind_tools([search_jobs])
    msg = model.invoke([("system", FETCH_SYSTEM),
                        ("human", json.dumps({"plan": plan, "broadening_level": level}))])
    return [dict(tc["args"]) for tc in msg.tool_calls if tc["name"] == "search_jobs"]


def fetch(state: ScoutState) -> dict:
    plan, level = state["plan"], state.get("retries", 0)
    notes, log = [], []
    try:
        calls = choose_tool_calls(plan, level)
    except Exception as e:
        calls, notes = [], [f"Tool-calling model failed ({e}); used deterministic search calls."]
    if not calls:
        calls = [{"what": v} for v in plan["title_variants"][:3]]
    calls = calls[:5]
    per_call = 100   # two pages per title variant; MAX_POSTINGS still caps the total

    new, errors = [], 0
    for args in calls:
        args = {
            "what": str(args.get("what", plan["title_variants"][0])),
            "country": plan["country_code"],                       # never let the model drift
            "where": str(args.get("where", plan["where"])) if level >= 2 else plan["where"],
            "max_days_old": min(max(int(args.get("max_days_old", plan["max_days_old"])), 1), 120),
            "max_results": per_call,
        }
        res = search_jobs.invoke(args)
        n = len(res["postings"])
        log.append(f"search_jobs(what={args['what']!r}, where={args['where']!r}, "
                   f"days={args['max_days_old']}) -> {n} postings "
                   f"(total available {res['total_available']})"
                   + (f" ERROR: {res['error']}" if res["error"] else ""))
        errors += bool(res["error"])
        new.extend(res["postings"])

    thr = 0.6 if level == 0 else 0.5
    relevant_new = [p for p in new if title_relevant(p["title"], plan["title_variants"], thr)]
    if len(relevant_new) < len(new):
        log.append(f"title pre-filter dropped {len(new) - len(relevant_new)} of {len(new)} fetched postings")
    merged, removed = dedupe_postings(state.get("postings", []), relevant_new)
    if len(merged) > MAX_POSTINGS:
        merged.sort(key=lambda p: p.get("created") or "", reverse=True)
        notes.append(f"Capped at the {MAX_POSTINGS} most recent postings (of {len(merged)}).")
        merged = merged[:MAX_POSTINGS]
    all_failed = errors == len(calls)
    if all_failed:
        notes.append("Every jobs-API call failed; the brief has no real data behind it.")
    return {"postings": merged, "dupes_removed": state.get("dupes_removed", 0) + removed,
            "fetch_log": log, "notes": notes, "fetch_failed": all_failed and not merged}


def broaden(state: ScoutState) -> dict:
    r = state.get("retries", 0) + 1
    return {"retries": r, "notes": [f"Only {len(state.get('postings', []))} relevant-looking postings "
                                    f"(wanted {state['plan']['min_relevant']}); broadened search (retry {r}/{MAX_BROADEN_RETRIES})."]}


def route_after_fetch(state: ScoutState):
    """Routing decision #2 + fan-out. Returns a node name or a list of Send objects."""
    postings = state.get("postings", [])
    if state.get("fetch_failed") and not postings:
        return "aggregate"
    if len(postings) < state["plan"]["min_relevant"] and state.get("retries", 0) < MAX_BROADEN_RETRIES:
        return "broaden"
    if not postings:
        return "aggregate"
    p = state["parsed"]
    return [Send("analyse_batch", {"batch": postings[i:i + BATCH_SIZE], "batch_idx": i // BATCH_SIZE,
                                   "role": p["role"], "location": p["location"]})
            for i in range(0, len(postings), BATCH_SIZE)]


# ---------------------------------------------------------------- analysis (parallel via Send)
def analyse_batch(inp: BatchInput) -> dict:
    batch, role = inp["batch"], inp["role"]
    cached = memory.recall_tags(role, [p["id"] for p in batch])     # self-learning: postings already read
    todo = [p for p in batch if str(p["id"]) not in cached]
    tags, notes = list(cached.values()), []
    if cached:
        notes.append(f"Memory: reused tags for {len(cached)} of {len(batch)} postings (no LLM tokens spent on them).")
    if todo:
        text = "\n\n".join(f"[id={p['id']}] {p['title']} @ {p['company']} ({p['location']})\n{p['description']}"
                           for p in todo)
        system = ANALYSE_SYSTEM.format(role=role, location=inp["location"])
        try:
            out = structured_call(BatchAnalysis, system, text)
            valid = {p["id"] for p in todo}
            fresh = [t.model_dump() for t in out.postings if t.id in valid]
            memory.save_tags(role, {str(t["id"]): t for t in fresh})
            tags += fresh
        except RuntimeError as e:
            notes.append(f"Batch {inp['batch_idx']} ({len(todo)} postings) failed analysis and was excluded: {e}")
    res = {"batch_results": [{"batch_idx": inp["batch_idx"], "tags": tags}]}
    if notes:
        res["notes"] = notes
    return res


def aggregate(state: ScoutState) -> dict:
    stats = compute_stats(state.get("postings", []), state.get("batch_results", []),
                          state["plan"]["country_code"], state.get("dupes_removed", 0),
                          state.get("retries", 0))
    return {"stats": stats}


# ---------------------------------------------------------------- brief
def _salary_band(pay: dict) -> str:
    if pay["n_with_pay"] < 5:
        return (f"Insufficient pay data: only {pay['n_with_pay']} relevant postings disclose a salary. "
                "Do not quote a band to the client.")
    return (f"{pay['currency']} {pay['p25']:,}-{pay['p75']:,} per year "
            f"(middle 50% of {pay['n_with_pay']} postings with disclosed pay; median {pay['median']:,})")


def _fallback_draft(role: str, location: str, s: dict) -> BriefDraft:
    top = [x["skill"] for x in s["skills"][:8]]
    return BriefDraft(
        summary=f"{s['n_relevant']} relevant postings were found for {role} in {location} "
                f"({s['pay']['pct_with_pay']}% disclose pay). This summary was generated without the LLM.",
        insights=[{"statement": f"{s['n_relevant']} relevant postings analysed.", "category": "demand",
                   "n_postings": s["n_relevant"]}],
        suggested_title=role, top_skills=top, outlook="Competitive",
        outlook_reason="LLM unavailable; default rating, not evidence-based.")


def _grounded_n(insight, s: dict) -> int:
    """Posting count for an insight, recomputed from stats. Skill insights use the WEAKEST skill
    they mention, so a claim can never be tagged stronger than its evidence."""
    cat, text = str(insight.category).lower(), insight.statement.lower()
    cap = s["n_relevant"]
    if any(w in cat for w in ("comp", "pay", "salary")):
        return min(s["pay"]["n_with_pay"], cap)
    hits = [x["postings"] for x in s["skills"]
            if re.search(r"(?<![\w+#])" + re.escape(x["skill"].lower()) + r"(?![\w+#])", text)]
    if hits:
        return min(min(hits), cap)
    if "demand" in cat:
        return cap
    return min(max(insight.n_postings, 0), cap)       # unknown kind: fall back to the old clamp


def write_brief(state: ScoutState) -> dict:
    p, s = state["parsed"], state["stats"]
    if s["n_relevant"] == 0:
        draft = BriefDraft(
            summary=f"No relevant postings were found for {p['role']} in {p['location']}. Either the role is "
                    "very niche there or the data source failed; nothing here is verified.",
            insights=[], suggested_title=p["role"], top_skills=[], outlook="Competitive",
            outlook_reason="Unverified: no postings to base a rating on.")
    else:
        try:
            draft = structured_call(BriefDraft, BRIEF_SYSTEM, json.dumps({"role": p["role"], "location": p["location"], "statistics": s}))
        except RuntimeError:
            draft = _fallback_draft(p["role"], p["location"], s)

    allowed = {x["skill"].lower() for x in s["skills"]}
    top_skills = [k for k in draft.top_skills if k.lower() in allowed][:8] or [x["skill"] for x in s["skills"][:8]]
    insights = []
    for i in draft.insights:
        n = _grounded_n(i, s)                                   # count comes from the stats, not the LLM
        conf, why = confidence_for(n, s["retries_used"])
        insights.append(Insight(statement=i.statement, category=i.category, n_postings=n,
                                confidence=conf, confidence_reason=why))
    brief = MarketBrief(
        role=p["role"], location=p["location"], summary=draft.summary, insights=insights,
        recommendations={"suggested_title": draft.suggested_title, "salary_band": _salary_band(s["pay"]),
                         "top_skills": top_skills},
        hiring_outlook={"rating": draft.outlook, "reason": draft.outlook_reason},
        run_notes={"questions_and_answers": state.get("qa", []), "postings_fetched": s["n_fetched"],
                   "postings_analysed": s["n_analysed"], "postings_relevant": s["n_relevant"],
                   "retries_used": s["retries_used"], "search_calls": state.get("fetch_log", []),
                   "assumptions": state.get("notes", [])})
    if s["n_relevant"] >= state["plan"]["min_relevant"]:
        memory.save_plan(p["role"], p["location"], state["plan"])   # this plan worked: remember it
    from .render import to_markdown
    b = brief.model_dump()
    return {"brief": b, "brief_md": to_markdown(b)}
