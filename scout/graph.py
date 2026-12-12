from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from . import nodes as n
from .memory import STORE
from .state import ScoutState


def build_graph(checkpointer=None, store=None):
    g = StateGraph(ScoutState)
    for name, fn in [("intake", n.intake), ("clarify", n.clarify), ("plan_search", n.plan_search),
                     ("approve_plan", n.approve_plan), ("fetch", n.fetch), ("broaden", n.broaden),
                     ("analyse_batch", n.analyse_batch), ("aggregate", n.aggregate),
                     ("write_brief", n.write_brief)]:
        g.add_node(name, fn)

    g.add_edge(START, "intake")
    g.add_conditional_edges("intake", n.route_after_intake, ["clarify", "plan_search"])  # clarify or skip
    g.add_edge("clarify", "intake")                                                      # re-parse with answers
    g.add_conditional_edges("plan_search", n.route_after_plan, ["approve_plan", "fetch"])
    g.add_edge("approve_plan", "fetch")
    g.add_conditional_edges("fetch", n.route_after_fetch, ["broaden", "aggregate", "analyse_batch"])
    g.add_edge("broaden", "fetch")                                                       # retry loop
    g.add_edge("analyse_batch", "aggregate")                                             # fan-in
    g.add_edge("aggregate", "write_brief")
    g.add_edge("write_brief", END)
    return g.compile(checkpointer=checkpointer or MemorySaver(), store=store or STORE)
