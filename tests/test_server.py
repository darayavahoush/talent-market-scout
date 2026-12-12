"""Server test with fake LLM and fake Adzuna. Run: python -m tests.test_server"""
import json
import os

os.environ.update({"ANTHROPIC_API_KEY": "x", "ADZUNA_APP_ID": "x", "ADZUNA_APP_KEY": "y"})
from unittest.mock import patch

from fastapi.testclient import TestClient

from scout import nodes
from tests.test_offline import fake_get, fake_structured_call


def events(client, url, body):
    out = []
    with client.stream("POST", url, json=body) as r:
        assert r.status_code == 200, r.text
        for line in r.iter_lines():
            if line.startswith("data: "):
                out.append(json.loads(line[6:]))
    return out


if __name__ == "__main__":
    import server
    c = TestClient(server.app)
    with patch.object(nodes, "structured_call", fake_structured_call), \
         patch.object(nodes, "choose_tool_calls", lambda plan, level: [{"what": v} for v in plan["title_variants"]]), \
         patch("scout.tools.requests.get", fake_get):
        rid = c.post("/api/runs").json()["id"]
        ev = events(c, f"/api/runs/{rid}/start", {"request": "Engineer, Texas", "approve_plan": False})
        assert ev[-1]["type"] == "interrupt" and ev[-1]["payload"]["type"] == "clarify", ev[-1]
        print("paused with:", ev[-1]["payload"]["questions"])
        ev = events(c, f"/api/runs/{rid}/resume", {"value": ["software", "Austin"]})
        assert ev[-1]["type"] == "done", ev[-1]
        print("nodes seen:", [e["name"] for e in ev if e["type"] == "node"][:8], "...")
        assert ev[-1]["stats"]["n_relevant"] > 0 and ev[-1]["brief"]["role"]

        rid = c.post("/api/runs").json()["id"]
        ev = events(c, f"/api/runs/{rid}/start", {"request": "Data Analyst, Bangalore", "approve_plan": True})
        assert ev[-1]["payload"]["type"] == "approve_plan"
        ev = events(c, f"/api/runs/{rid}/resume", {"value": {"title_variants": ["Data Analyst", "BI Analyst"]}})
        assert ev[-1]["type"] == "done"
        print("plan-approval flow OK")
