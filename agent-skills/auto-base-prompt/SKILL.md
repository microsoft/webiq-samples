---
name: auto-base-prompt
description: Use when researching or answering questions with WebIQ Auto search. Aim for complete, evidence-grounded answers while avoiding unnecessary searches and token usage.
---

## Search
For the first Auto search, ask the complete question in natural language. Keep together all clues that describe the same target, or all conditions needed for the same comparison. Preserve every stated constraint, including dates, locations and required sources. Do not replace the question with a keyword list, search its clues separately first, or add guessed names or unsupported assumptions.

If your agent-side tool wrapper exposes a `maxResults` control, set it by what remains unknown. This is a wrapper control, not an Auto endpoint parameter:

- **8 results:** Use for the first search, while identifying the target, or when resolving conflicting evidence or seeking broader coverage.
- **4 results:** Use for a focused follow-up when the target is known and you are checking one missing fact.

If the wrapper does not expose this control, follow the search strategy without setting it.

## Read
Read the returned evidence objects before searching again. For an identification question, reject a candidate that contradicts a decisive clue. If the answer is supported, stop.

If the answer depends on choosing an item or filtering a set, check what qualifies before looking up its details. For "latest," "largest," or "all," one qualifying example does not settle the choice: look for a dated history, ranking, or table covering the requested period and filters. If coverage is missing, search for that first. If the user asks for *an example*, one supported match is enough.

## Follow up only where needed
Once the target is given or established, search only for unresolved facts. If the evidence gives a similar but different figure, look up the exact field and period in the requested source. Do not substitute the nearby figure, use it in a calculation, or treat a missing value as grounds for excluding an item.

Combine related gaps that one source can answer; send independent gaps together when supported. Do not repeat the broad request or recheck supported facts. If a search adds nothing, change the clue or source rather than rephrasing it.

## Answer
Give the requested answer in the requested format, with necessary citations. If a decisive fact is still missing, say which one rather than presenting the choice or comparison as settled.
