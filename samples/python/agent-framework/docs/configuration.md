# Authentication and troubleshooting

Only `--live` reads `.env`, from the current directory; existing process
environment variables take precedence. Keep API keys, `.env`, and certificate
private keys out of source control. The repository includes placeholders only.

## Microsoft Foundry model

The sample uses MAF's `FoundryChatClient` and its standard settings:

| Setting | Value |
| --- | --- |
| `FOUNDRY_PROJECT_ENDPOINT` | Foundry project URL, such as `https://your-resource.services.ai.azure.com/api/projects/your-project` |
| `FOUNDRY_MODEL` | Deployment name of a model supporting Responses and function tools |

`AzureCliCredential` supplies the model's Entra credential. Sign in with
`az login` yourself using the tenant that can access your project and model;
the sample does not initiate a login, create a project, or grant access.
Foundry's SDK requests `https://ai.azure.com/.default`.

Use the **project endpoint**, not an Azure OpenAI resource origin, the
`/models` inference endpoint, or an endpoint already ending in `/openai/v1`.
Use the deployment name, which can differ from the underlying model name.
An unrelated `OPENAI_API_KEY`, `OPENAI_BASE_URL`, or old `AZURE_OPENAI_*` setting
does not select the model provider. There is no custom model-auth selector or
model API-key mode in this example.

For 401/403, check the Azure CLI tenant, project/model permissions, and network
access. A working resource API key does not establish that the signed-in user
has project access:

```powershell
az account show --query "{tenantId:tenantId, subscriptionId:id}"
```

See [Foundry role-based access control](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
for current access requirements. Allow new grants to propagate before retrying;
a status code alone does not establish the exact cause of an access failure.

## Web IQ

Web IQ authentication remains independent of the model:

| Setting | Required values |
| --- | --- |
| `WEBIQ_AUTH=api-key` (default) | `WEBIQ_API_KEY` for an AppID enabled for Auto |
| `WEBIQ_AUTH=entra` | `WEBIQ_TENANT_ID`, `WEBIQ_CLIENT_ID`, `WEBIQ_CLIENT_CERTIFICATE_PATH` |

API-key mode sends the SDK's `x-apikey` header. The key selects its Web IQ AppID.
`WEBIQ_APP_ID` is passed only in Entra mode.

Web IQ Entra uses an **app-only certificate credential**, not the model's Azure
CLI user token. Bind the app registration to the intended Web IQ AppID and supply
a readable PEM/PFX containing the private key; this example expects no certificate
password. The SDK's scope is `https://api.microsoft.ai/.default`. Optional
`WEBIQ_APP_ID` selects a **Web IQ AppID**, never an Entra application client ID.
Credentials are never reused across the two services.

See [Web IQ authentication](https://learn.microsoft.com/en-us/web-iq/get-started/authentication)
for provisioning and binding. This sample creates no identities or grants.

## Failures and diagnostics

Configuration errors return exit code 2; service failures reaching the CLI return
1; cancellation returns 130. Default diagnostics show exception types and known
HTTP status guidance, not raw service bodies.

For model validation failures, opt-in diagnostics can help:

```powershell
.\.venv\Scripts\python.exe -m webiq_agent_sample --live --diagnostics
```

This makes a new, potentially billable attempt. It includes a bounded structured
Foundry validation message with configured keys and common token patterns redacted,
not headers or full bodies. Inspect it locally before sharing; deployment and
parameter names may remain. `--diagnostics` alone does not enable live mode.

Web IQ errors are sanitized before entering the model's tool history. Throttling,
connection failures, and server errors stop retrieval for the current question.
Earlier results remain available, with a terminal warning about incomplete
coverage. If the first search fails, the agent is told not to invent an answer.
Follow service retry guidance before starting another run; the sample does not
automatically retry Web IQ calls.
