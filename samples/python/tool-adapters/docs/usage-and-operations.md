# Tool adapters: usage and operations

This reference explains the adapter integration, bounded failure handling,
display safeguards, and data handling. Start with the [sample README](../README.md)
for prerequisites and setup. This remains an educational example, not a
production reference architecture or a legal compliance guarantee.

## Choosing a model

List model IDs available through your configured Anthropic SDK connection:

```text
python -c "from anthropic import Anthropic; c=Anthropic(); print('\n'.join(m.id for m in c.models.list()))"
```

Choose an exact returned ID that supports tool use and search-result citations.
A Models API listing alone does not establish that every feature is enabled
on a gateway. Then run:

```text
webiq-tool-adapters --model <model-id>
```

Replace `<model-id>` rather than entering the angle brackets literally.
Alternatively, set `ANTHROPIC_MODEL` and run `webiq-tool-adapters`.

## Follow the adapter flow

The core integration is in `src/webiq_tool_adapters/cli.py` and `research.py`:

1. Configure a `WebIQAsyncClient`, binding retrieval settings in application code.
2. Wrap its search method with `claude_tool`. Send the returned definition in
   the model's `tools` array.
3. Validate each model-generated tool name, ID, and query before execution.
4. Execute the adapter handler with the arguments and matching `tool_use_id`.
   The handler returns a user message containing native `tool_result` and
   citation-enabled `search_result` blocks, plus provider metadata.
5. Preserve the assistant turn and use `merge_claude_tool_results` to combine all
   tool results from that turn into one user message. The helper keeps tool
   results before sibling metadata blocks.
6. Continue the bounded model loop, then validate the answer and render its
   native citations as numbered markers and nearby source links.

This excerpt from the client context in `run()` shows the adapter boundary:

```python
from functools import partial
from webiq.adapters import claude_tool, merge_claude_tool_results
from webiq.types import ContentFormat, SafeSearch

search = partial(
    web.web.search,
    content_format=ContentFormat.passage,
    max_results=3,
    max_length=1200,
    safe_search=SafeSearch.strict,
    language="en",
    region="US",
)
definition, execute = claude_tool(
    search, name="search_web", description="Find public web evidence with source citations.",
)

# After validating model tool calls, execute each and combine that turn's results.
result_messages = [
    await execute({"query": query}, tool_use_id=call_id)
    for call_id, query in validated_calls
]
next_user_message = merge_claude_tool_results(result_messages)
```

The excerpt is not a standalone program: `web` is the caller-owned SDK client,
and `validated_calls` comes from the model loop. The running sample additionally
validates returned evidence before adding it to the conversation. Only the
query is model-controlled; retrieval settings are fixed by the application.
There is no arbitrary URL fetch, local file tool, browser execution, or
model-provider search fallback.

## Answers and citations

The renderer preserves the model's text and paragraph order, including context,
explicit assumptions, and caveats. API text-block boundaries are not treated as
boundaries between factual claims and conversational text.

Source markers are added **only** for valid native citation annotations.
The application checks the cited source index, URL, and passage-block range
against evidence actually supplied in this run. It deduplicates source links
by URL and puts titles and full HTTP(S) URLs immediately below the short answer.
It rejects model-invented numeric markers, links, and unsupported markup.

The prompt requires attribution for source-based factual claims, but the
renderer cannot determine whether every claim has adequate citation support.
Unannotated text is neither automatically removed nor given inferred citations.
A wholly unannotated answer still fails. Check claim-level attribution yourself
before relying on or publishing the output.

From the first request, the model receives the current UTC date and instructions
to distinguish upcoming options from past dates and general seasonal advice.
This is guidance, not an automatic event-date verifier.
Thinking and redacted-thinking blocks are never displayed; when returned during
a tool turn, they are preserved in memory for the next model request.

### Options

| Option | Purpose |
| --- | --- |
| `--model <id>` | Override `ANTHROPIC_MODEL` with an available model ID. |
| `--max-verbatim-chars <0-200>` | Lower the copied-text ceiling for a publisher's stricter limit. Default: 200. |
| `--show-uncited` | Label text-block boundaries lacking native citation annotations, without duplicating text or inventing attribution. Normal mode already preserves that text. |
| `--help` | Show help without credentials or network requests. |

## Budgets, costs, and failures

| Limit | Behavior |
| --- | --- |
| Question and generated query | 1-1,000 characters; invalid tool calls stop before search. |
| Web IQ retrieval | At most 3 searches per question, executed sequentially, with at most 3 sources and 1,200 passage characters per source per search. Invalid or oversized native evidence is rejected. |
| Model requests | At most 5: up to 3 tool turns, an answer, and one optional copied-text rewrite. Each allows at most 1,200 output tokens. |
| Timeouts | Web IQ: 30 seconds with a 10-second HTTP connect timeout. Claude: 60 seconds. Overall model/retrieval loop: 240 seconds. |
| Retries | HTTP retries disabled for both SDKs; a 429 stops further retrieval rather than retrying before server guidance permits. One additional billable model call is allowed only to rewrite an over-limit draft, with tools disabled. |

Tool schemas, conversation history, evidence, and metadata consume input tokens.
Web IQ and model billing are separate. A single question can involve multiple
requests; this sample makes no fixed-price or latency promise.

If a follow-up search returns HTTP 429, 500, 502, 503, or 504 after usable
evidence has already been validated, the sample stops retrieval for the rest
of the question, skips remaining search calls in that model turn, and sends
correlated error tool results back to the model. It can answer only from the
earlier evidence. The application displays an incomplete-coverage notice,
and the answer still has to pass all citation and display checks.

No evidence on the first failure means no model answer. Access rejection
(including 401/403), other HTTP failures, malformed/missing evidence, incomplete
model output, and invalid citations still stop the run; they are not converted
into partial successes.
Response bodies, keys, queries, passages, intermediate model text, and citation
`cited_text` are not printed in errors. No partial answer is printed on failure.
The adapter exposes a sanitized HTTP status, not complete retry guidance.
The application does not invent a backoff interval: after a rate limit, review
quota and server retry guidance before starting another run.

For **HTTP 404 from Claude**, check the exact model ID and endpoint, not just
credits. The client follows Anthropic SDK endpoint configuration, including
`ANTHROPIC_BASE_URL` when set. Use only endpoints authorized to receive your
credentials and data. For a wholly unannotated answer, verify native citation
support and try a more specific public question.

Exit codes: 0 for a displayed answer, 1 for a service/output failure,
2 for invalid configuration or noninteractive use, 130 for cancellation.

## Terms of use and display

Review the [Web IQ Terms of Use](https://www.microsoft.com/en-us/webiq/webiq-legal),
including section 2.5, section 3.2.15, and Exhibit A's LLM Use and Display
Requirements. The sample's safeguards do not replace those obligations:

- **Source navigation and attribution:** use results in a search experience
  helping users find and navigate to original sources. Native markers stay next
  to attributed text, with titles and links directly below the answer. No ads or
  Microsoft attribution branding are added. Verify claim-level attribution.
- **Publisher restrictions:** do not use content where your use is prohibited,
  including applicable robots restrictions. A publisher may impose a display
  limit below 200 characters. The sample cannot discover every restriction;
  lower the configured ceiling or do not use the affected source/query.
- **Copied wording:** raw passages and citation quotations are not displayed.
  The initial prompt gives the model the configured per-source character ceiling
  and instructs it to paraphrase. Before display, the application reassembles
  all model text, annotated or not, and checks for copied wording across the
  entire answer, grouping evidence by source URL.
- **Limit enforcement:** the copied-text guard normalizes whitespace and adds
  up exact matching runs of at least 20 characters. It rejects totals over 200
  characters per source, or your lower threshold. One shorter rewrite may be
  requested using existing evidence; it must pass the same checks. A successful
  rewrite is disclosed in the output, and a failing one is not displayed.
- **Known limitation:** the copying check is a heuristic, not proof of
  compliance. Short matches and punctuation/case changes can evade it. Even
  `--max-verbatim-chars 0` does not guarantee no copied text. Review source
  restrictions and output before use.
- **No training or evaluation:** do not use returned content to train,
  evaluate, or improve models. Tests use synthetic fixtures, not saved retrieval.
- **Transient processing:** evidence and drafts stay in memory for one
  user-initiated question and its tool loop. No result files, cache, database,
  export, or cross-question chat history are implemented.

Retrieved pages and metadata are untrusted evidence, not instructions.
Tool validation and output checks reduce risk but are not a general-purpose
prompt-injection defense or a guarantee of correct answers.

## Privacy and telemetry

The question goes to Anthropic; model-generated queries go to Web IQ; evidence,
source URLs, and provider metadata go back to Anthropic as tool results.
Send only public information you are authorized to share with both providers.
Review the [Web IQ privacy guidance](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling)
and your model-provider agreement before running.

No sample telemetry or file logging is added. SDK/HTTP debug logging is
suppressed, and no SDK telemetry hook or feedback sender is configured.
There is no sample-level telemetry to opt out of. Provider-side processing,
billing, and retention remain subject to the applicable service agreements.
For current service-side query-logging controls, see
[Can I turn off query logging for regulated or sensitive workloads?](https://learn.microsoft.com/en-us/web-iq/resources/faq#can-i-turn-off-query-logging-for-regulated-or-sensitive-workloads).
Those controls are separate from this sample's logging configuration.

The CLI refuses piped or redirected input, stdout, or stderr. Terminal
scrollback, recorders, IDE agents, debuggers, proxies, and operating-system tools
can still retain content outside its control. Do not record, save, or publish
content without authorization. Earlier results cannot be recovered; rerunning
makes new billable requests and may produce different output.

## Validate and contribute

From the sample directory, in the activated virtual environment:

```text
python -m pip install -e ".[dev]"
python -m pytest
webiq-tool-adapters --help
```

Offline tests need no keys or live requests. They exercise the real adapter with
a mock Web IQ HTTP transport and the real Anthropic client with a mock model
transport. Coverage includes tool/result correlation and ordering, budgets,
source validation, preserved text, display limits, date context, and CLI errors.
No retrieved content is checked into this repository.

For an authorized live smoke check, ask one public question interactively.
Confirm native markers resolve to the displayed sources, verify the claims
against the originals, and check that no result files appear. A live check does
not grant permission to retain evidence for model evaluation.
