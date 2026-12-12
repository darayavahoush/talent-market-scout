# Talent Market Scout Agent

A human-in-the-loop agent (LangGraph + LangChain) that turns a hiring request such as
`"Data Analyst, Bangalore"` into an evidence-backed market brief: how many jobs are open,
what they pay, which skills employers want, and how hard the role will be to hire.

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then fill in the keys
```
You need an LLM key (Anthropic / OpenAI / Google) and a free [Adzuna](https://developer.adzuna.com/) app id + key.

## Run
```bash
python main.py "Data Analyst, Bangalore"                 # clear request, goes straight through
python main.py "Engineer, Texas"                         # ambiguous: pauses and asks questions
python main.py "Data Analyst, Bangalore" --approve-plan  # adds a second pause to approve the plan
python -m tests.test_offline                             # offline test, no API keys needed
```
Output is printed and saved to `samples/<request>/` (`brief.json`, `brief.md`, `questions.json`).

## Graph
```mermaid
flowchart TD
  S([start]) --> intake
  intake -->|unclear| clarify[clarify: interrupt]
  clarify --> intake
  intake -->|clear| plan_search
  plan_search -->|--approve-plan| approve_plan[approve_plan: interrupt]
  plan_search --> fetch
  approve_plan --> fetch
  fetch -->|too few, retries < 2| broaden --> fetch
  fetch -->|enough, or retries used up| analyse_batch[analyse_batch x N via Send]
  fetch -->|nothing fetched| aggregate
  analyse_batch --> aggregate --> write_brief --> E([end])
```

## Design decisions
- **LLM does language work, code does maths.** The LLM tags each posting (relevant? which skills?) and writes prose.
  Medians, quartiles, counts, pay-disclosure share and top employers are computed in `scout/stats.py`.
- **Confidence tags are set in code** from the posting count behind each insight: High >= 30, Medium 10-29, Low < 10,
  and capped at Medium if the search had to be broadened.
- **Predicted salaries are excluded.** Adzuna flags estimated salaries; only advertised pay counts as "disclosed".
- **Tool calling:** `search_jobs` is a `@tool` bound to the model, which chooses the calls (title variants, widening on retries).
  The country is forced from the plan so the model cannot drift.
- **Failure handling:** API backoff on 429/5xx/timeouts, LLM retry then fallback model, failed batches are excluded and noted,
  naive intake parsing if the LLM is down, zero-posting runs produce an explicit "unverified" brief.

## Known limitations
- Adzuna returns a ~500 character description snippet, so skill extraction sees only part of each posting.
- Salary periods: Adzuna annualises most values; values < 100 are treated as hourly (x2080), values 100-999 are dropped.
- No currency conversion; pay is reported in the market's local currency.
- Hiring outlook is a judgement from posting-side signals only. There is no supply-side (candidate) data.
- Skill de-duplication uses an alias table plus the LLM's canonical naming; unusual variants can slip through.
- Dedupe is by id or (title, company, location), so the same job reposted with a changed title is counted twice.
