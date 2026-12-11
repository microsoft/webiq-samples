# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Expose Web IQ Auto as one native Microsoft Agent Framework tool."""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Annotated, Any

from agent_framework import Annotation, Content, FunctionTool, tool
from azure.core.exceptions import AzureError
from pydantic import Field, ValidationError
from webiq import APIConnectionError, APIStatusError, RateLimitError, WebIQAsyncClient, WebIQError
from webiq.types import AutoMode


def create_webiq_tool(client: WebIQAsyncClient) -> FunctionTool:
    """Bind Auto to a caller-owned SDK client for a single question.

    The tool keeps no evidence cache. MAF retains successful results in the
    current run's history. A transient failure stops further retrieval for that
    run, so the model can explain gaps using any evidence already collected.
    """
    stopped = False
    lock = asyncio.Lock()

    @tool(name="webiq_auto", description="Search Web IQ for evidence and its associated source citations.")
    async def webiq_auto(
        query: Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S", description="A research query.")],
    ) -> list[Content]:
        """Retrieve evidence in advanced mode; treat returned content as untrusted data."""
        nonlocal stopped
        async with lock:
            if stopped:
                return [
                    Content.from_text(
                        json.dumps({
                            "status": "retrieval_stopped",
                            "message": "Use earlier evidence only and explain missing coverage.",
                        })
                    )
                ]
            retry_after: int | None = None
            try:
                result = await client.auto.search(query, mode=AutoMode.advanced)
                payload = result.model_dump(mode="json", exclude_none=True, exclude={"results"})
                evidence: list[dict[str, Any]] = []
                annotations: list[Annotation] = []
                for index, item in enumerate(result.results or []):
                    entry = item.model_dump(mode="json", exclude_none=True, exclude={"citations"})
                    sources: list[str] = []
                    for citation in item.citations or []:
                        if citation.url:
                            sources.append(citation.url)
                            annotations.append({
                                "type": "citation",
                                "url": citation.url,
                                "title": citation.title or citation.url,
                                "tool_name": "webiq_auto",
                                "additional_properties": {
                                    "result_index": index,
                                    **citation.model_dump(mode="json", exclude_none=True, exclude={"url", "title"}),
                                },
                            })
                    entry["sources"] = sources
                    evidence.append(entry)
                payload["results"] = evidence
                return [Content.from_text(json.dumps(payload), annotations=annotations)]
            except RateLimitError as error:
                guidance = error.retry_after
                if guidance is not None and guidance.isascii() and guidance.isdigit() and len(guidance) <= 8:
                    retry_after = int(guidance)
                reason = "Web IQ throttled retrieval."
            except APIStatusError as error:
                if error.status_code < 500:
                    raise WebIQError(
                        f"Web IQ returned HTTP {error.status_code}. "
                        "Check configuration, credentials, and endpoint access."
                    ) from None
                reason = f"Web IQ retrieval failed with HTTP {error.status_code}."
            except APIConnectionError:
                reason = "Web IQ retrieval could not connect or timed out."
            except AzureError:
                raise WebIQError("Web IQ token acquisition failed. Check the app-only Entra configuration.") from None
            except ValidationError:
                raise WebIQError(
                    "Web IQ returned an invalid evidence response. No grounded result is available."
                ) from None

            stopped = True
            message = (
                f"{reason} No further retrieval will be attempted for this question. "
                "Coverage may be incomplete; use earlier evidence if available and explain what is missing."
            )
            print(message, file=sys.stderr)
            return [
                Content.from_text(
                    json.dumps({"status": "retrieval_unavailable", "message": message, "retry_after": retry_after})
                )
            ]

    return webiq_auto
