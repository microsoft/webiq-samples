# Demo talk track

This 10–12 minute walkthrough uses scripted data for Cases 1–6, live Web IQ calls for Case 0, and an optional live Foundry agent in Case 6. Scripted content is fictional; do not present it as customer research or as a live API result.

## Opening

> “Web IQ gives an application direct access to web evidence through vertical search, public-page reading, and structured endpoints. The examples show what an application can build when it needs more than a generated summary.”

Start on **Why Web IQ**. Highlight the REST, SDK, and MCP integrations, and point to the official benchmark documentation rather than quoting benchmark results without context. Mention that model usage is billed separately and verify current Web IQ prices and terms.

## Six scripted scenarios

For each case, run the replay and point to the sources and API request in the lower panel. The scenarios work without credentials.

1. **Regulatory monitoring.** Find relevant updates across official domains and news, then read the source page for the actual obligations and dates.
2. **Competitor pricing.** Compare current offers and prices by reading public pages directly; show the source URLs and update times.
3. **Reputation crisis.** Cross-check news, web pages, and video across markets. Emphasize the dates and evidence behind the response.
4. **Third-party due diligence.** Combine public records, sanctions, news, and supplier information, keeping each source visible.
5. **Traveler assistant.** Combine structured local time and weather with a transport notice, news, an image, and a useful video moment.
6. **Supplier contract review.** A Foundry agent reads the synthetic case file with Foundry IQ, then uses Web IQ to add the reputation criterion that was missing from the comparison. Show how reputation changes the order of the decision matrix.

Use the **Evidence** panel to inspect excerpts, attribution, dates, and links. Use **API** to show the request and response shape. These runs are scripted examples, not current findings.

## Live playground

If live access is configured, open **Case 0 · Live** and enter a public, non-sensitive question. Show the Web IQ calls and source cards. When a model endpoint and deployment name are explicitly configured, the answer streams with numbered citations; without them, the search results are still shown.

> “The app decides what to do with the returned evidence. Web IQ supplies the search and page-reading capabilities; it does not replace the application’s orchestration or safety controls.”

Live requests may incur charges. Use an access code on public deployments, and do not enter personal or confidential information.

## Foundry agent

If the agent is configured, open **Case 6** and the **Foundry agent** tab, then run the preloaded prompt. Point out the knowledge base calls (internal documents) and the Web IQ calls (public evidence) as they stream, and open a cited document from the answer. The providers are fictional, so the agent should say when it finds no public coverage and fall back to market-level evidence; you can edit the prompt to ask about real providers.

## Closing

Invite the audience to switch between English and Spanish, select a generic sector profile, and open **Settings** to customize colors, themes, and local branding. Recheck the [Web IQ terms](https://www.microsoft.com/en-us/webiq/webiq-legal), [FAQ](https://learn.microsoft.com/en-us/web-iq/resources/faq), and [pricing](https://learn.microsoft.com/en-us/web-iq/resources/pricing) before a real evaluation.
