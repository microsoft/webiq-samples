# Microsoft Web IQ Demo

An interactive, bilingual (English/Spanish) demo of five scripted business scenarios and a live playground for Microsoft Web IQ. Each scenario illustrates how applications can combine vertical search, recent evidence, and direct page reading. The live playground sends real requests to Web IQ and can stream an answer from a model you explicitly configure. Generic sector profiles, themes, colors, and optional local branding make the demo adaptable for presentations. This sample is for exploring integrations, not for production procurement, compliance, or other business decisions.

**Customer-neutral by default:** the sample includes no customer names, logos, initials, or customer-specific palettes. Sector profiles are generic; all scripted sources, queries, latencies, and responses are fictional.

Adapted from the MIT-licensed [WebIQ-Demo](https://github.com/jrubiosainz/WebIQ-Demo). The original license is preserved in [`LICENSE`](LICENSE) and attribution in [`NOTICE`](NOTICE). Dependency, source, trademark, and third-party content notices are in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). Repository-wide contribution and security policies apply.

## Use cases

| Case | Example sector | What it demonstrates |
|---|---|---|
| **0 · Live** | Any | Ask a question using real data: Web IQ searches web, news, images, and videos; an explicitly configured model can stream a cited answer. |
| Regulatory monitoring | Insurance / public sector | Search official domains, cross-check multilingual news, and read guidance pages to extract obligations and dates. |
| Competitor pricing | Energy / retail | Compare prices by querying current pages directly instead of relying only on indexed copies. |
| Reputation crisis | Consumer / travel | Cross-check news, web, and video across markets, with dates and signals to guide a response. |
| Third-party due diligence | Procurement / risk | Bring official records, sanctions, news, and supplier websites together with traceable sources. |
| Traveler assistant | Travel / customer service | Combine structured time and weather with local alerts, web pages, images, and relevant moments from video. |

## Requirements and running the demo

- Node.js 22.12 or later (22 LTS or a newer supported LTS release).
- No key is required to explore the scripted scenarios.
- Live search requires Web IQ access and authorization for the selected endpoints; see the [Web IQ documentation](https://learn.microsoft.com/en-us/web-iq/).

```bash
cd samples/typescript/enterprise-demo
npm ci
npm run dev
```

Open `http://localhost:5173`. Scripted scenarios and API examples work without calling external services.

### Live playground

Case 0 is a live playground. Enter a question or choose an example; the server can call Web IQ's `/search/web`, `/search/news`, `/search/images`, and `/search/videos` endpoints in parallel and display the results and sources.

To stream a generated answer, configure an OpenAI v1-compatible model endpoint **and its deployment name**. `LLM_MODEL` is required whenever `LLM_ENDPOINT` is set; the sample does not select a model by default. Without a configured model endpoint, the playground still shows Web IQ results without a generated answer. Model tokens and Web IQ requests may incur charges under your contract and current rates.

**Protection:** the Web IQ key stays on the server and never reaches the browser. In production, the server refuses to start with Web IQ credentials unless `LIVE_ACCESS_CODE` is set. Live queries have per-IP, daily, and concurrency limits (`LIVE_*`); the individual-call proxy has separate limits (`WEBIQ_PROXY_*`). Limits are held in memory and reset when the process restarts. Public, multi-replica deployments should add centralized rate limits and budgets. Source snippets are limited to 200 characters, and the sample does not persist live results.

### Run the live server locally

Copy `.env.example` to `.env`, add a Web IQ credential, and explicitly configure the model if you want generated answers:

```bash
cp .env.example .env
# Set WEBIQ_API_KEY, LLM_ENDPOINT, and LLM_MODEL in .env
```

`LLM_ENDPOINT` must be an OpenAI v1-compatible endpoint, and `LLM_MODEL` must name a deployment available at that endpoint. If `LLM_API_KEY` is not set, the server requests an Entra token using your Azure CLI session locally or the App Service managed identity. That identity needs the **Cognitive Services OpenAI User** role on the model resource.

Run the proxy in another terminal while Vite is running:

```bash
npm run live
```

The proxy listens on `127.0.0.1:8787` by default; Vite forwards `/api` requests to it. `npm run start` builds and serves both the demo and proxy from one process. Do not publish `.env` or configure the proxy on a shared network without reviewing access controls.

## Azure hosting

The sample does not include infrastructure templates. For an existing Azure App Service on Linux with Node.js 22, build and upload the application bundle:

```bash
npm ci
npm test
npm run build
zip -q -r webiq-demo.zip dist server/index.mjs server/auth.mjs server/live.mjs
az webapp deploy \
  --subscription "$AZURE_SUBSCRIPTION_ID" \
  --resource-group "$AZ_RESOURCE_GROUP" \
  --name "$AZ_WEBAPP" \
  --src-path webiq-demo.zip --type zip
```

Configure `WEBIQ_API_KEY` (or Web IQ Entra authentication), `LIVE_ACCESS_CODE`, `TRUST_PROXY=1`, and the desired request limits in the App Service settings. To enable generated answers, also set both `LLM_ENDPOINT` and `LLM_MODEL`, plus either `LLM_API_KEY` or the managed identity permissions. Do not place credentials in the bundle or command line.

For Web IQ key management, create a key at <https://webiq.microsoft.ai/profiles> and use the sample's secure helper:

```bash
npm run set-key            # prompts for the key and saves it to .env
npm run set-key -- --local # local-only mode; does not upload to Azure
```

Uploading a key requires explicitly setting `AZURE_SUBSCRIPTION_ID`, `AZ_RESOURCE_GROUP`, and `AZ_WEBAPP`. The helper validates the key, saves `.env` with restrictive permissions, and passes the value to Azure through a temporary file.

## Language and customization

- Switch between English and Spanish in the header.
- Under **Settings → Profile**, choose a generic sector profile or Custom; optionally apply a palette, hide other profiles, or highlight recommended scenarios. The default is **Neutral (no profile)**.
- Under **Settings → Appearance**, choose a theme or customize background, panel, header, and accent colors; fonts, sizing, and corner radii are also configurable.
- Under **Settings → Logos**, upload an authorized SVG, PNG, or WebP logo for your own presentation. It is stored only in browser local storage. No organization logos are shipped; local logo files are excluded from Git. See [`public/logos/README.md`](public/logos/README.md).
- Preferences are stored in browser `localStorage` and are not sent to the server.

## Deep links

```text
?scenario=3&lang=en
?scenario=regulatory-watch&t=end&client=hospitality&theme=dark
?view=why
?view=guide&settings=open
?scenario=0&lang=en
```

`scenario` accepts a case number (0–5) or its identifier (`0` or `view=live` opens the live playground); `t=end` jumps to the final result; `tab` opens a lower-panel tab such as `api`. Unknown parameters are ignored.

`client` selects a generic profile: `energy`, `hospitality`, `travel`, `insurance`, `public-sector`, `custom`, or `none`. Custom overrides remain local. Use **Settings → Demo → Reset** or clear this site's storage for a fresh, neutral presentation.

## Data, terms, and pricing

- Scripted sources, queries, latencies, and responses are **fictional**. They illustrate workflows and are not real results or regulatory, financial, or travel advice.
- Demo responses show snippets limited to 200 characters per source. Follow the current [Web IQ terms](https://www.microsoft.com/en-us/webiq/webiq-legal) when displaying or reusing results.
- The live playground sends real requests to Web IQ and, when explicitly configured, the selected model service. Results reflect live data at request time.
- Web IQ list prices: web, news, images, and videos are $7 per 1,000 calls; browse is $1 per 1,000 calls; auto is $8 per 1,000 calls and $9 per 1,000 calls in advanced mode. auto has been generally available since 17 November 2026. Model usage is billed separately. Verify current prices, availability, and terms before use.
- Microsoft and Web IQ are trademarks or services of their respective owners. This demo is not sponsored or endorsed by them.

See the official [benchmarks](https://learn.microsoft.com/en-us/web-iq/concepts/benchmarks) and [FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq) for current information.

## Telemetry and data handling

The sample adds no analytics SDK or telemetry collector and sends no telemetry to repository maintainers. Scripted playback does not call Web IQ or a model. Live mode sends prompts, search queries, and retrieved evidence to the Web IQ and model services you configure. Use synthetic or public inputs only. Service-side data handling is separate; see the [Web IQ privacy guidance](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling) and the terms for your configured model and Azure services.

The server does not persist live results. It writes request counts, timing, startup configuration (including resource hostnames), and error diagnostics to stdout/stderr. Hosting-platform log collection and retention are controlled by the operator. UI preferences, user-supplied branding, and the live access code are stored in browser `localStorage`; clear site storage to remove them. Do not distribute exported settings containing private branding. Opening source links or displaying live media contacts those third-party sites.

## Development and checks

```bash
npm test
npm run build
```

The path-scoped **Enterprise demo** workflow runs `npm ci`, `npm test`, and `npm run build` on Node.js 22. Live-service and Azure hosting checks are opt-in and may incur costs; automated tests do not call the real API.

## Contributing and security

Contributions should include tests for new or fixed functionality and follow the [repository contribution guidelines](../../../CONTRIBUTING.md). Do not upload `.env`, API keys, access codes, Azure credentials, or local settings. Report vulnerabilities according to the [repository security policy](../../../SECURITY.md). See [`NOTICE`](NOTICE), [`LICENSE`](LICENSE), and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for attribution and licensing.
