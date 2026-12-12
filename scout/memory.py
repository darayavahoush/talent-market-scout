"""Self-learning memory: a small SQLite file that makes every run cheaper than the last.
  plans - full search plans that produced enough postings (skips the planning LLM call);
          also updated when you edit a plan at the approval pause
  tags  - the LLM's per-posting tags, keyed by role + posting id (skips re-reading postings)
  aliases - skill spellings merged once (not wired in yet)"""
import json, os, re, sqlite3

DB = os.getenv("SCOUT_MEMORY_DB", ".scout_memory.db")

def _c():
    c = sqlite3.connect(DB, timeout=30)
    c.executescript("""
      CREATE TABLE IF NOT EXISTS plans(k TEXT PRIMARY KEY, plan TEXT, uses INT DEFAULT 1);
      CREATE TABLE IF NOT EXISTS tags(k TEXT PRIMARY KEY, tag TEXT);
      CREATE TABLE IF NOT EXISTS aliases(raw TEXT PRIMARY KEY, canon TEXT, hits INT DEFAULT 1);
      CREATE TABLE IF NOT EXISTS stats(name TEXT PRIMARY KEY, n INT DEFAULT 0);""")
    return c

def _n(x): return re.sub(r"\s+", " ", str(x).lower()).strip()
def _key(role, location): return f"{_n(role)}|{_n(location)}"

def _bump(c, name, by=1):
    c.execute("INSERT INTO stats(name,n) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET n=n+?", (name, by, by))

def recall_plan(role, location):
    c = _c()
    try:
        r = c.execute("SELECT plan FROM plans WHERE k=?", (_key(role, location),)).fetchone()
        if r:
            c.execute("UPDATE plans SET uses=uses+1 WHERE k=?", (_key(role, location),)); _bump(c, "plan_hits"); c.commit()
            return json.loads(r[0])
    finally:
        c.close()
    return None

def save_plan(role, location, plan):
    c = _c()
    try:
        c.execute("INSERT INTO plans(k,plan) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET plan=excluded.plan",
                  (_key(role, location), json.dumps(plan))); c.commit()
    finally:
        c.close()

def recall_tags(role, pids):
    """-> {posting_id: tag_dict} for postings already read for this role."""
    ns, out, pids = _n(role), {}, [str(p) for p in pids]
    c = _c()
    try:
        for i in range(0, len(pids), 400):
            ch = pids[i:i + 400]
            q = ",".join("?" * len(ch))
            for k, t in c.execute(f"SELECT k,tag FROM tags WHERE k IN ({q})", [f"{ns}::{p}" for p in ch]):
                out[k.split("::", 1)[1]] = json.loads(t)
        _bump(c, "posting_hits", len(out)); c.commit()
    finally:
        c.close()
    return out

def save_tags(role, tags):
    ns = _n(role)
    c = _c()
    try:
        c.executemany("INSERT OR REPLACE INTO tags VALUES(?,?)", [(f"{ns}::{p}", json.dumps(t)) for p, t in tags.items()]); c.commit()
    finally:
        c.close()

def canon_skill(skill):
    c = _c()
    try:
        r = c.execute("SELECT canon FROM aliases WHERE raw=?", (_n(skill),)).fetchone()
        return r[0] if r else skill
    finally:
        c.close()

def learn_alias(raw, canon):
    if _n(raw) != _n(canon):
        c = _c()
        try:
            c.execute("INSERT OR REPLACE INTO aliases(raw,canon,hits) VALUES(?,?,1)", (_n(raw), canon)); c.commit()
        finally:
            c.close()

def savings():
    c = _c()
    try:
        return dict(c.execute("SELECT name,n FROM stats").fetchall())
    finally:
        c.close()
