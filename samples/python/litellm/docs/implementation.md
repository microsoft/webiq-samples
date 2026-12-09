# Implementation details

This document explains the two retrieval paths, source handling, structured
briefing and local PDF renderer. Start with the [README](../README.md) for
setup, costs and the Microsoft preview.

## Native LiteLLM Web integration

The key comes from the `WEBIQ_API_KEY` environment variable:

```python
response = litellm.search(
    query=query,
    search_provider="webiq",
    api_key=api_key,
    api_base="https://api.microsoft.ai/v3",
    max_results=max_results,
    country="US",
    contentFormat="passage",
    maxLength=3000,
    timeout=30.0,
    max_retries=0,
)
```

LiteLLM supplies `x-apikey`, maps `max_results` to `maxResults` and `country`
to `region`, and passes through the provider-specific passage parameters.
`webResults[].content` becomes `SearchResponse.results[].snippet`;
`lastUpdatedAt` becomes `last_updated`, which is not a publication date.
Titles and source URLs remain attached.

This consumes a public release, not copied provider code:

- [Upstream provider PR #50883](https://github.com/BerriAI/litellm/pull/50883),
  merged November 10, 2026.
- [Pinned LiteLLM 1.111.1 release](https://pypi.org/project/litellm/1.111.1/).
- [Provider source in that tag](https://github.com/BerriAI/litellm/blob/v1.111.1/litellm/llms/webiq/search/transformation.py).
- [Web API reference](https://learn.microsoft.com/en-us/web-iq/reference/web).

## Direct News tool call

The application's `run_news` callable uses published `webiq==1.2.1` with the
same key, result count and passage settings:

```python
from webiq import RetryPolicy, WebIQClient
from webiq.types import ContentFormat

with WebIQClient(
    api_key=api_key,
    timeout=30.0,
    retry=RetryPolicy(max_retries=0),
) as client:
    response = client.news.search(
        query,
        max_results=10,
        language="en",
        region="US",
        content_format=ContentFormat.passage,
        max_length=3000,
    )
```

The SDK supplies the API-key header and sends `POST /v3/search/news`.
`newsResults[].content` supplies passages, `source` retains publisher metadata,
and `lastUpdatedAt` remains an update timestamp. The client closes after each
request. Missing/null results or malformed items are errors; an empty
`newsResults: []` is a valid response, not an instruction to fall back to Web.

Python routes Recent News and News follow-ups to this tool. It is not
model-selected function calling or native LiteLLM News support. See the
[News API reference](https://learn.microsoft.com/en-us/web-iq/reference/news-search)
and [SDK guidance](https://learn.microsoft.com/en-us/web-iq/integrations/sdk).

## Research and review

The twelve initial queries cover identity/headquarters/listing, founding,
competitors, business, leadership, valuation, financial results, company news,
CEO news, testimony/hearings, legal/regulatory reporting and annual-report
risks. A coverage check does not imply a controversy or hearing exists.

The initial model pass can request up to four focused follow-ups using entities
already found in evidence. The final pass always receives the draft and all
original/new passages, even when no follow-ups were needed. It reviews
leadership, fiscal periods, financial figures and serious allegations, preferring
issuer announcements, filings and regulators. This is model-based grounding,
not independent fact verification.

All returned passages are retained in memory without client-side truncation or
an early item cap. Deduplicating source URLs does not discard query evidence.
Known tracking fields are removed from citation URLs while preserving other
query bytes and recognized signed URLs. Original URLs remain in memory.
Redirects are not resolved. Recognized shortened URLs remain research leads,
but their IDs are excluded from publishable citations.

The final report has seven sections:

| Section | Coverage |
|---|---|
| Company snapshot | Identity, headquarters, public/private status and listing |
| Founding and history | Founders, dates, milestones, rebrands and acquisitions |
| Business and leadership | Products, segments, customers and current leadership |
| Competitive positioning | Evidenced competitors and attributed differentiation |
| Valuation and financial context | Dated metric, currency, basis and fiscal period |
| Recent news | News-backed developments with evidenced dates or explicitly unknown dates |
| Risks and watchlist | Disclosures, attributed allegations and pending decisions |

Valuation, funding raised, revenue, enterprise value and acquisition price are
different measures. Private-round valuations must remain historical rather
than being presented as current. Upcoming dates belong in story text, not the
past/current `event_date`. Known news dates sort newest first; undated stories
remain cited and labeled **Date not established**.

Each News fact must cite a supporting source returned by News. Both model
passes receive eligible News IDs; unrelated News citations must not be added
just to pass validation. Web-only discoveries need a targeted News follow-up
before becoming Recent News, or stay in the appropriate non-News section.
News retrieval itself does not establish a publication date.

**Unresolved** identifies genuine missing/conflicting requested facts.
**Context** is for methodological notes in the full Markdown, not uncited
company claims. Pending cases belong in the cited watchlist, not generic gaps
merely because their outcomes remain unknown. These editorial instructions are
prompted, not independently proven by the validator.

Schema-invalid drafts, ambiguous identity, unsupported citation IDs and future
News dates fail explicitly. A schema-valid initial draft with an empty section
or Web-only News citations can pass explicit issue feedback to the already
budgeted final review. Final validation remains strict; invalid drafts are
never exported or silently filled from memory.

## One-page PDF

ReportLab renders the PDF locally using its bundled, embedded fonts. There are
no PDF services, browser downloads, financial-data feeds or hosted execution
sessions. The content is selected from the full briefing, not every sentence
squeezed onto one page.

The PDF includes a cited listing/private-status header when established,
summary, four cards and six panels: competitive position, history, business,
news, financial context and risks. An unknown card says **Not established**.
All company-specific assertions are cited facts; there is no uncited Context
field. The history panel has a timeline and the source footer contains links.

Each panel permits two facts at most and 260 combined characters across fact
texts and its gap. The complete overview permits twelve distinct sources,
all used in the full briefing. News highlights reference full-report indices,
retain their dates and supporting citations, and include the freshest dated
full-report story. Selection of another material story and semantic equivalence
of summaries still require human review.

Each output filters unused sources and numbers the remaining citations
consecutively in its own first-use order. Stable internal research IDs are not
renumbered during synthesis. PDF citation numbers may differ from Markdown.

Paragraphs, cards and source footers are measured before placement. Main text
stays at 9 pt or above. The renderer tries six column assignments with normal
then compact spacing, without shrinking fonts, dropping facts or adding pages.
Competitive position remains first on the left and news first on the right.
PDF sources follow the chosen layout's actual first-use order.

Full-report validation is separate from PDF validation. If the overview is
missing, invalid or too dense, valid Markdown is saved first and one PDF-only
request can repair the overview from that briefing, its citations and schema.
It receives no raw research passages and cannot research or change the full
report. The total stays at three model requests. If repair/rendering/writing
still fails, Markdown is preserved and the command reports failure.
Unsupported font characters fail explicitly rather than becoming missing
glyphs; another font requires a deliberate, appropriately licensed choice.

Safe diagnostic codes distinguish `panel_empty`, `panel_character_budget`,
`duplicate_card_labels`, `snapshot_citations` and `overview_source_budget`.
Diagnostics expose known schema paths and error categories, never raw values,
unknown field names or model transcripts.

## Optional model-selected Web search

`python search.py` displays search results without a model.
`python search.py --with-model` uses the same Azure OpenAI settings and requires
a deployment supporting Chat Completions and function calling.

The model receives a `webiq_search` function definition through
`litellm.completion`. It chooses focused queries; Python validates the arguments
and executes native LiteLLM Web search. Full returned passages, URLs and update
timestamps go back as tool-result messages with matching call IDs. This is a
small explicit loop, not a hosted search tool or framework agent.

It allows four sequential Web searches and five model requests. Parallel model
tool calls are disabled; the final request disables tools when the search
budget is exhausted. Invalid names/arguments, oversized batches and service
errors stop the loop. A final answer without usable evidence is suppressed.
This optional loop does not call News.

The terminal reports queries, source links, display-only excerpts, counters
and provider-reported input/output tokens. Missing/all-zero usage is labeled
unavailable. Private model reasoning and raw model responses are not shown.
Answers request grounded paraphrases and exact links, not guaranteed accuracy.

## Explicit live evaluation

`python evaluate_briefings.py --round 1` runs Microsoft once by default, using
the same interactive terminal and credentials as the normal CLI. Its default
ceiling is sixteen searches and three model requests.

The optional `--companies` list accepts at most five explicitly chosen public
names, with the same per-company cap. Duplicates are rejected and generated
folder names are sanitized. Each invocation creates a distinct ignored
`reports/evaluations/` directory, with append-only structural JSONL metrics.
There are no automatic research rounds or retries.

Checks cover output presence, counts, source numbering, known shortened links,
page count, text bounds, positioning and latest-news inclusion. They do not
certify source accuracy, entailment or editorial materiality. Failed runs are
recorded and remaining explicitly chosen runs continue. Inspect actual reports
between rounds; offline tests do not establish live service availability.
