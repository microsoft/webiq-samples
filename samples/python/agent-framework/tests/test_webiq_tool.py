# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Exercise the native MAF tool through the real SDK with offline HTTP."""

import asyncio
import json

import httpx
import pytest
from agent_framework import Content
from azure.core.credentials import AccessToken
from azure.identity import CredentialUnavailableError
from webiq import RetryPolicy, WebIQAsyncClient, WebIQError

from webiq_agent_sample.webiq_tool import create_webiq_tool


def evidence(content="Synthetic evidence.", url="https://example.com/source"):
    return {
        "results": [
            {
                "evidence": {"type": "text", "content": content},
                "citations": [{"url": url, "title": "Synthetic source"}],
            }
        ]
    }


async def test_auto_uses_sdk_auth_and_advanced_mode_without_truncating_evidence():
    seen = []
    long_passage = "Synthetic evidence. " * 1200

    def respond(request):
        seen.append(request)
        assert request.method == "POST"
        assert str(request.url) == "https://api.microsoft.ai/v3/auto"
        assert request.headers["x-apikey"] == "synthetic-webiq-key"
        assert "authorization" not in request.headers
        assert json.loads(request.content) == {"query": "A research question", "mode": "advanced"}
        return httpx.Response(200, json=evidence(long_passage))

    async with httpx.AsyncClient(
        base_url="https://api.microsoft.ai/v3", transport=httpx.MockTransport(respond)
    ) as http:
        async with WebIQAsyncClient(api_key="synthetic-webiq-key", http_client=http) as client:
            tool = create_webiq_tool(client)
            parts = await tool.invoke(arguments={"query": "A research question"})
            assert all(isinstance(part, Content) for part in parts)
            result = json.loads(parts[0].text)
        assert not http.is_closed
    assert len(seen) == 1
    assert result["results"][0]["evidence"]["content"] == long_passage
    assert result["results"][0]["sources"] == ["https://example.com/source"]
    assert "citations" not in result["results"][0]
    assert parts[0].annotations[0]["url"] == "https://example.com/source"


async def test_native_annotations_preserve_result_associations_without_serializing_ui_metadata():
    response = {
        "results": [
            {
                "evidence": {"type": "text", "content": "First result evidence."},
                "citations": [
                    {
                        "url": "https://example.com/shared",
                        "title": "UI_ONLY_FIRST_TITLE",
                        "siteIcon": "https://example.com/ui-only-icon.png",
                        "crawledAt": "2026-12-10T00:00:00Z",
                    }
                ],
            },
            {
                "evidence": {"type": "text", "content": "Different evidence from the same source."},
                "citations": [{"url": "https://example.com/shared", "title": "UI_ONLY_SECOND_TITLE"}],
            },
        ]
    }
    async with (
        httpx.AsyncClient(
            base_url="https://api.microsoft.ai/v3",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=response)),
        ) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http) as client,
    ):
        parts = await create_webiq_tool(client).invoke(arguments={"query": "Synthetic question"})
    assert len(parts) == 1
    content = parts[0]
    assert isinstance(content, Content)
    assert content.type == "text"
    payload = json.loads(content.text)
    assert len(payload["results"]) == 2
    assert all(result["sources"] == ["https://example.com/shared"] for result in payload["results"])
    assert [a["title"] for a in content.annotations] == ["UI_ONLY_FIRST_TITLE", "UI_ONLY_SECOND_TITLE"]
    assert [a["additional_properties"]["result_index"] for a in content.annotations] == [0, 1]
    assert content.annotations[0]["additional_properties"]["siteIcon"] == "https://example.com/ui-only-icon.png"
    assert "UI_ONLY" not in content.text
    assert "ui-only-icon" not in content.text
    assert "2026-12-10" not in content.text


@pytest.mark.parametrize(
    "response",
    [{"results": []}, {"results": [{"evidence": {"type": "text", "content": "No cited source."}}]}],
)
async def test_empty_or_uncited_results_remain_explicit_without_fabricated_annotations(response):
    async with (
        httpx.AsyncClient(
            base_url="https://api.microsoft.ai/v3",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=response)),
        ) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http) as client,
    ):
        parts = await create_webiq_tool(client).invoke(arguments={"query": "Synthetic question"})
    assert isinstance(parts[0], Content)
    assert not parts[0].annotations
    payload = json.loads(parts[0].text)
    assert len(payload["results"]) == len(response["results"])
    assert all(not result["sources"] for result in payload["results"])


async def test_followup_throttling_preserves_prior_result_and_blocks_queued_requests(capsys):
    seen = []

    async def respond(request):
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(200, json=evidence())
        await asyncio.sleep(0)
        return httpx.Response(429, json={"retryAfter": "30", "userMessage": "unsafe-service-diagnostics"})

    async with (
        httpx.AsyncClient(base_url="https://api.microsoft.ai/v3", transport=httpx.MockTransport(respond)) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http, retry=RetryPolicy(max_retries=0)) as client,
    ):
        tool = create_webiq_tool(client)
        earlier = json.loads((await tool.invoke(arguments={"query": "First query"}))[0].text)
        results = await asyncio.gather(
            tool.invoke(arguments={"query": "Follow-up query"}, skip_parsing=True),
            tool.invoke(arguments={"query": "Queued query"}, skip_parsing=True),
        )
    failed, stopped = [json.loads(result[0].text) for result in results]
    assert len(seen) == 2
    assert earlier["results"][0]["evidence"]["content"] == "Synthetic evidence."
    assert failed["status"] == "retrieval_unavailable"
    assert failed["retry_after"] == 30
    assert stopped["status"] == "retrieval_stopped"
    assert "unsafe-service-diagnostics" not in "".join(result[0].text for result in results)
    output = capsys.readouterr()
    assert not output.out
    assert "Coverage may be incomplete" in output.err
    assert "unsafe-service-diagnostics" not in output.err


@pytest.mark.parametrize("failure", ["server", "connection"])
async def test_transient_failure_stops_further_requests_without_inventing_evidence(failure, capsys):
    calls = 0

    def respond(request):
        nonlocal calls
        calls += 1
        if failure == "connection":
            raise httpx.ConnectError("unsafe-connection-details", request=request)
        return httpx.Response(503, json={"userMessage": "unsafe-service-diagnostics"})

    async with (
        httpx.AsyncClient(base_url="https://api.microsoft.ai/v3", transport=httpx.MockTransport(respond)) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http, retry=RetryPolicy(max_retries=0)) as client,
    ):
        tool = create_webiq_tool(client)
        failed = (await tool.invoke(arguments={"query": "First query"}))[0].text
        stopped = (await tool.invoke(arguments={"query": "Second query"}))[0].text
    assert calls == 1
    assert json.loads(failed)["status"] == "retrieval_unavailable"
    assert "results" not in json.loads(failed)
    assert json.loads(stopped)["status"] == "retrieval_stopped"
    assert "unsafe-" not in failed + stopped + capsys.readouterr().err


@pytest.mark.parametrize("status", [400, 401, 403])
async def test_request_or_auth_failures_remain_sanitized_errors(status):
    def respond(request):
        return httpx.Response(status, json={"userMessage": "unsafe-service-diagnostics"})

    async with (
        httpx.AsyncClient(base_url="https://api.microsoft.ai/v3", transport=httpx.MockTransport(respond)) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http, retry=RetryPolicy(max_retries=0)) as client,
    ):
        with pytest.raises(WebIQError, match=f"HTTP {status}") as caught:
            await create_webiq_tool(client).invoke(arguments={"query": "Synthetic question"}, skip_parsing=True)
    assert "unsafe-service-diagnostics" not in str(caught.value)


@pytest.mark.parametrize("token_failure", [False, True])
async def test_webiq_entra_uses_its_own_scope_app_selection_and_caller_owned_credential(token_failure):
    scopes = []
    seen = []

    class FakeCredential:
        closed = False

        async def get_token(self, *requested_scopes, **kwargs):
            scopes.append(requested_scopes)
            if token_failure:
                raise CredentialUnavailableError("unsafe-token-diagnostics")
            return AccessToken("synthetic-webiq-token", 4102444800)

        async def close(self):
            self.closed = True

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            await self.close()

    def respond(request):
        seen.append(request)
        assert request.headers["authorization"] == "Bearer synthetic-webiq-token"
        assert "x-apikey" not in request.headers
        assert request.url.params["appid"] == "selected-webiq-appid"
        return httpx.Response(200, json=evidence())

    credential = FakeCredential()
    async with (
        httpx.AsyncClient(base_url="https://api.microsoft.ai/v3", transport=httpx.MockTransport(respond)) as http,
        WebIQAsyncClient(credential=credential, app_id="selected-webiq-appid", http_client=http) as client,
    ):
        tool = create_webiq_tool(client)
        if token_failure:
            with pytest.raises(WebIQError, match="token acquisition failed") as caught:
                await tool.invoke(arguments={"query": "Synthetic question"}, skip_parsing=True)
            assert "unsafe-token-diagnostics" not in str(caught.value)
        else:
            result = json.loads((await tool.invoke(arguments={"query": "Synthetic question"}))[0].text)
            assert result["results"]
    assert scopes == [("https://api.microsoft.ai/.default",)]
    assert len(seen) == (0 if token_failure else 1)
    assert not credential.closed


async def test_malformed_success_response_is_not_returned_as_evidence():
    async with (
        httpx.AsyncClient(
            base_url="https://api.microsoft.ai/v3",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"results": "unsafe-body"})),
        ) as http,
        WebIQAsyncClient(api_key="synthetic-key", http_client=http) as client,
    ):
        with pytest.raises(WebIQError, match="invalid evidence response") as caught:
            await create_webiq_tool(client).invoke(arguments={"query": "Synthetic question"}, skip_parsing=True)
    assert "unsafe-body" not in str(caught.value)
