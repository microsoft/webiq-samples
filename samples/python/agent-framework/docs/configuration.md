# Authentication and troubleshooting

Run from the sample directory. Only `--live` reads `.env`, and existing process
environment variables take precedence. Keep `.env`, API keys, and certificate
private keys out of source control. The repository includes placeholders only.

## Configuration

| Service | Setting | Required values |
| --- | --- | --- |
| Azure OpenAI | `AZURE_OPENAI_AUTH=entra` (default) | Existing Azure CLI sign-in and inference access on the resource |
| Azure OpenAI | `AZURE_OPENAI_AUTH=api-key` | `AZURE_OPENAI_API_KEY` |
| Web IQ | `WEBIQ_AUTH=api-key` (default) | `WEBIQ_API_KEY` for an AppID enabled for Auto |
| Web IQ | `WEBIQ_AUTH=entra` | `WEBIQ_TENANT_ID`, `WEBIQ_CLIENT_ID`, `WEBIQ_CLIENT_CERTIFICATE_PATH` |

Both model modes require `AZURE_OPENAI_ENDPOINT` and `AZURE_OPENAI_MODEL`.
Credentials for the two services are independent and are never reused across them.

### Azure OpenAI

Use the Azure resource origin, such as `https://your-resource.openai.azure.com`,
without `/openai/v1` or a deployments path. `AZURE_OPENAI_MODEL` is the deployment
name, which can differ from the underlying model name. The deployment must
support Responses and function tools.

The sample uses MAF's `OpenAIChatClient` with an explicit Azure endpoint, so an
ambient `OPENAI_API_KEY` does not switch it to the public model endpoint.
Leave `AZURE_OPENAI_BASE_URL` unset; the provider's endpoint and base-URL settings
are mutually exclusive.

Entra mode uses `AzureCliCredential` and the scope
`https://cognitiveservices.azure.com/.default`. Sign in with `az login` yourself
if needed; the sample never initiates a login.

If an API key works but Entra returns 401, check the signed-in resource tenant
and **Cognitive Services OpenAI User**, or another suitable inference role, on
the resource. A working resource key does not establish user data-plane access.

```powershell
az account show --query "{tenantId:tenantId, subscriptionId:id}"
```

Use the resource's tenant and subscription, allow role assignments to propagate,
and refresh sign-in before retrying. A 401 alone cannot establish whether the
cause is tenant selection, token validation, or an access grant.

### Web IQ

API-key mode sends the SDK's `x-apikey` header. The key selects its Web IQ AppID.
`WEBIQ_APP_ID` is passed only in Entra mode.

Web IQ Entra uses an **app-only certificate credential**, not the model's Azure
CLI user token. The app registration must already be bound to the intended Web IQ
AppID. Supply a readable PEM/PFX containing the private key; this example expects
no certificate password. The SDK's scope is
`https://api.microsoft.ai/.default`. Optional `WEBIQ_APP_ID` selects a
**Web IQ AppID**, never an Entra application client ID.

See the current [Web IQ authentication documentation](https://learn.microsoft.com/en-us/web-iq/get-started/authentication)
for provisioning and binding. This sample creates no identities, resources,
permissions, or grants.

## Failures and diagnostics

Configuration errors return exit code 2; service failures reaching the CLI return
1; cancellation returns 130. Default diagnostics show exception types and known
HTTP status guidance, not raw service bodies.

For model validation failures, opt-in diagnostics can help:

```powershell
.\.venv\Scripts\python.exe -m webiq_agent_sample --live --diagnostics
```

This makes a new, potentially billable attempt. It includes a bounded structured
Azure validation message with configured keys and common token patterns redacted,
not request headers or full bodies. Inspect it locally before sharing; deployment
and parameter names may remain. `--diagnostics` alone does not enable live mode.

Web IQ errors are sanitized before entering the model's tool history. Throttling,
connection failures, and server errors stop retrieval for the current question.
Earlier results remain available to MAF, but the terminal warning makes incomplete
coverage explicit even if the model fails to mention it. No evidence is invented
when the first search fails. The sample does not automatically retry Web IQ calls;
follow service retry guidance before starting another run.
