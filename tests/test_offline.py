"""Offline end-to-end test: fake LLM + fake Adzuna. No API keys needed.
Run:  python -m tests.test_offline"""
import re
import tempfile
from unittest.mock import patch

from scout import nodes
from scout.models import (BatchAnalysis, BriefDraft, ParsedRequest, PostingTag, SearchPlan)


def fake_structured_call(schema, system, user, tries=2):
    if schema is ParsedRequest:
        if "Engineer" in user and "Q:" not in user:
            return ParsedRequest(role="Engineer", location="Texas", country_code="us", is_clear=False,
                                 clarifying_questions=["Which kind of engineer (software, civil, mechanical)?",
                                                       "Whole state or a specific city?"])
        role = "Software Engineer" if "Q:" in user else "Data Analyst"
        loc = "Austin" if "Q:" in user else "Bangalore"
        return ParsedRequest(role=role, location=loc, country_code="us" if "Q:" in user else "in",
                             is_clear=True, assumptions=["onsite assumed"])
    if schema is SearchPlan:
        role = re.search(r'"role": "([^"]+)"', user).group(1)
        return SearchPlan(title_variants=[role, f"Senior {role}"], where="X", country_code="in",
                          max_days_old=30, target_postings=150, min_relevant=20)
    if schema is BatchAnalysis:
        ids = re.findall(r"\[id=([^\]]+)\]", user)
        return BatchAnalysis(postings=[PostingTag(id=i, relevant=True,
                             skills=["Postgres", "PostgreSQL", "Python"]) for i in ids])
    if schema is BriefDraft:
        return BriefDraft(summary="s", insights=[
            {"statement": "Lots of postings", "category": "demand", "n_postings": 9999},
            {"statement": "Few pay", "category": "compensation", "n_postings": 4}],
            suggested_title="Data Analyst", top_skills=["PostgreSQL", "Made Up Skill"],
            outlook="Competitive", outlook_reason="r")
    raise AssertionError(schema)


class FakeResp:
    status_code = 200
    headers = {}
    def __init__(self, page, what): self.page, self.what = page, what
    def raise_for_status(self): pass
    def json(self):
        n = 50 if self.page <= 2 else 10
        return {"count": 110, "results": [
            {"id": f"{self.what}-{self.page}-{i}", "title": f"<strong>{self.what}</strong> {i}",
             "company": {"display_name": f"Co{i % 7}"}, "location": {"display_name": "Loc"},
             "created": "2026-12-05T00:00:00Z", "description": "sql python",
             "salary_min": 800000 + i * 1000 if i % 2 == 0 else None,
             "salary_max": 1200000 if i % 2 == 0 else None,
             "salary_is_predicted": "1" if i % 10 == 0 else "0"} for i in range(n)]}


def fake_get(url, params, timeout):
    return FakeResp(int(url.rsplit("/", 1)[1]), params["what"])


def run_case(request, answers):
    import os
    os.environ["ADZUNA_APP_ID"], os.environ["ADZUNA_APP_KEY"] = "x", "y"
    from main import run
    it = iter(answers)
    with patch.object(nodes, "structured_call", fake_structured_call), \
         patch.object(nodes, "choose_tool_calls", lambda plan, level: [{"what": v} for v in plan["title_variants"]]), \
         patch("scout.tools.requests.get", fake_get), \
         tempfile.TemporaryDirectory() as d:
        return run(request, ask=lambda prompt: next(it), out_dir=d)


if __name__ == "__main__":
    v = run_case("Data Analyst, Bangalore", [])
    assert not v.get("qa"), "clear request must skip the pause"
    b = v["brief"]
    assert all(i["n_postings"] <= b["run_notes"]["postings_relevant"] for i in b["insights"])
    assert b["insights"][1]["confidence"] == "Low"
    assert "Made Up Skill" not in b["recommendations"]["top_skills"]
    print("clear run OK:", v["stats"]["n_fetched"], "postings,", v["stats"]["pay"]["n_with_pay"], "with pay")
    print(v["brief_md"][:900])

    v = run_case("Engineer, Texas", ["software", "Austin"])
    assert len(v["qa"]) == 2 and v["clarify_rounds"] == 1, v.get("qa")
    print("ambiguous run OK: resumed after pause, role =", v["parsed"]["role"])
