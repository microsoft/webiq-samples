# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import asyncio
from functools import partial
import json

import httpx
import pytest
from webiq import RetryPolicy, WebIQAsyncClient
from webiq.types import ContentFormat

from webiq_tool_adapters.research import MAX_PASSAGE_LENGTH, MAX_RESULTS, read_sources


def test_native_adapter_contract():
    import webiq.adapters as adapters
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"webResults": [
            {"url": f"https://example.com/synthetic/{index}", "title": "Synthetic source",
             "content": "x" * 3000}
            for index in range(7)
        ]})

    async def run():
        async with (
            adapters.BoundedWebIQHTTPClient(
                base_url="https://api.microsoft.ai/v3",
                transport=httpx.MockTransport(handle),
            ) as http,
            WebIQAsyncClient(api_key="synthetic-key", http_client=http, retry=RetryPolicy(max_retries=0)) as web,
        ):
            definition, execute = adapters.claude_tool(
                partial(
                    web.web.search, content_format=ContentFormat.passage,
                    max_results=MAX_RESULTS, max_length=MAX_PASSAGE_LENGTH,
                ),
                name="search_web", description="Search synthetic evidence",
            )
            assert set(definition["input_schema"]["properties"]) == {"query"}
            first = await execute({"query": "synthetic"}, tool_use_id="call-1")
            second = await execute({"query": "synthetic"}, tool_use_id="call-2")
            sources = read_sources(first)
            assert len(sources) == 7
            assert sources[0].url == "https://example.com/synthetic/0"
            assert all(len(source.passages[0]) == 3000 for source in sources)
            merged = adapters.merge_claude_tool_results([first, second])
            assert [block["tool_use_id"] for block in merged["content"][:2]] == ["call-1", "call-2"]
            unavailable = {
                "role": "user", "content": [{
                    "type": "tool_result", "tool_use_id": "call-3",
                    "is_error": True, "content": "Search unavailable; use earlier evidence only.",
                }],
            }
            partial_result = adapters.merge_claude_tool_results([first, unavailable])
            assert [block["tool_use_id"] for block in partial_result["content"][:2]] == ["call-1", "call-3"]
            assert partial_result["content"][1]["is_error"] is True
            assert hasattr(adapters, "ToolContractError") and hasattr(adapters, "WebIQAccessRejected")

    asyncio.run(run())
    assert all(request["contentFormat"] == "passage" for request in requests)
    assert all(request["maxResults"] == 7 and request["maxLength"] == 3000 for request in requests)


@pytest.mark.parametrize("status", [429, 503])
def test_native_adapter_exposes_content_free_http_status_for_failure_handling(status):
    import webiq.adapters as adapters

    async def run():
        async with (
            adapters.BoundedWebIQHTTPClient(
                base_url="https://api.microsoft.ai/v3",
                transport=httpx.MockTransport(lambda request: httpx.Response(
                    status, json={"errorCode": "SyntheticFailure", "userMessage": "Synthetic private detail"},
                )),
            ) as http,
            WebIQAsyncClient(api_key="synthetic-key", http_client=http, retry=RetryPolicy(max_retries=0)) as web,
        ):
            _, execute = adapters.claude_tool(
                partial(
                    web.web.search, content_format=ContentFormat.passage,
                    max_results=MAX_RESULTS, max_length=MAX_PASSAGE_LENGTH,
                ),
                name="search_web", description="Search synthetic evidence",
            )
            with pytest.raises(adapters.ToolContractError) as error:
                await execute({"query": "synthetic"}, tool_use_id="call-1")
            assert getattr(error.value, "status_code", None) == status
            assert "Synthetic private detail" not in str(error.value)

    asyncio.run(run())
