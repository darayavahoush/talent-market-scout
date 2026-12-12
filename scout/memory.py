"""Long-term memory on the LangGraph Store API.
Plans, posting tags and skill aliases learned in one run are reused by the next."""
from langgraph.store.memory import InMemoryStore

STORE = InMemoryStore()


def _n(*parts) -> str:
    return "|".join(str(p).strip().lower() for p in parts)


def _bump(name, by=1):
    item = STORE.get(("stats",), name)
    STORE.put(("stats",), name, {"n": (item.value["n"] if item else 0) + by})


def recall_plan(role, location):
    item = STORE.get(("plans",), _n(role, location))
    if item:
        _bump("plans_reused")
    return item.value if item else None


def save_plan(role, location, plan):
    STORE.put(("plans",), _n(role, location), dict(plan))


def recall_tags(role, ids):
    out = {}
    for i in ids:
        item = STORE.get(("tags", _n(role)), str(i))
        if item:
            out[str(i)] = item.value
    if out:
        _bump("tags_reused", len(out))
    return out


def save_tags(role, tags: dict):
    for i, tag in tags.items():
        STORE.put(("tags", _n(role)), str(i), dict(tag))


def canon_skill(skill):
    item = STORE.get(("aliases",), _n(skill))
    return item.value["canon"] if item else skill


def learn_alias(raw, canon):
    if _n(raw) != _n(canon):
        STORE.put(("aliases",), _n(raw), {"canon": canon})


def savings():
    return {i.key: i.value["n"] for i in STORE.search(("stats",))}
