# Talent Market Scout

A human-in-the-loop AI agent (LangGraph + LangChain) that turns a hiring request such as
**"Data Analyst, Bangalore"** into an evidence-backed talent market brief built from live job postings:
how competitive the role is, what to pay, and which skills the job ad should lead with.

Every number in the brief is computed in code from real postings. The LLM reads text and writes prose; it never does the maths.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in the keys (see below)
python -m tests.test_offline                # needs no keys
python main.py "Data Analyst, Bangalore"    # clear request, goes straight through
python main.py "Engineer, Texas"            # ambiguous, pauses and asks you
python main.py "Data Analyst, Bangalore" --approve-plan   # adds a second pause to edit the plan
```

Each run writes `brief.json`, `brief.md` and `questions.json` to `samples/<request>/`.

### Web UI

```bash
source .venv/bin/activate
python -m uvicorn server:app --reload       # open http://127.0.0.1:8000
```

The page shows the agent's progress on a trail, shows the pause as a sheet you answer, and explains each step
in "Field notes". The **How it works** tab explains the whole system in detail. The built React app is committed in `web/`;
the source is in `frontend/` (`npm install && npm run build` rebuilds into `web/`).

### Environment

| Variable | Purpose |
|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Free keys from developer.adzuna.com |
| `LLM_MODEL` | e.g. `anthropic:claude-haiku-5-5`, `openai:gpt-4o-mini`, or `azure_openai:<deployment>` |
| `FALLBACK_LLM_MODEL` | Second model used when the first fails |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | Key for the chosen provider |
| `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION` | When using Azure OpenAI |
| `SCOUT_MEMORY_DB` | Path of the memory file (default `.scout_memory.db`) |

## How it works

```mermaid
flowchart TD
    A[intake] -->|clear| B[plan_search]
    A -->|ambiguous| C[clarify: interrupt]
    C --> A
    B -->|--approve-plan| D[approve_plan: interrupt]
    B --> E[fetch: search_jobs tool]
    D --> E
    E -->|too few postings, max 2 times| F[broaden]
    F --> E
    E -->|enough| G["analyse_batch x N (Send, parallel)"]
    G --> H[aggregate: stats in code]
    E -->|nothing found| H
    H --> I[write_brief]
```

| Step | What happens |
|---|---|
| **intake** | The LLM parses the request into a typed schema and decides if it is clear. If not, it asks 1 to 3 questions. Capped at 2 rounds. |
| **clarify** | `interrupt()` pauses the run. The answer comes back through `Command(resume=...)` on the same `thread_id`; a `MemorySaver` checkpointer holds the paused state. |
| **plan_search** | Up to 5 title variants, country, date window, minimum relevant postings. |
| **fetch** | `search_jobs` (Adzuna) is a `@tool` bound to the model, which picks the calls. Country is forced from the plan. Title pre-filter, then de-duplication. Backoff on rate limits and timeouts. |
| **broaden** | A conditional edge loops back to fetch with a wider window when postings are too few, at most twice. |
| **analyse_batch** | Batches of 50 run in parallel with the `Send` API. The LLM only tags relevance and skills per posting. |
| **aggregate** | `scout/stats.py` computes counts, median and middle 50% of pay, share disclosing pay, posting age, top employers and skills (once per posting, variants merged). |
| **write_brief** | The LLM fills a Pydantic schema. Code sets each insight's posting count from the stats and assigns confidence. |

### Typed state

`scout/state.py` holds a `TypedDict`. Fields with an `operator.add` reducer (`qa`, `fetch_log`, `batch_results`, `notes`)
append instead of overwriting, so parallel `Send` branches and repeated loops accumulate correctly.

### Confidence and trust

- **High**: 30 or more postings. **Medium**: 10 to 29. **Low**: fewer than 10.
- If the search was broadened, confidence is capped at Medium.
- A salary band is only quoted when at least 5 postings disclose pay.
- An insight's posting count is recomputed from the stats (a skills insight uses the weakest skill it mentions), so a weak claim cannot get a strong tag.

### Self-learning memory

`scout/memory.py` keeps a small SQLite file (`.scout_memory.db`, git-ignored):

- **plans**: search plans that produced enough postings, or that you edited at the approval pause. A repeat request skips the planning call.
- **tags**: the LLM's per-posting tags, keyed by role and posting id. Postings already read are not sent to the LLM again.

In a test, the second run of the same request reused 40 of 40 posting tags. Reused tags are not refreshed, so a posting edited after it was tagged keeps its old tag.

### Failure handling

| Case | Behaviour |
|---|---|
| Vague answers to questions | Capped at 2 rounds, then proceeds and records its assumptions |
| Very few postings | Broadens twice, then reports the low count with Low confidence |
| More than 200 postings | Parallel batches; total capped at the most recent `MAX_POSTINGS` |
| Messy or missing pay | Only postings with pay are used; shares are reported; thin data is flagged |
| LLM failure | Retries, then falls back to a second model, then to a plain summary |
| Jobs API failure | Backoff; if every call fails, the brief says it has no real data |

### Known limitations

- Adzuna returns description snippets, not full postings, so some skills are missed.
- Salary period (yearly or hourly) is inferred when not stated.
- Only a minority of postings disclose pay (7 of 23 in the Delhi sample), so salary bands can rest on few postings.
- The hiring outlook has no supply-side data (number of candidates); it is a judgement from demand signals.
- `MemorySaver` is in-process, so a paused run is lost if the server restarts. Run one worker.

## Project layout

```
main.py                 command-line entry (--approve-plan)
server.py               FastAPI: POST /api/runs, /api/runs/{id}/start, /api/runs/{id}/resume (streaming)
scout/                  graph.py, nodes.py, state.py, models.py, tools.py, llm.py, stats.py,
                        prompts.py, render.py, memory.py, config.py, preflight.py
web/                    built React app served by server.py
frontend/               React source (Vite)
tests/                  test_offline.py, test_server.py (fake LLM and fake Adzuna data)
samples/                example runs: a clear request and an ambiguous one
```
