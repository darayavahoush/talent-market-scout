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

import { f, st } from "./util";
import { Sky, Cloud, Pine, Flower, Scout, Fox, JobCard } from "./parts.jsx";

const ART = [
  () => <g><rect x="18" y="20" width="78" height="42" rx="14" style={f("paper")} /><path d="M34 60 l-6 16 l22 -16z" style={f("paper")} />{[38, 54, 70].map((x) => <circle key={x} cx={x} cy="41" r="4.5" style={f("dark")} />)}<rect x="66" y="64" width="76" height="38" rx="14" style={f("coral")} /><text x="104" y="92" textAnchor="middle" fontSize="28" fontWeight="800" fill="#fff">?</text></g>,
  () => <g><path d="M20 30 L60 20 L100 32 L140 22 V100 L100 110 L60 98 L20 108z" style={f("paper")} /><path d="M30 90 Q60 40 90 72 T130 42" style={st("coral", 3, { strokeDasharray: "6 6" })} /><circle cx="130" cy="42" r="8" style={f("marigold")} /><path d="M126 38l8 8M134 38l-8 8" style={st("dark", 2)} /></g>,
  () => <g><JobCard x={52} y={34} r={-10} s={.7} /><JobCard x={84} y={26} r={8} s={.7} tone="teal" delay={.6} /><JobCard x={114} y={40} r={-4} s={.6} tone="marigold" delay={1.2} /><path d="M32 78 H128 L118 108 H42z" style={f("wood")} /><path d="M32 78 H128" style={st("wood-dark", 4)} /><path d="M60 80 L64 106 M80 80 V106 M100 80 L96 106" style={st("wood-dark", 2)} /></g>,
  () => <g><path d="M112 42 A34 34 0 1 0 118 80" style={st("teal", 8)} /><path d="M98 30 L118 40 L102 56z" style={f("teal")} /><text x="80" y="72" textAnchor="middle" fontSize="26" fontWeight="800" fill="var(--c-snow)">2×</text></g>,
  () => <g>{[0, 1, 2].map((i) => <g key={i}><rect x={18 + i * 46} y="18" width="40" height="64" rx="6" style={f("paper")} /><rect x={24 + i * 46} y="28" width="28" height="5" rx="2" style={f("stone")} /><rect x={24 + i * 46} y="40" width="20" height="5" rx="2" style={f("stone")} /><circle cx={38 + i * 46} cy="98" r="10" style={f("teal")} /><path d={`M${33 + i * 46} 98 l4 4 l8 -8`} style={st("snow", 3)} /></g>)}</g>,
  () => <g><rect x="22" y="18" width="116" height="86" rx="6" style={st("wood-dark", 6)} />{[[0, 1, 2, 5, 6], [0, 3, 4, 5], [1, 2, 5, 6, 7]].map((r, i) => <g key={i}><path d={`M28 ${40 + i * 22} H132`} style={st("wood", 2)} />{r.map((x) => <circle key={x} cx={36 + x * 13} cy={40 + i * 22} r="6" style={f(i === 1 ? "marigold" : "coral")} />)}</g>)}</g>,
  () => <g><rect x="38" y="12" width="84" height="96" rx="8" style={f("paper")} /><rect x="52" y="24" width="56" height="6" rx="3" style={f("stone")} /><rect x="52" y="36" width="38" height="6" rx="3" style={f("stone")} /><rect x="54" y="78" width="14" height="20" style={f("teal")} /><rect x="74" y="64" width="14" height="34" style={f("coral")} /><rect x="94" y="52" width="14" height="46" style={f("marigold")} /><circle cx="116" cy="102" r="12" style={f("coral")} /><path d="M110 102 l4 4 l8 -8" style={st("snow", 3)} /></g>,
];
function Tile({ i }) {
  const A = ART[i];
  return <svg viewBox="0 0 160 120" className="tile" role="img" aria-label={STEPS[i][1]}><rect width="160" height="120" rx="18" style={{ fill: "var(--c-sky-b)", opacity: .55 }} /><A /></svg>;
}
function Banner() {
  return (
    <div className="hero banner"><svg viewBox="0 0 600 230" preserveAspectRatio="xMidYMax slice" role="img" aria-label="The scout and fox on a trail">
      <Sky id="ab" w={600} h={230} sunX={510} sunY={70} r={34} /><Cloud x={120} y={70} s={.8} /><Cloud x={380} y={50} s={.6} />
      <path d="M0 150 Q120 100 250 145 T480 135 T600 125 V230 H0z" style={{ fill: "var(--c-hill-3)" }} />
      <path d="M0 185 Q160 150 330 180 T600 170 V230 H0z" style={{ fill: "var(--c-hill-2)" }} />
      <Pine x={470} y={185} s={1} /><Pine x={505} y={190} s={.7} tone={2} /><Pine x={560} y={182} s={.9} />
      <path d="M-10 212 Q200 186 330 202 T610 196" style={{ fill: "none", stroke: "var(--c-wood)", strokeWidth: 14, strokeLinecap: "round", opacity: .35 }} />
      <Flower x={230} y={214} /><Flower x={330} y={218} c="marigold" />
      <Scout x={150} y={214} s={.6} bob /><Fox x={92} y={216} s={.42} flip />
      <JobCard x={250} y={80} r={-10} s={.7} /><JobCard x={300} y={60} r={8} s={.55} tone="teal" delay={.8} />
    </svg><div className="tag"><h2>How Talent Market Scout works</h2></div></div>
  );
}

export default function About({ onStart }) {
  return (
    <div className="about">
      <Banner />
      <p className="lede">Before a campaign, a client asks three things: how competitive is hiring for this role in this place, what should we pay, and which skills should the job ad lead with? Answering by hand takes hours and leaves no evidence. This agent answers in about a minute, and every number in its brief traces back to real postings.</p>

      <h3>The journey of one request</h3>
      <div className="steps">{STEPS.map(([n, t, node, d], i) => (
        <article key={n}><div className="art"><Tile i={i} /><span className="no">{n}</span></div><div><h4>{t} <code>{node}</code></h4><p>{d}</p></div></article>))}</div>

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
