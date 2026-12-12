"""Web server for the Talent Market Scout UI.
Run:  uvicorn server:app --reload
Each run is a LangGraph thread; /start and /resume stream progress as server-sent events,
and an interrupt() pause arrives as an event the browser answers with POST /resume."""
import json
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from langgraph.types import Command
from pydantic import BaseModel

from scout.graph import build_graph
from scout.preflight import check

check()  # fail fast with a readable message if .env is incomplete

app = FastAPI(title="Talent Market Scout")
graph = build_graph()            # one MemorySaver for the whole process
RUNS: set[str] = set()
WEB = Path(__file__).parent / "web"


class StartBody(BaseModel):
    request: str
    approve_plan: bool = False


class ResumeBody(BaseModel):
    value: Any


def sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, default=str)}\n\n"


def summarise(node: str, upd: dict | None) -> list[str]:
    """Short human-readable lines for the activity log (never raw state)."""
    upd = upd or {}
    if node == "intake":
        p = upd.get("parsed", {})
        if upd.get("is_clear"):
            return [f"Understood: {p.get('role')} in {p.get('location')} ({p.get('country_code')})"]
        return ["The request is ambiguous, so I have questions for you"]
    if node == "clarify":
        return ["Got your answers, re-reading the request"]
    if node == "plan_search":
        pl = upd.get("plan", {})
        return [f"Search plan: {', '.join(pl.get('title_variants', []))} "
                f"(last {pl.get('max_days_old')} days, want at least {pl.get('min_relevant')} postings)"]
    if node == "approve_plan":
        return upd.get("notes") or ["Plan approved as written"]
    if node == "fetch":
        return list(upd.get("fetch_log", [])) + [f"{len(upd.get('postings', []))} unique postings so far"]
    if node == "broaden":
        return list(upd.get("notes", []))
    if node == "analyse_batch":
        br = (upd.get("batch_results") or [{}])[0]
        return [f"Batch {br.get('batch_idx', 0) + 1} read: {len(br.get('tags', []))} postings tagged"]
    if node == "aggregate":
        s = upd.get("stats", {})
        return [f"{s.get('n_relevant')} relevant postings, {s.get('pay', {}).get('n_with_pay')} with disclosed pay"]
    if node == "write_brief":
        return ["Brief written"]
    return []


def run_stream(thread_id: str, inp):
    config = {"configurable": {"thread_id": thread_id}}
    try:
        for chunk in graph.stream(inp, config, stream_mode="updates"):
            for node, upd in chunk.items():
                if node == "__interrupt__":
                    continue
                yield sse({"type": "node", "name": node, "detail": summarise(node, upd),
                           "next": list(graph.get_state(config).next)})
        snap = graph.get_state(config)
        pending = [i for t in snap.tasks for i in t.interrupts] if snap.next else []
        if pending:
            yield sse({"type": "interrupt", "payload": pending[0].value, "next": list(snap.next)})
            return
        v = snap.values
        yield sse({"type": "done", "brief": v.get("brief"), "brief_md": v.get("brief_md"),
                   "stats": v.get("stats")})
    except Exception as e:  # surface to the UI instead of hanging the stream
        yield sse({"type": "error", "message": str(e)})


def streaming(gen):
    return StreamingResponse(gen, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/runs")
def create_run():
    rid = str(uuid.uuid4())
    RUNS.add(rid)
    return {"id": rid}


@app.post("/api/runs/{rid}/start")
def start(rid: str, body: StartBody):
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return streaming(run_stream(rid, {"raw_request": body.request, "approve_plan": body.approve_plan}))


@app.post("/api/runs/{rid}/resume")
def resume(rid: str, body: ResumeBody):
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return streaming(run_stream(rid, Command(resume=body.value)))


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")

from fastapi.staticfiles import StaticFiles
app.mount("/assets", StaticFiles(directory="web/assets"), name="assets")

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
