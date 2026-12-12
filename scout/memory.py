"""Long-term memory on the LangGraph Store API.
Plans and posting tags learned in one run are reused by the next."""
from langgraph.store.memory import InMemoryStore

STORE = InMemoryStore()


def _k(*parts) -> str:
    return "|".join(str(p).strip().lower() for p in parts)


def recall_plan(role, location):
    item = STORE.get(("plans",), _k(role, location))
    return item.value if item else None


def save_plan(role, location, plan):
    STORE.put(("plans",), _k(role, location), dict(plan))


def recall_tags(role, ids):
    out = {}
    for i in ids:
        item = STORE.get(("tags", _k(role)), str(i))
        if item:
            out[str(i)] = item.value
    return out


def save_tags(role, tags: dict):
    for i, tag in tags.items():
        STORE.put(("tags", _k(role)), str(i), dict(tag))
