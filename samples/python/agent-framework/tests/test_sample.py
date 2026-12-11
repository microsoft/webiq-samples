# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from importlib import import_module
from importlib.util import find_spec

import httpx
import pytest
from agent_framework.exceptions import ChatClientException
from agent_framework.foundry import FoundryChatClient
from azure.core.credentials import AccessToken
from openai import APIStatusError
from webiq import WebIQAsyncClient

from webiq_agent_sample import app


def configured_environment():
    return {
        "FOUNDRY_PROJECT_ENDPOINT": "https://sample.services.ai.azure.com/api/projects/sample-project",
        "FOUNDRY_MODEL": "sample-deployment",
        "WEBIQ_AUTH": "api-key",
        "WEBIQ_API_KEY": "synthetic-webiq-key",
        "WEBIQ_TENANT_ID": "sample-tenant",
        "WEBIQ_CLIENT_ID": "sample-client",
        "WEBIQ_CLIENT_CERTIFICATE_PATH": "unused-test-certificate.pem",
        "WEBIQ_APP_ID": "selected-webiq-appid",
    }


async def test_offline_agent_invokes_native_tool_and_returns_its_evidence(monkeypatch):
    seen = []
    from webiq.resources import AsyncAutoResource

    original = AsyncAutoResource.search

    async def observe(self, query, **kwargs):
        seen.append((query, kwargs))
        return await original(self, query, **kwargs)

    monkeypatch.setattr(AsyncAutoResource, "search", observe)
    answer = await app.run_offline("A specific research question")

    assert len(seen) == 1
    assert seen == [("A specific research question", {"mode": "advanced"})]
    assert "Synthetic evidence from the Web IQ Auto tool." in answer
    assert "[Synthetic source](https://example.com/source)" in answer
    assert "Offline demonstration only" in answer


def test_default_cli_never_loads_dotenv_or_enters_live_mode(monkeypatch, capsys):
    def fail(*args, **kwargs):
        pytest.fail("Default mode attempted to read credentials or call live services.")

    monkeypatch.setattr(app, "load_dotenv", fail)
    monkeypatch.setattr(app, "run_live", fail)

    assert app.main([]) == 0
    captured = capsys.readouterr()
    assert "Synthetic evidence" in captured.out
    assert "Offline mode" in captured.err


@pytest.mark.parametrize("webiq_auth", ["api-key", "entra"])
@pytest.mark.parametrize("fail_run", [False, True])
async def test_live_auth_is_separate_and_owned_resources_close(monkeypatch, webiq_auth, fail_run):
    active = set()
    created = {}
    closed = []

    @asynccontextmanager
    async def resource(name, **kwargs):
        value = object()
        created[name] = (value, kwargs)
        active.add(name)
        try:
            yield value
        finally:
            active.remove(name)
            closed.append(name)

    monkeypatch.setattr(app, "WebIQAsyncClient", lambda **kwargs: resource("webiq", **kwargs))
    monkeypatch.setattr(app, "FoundryChatClient", lambda **kwargs: resource("model", **kwargs))
    monkeypatch.setattr(app, "AzureCliCredential", lambda: resource("azure-credential"))
    monkeypatch.setattr(app, "CertificateCredential", lambda **kwargs: resource("webiq-credential", **kwargs))

    async def answer(chat_client, webiq, prompt):
        assert chat_client is created["model"][0]
        assert webiq is created["webiq"][0]
        assert {"model", "webiq"} <= active
        assert prompt == "A live-mode test question"
        if fail_run:
            raise ChatClientException("Synthetic model failure")
        return "Synthetic answer"

    monkeypatch.setattr(app, "_run_agent", answer)
    env = {**configured_environment(), "WEBIQ_AUTH": webiq_auth}
    if fail_run:
        with pytest.raises(ChatClientException):
            await app.run_live("A live-mode test question", env)
    else:
        assert await app.run_live("A live-mode test question", env) == "Synthetic answer"

    assert not active
    assert closed[:2] == ["model", "webiq"]
    model_options = created["model"][1]
    webiq_options = created["webiq"][1]
    assert model_options["project_endpoint"] == env["FOUNDRY_PROJECT_ENDPOINT"]
    assert model_options["model"] == env["FOUNDRY_MODEL"]
    assert model_options["credential"] is created["azure-credential"][0]
    assert "api_key" not in model_options
    if webiq_auth == "entra":
        assert webiq_options["credential"] is created["webiq-credential"][0]
        assert webiq_options["api_key"] is None
        assert webiq_options["app_id"] == "selected-webiq-appid"
        assert created["webiq-credential"][1] == {
            "tenant_id": "sample-tenant",
            "client_id": "sample-client",
            "certificate_path": "unused-test-certificate.pem",
        }
    else:
        assert webiq_options["credential"] is None
        assert webiq_options["api_key"] == "synthetic-webiq-key"
        assert webiq_options["app_id"] is None


async def test_live_provider_is_explicitly_foundry_despite_ambient_model_configuration(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated-synthetic-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://unrelated.example/v1")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://unrelated.openai.azure.com")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "unrelated-synthetic-key")
    monkeypatch.setenv("AZURE_OPENAI_AUTH", "unknown")
    clients = []

    async def answer(chat_client, webiq, prompt):
        assert isinstance(chat_client, FoundryChatClient)
        assert isinstance(webiq, WebIQAsyncClient)
        assert str(chat_client.client.base_url) == (
            "https://sample.services.ai.azure.com/api/projects/sample-project/openai/v1/"
        )
        assert chat_client.model == "sample-deployment"
        clients.extend([chat_client, webiq])
        return "No model or service request was sent."

    monkeypatch.setattr(app, "_run_agent", answer)
    assert await app.run_live("Test configuration", configured_environment()) == "No model or service request was sent."
    assert clients[0].client.is_closed()
    assert clients[1]._transport.client.is_closed


@pytest.mark.parametrize(
    "overrides,missing",
    [
        ({"FOUNDRY_MODEL": ""}, "FOUNDRY_MODEL"),
        ({"FOUNDRY_PROJECT_ENDPOINT": ""}, "FOUNDRY_PROJECT_ENDPOINT"),
        ({"WEBIQ_AUTH": "unknown"}, "WEBIQ_AUTH"),
        ({"WEBIQ_API_KEY": ""}, "WEBIQ_API_KEY"),
        ({"WEBIQ_AUTH": "entra", "WEBIQ_CLIENT_ID": ""}, "WEBIQ_CLIENT_ID"),
        ({"WEBIQ_AUTH": "entra", "WEBIQ_CLIENT_CERTIFICATE_PATH": ""}, "WEBIQ_CLIENT_CERTIFICATE_PATH"),
    ],
)
async def test_required_configuration_is_checked_before_agent_execution(monkeypatch, overrides, missing):
    def fail(*args, **kwargs):
        pytest.fail("An agent was constructed before configuration validation finished.")

    monkeypatch.setattr(app, "FoundryChatClient", fail)
    with pytest.raises(app.ConfigurationError, match=missing):
        await app.run_live("Test missing configuration", {**configured_environment(), **overrides})


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://sample.services.ai.azure.com/api/projects/sample-project",
        "https://sample.openai.azure.com/openai/v1",
        "https://sample.services.ai.azure.com",
        "https://user:synthetic-secret@sample.services.ai.azure.com/api/projects/sample-project",
        "https://sample.services.ai.azure.com/api/projects/sample-project?secret=synthetic-secret",
        "https://sample.services.ai.azure.com:not-a-port/api/projects/sample-project",
        "https://[",
    ],
)
async def test_invalid_endpoint_is_rejected_without_echoing_its_contents(endpoint):
    with pytest.raises(app.ConfigurationError) as caught:
        await app.run_live(
            "Test invalid configuration", {**configured_environment(), "FOUNDRY_PROJECT_ENDPOINT": endpoint}
        )
    assert "FOUNDRY_PROJECT_ENDPOINT" in str(caught.value)
    assert "synthetic-secret" not in str(caught.value)


def test_cli_redacts_provider_failure_and_returns_nonzero(monkeypatch, capsys):
    async def fail(prompt):
        raise ChatClientException("Synthetic provider body containing synthetic-secret")

    monkeypatch.setattr(app, "run_live", fail)
    monkeypatch.setattr(app, "load_dotenv", lambda **kwargs: None)
    assert app.main(["--live", "Test a provider failure"]) == 1
    captured = capsys.readouterr()
    assert not captured.out
    assert "ChatClientException" in captured.err
    assert "synthetic-secret" not in captured.err


@pytest.mark.parametrize(
    "status,code,hint",
    [
        (404, "DeploymentNotFound", "deployment was not found"),
        (401, None, "authentication failed"),
        (400, "invalid_function_parameters", "JSON schema"),
        (400, "synthetic-secret", "rejected the request"),
    ],
)
def test_cli_exposes_wrapped_http_failure_without_raw_messages(monkeypatch, capsys, status, code, hint):
    response = httpx.Response(
        status,
        request=httpx.Request("POST", "https://sample.openai.azure.com/openai/v1/responses"),
    )
    provider_error = APIStatusError(
        "Unsafe provider diagnostics containing synthetic-secret",
        response=response,
        body={"code": code, "message": "synthetic-secret"},
    )

    async def fail(prompt):
        try:
            raise provider_error
        except APIStatusError as cause:
            raise ChatClientException("Unsafe wrapper containing synthetic-secret", inner_exception=cause) from cause

    monkeypatch.setattr(app, "run_live", fail)
    monkeypatch.setattr(app, "load_dotenv", lambda **kwargs: None)
    assert app.main(["--live"]) == 1
    captured = capsys.readouterr()
    assert f"HTTP {status}" in captured.err
    assert hint in captured.err
    assert "synthetic-secret" not in captured.err
    assert not captured.out


@pytest.mark.parametrize("followup_status", [None, 429])
async def test_real_foundry_provider_and_native_tool_complete_a_mocked_round_trip(monkeypatch, followup_status, capsys):
    seen = []
    model_calls = 0
    webiq_calls = 0
    requested_scopes = []

    class FakeCredential:
        closed = False

        async def get_token(self, *scopes, **kwargs):
            requested_scopes.append(scopes)
            return AccessToken("synthetic-entra-token", 4102444800)

        async def close(self):
            self.closed = True

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            await self.close()

    credential = FakeCredential()
    monkeypatch.setattr(app, "AzureCliCredential", lambda: credential)

    async def respond(request):
        nonlocal model_calls, webiq_calls
        seen.append(request)
        if request.url.host == "api.microsoft.ai" and request.url.path == "/v3/auto":
            webiq_calls += 1
            query = "Synthetic question" if webiq_calls == 1 else "Follow-up question"
            assert json.loads(request.content) == {"query": query, "mode": "advanced"}
            if webiq_calls > 1:
                assert followup_status == 429
                return httpx.Response(429, json={"retryAfter": "30", "userMessage": "unsafe-service-diagnostics"})
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "evidence": {"type": "text", "content": "Mocked Web IQ evidence."},
                            "citations": [
                                {
                                    "url": "https://example.com/source",
                                    "title": "UI_ONLY_CITATION_TITLE",
                                    "siteIcon": "https://example.com/ui-only-icon.png",
                                }
                            ],
                        }
                    ]
                },
            )
        if request.url.host != "sample.services.ai.azure.com" or not request.url.path.endswith("/responses"):
            pytest.fail("Unexpected mocked route; no live calls are permitted.")
        model_calls += 1
        assert json.loads(request.content)["model"] == "sample-deployment"
        assert request.headers["authorization"] == "Bearer synthetic-entra-token"
        assert "api-key" not in request.headers
        assert b"UI_ONLY_CITATION_TITLE" not in request.content
        assert b"ui-only-icon.png" not in request.content
        if model_calls == 1:
            output = [
                {
                    "type": "function_call",
                    "id": "fc_mock",
                    "call_id": "call_mock",
                    "name": "webiq_auto",
                    "arguments": json.dumps({"query": "Synthetic question"}),
                    "status": "completed",
                }
            ]
        elif model_calls == 2 and followup_status is not None:
            assert b"Mocked Web IQ evidence." in request.content
            assert b"https://example.com/source" in request.content
            output = [
                {
                    "type": "function_call",
                    "id": "fc_followup",
                    "call_id": "call_followup",
                    "name": "webiq_auto",
                    "arguments": json.dumps({"query": "Follow-up question"}),
                    "status": "completed",
                }
            ]
        elif model_calls == (3 if followup_status else 2):
            if followup_status:
                # Responses continues earlier evidence through the provider response ID.
                assert json.loads(request.content)["previous_response_id"] == "resp_mock_2"
                assert b"retrieval_unavailable" in request.content
                assert b"unsafe-service-diagnostics" not in request.content
            else:
                assert b"Mocked Web IQ evidence." in request.content
                assert b"https://example.com/source" in request.content
            output = [
                {
                    "type": "message",
                    "id": "msg_mock",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "Mocked answer [source](https://example.com/source)."
                            + (" Coverage incomplete." if followup_status else ""),
                            "annotations": [],
                        }
                    ],
                }
            ]
        else:
            pytest.fail("The mocked model exceeded the expected tool loop.")
        return httpx.Response(
            200,
            json={
                "id": f"resp_mock_{model_calls}",
                "object": "response",
                "created_at": 0,
                "status": "completed",
                "model": "sample-deployment",
                "output": output,
                "error": None,
                "incomplete_details": None,
                "instructions": None,
                "metadata": {},
                "parallel_tool_calls": False,
                "temperature": 1,
                "tool_choice": "auto",
                "tools": [],
                "top_p": 1,
                "usage": {
                    "input_tokens": 10,
                    "output_tokens": 10,
                    "total_tokens": 20,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0},
                },
            },
        )

    async def transport_response(self, request):
        response = await respond(request)
        if isinstance(request, httpx.Request):
            return response
        return import_module("httpx2").Response(
            response.status_code, headers=dict(response.headers), content=response.content
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", transport_response)
    if find_spec("httpx2") is not None:
        monkeypatch.setattr(import_module("httpx2").AsyncHTTPTransport, "handle_async_request", transport_response)
    assert await app.run_live("Synthetic question", configured_environment()) == (
        "Mocked answer [source](https://example.com/source)." + (" Coverage incomplete." if followup_status else "")
    )
    assert len(seen) == (5 if followup_status else 3)
    assert model_calls == (3 if followup_status else 2)
    assert webiq_calls == (2 if followup_status else 1)
    if followup_status:
        assert "Coverage may be incomplete" in capsys.readouterr().err
    assert requested_scopes
    assert all(scopes == ("https://ai.azure.com/.default",) for scopes in requested_scopes)
    assert credential.closed


def test_opt_in_diagnostics_preserves_validation_reason_but_redacts_credentials(monkeypatch, capsys):
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "configured-model-secret")
    monkeypatch.setenv("WEBIQ_API_KEY", "configured-webiq-secret")
    response = httpx.Response(
        400,
        request=httpx.Request(
            "POST",
            "https://sample.openai.azure.com/openai/v1/responses",
            headers={"Authorization": "Bearer active-token-secret"},
        ),
    )
    provider_error = APIStatusError(
        "Unsafe wrapper message",
        response=response,
        body={
            "error": {
                "message": (
                    "Invalid schema for function 'webiq_auto': additionalProperties must be false. "
                    "configured-model-secret configured-webiq-secret Bearer active-token-secret "
                    "eyJhbGciOi.testpayload.testsignature sk-unknownsecret"
                )
            }
        },
    )

    async def fail(prompt):
        raise ChatClientException("Unsafe wrapper", inner_exception=provider_error) from provider_error

    monkeypatch.setattr(app, "run_live", fail)
    monkeypatch.setattr(app, "load_dotenv", lambda **kwargs: None)
    assert app.main(["--live", "--diagnostics"]) == 1
    captured = capsys.readouterr()
    assert "additionalProperties must be false" in captured.err
    for secret in (
        "configured-model-secret",
        "configured-webiq-secret",
        "active-token-secret",
        "eyJhbGciOi.testpayload.testsignature",
        "sk-unknownsecret",
    ):
        assert secret not in captured.err
    assert not captured.out


def test_cli_reports_missing_configuration_and_returns_nonzero(monkeypatch, capsys):
    monkeypatch.setattr(app, "load_dotenv", lambda **kwargs: None)
    original = app.run_live

    async def missing_configuration(prompt):
        return await original(prompt, {})

    monkeypatch.setattr(app, "run_live", missing_configuration)
    assert app.main(["--live"]) == 2
    captured = capsys.readouterr()
    assert "FOUNDRY_PROJECT_ENDPOINT" in captured.err
    assert not captured.out


def test_cli_rejects_empty_question(capsys):
    with pytest.raises(SystemExit) as caught:
        app.main(["   "])
    assert caught.value.code == 2
    assert "prompt must not be blank" in capsys.readouterr().err
