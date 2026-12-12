def to_markdown(b: dict) -> str:
    rn, rec, ho = b["run_notes"], b["recommendations"], b["hiring_outlook"]
    out = [f"# Talent Market Brief: {b['role']} in {b['location']}", ""]
    if rn["postings_relevant"] < 10:
        out += [f"> **Data-quality warning:** only {rn['postings_relevant']} relevant postings "
                "were found. Treat everything below as directional.", ""]
    out += ["## Summary", b["summary"], "",
            f"## Hiring outlook: **{ho['rating']}**", ho["reason"], "",
            "## Insights", "| Insight | Confidence | Postings |", "|---|---|---|"]
    for i in b["insights"]:
        out.append(f"| {i['statement']} | **{i['confidence']}** ({i['confidence_reason']}) | {i['n_postings']} |")
    out += ["", "## Recommendations",
            f"- **Suggested job title:** {rec['suggested_title']}",
            f"- **Salary band:** {rec['salary_band']}",
            f"- **Lead the job description with:** {', '.join(rec['top_skills']) or 'n/a'}", "",
            "## Run notes",
            f"- Postings fetched: {rn['postings_fetched']}, analysed: {rn['postings_analysed']}, "
            f"relevant: {rn['postings_relevant']}",
            f"- Search broadened {rn['retries_used']} time(s)"]
    if rn["questions_and_answers"]:
        out.append("- Clarifying questions:")
        out += [f"  - Q: {x['question']} / A: {x['answer']}" for x in rn["questions_and_answers"]]
    if rn["assumptions"]:
        out.append("- Assumptions and caveats:")
        out += [f"  - {a}" for a in rn["assumptions"]]
    out.append("- Search calls:")
    out += [f"  - `{c}`" for c in rn["search_calls"]]
    return "\n".join(out) + "\n"
