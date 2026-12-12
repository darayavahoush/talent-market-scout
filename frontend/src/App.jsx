import Icon from "./icons.jsx";
import { useRef, useState } from "react";
import About from "./About.jsx";
const API = import.meta.env.VITE_API_BASE || "";
import { Sky, Cloud, Pine, RoundTree, Tuft, Flower, Scout, Fox, JobCard } from "./parts.jsx";

const STOPS = ["Understand", "Plan", "Fetch", "Read", "Brief"];
const NODE2STOP = { intake: 0, clarify: 0, plan_search: 1, approve_plan: 1, fetch: 2, broaden: 2, analyse_batch: 3, aggregate: 3, write_brief: 4 };
const WORKING = ["Reading your request…", "Drafting a search plan…", "Pulling live job postings…", "Reading postings and tagging skills…", "Writing the brief…"];
const fmt = (n) => (n == null ? "n/a" : Number(n).toLocaleString());

async function stream(url, body, onEvent) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error("The server answered " + r.status);
  const reader = r.body.getReader(), dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
      if (chunk.startsWith("data: ")) onEvent(JSON.parse(chunk.slice(6)));
    }
  }
}

function Scene({ stop, paused }) {
  const x = 70 + Math.min(stop, 5) * 92;
  return (
    <svg viewBox="0 0 600 330" preserveAspectRatio="xMidYMax slice" role="img" aria-label="A scout with binoculars and a fox on a trail through hills">
      <Sky id="h" w={600} h={330} sunX={470} sunY={120} r={46} />
      <Cloud x={90} y={90} s={1} /><Cloud x={350} y={60} s={.8} /><Cloud x={520} y={150} s={.7} />
      <path d="M0 210 Q90 150 190 200 T380 190 T600 175 V330 H0z" style={{ fill: "var(--c-hill-3)" }} />
      <path d="M0 240 Q120 190 240 235 T460 225 T600 220 V330 H0z" style={{ fill: "var(--c-hill-2)" }} />
      <Pine x={40} y={250} s={1.2} /><Pine x={75} y={256} s={.9} tone={2} /><Pine x={540} y={240} s={1.3} /><Pine x={575} y={250} s={.9} tone={2} />
      <path d="M0 275 Q150 250 300 272 T600 262 V330 H0z" style={{ fill: "var(--c-hill-1)" }} />
      <path d="M-10 300 Q200 268 330 288 T610 280" style={{ fill: "none", stroke: "var(--c-wood)", strokeWidth: 16, strokeLinecap: "round", opacity: .35 }} />
      <RoundTree x={470} y={285} s={1.1} /><Tuft x={160} y={296} /><Tuft x={400} y={300} s={1.2} />
      <Flower x={120} y={300} /><Flower x={430} y={304} c="marigold" /><Flower x={250} y={306} c="plum" />
      <JobCard x={x + 120} y={150} r={-12} s={.9} delay={0} /><JobCard x={x + 190} y={120} r={9} s={.7} tone="teal" delay={.8} />
      <JobCard x={x + 60} y={105} r={14} s={.6} tone="marigold" delay={1.6} />
      <g className="walker" style={{ transform: `translateX(${x}px)` }}>
        <Scout x={0} y={296} s={.78} bob={!paused && stop > 0} />
        <Fox x={-62} y={298} s={.55} flip />
      </g>
    </svg>
  );
}

function Pause({ p, onResume }) {
  const [vals, setVals] = useState(() => (p.type === "clarify" ? p.questions.map(() => "") : [p.plan?.title_variants.join(", ")]));
  const set = (i, v) => setVals(vals.map((x, j) => (j === i ? v : x)));
  const submit = (e) => {
    e.preventDefault();
    if (p.type === "clarify") return onResume(vals.map((v) => v.trim()));
    const t = vals[0].split(",").map((s) => s.trim()).filter(Boolean);
    onResume({ title_variants: t.length ? t : p.plan.title_variants }); // never send {}: LangGraph ignores an empty dict resume
  };
  return (
    <form className="sheet" onSubmit={submit}>
      {p.type === "clarify" ? (<>
        <h2><Icon name="fox" size="1.2em"/> Before I search, a few questions</h2><p>Short answers are fine.</p>
        {p.questions.map((q, i) => (<label key={i}>{q}<input required autoFocus={i === 0} value={vals[i]} onChange={(e) => set(i, e.target.value)} style={{ width: "100%", marginTop: 6 }} /></label>))}
        <button className="go">Send answers</button>
      </>) : (<>
        <h2><Icon name="map" size="1.2em"/> Here is the search plan</h2><p>Edit the job titles if you want, then run it.</p>
        <dl><dt>Where</dt><dd>{p.plan.where} ({p.plan.country_code})</dd><dt>Postings from the last</dt><dd>{p.plan.max_days_old} days</dd><dt>Wants at least</dt><dd>{p.plan.min_relevant} relevant postings</dd></dl>
        <label>Job titles, separated by commas<textarea rows={2} value={vals[0]} onChange={(e) => set(0, e.target.value)} style={{ width: "100%", marginTop: 6 }} /></label>
        <button className="go">Run this plan</button>
      </>)}
    </form>
  );
}

function download(name, text, type) {
  const u = URL.createObjectURL(new Blob([text], { type })), a = document.createElement("a");
  a.href = u; a.download = name; a.click(); URL.revokeObjectURL(u);
}


const EXPLAIN = {
  intake: ["Understood your request", "An LLM turns your sentence into a typed schema and decides if it is clear. If not, the graph calls interrupt() and pauses here."],
  clarify: ["Asked you to clarify", "interrupt() froze the run. Your answer resumes the same thread through the checkpointer."],
  plan_search: ["Planned the search", "Title variants, location and date window are fixed up front, so every later call is traceable to this plan."],
  approve_plan: ["Waited for your OK", "A second pause lets a human edit the plan before any API call is spent."],
  fetch: ["Fetched real postings", "search_jobs is a @tool bound to the model. Results are de-duplicated, then a conditional edge asks: are there enough?"],
  broaden: ["Too few postings, so it looped back", "A conditional edge sent the graph back to fetch with a wider date window. It can do this at most twice."],
  analyse_batch: ["Read postings in parallel", "The Send API fans out batches of 50. The LLM only tags relevance and skills; it never does the maths."],
  aggregate: ["Did the maths in code", "Medians, quartiles, counts and top employers are computed in Python, so every number traces back to real postings."],
  write_brief: ["Wrote the brief", "A Pydantic schema forces structured output. Confidence tags are assigned by code from posting counts, not by the model."],
};
function Notes({ log }) {
  const groups = [];
  log.forEach(([n, t]) => { const g = groups[groups.length - 1]; g && g.n === n ? g.t.push(t) : groups.push({ n, t: [t] }); });
  return (
    <section className="field">
      <h3>Field notes: what the agent just did, and why</h3>
      {groups.map((g, i) => (
        <article key={i}><span className="no">{i + 1}</span>
          <div><h4>{(EXPLAIN[g.n] || [g.n])[0]}</h4><p>{(EXPLAIN[g.n] || [])[1]}</p>
            <ul>{g.t.map((x, k) => <li key={k}>{x}</li>)}</ul></div></article>))}
    </section>
  );
}
function Funnel({ rn, pay }) {
  const rows = [["Fetched", rn.postings_fetched], ["Read by the LLM", rn.postings_analysed], ["Relevant", rn.postings_relevant], ["Disclose pay", pay.n_with_pay || 0]];
  const max = Math.max(1, rows[0][1]);
  return (<><h3>From postings to answer</h3><ul className="funnel">{rows.map(([k, v]) => (
    <li key={k}><span>{k}</span><div className="bar"><i style={{ width: ((v || 0) / max) * 100 + "%" }} /></div><b>{fmt(v)}</b></li>))}</ul></>);
}
function Trust({ rn, pay }) {
  const pct = pay.pct_with_pay || 0;
  const rows = [
    [rn.postings_relevant >= 30, `${fmt(rn.postings_relevant)} relevant postings`, "30 or more gives High confidence; fewer lowers it."],
    [pct >= 30, `${pct}% of postings show pay`, "The salary band only reflects postings that disclose pay."],
    [rn.retries_used === 0, rn.retries_used ? `Search widened ${rn.retries_used} time(s)` : "No widening needed", "Widening adds older postings, so confidence is capped at Medium."],
  ];
  return (<><h3>Can you trust this brief?</h3><ul className="trust">{rows.map(([ok, a, b]) => (
    <li key={a} data-ok={ok}><i>{ok ? <Icon name="check"/> : <Icon name="alert"/>}</i><div><b>{a}</b><small>{b}</small></div></li>))}</ul></>);
}

function Brief({ b, s, md, onAgain }) {
  const r = b.recommendations, pay = s.pay || {}, rec = s.recency || {}, rn = b.run_notes;
  const mem = (rn.assumptions || []).filter((a) => a.startsWith("Memory:"));
  const skills = (s.skills || []).slice(0, 10), max = Math.max(1, ...skills.map((x) => x.pct));
  return (
    <section className="brief">
      <h2>{b.role} in {b.location}</h2>
      <div className="grid">
        <div>
          <p className="verdict"><span>{b.hiring_outlook.rating}</span></p>
          <p>{b.hiring_outlook.reason}</p>
          {rn.postings_relevant < 10 && <p className="warn">Only {rn.postings_relevant} relevant postings were found, so treat everything here as a direction, not a fact.</p>}
          <p style={{ fontFamily: "var(--serif)", fontSize: 19 }}>{b.summary}</p>
          <Trust rn={rn} pay={pay} />
          <h3>What the postings say</h3>
          <ul className="insights">{b.insights.map((i, k) => (
            <li key={k}><p>{i.statement}</p><div className="meta"><span className={"conf " + i.confidence} title={i.confidence_reason}>{i.confidence} confidence</span><span>from {fmt(i.n_postings)} postings</span></div></li>))}</ul>
          <h3>How this was made</h3>
          <details className="notes"><summary>Run notes</summary><ul>
            <li>{fmt(rn.postings_fetched)} fetched, {fmt(rn.postings_analysed)} read, {fmt(rn.postings_relevant)} relevant; widened {rn.retries_used} time(s).</li>
            {rn.questions_and_answers.map((q, i) => <li key={i}>Asked: {q.question} You said: {q.answer}</li>)}
            {rn.assumptions.map((a, i) => <li key={"a" + i}>{a}</li>)}</ul></details>
        </div>
        <aside>
          {mem.length > 0 && <div className="learn"><b><Icon name="brain"/> Self-learning: cheaper than the last run</b>{mem.map((m, i) => <p key={i}>{m.replace("Memory: ", "")}</p>)}</div>}
          <Funnel rn={rn} pay={pay} />
          <h3>Recommendation</h3>
          <div className="card"><p><b>Job title: </b>{r.suggested_title}</p><p><b>Salary band: </b>{r.salary_band}</p><p><b>Lead the ad with: </b>{r.top_skills.join(", ") || "n/a"}</p></div>
          <h3>The numbers</h3>
          <dl className="ledger">
            {[["Relevant postings", fmt(s.n_relevant)], ["Postings that show pay", s.pay ? `${pay.pct_with_pay}% (${fmt(pay.n_with_pay)})` : "n/a"],
              ["Median pay per year", pay.median ? `${pay.currency} ${fmt(pay.median)}` : "n/a"], ["Median posting age", rec.median_age_days != null ? `${rec.median_age_days} days` : "n/a"],
              ["Posted in the last week", rec.pct_last_7d != null ? `${rec.pct_last_7d}%` : "n/a"]].map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
          </dl>
          {skills.length > 0 && <><h3>Skills asked for</h3><ul className="skills">{skills.map((x) => (
            <li key={x.skill} title={`${x.postings} postings`}><span>{x.skill}</span><div className="bar"><i style={{ width: (x.pct / max) * 100 + "%" }} /></div><span>{x.pct}%</span></li>))}</ul></>}
          {(s.top_employers || []).length > 0 && <><h3>Who is hiring most</h3><ol>{s.top_employers.slice(0, 6).map((e) => <li key={e.name}>{e.name}, {e.postings} postings</li>)}</ol></>}
        </aside>
      </div>
      <div className="actions">
        <button onClick={() => download("brief.json", JSON.stringify(b, null, 2), "application/json")}>Download JSON</button>
        <button onClick={() => download("brief.md", md, "text/markdown")}>Download Markdown</button>
        <button onClick={onAgain}>Scout another role</button>
      </div>
    </section>
  );
}

export default function App() {
  const [role, setRole] = useState(""), [loc, setLoc] = useState(""), [approve, setApprove] = useState(false);
  const [phase, setPhase] = useState("idle"), [stop, setStop] = useState(0), [done, setDone] = useState(-1);
  const [say, setSay] = useState("Tell the scout what you need."), [log, setLog] = useState([]);
  const [pause, setPause] = useState(null), [err, setErr] = useState(""), [res, setRes] = useState(null);
  const [view, setView] = useState(location.hash === "#how" ? "about" : "scout");
  const go = (v) => { setView(v); location.hash = v === "about" ? "how" : ""; window.scrollTo(0, 0); };
  const runId = useRef(null), top = useRef(null);

  const onEvent = (ev) => {
    if (ev.type === "node") {
      const k = NODE2STOP[ev.name];
      if (k != null) { setStop(k); if (ev.name !== "analyse_batch") setDone((d) => Math.max(d, k)); }
      setLog((l) => [...l, ...(ev.detail || []).map((t) => [ev.name, t])]);
      const n = NODE2STOP[(ev.next || [])[0]]; if (n != null) setSay(WORKING[n]);
    } else if (ev.type === "interrupt") { setPhase("paused"); setPause(ev.payload); setSay("The scout is waiting on you."); }
    else if (ev.type === "done") { setPhase("done"); setStop(5); setDone(4); setRes(ev); setSay("Done. The brief is below."); }
    else if (ev.type === "error") { setPhase("idle"); setErr(ev.message); setSay("Stopped."); }
  };
  const start = async (e) => {
    e.preventDefault();
    if (!role.trim() || !loc.trim()) return setSay("Fill in both the role and the place.");
    setPhase("running"); setErr(""); setPause(null); setRes(null); setLog([]); setStop(0); setDone(-1); setSay(WORKING[0]);
    try {
      runId.current = (await (await fetch(`${API}/api/runs`, { method: "POST" })).json()).id;
      await stream(`${API}/api/runs/${runId.current}/start`, { request: `${role.trim()}, ${loc.trim()}`, approve_plan: approve }, onEvent);
    } catch (x) { setPhase("idle"); setErr(x.message); }
  };
  const resume = async (value) => {
    setPause(null); setPhase("running"); setSay("Picking up where it left off…");
    try { await stream(`${API}/api/runs/${runId.current}/resume`, { value }, onEvent); } catch (x) { setPhase("idle"); setErr(x.message); }
  };
  const state = (i) => (phase === "done" || i <= done ? "done" : i === stop && phase === "paused" ? "paused" : i === stop && phase === "running" ? "active" : "idle");

  return (
    <div className="wrap" ref={top}>
      <nav className="nav"><b><Icon name="compass"/> Scout</b><span><button className={view === "scout" ? "on" : ""} onClick={() => go("scout")}>Scout a role</button><button className={view === "about" ? "on" : ""} onClick={() => go("about")}>How it works</button></span></nav>
      {view === "about" ? <About onStart={() => go("scout")} /> : (<>
      <div className="hero">
        <Scene stop={phase === "idle" ? 0 : stop} paused={phase !== "running"} />
        <div className="tag"><h1>Talent Market Scout</h1><p>An agent that scouts live job postings so you don't have to.</p></div>
      </div>
      <form className="ask" onSubmit={start}>
        <div className="q">How hard is it to hire a <input value={role} onChange={(e) => setRole(e.target.value)} placeholder="data analyst" size={Math.max(12, role.length + 1)} /> in <input value={loc} onChange={(e) => setLoc(e.target.value)} placeholder="Bangalore" size={Math.max(9, loc.length + 1)} />?</div>
        <div className="row">
          <button className="go" disabled={phase === "running" || phase === "paused"}>Send the scout</button>
          <label className="chk"><input type="checkbox" checked={approve} onChange={(e) => setApprove(e.target.checked)} />Show me the search plan first</label>
          {[["Data Analyst", "Bangalore"], ["Engineer", "Texas"], ["Nurse", "Chicago"]].map(([r, l]) => <button type="button" className="chip" key={r} onClick={() => { setRole(r); setLoc(l); }}>{r}, {l}</button>)}
        </div>
      </form>
      <div className="trail">{STOPS.map((s, i) => <div className="stop" key={s} data-s={state(i)}><i />{s}</div>)}</div>
      <p className="status" aria-live="polite">{say}</p>
      {err && <div className="err"><b>The run stopped. </b>{err} Check the terminal running the server, then start again.</div>}
      {pause && <Pause p={pause} onResume={resume} />}
      {log.length > 0 && <Notes log={log} />}
      {res && <Brief b={res.brief} s={res.stats || {}} md={res.brief_md} onAgain={() => { setPhase("idle"); setRes(null); top.current.scrollIntoView({ behavior: "smooth" }); }} />}
    </>)}
    </div>
  );
}
