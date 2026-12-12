# Talent Market Scout: 1-Page Write-Up

An agent that turns a plain-English hiring or job-search request into a structured labour-market brief (JSON + Markdown), grounded in live Adzuna postings.

## Architecture
A LangGraph `StateGraph` over a typed `ScoutState` (TypedDict) with nine nodes:
`intake → (clarify) → plan_search → (approve_plan) → fetch → (broaden) → analyse_batch ×N → aggregate → write_brief`.

- **Intake** parses the request into a Pydantic `ParsedRequest`.
- **Jobs API as a tool:** Adzuna is a LangChain `@tool` (`search_jobs`) bound to the model with `bind_tools`.
- **Parallel analysis:** postings are split into batches (`BATCH_SIZE=50`, up to `MAX_POSTINGS=300`) and fanned out with the `Send` API to `analyse_batch`, then fanned in at `aggregate`.
- **Structured output:** every LLM step returns a validated Pydantic model, ending in `MarketBrief`. Insight counts are computed from stats, not written freehand by the model.
- **Memory:** a LangGraph `Store` holds search plans, per-posting tags and skill aliases, so repeat runs skip LLM calls.
- **Serving:** FastAPI streams node events over SSE; a React UI (Vercel) talks to the backend (Azure Container Apps).

## Human-in-the-loop
Two `interrupt()` pauses, resumed with `Command(resume=...)` on a checkpointer (`MemorySaver`):
1. **Clarify:** if the request is ambiguous (e.g. "engineer"), the graph asks questions and re-parses with the answers. Clear requests skip it via a conditional edge. See `samples/engineer-texas`.
2. **Approve plan:** the user can approve or edit the search plan before any API call is made.
Nodes have no side effects before `interrupt()`, because a node re-runs from the top on resume.

## Failure modes and handling
- **Too few postings:** `route_after_fetch` sends the run to `broaden`, which widens the search and retries, capped by `MAX_BROADEN_RETRIES`. After that it proceeds with what it has and notes this in the brief.
- **Malformed or failed LLM output:** `structured_call` validates against the Pydantic schema, retries twice per model with backoff, then falls back to a second model (`gpt-4.1`). If all attempts fail it raises a clear error instead of returning a partial brief.
- **Hallucinated IDs:** batch results are filtered to the posting IDs that were actually sent.
- **Rate limits and cost:** postings are capped, and the Store avoids re-analysing postings already tagged.

## Known limitations
- The checkpointer and Store are in-process, so a restart loses paused runs and memory. The backend is pinned to one replica for this reason.
- CORS is open (`*`) and there is no auth; fine for a demo, not for production.
- Adzuna coverage and salary data vary by country and role.

## What's next
- Swap in a persistent checkpointer and Store (SQLite or Postgres) so runs and memory survive restarts and scale past one replica.
- Restrict CORS, add auth and per-user memory namespaces.
- Add an eval set (known roles, expected skills) to catch regressions in the brief.
- Add more job sources and deduplicate postings across them.
