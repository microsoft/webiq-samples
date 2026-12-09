# Web IQ tool adapters

Let a model choose Web IQ searches, then display a short answer with native
citations and links to the original sources. For Python developers integrating
model tool use, this sample demonstrates
[`webiq-adapters`](https://pypi.org/project/webiq-adapters/), using Claude as the
example model provider, without an agent framework.

- `webiq` owns search requests and typed responses.
- `webiq-adapters` supplies the model-native tool definition, result messages,
  citation-enabled search-result blocks, and multi-tool message merging.
- The application owns the bounded model loop, evidence checks, and display.

**Before running:** review the [Web IQ Terms of Use](https://www.microsoft.com/en-us/webiq/webiq-legal)
and [display safeguards](docs/usage-and-operations.md#terms-of-use-and-display).
Use only authorized public questions. Retrieved evidence is sent to the model,
and both services incur separate charges. This is an educational sample,
not a production reference architecture or a compliance guarantee.

## Prerequisites

- Python 3.11+ and an interactive terminal.
- A [Web IQ API key](https://learn.microsoft.com/en-us/web-iq/get-started/quickstart)
  with **Web search** access; Auto, News, and Browse are not required.
- A [Claude API account](https://platform.claude.com/) with usable credits,
  an API key, and a model supporting tool use and native search-result citations.
  A chat or Copilot subscription does not supply credentials for this app.
- Authorization to send your question and retrieved evidence to both providers.

## Setup and run

Run from `samples/python/tool-adapters`. Replace the placeholders; keep keys
out of source files and use an approved secret store outside this local demo.

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
$env:WEBIQ_API_KEY = "<Web IQ API key>"
$env:ANTHROPIC_API_KEY = "<Anthropic API key>"
$env:ANTHROPIC_MODEL = "<available model ID>"
webiq-tool-adapters
```

### macOS/Linux (Bash)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
export WEBIQ_API_KEY="<Web IQ API key>"
export ANTHROPIC_API_KEY="<Anthropic API key>"
export ANTHROPIC_MODEL="<available model ID>"
webiq-tool-adapters
```

For model discovery or HTTP 404 errors, see [Choosing a model](docs/usage-and-operations.md#choosing-a-model).
At the prompt, try:

```text
Compare Django and Flask's published Python version support, using their official documentation.
```

The answer preserves context and caveats, adds markers only for validated native
citations, and puts source titles and URLs directly below. Open those sources
and verify claim-level attribution: valid references do not prove every claim
is correct or supported. No result files or cross-question history are saved.

## Find the adapter integration

| File | What to look for |
| --- | --- |
| [`cli.py`](src/webiq_tool_adapters/cli.py) | Bind passage format, safe search, and retrieval limits to the SDK method; call `claude_tool` to get a model-native definition and async executor. |
| [`research.py`](src/webiq_tool_adapters/research.py) | Execute validated model calls with their `tool_use_id`; use `merge_claude_tool_results` for one ordered user turn; validate native citations before rendering. |
| [`test_adapter_contract.py`](tests/test_adapter_contract.py) | Exercise the actual adapter with a mock HTTP transport, including status sanitization and mixed success/error tool results. |

`BoundedWebIQHTTPClient` also demonstrates decoded-response-size protection.
The application owns and closes all clients. Only search queries are
model-controlled; there is no arbitrary URL fetch or local file tool.
See the [adapter walkthrough](docs/usage-and-operations.md#follow-the-adapter-flow)
for the code excerpt and message sequence.

The adapters package also offers OpenAI bindings, but this sample implements
only the Claude integration. Another provider requires changes to the model
client, binding, loop, and citation renderer, not just an API-key change.

## Limits and failure handling

- At most **3 searches**, each returning at most **7 sources** and **3,000 passage
  characters per source**. No earlier search can consume a global evidence cap
  and starve later results; all successful searches' evidence is retained for this question.
- At most **5 model requests**, each allowing 1,200 output tokens, within a
  240-second loop deadline. HTTP retries are disabled.
- A follow-up **HTTP 429 or selected transient server error** stops further
  searches. The model may finish from already validated evidence, with an
  application-generated incomplete-coverage notice. Without prior evidence,
  or for access rejection and invalid evidence, the run fails explicitly.
- All displayed model text passes the per-source copied-text guard: **200
  characters**, or a lower publisher ceiling you configure. One extra billable
  rewrite may be attempted; the guard is a heuristic, not proof of compliance.

Use `--model <id>` to override `ANTHROPIC_MODEL`,
`--max-verbatim-chars <0-200>` to lower the display ceiling,
`--show-uncited` to label unannotated text-block boundaries, or `--help`
without credentials. Detailed behavior is in
[usage and operations](docs/usage-and-operations.md).

## Privacy and telemetry

No sample telemetry, logs, result cache, or files are added; SDK debug logging
is suppressed. Questions go to Anthropic, queries to Web IQ, and retrieved
evidence and source metadata back to Anthropic for the current tool loop.
Provider-side processing and retention are separate; see the
[Web IQ privacy FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling)
and [query-logging guidance](https://learn.microsoft.com/en-us/web-iq/resources/faq#can-i-turn-off-query-logging-for-regulated-or-sensitive-workloads).

The CLI refuses redirected input/output, but terminals and external tools can
still retain content. Do not record, save, publish, or use retrieved content to
train/evaluate models without the necessary authorization under the terms.
Review [publisher restrictions and copied-text limitations](docs/usage-and-operations.md#terms-of-use-and-display)
and [data handling](docs/usage-and-operations.md#privacy-and-telemetry).

## Validate

From this directory in the activated virtual environment:

```text
python -m pip install -e ".[dev]"
python -m pytest
webiq-tool-adapters --help
```

Tests use synthetic data and mocked transports; no keys, live requests,
or retained service evidence are needed. For an authorized live smoke check,
ask a public question and verify the source links, attribution, and lack of
saved results. See [validation details](docs/usage-and-operations.md#validate-and-contribute).
