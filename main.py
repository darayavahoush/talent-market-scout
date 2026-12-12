"""CLI runner. Handles interrupt() pauses and resumes with Command(resume=...)."""
import argparse
import json
import re
import uuid
from pathlib import Path

from langgraph.types import Command

from scout.graph import build_graph
from scout.preflight import check


def pending_interrupts(graph, config):
    snap = graph.get_state(config)
    return [i for t in snap.tasks for i in t.interrupts] if snap.next else []


def run(request: str, approve_plan: bool = False, ask=input, out_dir: str | None = None) -> dict:
    graph = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}   # same thread_id => resume same run
    graph.invoke({"raw_request": request, "approve_plan": approve_plan}, config)

    while (pend := pending_interrupts(graph, config)):
        payload = pend[0].value
        if payload["type"] == "clarify":
            print("\nI need a bit more detail:")
            answers = [ask(f"  {i}. {q}\n     > ") for i, q in enumerate(payload["questions"], 1)]
            resume = answers
        else:  # approve_plan
            print("\nProposed search plan:\n" + json.dumps(payload["plan"], indent=2))
            raw = ask("Press Enter to approve, or type new title variants (comma-separated): ").strip()
            resume = {"title_variants": [x for x in raw.split(",")]} if raw else {}
        graph.invoke(Command(resume=resume), config)

    values = graph.get_state(config).values
    if out_dir:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / "brief.json").write_text(json.dumps(values["brief"], indent=2, ensure_ascii=False))
        (d / "brief.md").write_text(values["brief_md"])
        (d / "questions.json").write_text(json.dumps(values.get("qa", []), indent=2, ensure_ascii=False))
    return values


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Talent Market Scout Agent")
    ap.add_argument("request", help='e.g. "Data Analyst, Bangalore"')
    ap.add_argument("--approve-plan", action="store_true", help="pause to approve/edit the search plan")
    ap.add_argument("--out", help="folder to save brief.json / brief.md / questions.json")
    a = ap.parse_args()
    check()
    out = a.out or "samples/" + re.sub(r"[^a-z0-9]+", "-", a.request.lower()).strip("-")
    v = run(a.request, a.approve_plan, out_dir=out)
    print("\n" + v["brief_md"])
    print(f"Saved to {out}/")
