# Data handling and troubleshooting

This sample deliberately separates in-memory research evidence from exported
summaries. Read this guidance before running it or adapting its logging,
retention or failure behavior. Setup is in the [README](../README.md).

## Terms, export and retention

Review the [Web IQ Terms of Use](https://www.microsoft.com/en-us/webiq/webiq-legal),
including storage/caching, LLM-summary and Use and Display Requirements.
Saving an original generated summary instead of passages does not by itself
establish that export, retention or redistribution is permitted. Confirm the
intended use under your applicable agreement and source rights.

Only send public company names/questions you are authorized to send. Do not
pipe, redirect, record or separately save retrieved passages or raw responses.
Debuggers, terminal recording, proxies and external instrumentation may retain
data outside the sample's control.

The current [Web IQ privacy and data-handling FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling)
is the source for service-side privacy and query-logging guidance. Service-side
handling is separate from the application's diagnostics.

## What goes where

| Mode | Sent to services | Displayed or saved locally |
|---|---|---|
| Company briefing | Company name and generated queries to Web IQ; all returned passages, titles, URLs, publisher/update metadata and draft to configured Azure OpenAI | Progress and output paths in the terminal; final generated Markdown/PDF summaries and cited titles/links in ignored `reports/` |
| Search only | Public question to Web IQ | Source titles, links, update times and up to 200 passage characters per result in the terminal; nothing saved |
| Optional model loop | Question/queries to Web IQ; full passages and metadata to configured Azure OpenAI | Model-selected queries, source excerpts, generated answer and counters in the terminal; nothing saved |
| Explicit evaluation | Same requests as its selected company runs | Generated reports plus structural counters, status and local report paths in ignored JSONL metadata |

Full returned passages are used for synthesis without display truncation.
Raw responses, passages, intermediate JSON and model transcripts remain in
memory and are not written by the sample. In-memory evidence is not attached
to a browser history or persistent chat session; it ends with the CLI process.
There is no resumable evidence cache. Generated summaries can still contain
inaccurate or sensitive text and need review before sharing.

Source URLs are limited to HTTP(S), without user information or control
characters. Rendered text escapes generated markup. Configured API keys are
redacted from diagnostic output and rejected if found in a generated report.
These checks are not a general secret/PII detector, fact checker or entitlement
check. Source links are not fetched or redirected by the sample.

Terminal excerpts stop at 200 characters, including an ellipsis if shortened.
This is a display limit, not a limit on reasoning evidence or a guarantee of
license compliance; a source owner may impose stricter requirements.

## Telemetry and logging

No sample telemetry is sent to repository maintainers. No logging callbacks or
telemetry exporters are configured. LiteLLM debug hints, its standard loggers
and the Web IQ SDK transport logger are disabled in this standalone example.
`LITELLM_LOCAL_MODEL_COST_MAP=True` uses bundled pricing metadata rather than
downloading a pricing map on import.

Do not enable external callbacks or debug logging without reviewing their data
handling. If embedding this code, review the host application's logging,
callbacks, HTTP lifecycle, credentials and retention. Do not assume the CLI's
local logging configuration controls an embedding application or either service.

## Errors and throttling

Search requests use a 30-second timeout and model requests a 60-second timeout.
Both have automatic transport retries disabled. The clients are the installed
LiteLLM and Web IQ SDK packages; the sample adds neither a separate HTTP client
nor a streaming response-size limit.

| Failure | Behavior and next action |
|---|---|
| HTTP 401 | Stop; check the appropriate key and expiry |
| HTTP 403 | Stop; confirm Web/News access or model deployment permission |
| HTTP 429 | Stop with throttling guidance; check quota and service retry guidance, including `Retry-After` when provided, before a deliberate later run |
| Timeout, network or service error | Stop with a safe message; no exception body, automatic retry or alternative provider |
| Malformed response, invalid URL or incomplete full briefing | Stop rather than treating the failure as empty evidence or successful research |
| Valid empty News results | Explain the coverage gap; do not silently substitute Web sources |
| Invalid/overflowing PDF overview | Preserve valid Markdown; allow one PDF-only repair, then fail explicitly if still invalid |
| Missing font glyph | Preserve Markdown and fail explicitly; do not hide missing characters or waste a repair request |

Sequential execution and explicit caps bound requests, but are not an adaptive
rate limiter. Automatic 429 retries would need their own request accounting and
documented limits. This sample intentionally does not reissue billed requests.
A failed follow-up also stops the research: it does not silently export the
pre-review draft or pretend the requested coverage was completed. A manually
restarted run repeats research and may incur additional charges.

Diagnostic schema paths/error categories omit model values and unknown field
names. For example, `tear_sheet.news: panel_character_budget` identifies a
combined text-budget violation without printing the news content.

## Exit codes and offline validation

- `0`: completed search (including valid empty results), evidence-backed
  optional answer, or both saved company-report outputs.
- `1`: input/configuration/service/incomplete-research or export failure.
- `2`: invalid CLI options.
- `130`: cancellation.

PDF failures can return nonzero while preserving a saved Markdown file. Errors
and cancellations remove partially created report files without overwriting
pre-existing files.

The README's tests use synthetic facts/keys and replace real adapters' HTTP
responses at `httpx.Client.send`. They cover request mapping, routing, complete
evidence, source IDs, tool-call IDs, bounded follow-ups, exact diagnostic
categories, credential redaction, PDF links/fonts/bounds and file cleanup.
Development PDF inspection uses permissively licensed dependencies and does
not call a hosted renderer. A live check is separately billed and requires
your own credentials and an interactive terminal.
