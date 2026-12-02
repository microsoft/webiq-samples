# Auto base prompt

Optional instructions for agents that research and answer questions using
WebIQ Auto. The skill encourages complete initial questions, careful reading
of evidence, and focused follow-up searches.

It aims to balance answer completeness with efficient search and token usage.
It does not change Auto itself or guarantee accuracy, token savings, lower
total cost, or lower latency.

## Prerequisites

- An agent with access to WebIQ Auto.
- Support for independent parallel tool calls if you want parallel follow-ups.
- Optionally, an agent-side wrapper exposing a `maxResults` control.
  This is not an Auto endpoint parameter. No wrapper is included here.

## Install

For agents that support skill folders, copy `auto-base-prompt/` into the
agent's documented skills directory.

For other agents, include the body of `SKILL.md`—everything after the closing
front-matter delimiter—with the task in the user message. Keep the existing
system instructions unchanged.

Instruction placement can affect behavior. Validate your chosen placement
and agent configuration before adoption.

## How it works

- Start with the complete natural-language question and its constraints.
- Read the returned evidence before deciding whether another search is needed.
- Check coverage before settling rankings, comparisons, or exhaustive lists.
- Search only for unresolved facts and preserve uncertainty in the answer.
- When supported by your wrapper, request eight results for broad searches
  and four for focused follow-ups.

## Validate in your setup

Compare the same agent with and without the skill on representative tasks,
including difficult identification, comparison, and coverage questions.
Keep the model, tools, existing instructions, and execution limits fixed.

Measure answer correctness, completeness, citations, agent tokens, search
calls, total cost including search charges, and latency.

This version includes wording changes from the supplied prompt. No benchmark
results are claimed for this exact version; results from other prompt variants
should not be assumed to apply.

## Data handling and cost

These instruction files add no executable code, logging, or telemetry.
Your agent, model provider, and WebIQ integration retain their own data-handling
behavior and charges.
