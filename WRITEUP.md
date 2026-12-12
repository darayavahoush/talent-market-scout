# Write-up (1 page): Talent Market Scout Agent

## Architecture
<!-- Describe the graph and state. Why a typed state? Why do the LLM calls only label/write while code computes statistics? -->

## Human-in-the-loop
<!-- Where it pauses (clarify, optional plan approval), how interrupt() + Command(resume=) + MemorySaver + thread_id resume it,
     and why nodes must be side-effect-free before interrupt() (they re-run on resume). -->

## Failure modes (be honest)
<!-- Snippet-only descriptions, hourly/monthly salary guesses, outlook has no supply-side data, reposted jobs, skill-name variants... -->

## What's next
<!-- Web UI for the pause, deploy, LangGraph Store for currency preference, supply-side data, evals against hand-labelled postings. -->
