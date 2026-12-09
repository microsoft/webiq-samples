# Web IQ Samples

Runnable examples and agent instruction skills for building applications with Microsoft Web IQ.

## Project status

This repository includes the runnable code, released-SDK integration examples,
deployment samples, and agent instruction skills listed below.
These are educational samples, not production-ready reference architectures.
Review each sample's security, cost, and operational requirements before use
or deployment. No third-party source code is vendored; the samples install
their dependencies separately.

## Samples

Samples are organized by implementation language or infrastructure technology:

```text
samples/
  <language-or-technology>/
    <sample-name>/
```

Each sample is self-contained and includes its own prerequisites, configuration,
run instructions, and validation steps.

| Sample | Language | Description | Telemetry and notices |
|---|---|---|---|
| [WebIQ Auto agent skills](agent-skills/README.md) | Agent instructions | Optional Auto base prompt for general research and WebIQ Auto efficiency skill for token-sensitive workloads. Includes skill-specific installation and validation guidance; no benchmarks are claimed for the base prompt, and quality preservation is not established for the efficiency skill. | No telemetry is added by the instruction files. Model and search usage may incur separate costs. |
| [Movie Night](samples/typescript/movie-chat/) | TypeScript | Agent-planned Web IQ Auto queries, linked citations, and movie media in a React chat UI. Certificate-based Entra authentication for Web IQ. Uses Azure OpenAI; model usage is a separate cost. | Local logs include queries and cited URLs by default; browser diagnostics expose retrieved passages. [Logging, retention, opt-out, and data-handling constraints](samples/typescript/movie-chat/README.md#data-handling-and-usage-constraints). No telemetry is sent to repository maintainers. |
| [Web IQ + Foundry Voice Agent](samples/python/foundry-voice-agent/) | Python, TypeScript | Native Microsoft Foundry voice agent that decides when to search Web IQ Auto web and news evidence and shows cited sources after speaking. Choose a compatible model; model usage is a separate cost. | Bounded local timing/count logs are disabled by default; set `PERF_LOG_ENABLED=1` to enable. [Privacy and retention guidance](samples/python/foundry-voice-agent/README.md#telemetry). No telemetry is sent to repository maintainers. |
| [Market briefing](samples/python/market-briefing/) | Python | Uses Web IQ web and news passages to generate a cited Markdown briefing. Azure OpenAI is the example model provider; other chat models require small integration changes. Model usage is a separate cost. Supports API-key or certificate-based Microsoft Entra authentication for Web IQ. | Local stderr diagnostics include search queries and returned URLs; [review and redact before sharing](samples/python/market-briefing/docs/troubleshooting.md#share-diagnostics-safely). |
| [Vendor security questionnaire](samples/python/vendor-questionnaire/) | Python | Uses Web IQ Browse passages to pre-fill a vendor security questionnaire from the vendor's public pages, with short quotes, links, and crawl dates. Prepares the passages as input for your own model without calling one. | No telemetry. Nothing is written to files or logs. |
| [Auto claim check](samples/python/claim-check/) | Python | Calls the Auto REST API once for a statement and shows web and news evidence with each item's sources and their freshness, for human review before publishing. No model and no saved results. | No telemetry, logs, or saved output; evidence is shown in the terminal only. [Data handling](samples/python/claim-check/README.md#data-handling). |
| [Company briefings with LiteLLM](samples/python/litellm/) | Python | Native LiteLLM Web IQ Web search plus a directly executed SDK News tool call. Researches a company and saves full cited Markdown and a one-page PDF. Uses 12-16 searches and at most three Azure OpenAI requests, including one optional PDF-only repair. Includes a Microsoft preview and an explicit evaluation helper; no Auto or proxy. | Saves generated summaries/source links, not raw passages or responses. PDF rendering is local. Web IQ/model usage is billed separately. [Data handling and export rights](samples/python/litellm/docs/data-handling.md). No telemetry is sent to repository maintainers. |
| [APIM managed identity gateway](samples/terraform/apim-managed-identity/README.md) | Terraform | Protect Web IQ with Entra authentication, query redaction, and optional operational telemetry. | Azure Monitor telemetry stays in your subscription and is disabled by default. [Collection, retention, and opt-out guidance](samples/terraform/apim-managed-identity/docs/security-and-logging.md#logging). |
| [Web IQ resource](samples/terraform/webiq-resource/README.md) | Terraform | Create the Web IQ resource in your Azure subscription with the AzAPI provider, then connect its resource ID in the Web IQ portal to get a Web IQ AppID. | The sample adds no telemetry. |
| [Named scopes (Python)](samples/python/named-scopes/) | Python | Manage named scopes through the Web IQ management API, then use an API- or UI-authored scope with the web endpoint. Covers workload authorization, ETag-protected writes, and separate runtime authentication. | No custom telemetry. Management commands print account/scope data to stdout; [review and redact before sharing](samples/python/named-scopes/README.md#errors-and-operational-limits). |
| [Named scopes (.NET)](samples/dotnet/named-scopes/) | .NET / C# | Manage scopes through the Web IQ management API and consume scoped web search with `HttpClient`, certificate-based Entra authentication, or a runtime API key. Includes offline contract tests and links to Learn setup guidance. | No custom telemetry. Management commands print account/scope data to stdout; [review and redact before sharing](samples/dotnet/named-scopes/README.md#errors-privacy-and-validation). |
| [Named scopes (Rust)](samples/rust/named-scopes/) | Rust | Manage scopes through the Web IQ management API and consume scoped web search with `reqwest`, a runtime API key, or optional certificate-based Entra authentication. Includes offline transport tests and links to Learn setup guidance. | No custom telemetry. Management commands print account/scope data to stdout; [review and redact before sharing](samples/rust/named-scopes/README.md#errors-privacy-and-validation). |

### Company briefing preview

<a href="samples/python/litellm/"><img src="samples/python/litellm/assets/microsoft-tear-sheet.png" alt="Microsoft company briefing header and snapshot cards" width="680"></a>

*Cropped AI-generated Microsoft research draft from December 9, 2026, not
independently verified or current financial data.
[Scenario, source links and setup](samples/python/litellm/README.md#microsoft-preview).*

Web IQ service-side data handling is separate from sample diagnostics; see the
[Web IQ privacy guidance](https://learn.microsoft.com/en-us/web-iq/resources/faq#privacy-and-data-handling).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for repository structure, sample
requirements, validation expectations, and public-content restrictions.

This project has adopted the [Microsoft Open Source Code of Conduct](CODE_OF_CONDUCT.md).

## Support

See [SUPPORT.md](SUPPORT.md) for questions, bug reports, and feature requests.

## Security

Do not report security vulnerabilities through public GitHub issues. See
[SECURITY.md](SECURITY.md) for reporting guidance.

## License

This project is licensed under the [MIT License](LICENSE.txt).

## Trademarks

This project may contain trademarks or logos for projects, products, or services.
Authorized use of Microsoft trademarks or logos is subject to and must follow
[Microsoft's Trademark & Brand Guidelines](https://www.microsoft.com/legal/intellectualproperty/trademarks).
Use of Microsoft trademarks or logos in modified versions of this project must
not cause confusion or imply Microsoft sponsorship. Any use of third-party
trademarks or logos are subject to those third-party's policies.
