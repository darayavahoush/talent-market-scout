"""Typed graph state. Fields with a reducer (operator.add) are append-only, so parallel
Send branches and repeated loops accumulate instead of overwriting."""
import operator
from typing import Annotated, TypedDict


class ScoutState(TypedDict, total=False):
    # input
    raw_request: str                                  # what the user typed
    approve_plan: bool                                # enable the optional 2nd pause
    # intake / clarify
    parsed: dict                                      # ParsedRequest as dict
    is_clear: bool                                    # drives the clarify-or-skip edge
    questions: list[str]                              # questions shown to the user
    qa: Annotated[list[dict], operator.add]           # accumulated Q&A (grows per round)
    clarify_rounds: int                               # loop guard
    # plan / fetch
    plan: dict                                        # SearchPlan as dict
    retries: int                                      # broaden attempts used (max 2)
    postings: list[dict]                              # deduped, pre-filtered postings
    dupes_removed: int
    fetch_failed: bool                                # every API call errored
    fetch_log: Annotated[list[str], operator.add]     # one line per tool call (traceability)
    # analysis
    batch_results: Annotated[list[dict], operator.add]  # one entry per parallel batch
    stats: dict                                       # computed deterministically
    # output
    brief: dict
    brief_md: str
    notes: Annotated[list[str], operator.add]         # assumptions / caveats for run notes


class BatchInput(TypedDict):
    """Private input for each parallel analyse_batch branch (Send API)."""
    batch: list[dict]
    batch_idx: int
    role: str
    location: str
