# Company briefings with Web IQ and LiteLLM

Enter a **company name** to research its history, business, leadership,
competitive position, dated financial context, recent news and risks.
The sample saves a full cited Markdown briefing and a designed one-page PDF.
It is for developers learning two integration patterns:

- **LiteLLM-native Web search:** `litellm.search(search_provider="webiq")`
  uses the released provider's `/v3/search/web` integration.
- **A News tool call:** the application's `run_news` Python callable uses the
  released Web IQ SDK's `client.news.search()` for `/v3/search/news`.
  This is a directly executed tool, not native LiteLLM News support or
  model-selected function calling.

Azure OpenAI synthesis also runs through LiteLLM. There is no Auto request,
LiteLLM proxy, custom HTTP adapter, or copied provider implementation.

> **Before exporting:** review the [Web IQ Terms of Use](https://www.microsoft.com/en-us/webiq/webiq-legal)
> and your applicable agreement's storage, LLM-summary and display requirements.
> Saving generated summaries instead of passages does not itself authorize
> retention or publication. Use only public questions you are authorized to send.

## Microsoft preview

<img src="assets/microsoft-tear-sheet.png" alt="Microsoft tear-sheet header and four cited snapshot cards" width="760">

*Cropped from this sample's Microsoft PDF on December 9, 2026. This is a static
AI-generated research draft, not independently verified or current financial
data. The crop shows the header and snapshot cards only; the generated PDF also
contains six research panels and a linked source footer.*

The illustrated fields cite these public sources:
[1](https://stockanalysis.com/stocks/msft/company/),
[2](https://microsoft.gcs-web.com/static-files/8a9beeed-0e9e-48e6-b4fb-593d558e2693),
[3](https://business.otrecord.news/company/msft/),
[4](https://www.history.com/this-day-in-history/April-4/microsoft-founded),
[5](https://news.microsoft.com/source/exec/satya-nadella/),
[6](https://stockanalysis.com/stocks/msft/market-cap/).
The image is original sample output, not third-party source code or a
third-party tear-sheet design.

## Prerequisites

- Python 3.11 or later; exercised with Python 3.12.
- An interactive terminal.
- A [Web IQ API key](https://learn.microsoft.com/en-us/web-iq/get-started/quickstart)
  with both Web and News search access.
- An Azure OpenAI Chat Completions deployment supporting JSON mode, its API key,
  and a compatible API version. Choose enough context capacity for the evidence
  described [below](#request-budgets-and-behavior).

## Setup and run

From this sample's directory in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# PowerShell 7.1+: keys are not echoed or placed in command history.
$env:WEBIQ_API_KEY = Read-Host "Web IQ API key" -MaskInput
$env:AZURE_OPENAI_ENDPOINT = "https://<resource>.openai.azure.com"
$env:AZURE_OPENAI_DEPLOYMENT = "<chat model deployment name>"
$env:AZURE_OPENAI_API_KEY = Read-Host "Azure OpenAI API key" -MaskInput
$env:AZURE_OPENAI_API_VERSION = "2024-10-21" # Optional; the default.

python company_briefing.py
```

On macOS/Linux, create the environment with `python3 -m venv .venv`, activate
with `source .venv/bin/activate`, and set the same environment variables through
your shell or approved secret manager. The script does not read `.env` files.
Only standard public Azure OpenAI endpoints ending in `.openai.azure.com` are
accepted; sovereign clouds, proxies and custom endpoints require an adapter change.

With credentials configured, the only interactive input is:

```text
Company name: Microsoft
```

The terminal reports progress and the absolute Markdown/PDF paths.
Files use unique names in ignored `reports/`; existing reports are never
silently overwritten. `python company_briefing.py --help` makes no service calls.
Do not redirect or record runs; stdin, stdout and stderr must be interactive.

## Request budgets and behavior

```text
Company name
  -> 12 focused searches: 9 native LiteLLM Web + 3 SDK News tool calls
  -> coverage assessment and draft through LiteLLM completion
  -> up to 4 focused follow-up searches when requested
  -> final source-review synthesis through LiteLLM completion
  -> validate and independently number used sources
  -> full Markdown briefing + one-page PDF
```

A run uses **12-16 searches and two research/review model requests**. One
additional PDF-only repair may use the validated briefing, without repeating
searches: **at most 16 searches and three model requests**. Web IQ and model
requests incur [separate charges](https://learn.microsoft.com/en-us/web-iq/resources/pricing),
including requests made by a failed run.

Each search requests ten results, passage format and 3,000 characters per result.
All returned passages, including multiple passages for the same source, remain
available to synthesis; only citation identities are deduplicated. There is no
early evidence-item cap that favors the first queries. Requested passage
capacity can reach 480,000 characters, plus metadata and the draft; character
counts are not token counts.

Recent News and its follow-ups use News, not a Web fallback. There is no fixed
news-age cutoff. Dates must come from the evidence, not crawl/update timestamps.
Requests run sequentially with 30-second search and 60-second model timeouts,
without automatic transport retries. Throttling and service errors stop with
explicit guidance rather than silently switching providers.

**Outputs are research drafts.** Citation membership, News provenance, content
budgets and layout are checked; factual accuracy and paraphrase equivalence are
not independently verified. Review the sources before sharing. Invalid full
briefings are not exported. A failed PDF repair preserves valid Markdown and
returns an error; text is never silently clipped or shrunk onto a second page.

## Optional diagnostics and evaluation

```powershell
python search.py                        # Search only; no model.
python search.py --with-model           # Model-selected Web search tool loop.
python search.py --max-results 2        # Request fewer diagnostic results.
```

The optional model loop is **Web-only**, capped at four searches and five model
requests. It is separate from the company briefing's directly executed News tool.
See [integration details](docs/implementation.md#optional-model-selected-web-search).

For an explicitly requested live evaluation, install the development
requirements below and run `python evaluate_briefings.py --round 1`.
It defaults to **Microsoft only**. Review the reports before requesting another
round. Safe structural metrics go to a new ignored `reports/evaluations/`
folder; there are no automatic retries or saved evidence transcripts.
For an individual run with a chosen output folder:

```powershell
python company_briefing.py --company Microsoft --output-dir .\reports\microsoft-review
```

## Validation

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m pip check
```

Tests exercise the installed LiteLLM Web/Azure adapters and Web IQ News SDK with
mocked HTTP and synthetic payloads. They cover routing, complete evidence,
citations, budgets, safe errors, redaction, actual PDF layout/links/Unicode and
bounded recovery. No credentials or live search/model calls are needed.
Development-only `pdfplumber` provides PDF inspection and local preview
rendering; it is not required to generate reports.

## Further details

- [Implementation, schemas, provider mapping and release evidence](docs/implementation.md)
- [Data handling, telemetry, retention and troubleshooting](docs/data-handling.md)
- [Current Web IQ privacy and service-side data-handling FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling)

The application code and PDF layout are independently implemented. No
third-party source or fonts are vendored; dependencies are installed separately.
Runtime dependencies use MIT, BSD or Apache licenses. Development inspection
uses MIT-licensed `pdfplumber` and `pdfminer.six`, with a permissively licensed
PDFium rendering dependency; their installed distributions carry their notices.
