# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import argparse
import asyncio
from functools import partial
import logging
import os
import sys

from anthropic import APIConnectionError, APIError, APIStatusError, AsyncAnthropic
import httpx
from webiq import RetryPolicy, WebIQAsyncClient, WebIQError
from webiq.types import ContentFormat, SafeSearch

from .research import MAX_PASSAGE_LENGTH, MAX_RESULTS, ResearchError, research, terminal_text


async def run(
    question: str, model: str, webiq_key: str, claude_key: str, verbatim_limit: int, *,
    show_uncited: bool = False,
) -> str:
    from webiq.adapters import (
        BoundedWebIQHTTPClient,
        ToolContractError,
        WebIQAccessRejected,
        claude_tool,
        merge_claude_tool_results,
    )

    try:
        async with (
            BoundedWebIQHTTPClient(
                base_url="https://api.microsoft.ai/v3",
                timeout=httpx.Timeout(30.0, connect=10.0),
                follow_redirects=False,
            ) as http,
            WebIQAsyncClient(
                api_key=webiq_key, http_client=http, timeout=30.0,
                retry=RetryPolicy(max_retries=0),
            ) as web,
            AsyncAnthropic(
                api_key=claude_key, timeout=60.0, max_retries=0,
            ) as claude,
        ):
            search = partial(
                web.web.search,
                content_format=ContentFormat.passage,
                max_results=MAX_RESULTS,
                max_length=MAX_PASSAGE_LENGTH,
                safe_search=SafeSearch.strict,
                language="en",
                region="US",
            )
            definition, execute = claude_tool(
                search, name="search_web", description="Find public web evidence with source citations.",
            )
            async with asyncio.timeout(240):
                return await research(
                    claude, model, question, definition, execute, merge_claude_tool_results,
                    verbatim_limit=verbatim_limit, show_uncited=show_uncited,
                )
    except WebIQAccessRejected:
        raise ResearchError("Web IQ denied access. Check the key and application Web access.") from None
    except (ToolContractError, WebIQError):
        raise ResearchError(
            "Web IQ retrieval failed (service, rate limit, network, or response contract). "
            "Check service access and quota before retrying."
        ) from None
    except APIStatusError as error:
        if error.status_code == 404:
            raise ResearchError(
                "Claude API returned HTTP 404. Check the model ID and its availability on the "
                "configured endpoint (ANTHROPIC_BASE_URL, or the SDK default)."
            ) from None
        raise ResearchError(
            f"Claude API returned HTTP {error.status_code}. Check credentials, model access, and credit/quota."
        ) from None
    except (APIConnectionError, httpx.HTTPError):
        raise ResearchError("A service connection failed. Check connectivity before retrying.") from None
    except APIError:
        raise ResearchError("Claude returned an invalid API response. No answer was displayed.") from None
    except TimeoutError:
        raise ResearchError("The four-minute research deadline expired. No answer was displayed.") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Explore webiq-adapters with model-chosen Web IQ searches and native citations."
    )
    parser.add_argument("--model", default=os.environ.get("ANTHROPIC_MODEL"),
                        help="Claude model ID supporting tool use and search-result citations; or ANTHROPIC_MODEL.")
    parser.add_argument("--max-verbatim-chars", type=int, default=200,
                        help="Lower the per-source copied-text ceiling for publisher restrictions (0-200).")
    parser.add_argument("--show-uncited", action="store_true",
                        help="Label text-block boundaries without native citation annotations for inspection.")
    args = parser.parse_args(argv)
    if not args.model or not args.model.strip():
        parser.error("Set ANTHROPIC_MODEL or pass --model with a model available to your API account.")
    if not 0 <= args.max_verbatim_chars <= 200:
        parser.error("--max-verbatim-chars must be between 0 and 200.")
    if not sys.stdin.isatty() or not sys.stdout.isatty() or not sys.stderr.isatty():
        print("Use an interactive terminal; recording, piping, and redirected output are not supported.",
              file=sys.stderr)
        return 2
    webiq_key = os.environ.get("WEBIQ_API_KEY", "").strip()
    claude_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not webiq_key or not claude_key:
        print("Set WEBIQ_API_KEY and ANTHROPIC_API_KEY. Never put keys in source files.", file=sys.stderr)
        return 2
    # SDK debug logging can include headers, prompts, tool arguments, and response bodies.
    for name in ("webiq", "anthropic", "httpx", "httpcore"):
        logging.getLogger(name).disabled = True
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)
    try:
        print("Use public questions only. Questions and evidence go to Web IQ and Anthropic.")
        question = input("Question: ").strip()
        if not 1 <= len(question) <= 1000 or terminal_text(question) != question:
            print("Enter 1-1,000 characters of public text without terminal controls.", file=sys.stderr)
            return 2
        answer = asyncio.run(run(
            question, args.model.strip(), webiq_key, claude_key, args.max_verbatim_chars,
            show_uncited=args.show_uncited,
        ))
        print("\n" + answer)
        print(
            "\nReview the original sources. Markers reflect Claude's citation annotations, "
            "not proof that every claim is supported."
        )
        return 0
    except ModuleNotFoundError as error:
        if error.name not in {"webiq.adapters", "webiq"}:
            raise
        print("Missing Web IQ adapters. Install this sample with python -m pip install .", file=sys.stderr)
        return 1
    except ResearchError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled; no answer saved.", file=sys.stderr)
        return 130


def entrypoint() -> None:
    raise SystemExit(main())
