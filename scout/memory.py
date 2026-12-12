"""Self-learning memory: a small SQLite file that makes every run cheaper than the last.

Three things are learned and reused, so the LLM is called less over time:
  1. plans   - title variants that worked for a role+location (skips the planning call)
  2. tags    - relevance + skills per posting id (skips re-reading postings already seen)
  3. aliases - skill spellings merged once (skips fuzzy merging; "PostgreSQL" -> "Postgres")
"""
import json, os, re, sqlite3

DB = os.getenv("SCOUT_MEMORY_DB", ".scout_memory.db")

def _c():
    c = sqlite3.connect(DB)
    c.executescript("""
      CREATE TABLE IF NOT EXISTS plans(k TEXT PRIMARY KEY, titles TEXT, uses INT DEFAULT 1);
      CREATE TABLE IF NOT EXISTS tags(pid TEXT PRIMARY KEY, relevant INT, skills TEXT);
      CREATE TABLE IF NOT EXISTS aliases(raw TEXT PRIMARY KEY, canon TEXT, hits INT DEFAULT 1);
      CREATE TABLE IF NOT EXISTS stats(name TEXT PRIMARY KEY, n INT DEFAULT 0);""")
    return c

def _bump(c, name, by=1):
    c.execute("INSERT INTO stats(name,n) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET n=n+?", (name, by, by))

def _key(role, location):
    n = lambda x: re.sub(r"\s+", " ", x.lower()).strip()
    return f"{n(role)}|{n(location)}"

# 1. plans
def recall_plan(role, location):
    with _c() as c:
        r = c.execute("SELECT titles FROM plans WHERE k=?", (_key(role, location),)).fetchone()
        if r:
            c.execute("UPDATE plans SET uses=uses+1 WHERE k=?", (_key(role, location),)); _bump(c, "plan_hits")
            return json.loads(r[0])
    return None

def save_plan(role, location, titles):
    with _c() as c:
        c.execute("INSERT OR REPLACE INTO plans(k,titles,uses) VALUES(?,?,COALESCE((SELECT uses FROM plans WHERE k=?),0)+1)",
                  (_key(role, location), json.dumps(titles), _key(role, location)))

# 2. per-posting tags
def recall_tags(pids):
    """-> {pid: {"relevant": bool, "skills": [...]}} for postings already read."""
    pids = list(pids)
    out = {}
    with _c() as c:
        for i in range(0, len(pids), 500):
            chunk = pids[i:i + 500]
            q = ",".join("?" * len(chunk))
            for pid, rel, sk in c.execute(f"SELECT pid,relevant,skills FROM tags WHERE pid IN ({q})", chunk):
                out[pid] = {"relevant": bool(rel), "skills": json.loads(sk)}
        _bump(c, "posting_hits", len(out))
    return out

def save_tags(tags):
    with _c() as c:
        c.executemany("INSERT OR REPLACE INTO tags VALUES(?,?,?)",
                      [(pid, int(t["relevant"]), json.dumps(t["skills"])) for pid, t in tags.items()])

# 3. skill aliases
def _norm(s): return re.sub(r"[^a-z0-9+#]+", " ", s.lower()).strip()

def canon_skill(skill):
    n = _norm(skill)
    with _c() as c:
        r = c.execute("SELECT canon FROM aliases WHERE raw=?", (n,)).fetchone()
        if r:
            c.execute("UPDATE aliases SET hits=hits+1 WHERE raw=?", (n,))
            return r[0]
    return skill

def learn_alias(raw, canon):
    if _norm(raw) and _norm(raw) != _norm(canon):
        with _c() as c:
            c.execute("INSERT OR REPLACE INTO aliases(raw,canon,hits) VALUES(?,?,1)", (_norm(raw), canon))

def savings():
    """What the memory has saved so far, for the UI and the write-up."""
    with _c() as c:
        s = dict(c.execute("SELECT name,n FROM stats").fetchall())
    s["llm_calls_avoided_est"] = s.get("plan_hits", 0) + s.get("posting_hits", 0) // 50
    return s
