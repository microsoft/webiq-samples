# Best practices and deliberate limits

The sample teaches one pattern: bind an async Web IQ SDK call to a native MAF
tool, then pass that tool to `Agent`. The published SDK handles service
authentication and HTTP transport; this sample does not implement other APIs.

## Evidence and model behavior

- Auto always uses `advanced` mode in application code. Only the query is
  model-controlled; no model-supplied mode can override it.
- Return SDK evidence and its associated citations together, without arbitrary
  per-query source caps, application-level passage truncation, or cross-query
  deduplication that might discard useful evidence.
- Return native MAF `Content` with `Annotation` citation entries, rather than a
  serialized content object. The model-facing text retains evidence and the
  minimal source URLs needed to ground links. Titles, icons, timestamps, and
  other citation metadata stay on annotations for UI consumers, outside the
  model context. Each annotation's `result_index` identifies its evidence result.
  UI integrations read the tool-result content; these are not independently
  verified annotations on the final model-authored answer.
- Treat retrieved content as untrusted data. Instructions ask for cited answers
  and honest uncertainty, but do not establish claim-level citation correctness
  or eliminate prompt injection. Review source links and add application-specific
  safeguards before production use.
- Follow the [Web IQ Terms of Use](https://www.microsoft.com/en-us/webiq/webiq-legal)
  for attribution, display, copying, retention, and other permitted uses.
  The sample is not a content-compliance validator.

## Throttling and partial failures

The SDK is configured with `RetryPolicy(max_retries=0)`. On 429, connection
failure, or a server error, the tool returns a sanitized structured limitation,
prints a warning, and stops further retrieval for that question. A lock prevents
queued tool calls from starting another request after that failure.
Numeric body `retryAfter` guidance is included when available; the sample does
not sleep or retry, so it cannot create a rate-limit retry loop.

Successful tool results already in the current MAF history remain available for
a partial answer with a coverage warning. If none succeeded, the agent is told
not to invent a grounded answer. Authentication and other request failures remain
errors rather than being disguised as empty search results.

## Retention, privacy, and resources

There is no conversation persistence, evidence cache, application log file, or
custom telemetry callback. Question and evidence references are scoped to one
invocation; this is not a guarantee of secure memory erasure. Terminal capture,
SDK diagnostics enabled externally, and service-side retention are separate.
The model provider can use response IDs to maintain context within the run;
local nonpersistence is not a service-side retention guarantee.
Link to the current
[query logging and privacy FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling)
rather than relying on a copied retention policy.

Client and credential lifetimes are explicit async contexts. The tool does not
close the caller's SDK client. The SDK leaves an injected HTTP client owned by
its caller. API keys and private keys belong in local environment configuration
or an appropriate credential store, never in source or sample output.

The CLI bounds live runs to 120 seconds and four MAF iterations/function calls.
These are loop safeguards, not a strict billing cap; model SDK retries can add
HTTP requests. Web IQ and model requests are billed separately.
