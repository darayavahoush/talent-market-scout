const STEPS = [
  ["1", "Understand", "intake", "An LLM turns your sentence into a typed schema (role, location, country, seniority) and decides whether it is clear. \"Engineer, Texas\" is not: which kind of engineer? Unclear requests go to the pause below. After 2 rounds of questions it stops asking and proceeds with stated assumptions, so vague answers can never loop forever."],
  ["2", "Plan", "plan_search", "It builds a search plan: up to 5 title variants (\"AI Engineer\", \"Machine Learning Engineer\"...), the country, a date window of 7 to 90 days, and how many relevant postings it wants. If it has solved this role and place before, it reuses the saved plan and skips this LLM call."],
  ["3", "Fetch", "fetch", "The model is given search_jobs, a tool wrapping the Adzuna jobs API, and chooses the calls itself, one per title variant, two pages each. The country is forced from the plan so the model cannot drift. Results are filtered by title match, then de-duplicated across calls. Rate limits and timeouts are retried with backoff."],
  ["4", "Check and broaden", "broaden", "A conditional edge counts the relevant postings. Too few and the graph loops back to Fetch with a wider window, at most twice. Anything it widened is flagged later, and confidence is capped."],
  ["5", "Read in parallel", "analyse_batch", "Postings are split into batches of 50 and read at the same time using LangGraph's Send API. The LLM only tags each posting: is it really this role, and which skills does it ask for. Postings it has read in an earlier run are skipped."],
  ["6", "Do the maths", "aggregate", "Code, not the LLM, computes every number: counts, median and middle 50% of pay, share of postings that disclose pay, posting age, top employers, and skills counted once per posting with spelling variants merged."],
  ["7", "Write the brief", "write_brief", "The LLM writes the prose into a Pydantic schema. Code then overwrites each insight's posting count from the computed stats and assigns the confidence tag. The output is JSON and Markdown."],
];
const CODE = [
  ["Reads a request and finds ambiguity", "LLM"], ["Chooses which searches to run", "LLM"], ["Fetches postings", "Code (Adzuna API)"],
  ["Removes duplicates, filters titles", "Code"], ["Tags relevance and skills per posting", "LLM"], ["Medians, quartiles, counts, percentages", "Code"],
  ["Writes the summary and recommendations", "LLM"], ["Posting counts and High/Medium/Low tags", "Code"], ["Salary band wording", "Code"],
];
const LIMITS = [
  "Adzuna returns short description snippets, not full postings, so skills hidden later in a posting are missed.",
  "Only a minority of postings disclose pay (7 of 23 in our Delhi run), so salary bands can rest on very few postings. The brief says so.",
  "Salary period (yearly or hourly) is inferred when a posting does not state it.",
  "The hiring outlook is built from demand signals only. There is no data on how many candidates exist, so it is a judgement, not a measurement.",
  "Memory reuses tags without refreshing them, so a posting that changes after it was read keeps its old tag.",
  "Adzuna's index is not every job on the internet. Coverage varies by country.",
];

export default function About({ onStart }) {
  return (
    <div className="about">
      <h2>How Talent Market Scout works</h2>
      <p className="lede">Before a campaign, a client asks three things: how competitive is hiring for this role in this place, what should we pay, and which skills should the job ad lead with? Answering by hand takes hours and leaves no evidence. This agent answers in about a minute, and every number in its brief traces back to real postings.</p>

      <h3>The journey of one request</h3>
      <div className="steps">{STEPS.map(([n, t, node, d]) => (
        <article key={n}><span className="no">{n}</span><div><h4>{t} <code>{node}</code></h4><p>{d}</p></div></article>))}</div>

      <h3>Where the data comes from</h3>
      <p>There is no database of our own. The agent calls the Adzuna jobs API live, a search over listings collected from many job boards. The only things stored are a small local memory file (below) and the paused state of a run while it waits for you.</p>

      <h3>The agent asks when it should</h3>
      <p>When a request is ambiguous, the graph calls <code>interrupt()</code>. The run freezes, its state is held by a checkpointer, and this page shows you the questions. Your answers resume the same thread with <code>Command(resume=...)</code>. Tick "Show me the search plan first" for a second pause where you can edit the job titles before any search is spent. Nothing before an interrupt may have side effects, because the node re-runs from the top when it resumes.</p>

      <h3>Who does what: the LLM or the code</h3>
      <table className="tbl"><tbody>{CODE.map(([a, b]) => <tr key={a}><td>{a}</td><td><b data-k={b.startsWith("LLM") ? "llm" : "code"}>{b}</b></td></tr>)}</tbody></table>
      <p>This split is deliberate. Language models are good at reading text and bad at arithmetic, so they never produce a number you rely on.</p>

      <h3>How much to trust a brief</h3>
      <p>Each insight carries a posting count and a tag. <b>High</b> means 30 or more postings back it, <b>Medium</b> means 10 to 29, and <b>Low</b> means fewer than 10. If the search had to be widened, nothing is rated above Medium. Salary bands are only quoted when at least 5 postings disclose pay. The Trust check on each brief shows these conditions in plain view.</p>

      <h3>It gets cheaper the more it is used</h3>
      <p>A small local memory (SQLite) saves the search plans that worked and the tags the LLM gave each posting. A repeat request skips the planning call, and postings already read are never sent to the LLM again. In a test, a second run reused all 40 posting tags and spent no tokens on reading.</p>

      <h3>What goes wrong, honestly</h3>
      <ul className="limits">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
      <p>If the LLM fails, calls retry and fall back to a second model. If every jobs API call fails, the brief says so instead of inventing data.</p>

      <h3>Built with</h3>
      <p>Python, LangGraph (StateGraph, interrupt, Command, MemorySaver, Send), LangChain tool calling and structured output with Pydantic, FastAPI with a streaming endpoint, SQLite, and this React interface.</p>
      <button className="go" onClick={onStart}>Try it: send the scout</button>
    </div>
  );
}
