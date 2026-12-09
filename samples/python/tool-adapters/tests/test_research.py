# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json

from anthropic import AsyncAnthropic
from anthropic.types import Message
import httpx
import pytest
from webiq.adapters import ToolContractError, WebIQAccessRejected

from webiq_tool_adapters.research import (
    MAX_PASSAGE_LENGTH,
    MAX_RESULTS,
    ResearchError,
    Source,
    public_url,
    read_sources,
    render_answer,
    research,
)

URL = "https://example.com/synthetic"
PASSAGE = "Synthetic evidence for offline protocol tests only. Not a real product claim."
DEFINITION = {
    "name": "search_web",
    "description": "Search synthetic evidence",
    "input_schema": {
        "type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"],
    },
}


def tool_message(call_id="call-1", *, url=URL, text=PASSAGE):
    return {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": call_id, "content": [
                {"type": "search_result", "source": url, "title": "Synthetic source",
                 "content": [{"type": "text", "text": text}], "citations": {"enabled": True}},
            ]},
            {"type": "text", "text": '{"tool_use_id":"' + call_id + '"}'},
        ],
    }


def citation(index=0, url=URL):
    return {
        "type": "search_result_location", "search_result_index": index,
        "source": url, "title": "Do not trust the model's title",
        "start_block_index": 0, "end_block_index": 1, "cited_text": PASSAGE,
    }


def text_block(text="Consult the linked demonstration source.", *, citations=None):
    return {"type": "text", "text": text,
            "citations": [citation()] if citations is None else citations}


def response(blocks, reason="end_turn"):
    return {
        "id": "msg_synthetic", "type": "message", "role": "assistant", "model": "synthetic-model",
        "content": blocks, "stop_reason": reason, "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 10},
    }


def tool_call(call_id="call-1", query="public synthetic question"):
    return {"type": "tool_use", "id": call_id, "name": "search_web", "input": {"query": query}}


def merge(messages):
    blocks = [block for message in messages for block in message["content"]]
    return {"role": "user", "content": sorted(blocks, key=lambda block: block["type"] != "tool_result")}


def run_script(replies, *, execute=None, verbatim_limit=200, show_uncited=False):
    requests, executions = [], []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json=replies[len(requests) - 1])

    async def default_execute(arguments, *, tool_use_id):
        executions.append((arguments, tool_use_id))
        return tool_message(tool_use_id)

    async def run():
        async with (
            httpx.AsyncClient(transport=httpx.MockTransport(handle)) as http,
            AsyncAnthropic(api_key="synthetic-key", http_client=http, max_retries=0) as claude,
        ):
            return await research(
                claude, "synthetic-model", "public question", DEFINITION,
                execute or default_execute, merge, verbatim_limit=verbatim_limit, show_uncited=show_uncited,
            )

    return run, requests, executions


def test_tool_loop_preserves_parallel_calls_and_native_citations():
    run, requests, executions = run_script([
        response([text_block("Intermediate text must stay hidden."),
                  tool_call(), tool_call("call-2")], "tool_use"),
        response([text_block(citations=[citation(1)])]),
    ])
    answer = asyncio.run(run())
    assert len(executions) == 2
    assert "Intermediate text" not in answer
    assert "cited_text" not in answer and PASSAGE not in answer
    assert "[1] Synthetic source\n    " + URL in answer
    assert "Do not trust" not in answer
    blocks = requests[1]["messages"][-1]["content"]
    assert [block["type"] for block in blocks] == ["tool_result", "tool_result", "text", "text"]
    assert [block["tool_use_id"] for block in blocks[:2]] == ["call-1", "call-2"]


@pytest.mark.parametrize("limit", [0, 30, 200])
def test_configured_copy_limit_is_sent_from_first_model_request(limit):
    run, requests, _ = run_script([
        response([tool_call()], "tool_use"),
        response([text_block()]),
    ], verbatim_limit=limit)
    asyncio.run(run())
    assert len(requests) == 2
    for request in requests:
        instructions = request["system"]
        assert f"at most {limit} characters of copied wording per source URL" in instructions
        assert "across the entire answer" in instructions
        assert "character limit, not a word limit" in instructions
        assert "All copied excerpts from the same source count together" in instructions


def test_current_utc_date_is_sent_from_first_model_request(monkeypatch):
    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is timezone.utc
            return cls(2026, 12, 9, 18, 30, tzinfo=tz)

    monkeypatch.setattr("webiq_tool_adapters.research.datetime", FrozenDateTime)
    run, requests, _ = run_script([
        response([tool_call()], "tool_use"),
        response([text_block()]),
    ])
    asyncio.run(run())
    for request in requests:
        instructions = request["system"]
        assert "Current date: 2026-12-09 (UTC)" in instructions
        assert "Do not present elapsed event dates as upcoming" in instructions
        assert "verified dates for the current event" in instructions
        assert "citations on EVERY" not in instructions


@pytest.mark.parametrize("change", ["unknown-tool", "extra-argument", "oversized-query", "duplicate-id"])
def test_invalid_tool_batch_is_rejected_before_any_search(change):
    calls = [tool_call()]
    if change == "unknown-tool":
        calls[0]["name"] = "read_local_file"
    elif change == "extra-argument":
        calls[0]["input"]["max_results"] = 100
    elif change == "oversized-query":
        calls[0]["input"]["query"] = "x" * 1001
    else:
        calls.append(tool_call())
    run, _, executions = run_script([response(calls, "tool_use")])
    with pytest.raises(ResearchError, match="invalid tool"):
        asyncio.run(run())
    assert not executions


def test_budget_rejects_entire_oversized_batch_without_searching():
    run, _, executions = run_script([
        response([tool_call(f"call-{index}") for index in range(4)], "tool_use"),
    ])
    with pytest.raises(ResearchError, match="three-search budget"):
        asyncio.run(run())
    assert not executions


def test_total_budget_disables_tools_on_final_model_call():
    run, requests, executions = run_script([
        response([tool_call("call-1")], "tool_use"),
        response([tool_call("call-2")], "tool_use"),
        response([tool_call("call-3")], "tool_use"),
        response([text_block()]),
    ])
    asyncio.run(run())
    assert len(executions) == 3 and len(requests) == 4
    assert requests[-1]["tool_choice"] == {"type": "none"}


class SyntheticToolError(ToolContractError):
    def __init__(self, status_code):
        super().__init__("Synthetic error content must not appear in output.")
        self.status_code = status_code


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_followup_failure_preserves_evidence_and_stops_pending_searches(status):
    executions = []

    async def execute(arguments, *, tool_use_id):
        executions.append(tool_use_id)
        if tool_use_id == "call-2":
            raise SyntheticToolError(status)
        return tool_message(tool_use_id)

    run, requests, _ = run_script([
        response([tool_call("call-1"), tool_call("call-2"), tool_call("call-3")], "tool_use"),
        response([text_block()]),
    ], execute=execute)
    answer = asyncio.run(run())
    assert executions == ["call-1", "call-2"]
    assert f"HTTP {status}; using earlier evidence only" in answer
    assert "coverage may be incomplete" in answer
    assert "Synthetic error content" not in answer
    assert "[1] Synthetic source\n    " + URL in answer
    assert requests[-1]["tool_choice"] == {"type": "none"}
    blocks = requests[-1]["messages"][-1]["content"]
    assert [block["tool_use_id"] for block in blocks[:3]] == ["call-1", "call-2", "call-3"]
    assert all(block["is_error"] for block in blocks[1:3])
    assert "incomplete" in blocks[1]["content"]


@pytest.mark.parametrize("status", [429, 503])
def test_first_search_failure_does_not_produce_an_answer_without_evidence(status):
    async def execute(arguments, *, tool_use_id):
        raise SyntheticToolError(status)

    run, requests, _ = run_script([
        response([tool_call()], "tool_use"),
    ], execute=execute)
    with pytest.raises(ResearchError, match=f"HTTP {status}") as error:
        asyncio.run(run())
    assert "No evidence was available" in str(error.value)
    assert "Synthetic error content" not in str(error.value)
    assert len(requests) == 1


@pytest.mark.parametrize("failure", ["access", "malformed", None, 400, 404])
def test_followup_fatal_failure_is_not_converted_to_partial_success(failure):
    async def execute(arguments, *, tool_use_id):
        if tool_use_id == "call-1":
            return tool_message(tool_use_id)
        if failure == "access":
            raise WebIQAccessRejected("Synthetic access failure")
        if failure == "malformed":
            return tool_message(tool_use_id, url="file:///not-a-source")
        raise SyntheticToolError(failure)

    run, requests, _ = run_script([
        response([tool_call("call-1"), tool_call("call-2")], "tool_use"),
    ], execute=execute)
    with pytest.raises((WebIQAccessRejected, ResearchError, ToolContractError)):
        asyncio.run(run())
    assert len(requests) == 1


@pytest.mark.parametrize("valid_citation", [True, False])
def test_failure_in_later_turn_keeps_only_previously_validated_citable_sources(valid_citation):
    executions = []

    async def execute(arguments, *, tool_use_id):
        executions.append(tool_use_id)
        if tool_use_id == "call-2":
            raise SyntheticToolError(429)
        return tool_message(tool_use_id)

    run, requests, _ = run_script([
        response([tool_call("call-1")], "tool_use"),
        response([tool_call("call-2")], "tool_use"),
        response([text_block(citations=[citation(0 if valid_citation else 1)])]),
    ], execute=execute)
    if valid_citation:
        assert "using earlier evidence only" in asyncio.run(run())
    else:
        with pytest.raises(ResearchError, match="unknown search result"):
            asyncio.run(run())
    assert executions == ["call-1", "call-2"]
    assert requests[1]["tool_choice"] == {"type": "auto"}
    assert requests[2]["tool_choice"] == {"type": "none"}


def test_model_cannot_resume_searching_after_a_followup_rate_limit():
    executions = []

    async def execute(arguments, *, tool_use_id):
        executions.append(tool_use_id)
        if tool_use_id == "call-2":
            raise SyntheticToolError(429)
        return tool_message(tool_use_id)

    run, requests, _ = run_script([
        response([tool_call("call-1"), tool_call("call-2")], "tool_use"),
        response([tool_call("call-3")], "tool_use"),
    ], execute=execute)
    with pytest.raises(ResearchError, match="after retrieval stopped"):
        asyncio.run(run())
    assert executions == ["call-1", "call-2"]
    assert len(requests) == 2


def test_partial_evidence_still_passes_copy_guard_and_only_one_rewrite():
    copied = "Synthetic repetitive source wording for a copied draft. " * 5

    async def execute(arguments, *, tool_use_id):
        if tool_use_id == "call-2":
            raise SyntheticToolError(429)
        return tool_message(tool_use_id, text=copied)

    run, requests, _ = run_script([
        response([tool_call("call-1"), tool_call("call-2")], "tool_use"),
        response([text_block(copied)]),
        response([text_block("Review the linked page.")]),
    ], execute=execute)
    answer = asyncio.run(run())
    assert "using earlier evidence only" in answer and "rewritten and rechecked" in answer
    assert copied not in answer
    assert len(requests) == 3
    assert requests[1]["tool_choice"] == requests[2]["tool_choice"] == {"type": "none"}


def test_all_three_searches_can_contribute_their_full_source_budget():
    async def execute(arguments, *, tool_use_id):
        result = tool_message(tool_use_id)
        template = result["content"][0]["content"][0]
        result["content"][0]["content"] = [
            {**template, "source": f"https://example.com/{tool_use_id}/{index}"}
            for index in range(7)
        ]
        return result

    last_url = "https://example.com/call-3/6"
    run, _, _ = run_script([
        response([tool_call("call-1"), tool_call("call-2"), tool_call("call-3")], "tool_use"),
        response([text_block(citations=[citation(20, last_url)])]),
    ], execute=execute)
    assert last_url in asyncio.run(run())


@pytest.mark.parametrize("limit", [30, 200])
def test_copy_limit_rewrite_uses_existing_sources_and_rechecks_output(limit):
    copied = "Synthetic repetitive source wording for a copied draft. " * 5

    async def execute(arguments, *, tool_use_id):
        return tool_message(tool_use_id, text=copied)

    run, requests, _ = run_script([
        response([tool_call("call-1")], "tool_use"),
        response([tool_call("call-2")], "tool_use"),
        response([tool_call("call-3")], "tool_use"),
        response([text_block(copied)]),
        response([text_block("Review the linked page.")]),
    ], execute=execute, verbatim_limit=limit)
    answer = asyncio.run(run())
    assert len(requests) == 5
    assert requests[-1]["tool_choice"] == {"type": "none"}
    assert f"ceiling of {limit} characters" in requests[-1]["messages"][-1]["content"]
    assert requests[-1]["messages"][-2]["content"][0]["text"] == copied
    assert "rewritten and rechecked" in answer
    assert copied not in answer
    assert "Review the linked page." in answer
    assert "[1] Synthetic source\n    " + URL in answer


@pytest.mark.parametrize("rewrite", ["still-copied", "invalid-citation", "extra-tool"])
def test_rewrite_never_bypasses_output_checks_or_adds_searches(rewrite):
    copied = "Synthetic repetitive source wording for a copied draft. " * 5
    executions = []

    async def execute(arguments, *, tool_use_id):
        executions.append(tool_use_id)
        return tool_message(tool_use_id, text=copied)

    if rewrite == "still-copied":
        final = response([text_block(copied)])
        expected = "copied-text limit"
    elif rewrite == "invalid-citation":
        final = response([text_block(citations=[citation(9)])])
        expected = "unknown search result"
    else:
        final = response([tool_call("rewrite-call")], "tool_use")
        expected = "tools during the rewrite"
    run, requests, _ = run_script([
        response([tool_call()], "tool_use"),
        response([text_block(copied)]),
        final,
    ], execute=execute)
    with pytest.raises(ResearchError, match=expected) as error:
        asyncio.run(run())
    assert copied not in str(error.value)
    assert len(requests) == 3
    assert executions == ["call-1"]
    assert requests[-1]["tool_choice"] == {"type": "none"}


@pytest.mark.parametrize("reason", ["max_tokens", "refusal", "pause_turn"])
def test_incomplete_response_never_displays_partial_text(reason):
    run, _, _ = run_script([response([text_block("PRIVATE BODY")], reason)])
    with pytest.raises(ResearchError) as error:
        asyncio.run(run())
    assert "PRIVATE BODY" not in str(error.value)


def test_model_cannot_answer_without_retrieval():
    run, _, _ = run_script([response([text_block()])])
    with pytest.raises(ResearchError, match="without Web IQ evidence"):
        asyncio.run(run())


@pytest.mark.parametrize("auxiliary", [
    {"type": "thinking", "thinking": "Synthetic private reasoning", "signature": "synthetic-signature"},
    {"type": "redacted_thinking", "data": "synthetic-opaque-data"},
])
def test_thinking_is_preserved_in_tool_history_but_never_displayed(auxiliary):
    run, requests, _ = run_script([
        response([auxiliary, tool_call()], "tool_use"),
        response([auxiliary, text_block()]),
    ])
    answer = asyncio.run(run())
    assert requests[1]["messages"][1]["content"][0] == auxiliary
    assert "Consult the linked demonstration source." in answer
    assert "[1] Synthetic source\n    " + URL in answer
    assert all(value not in answer for value in auxiliary.values())
    assert "withheld" not in answer


def test_thinking_does_not_substitute_for_a_cited_answer():
    message = Message.model_validate(response([
        {"type": "thinking", "thinking": "Synthetic private reasoning", "signature": "synthetic-signature"},
    ]))
    with pytest.raises(ResearchError, match="no text with native search-result citations") as error:
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200)
    assert "Synthetic private reasoning" not in str(error.value)


def test_unsupported_block_error_reports_only_type():
    message = Message.model_validate(response([
        text_block(),
        {"type": "container_upload", "file_id": "synthetic-private-file"},
    ]))
    with pytest.raises(ResearchError, match=r"unsupported answer block \(container_upload\)") as error:
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200)
    assert "synthetic-private-file" not in str(error.value)
    assert "Consult the linked" not in str(error.value)


def test_tool_loop_preserves_context_and_caveats_without_inventing_citations():
    run, _, _ = run_script([
        response([tool_call()], "tool_use"),
        response([
            text_block("An explicit assumption.\n\n", citations=[]),
            text_block(),
            text_block("\n\nA caveat about the evidence.", citations=[]),
        ]),
    ])
    answer = asyncio.run(run())
    assert answer.startswith(
        "An explicit assumption.\n\nConsult the linked demonstration source. [1]\n\n"
        "A caveat about the evidence.\n\nSources:"
    )
    assert "[1] Synthetic source\n    " + URL in answer
    assert "withheld" not in answer and "unverified" not in answer


def test_diagnostic_mode_shows_uncited_blocks_in_order_without_fabricated_citations():
    run, _, _ = run_script([
        response([tool_call()], "tool_use"),
        response([
            {"type": "thinking", "thinking": "Synthetic private reasoning", "signature": "synthetic-signature"},
            text_block("UNCITED INTRODUCTION\x1b", citations=[]),
            text_block(),
            text_block("UNCITED CONCLUSION", citations=[]),
        ]),
    ], show_uncited=True)
    answer = asyncio.run(run())
    assert "2 text block(s) have no native citation annotation" in answer
    assert answer.index("UNCITED INTRODUCTION") < answer.index("Consult the linked")
    assert answer.index("Consult the linked") < answer.index("UNCITED CONCLUSION")
    assert "[Text block 1: no native citation]" in answer
    assert "[Text block 3: no native citation]" in answer
    assert answer.count("[1] Synthetic source\n    " + URL) == 1
    assert "Retrieved context:" not in answer
    assert "\x1b" not in answer and "Synthetic private reasoning" not in answer
    assert PASSAGE not in answer


@pytest.mark.parametrize("show_uncited", [False, True])
def test_copy_guard_counts_cited_and_uncited_text_together_in_all_modes(show_uncited):
    first, second = "A" * 100, "B" * 101
    message = Message.model_validate(response([
        text_block(first),
        text_block(second, citations=[]),
    ]))
    sources = [Source(URL, "Synthetic", (first + " " + second,))]
    with pytest.raises(ResearchError, match="copied-text limit"):
        render_answer(message, sources, 200, show_uncited=show_uncited)


@pytest.mark.parametrize("show_uncited", [False, True])
@pytest.mark.parametrize("text", ["Visit https://example.com/invented", "[link](bad)", "<script>"])
def test_all_modes_apply_markup_guards_to_unannotated_text(text, show_uncited):
    message = Message.model_validate(response([
        text_block(), text_block(text, citations=[]),
    ]))
    with pytest.raises(ResearchError, match="unsupported links"):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200, show_uncited=show_uncited)


def test_diagnostic_mode_still_rejects_invalid_native_citations():
    message = Message.model_validate(response([
        text_block("Unverified introduction", citations=[]),
        text_block(citations=[citation(9)]),
    ]))
    with pytest.raises(ResearchError, match="unknown search result"):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200, show_uncited=True)


@pytest.mark.parametrize("show_uncited", [False, True])
def test_wholly_uncited_answer_stops_without_displaying_model_text(show_uncited):
    run, _, _ = run_script([
        response([tool_call()], "tool_use"),
        response([text_block("UNCITED ANSWER", citations=[])]),
    ], show_uncited=show_uncited)
    with pytest.raises(ResearchError, match="no text with native search-result citations") as error:
        asyncio.run(run())
    assert "UNCITED ANSWER" not in str(error.value)


def test_uncited_blocks_do_not_hide_invalid_citations_in_other_blocks():
    message = Message.model_validate(response([
        text_block("UNCITED INTRODUCTION", citations=[]),
        text_block(citations=[citation(9)]),
    ]))
    with pytest.raises(ResearchError, match="unknown search result"):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200)


def test_uncited_block_does_not_bypass_copied_text_guard():
    message = Message.model_validate(response([
        text_block("UNCITED INTRODUCTION", citations=[]),
        text_block(PASSAGE),
    ]))
    with pytest.raises(ResearchError, match="copied-text limit"):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 20)


@pytest.mark.parametrize("change", ["missing", "unknown-index", "wrong-url", "bad-range", "other-type"])
def test_invalid_citations_are_rejected(change):
    item = citation()
    citations = [item]
    if change == "missing":
        citations = []
    elif change == "unknown-index":
        item["search_result_index"] = 4
    elif change == "wrong-url":
        item["source"] = "https://example.com/invented"
    elif change == "bad-range":
        item["end_block_index"] = 2
    else:
        item = {"type": "web_search_result_location", "url": URL, "title": "Synthetic",
                "encrypted_index": "synthetic", "cited_text": "synthetic"}
        citations = [item]
    message = Message.model_validate(response([text_block(citations=citations)]))
    with pytest.raises(ResearchError):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200)


def test_repeated_source_and_separate_answer_blocks_share_copy_budget():
    first = "A" * 100
    second = "B" * 100
    sources = [Source(URL, "Synthetic", (first,)), Source(URL, "Synthetic again", (second,))]
    message = Message.model_validate(response([
        text_block(first, citations=[citation(0)]),
        text_block(second, citations=[citation(1)]),
    ]))
    with pytest.raises(ResearchError, match="copied-text limit"):
        render_answer(message, sources, 199)
    assert first in render_answer(message, sources, 200)


def test_text_and_citation_markers_preserve_sentence_and_paragraph_boundaries():
    message = Message.model_validate(response([
        text_block("Assuming the example location.\n\n", citations=[]),
        text_block("A synthetic recommendation", citations=[citation()]),
        text_block(", subject to availability.\n\n", citations=[]),
        text_block("Review before relying on it.", citations=[]),
    ]))
    answer = render_answer(message, [Source(URL, "Synthetic source", (PASSAGE,))], 200)
    assert answer.split("\n\nSources:")[0] == (
        "Assuming the example location.\n\n"
        "A synthetic recommendation [1], subject to availability.\n\n"
        "Review before relying on it."
    )


def test_sources_are_numbered_by_first_citation_and_deduplicated_by_url():
    second_url = "https://example.com/other"
    sources = [
        Source(URL, "First source", (PASSAGE,)),
        Source(second_url, "Second source", (PASSAGE,)),
        Source(URL, "Repeated first source", (PASSAGE,)),
    ]
    message = Message.model_validate(response([
        text_block("One claim. ", citations=[citation(1, second_url), citation(1, second_url)]),
        text_block("Another claim. ", citations=[citation(0)]),
        text_block("A final claim.", citations=[citation(2)]),
    ]))
    answer = render_answer(message, sources, 200)
    assert answer.startswith("One claim. [1] Another claim. [2] A final claim. [2]")
    assert answer.endswith(f"Sources:\n[1] Second source\n    {second_url}\n[2] First source\n    {URL}")
    assert "Repeated first source" not in answer


def test_copy_guard_reassembles_passages_split_between_api_text_blocks():
    copied = "Synthetic text copied across a provider text-block boundary. " * 4
    message = Message.model_validate(response([
        text_block(copied[:15]),
        text_block(copied[15:], citations=[]),
    ]))
    with pytest.raises(ResearchError, match="copied-text limit"):
        render_answer(message, [Source(URL, "Synthetic source", (copied,))], 200)


@pytest.mark.parametrize("blocks", [
    [text_block("See [99] for details."), text_block("", citations=[])],
    [text_block("See [", citations=[]), text_block("99] for details.")],
    [text_block("https", citations=[]), text_block("://example.com/invented")],
])
def test_model_cannot_forge_source_markers_or_split_links_across_blocks(blocks):
    message = Message.model_validate(response(blocks))
    with pytest.raises(ResearchError, match="unsupported links"):
        render_answer(message, [Source(URL, "Synthetic source", (PASSAGE,))], 200)


def test_tool_results_must_match_requested_call():
    with pytest.raises(ResearchError, match="uncorrelated"):
        read_sources(tool_message("other-call"), tool_use_id="requested-call")


def test_lower_publisher_limit_and_whitespace_normalization():
    passage = "A synthetic sequence of words that is long enough to trigger the guard."
    message = Message.model_validate(response([text_block(passage.replace(" ", "  "))]))
    with pytest.raises(ResearchError, match="copied-text limit"):
        render_answer(message, [Source(URL, "Synthetic", (passage,))], 30)


def test_output_removes_terminal_controls_and_omits_citation_quotes():
    message = Message.model_validate(response([text_block("Read \x1bthe synthetic source.")]))
    answer = render_answer(message, [Source(URL, "Syn\x1bthetic\u202e", (PASSAGE,))], 200)
    assert "\x1b" not in answer and "\u202e" not in answer and PASSAGE not in answer


@pytest.mark.parametrize("text", ["Visit https://example.com/invented", "[link](bad)", "<script>"])
def test_model_generated_links_or_markup_are_not_displayed(text):
    message = Message.model_validate(response([text_block(text)]))
    with pytest.raises(ResearchError, match="unsupported links"):
        render_answer(message, [Source(URL, "Synthetic", (PASSAGE,))], 200)


@pytest.mark.parametrize("url", [
    "file:///private", "javascript:alert(1)", "https://user:password@example.com/",
    "https://example.com/\x1b", "https://example.com/a b", "https://[broken",
])
def test_unsafe_source_urls_are_rejected(url):
    assert not public_url(url)


@pytest.mark.parametrize("change", ["empty", "json-fallback", "too-long", "bad-source", "too-many", "error"])
def test_unusable_evidence_is_not_treated_as_success(change):
    message = deepcopy(tool_message())
    result = message["content"][0]
    if change == "empty":
        result["content"] = []
    elif change == "json-fallback":
        result["content"] = '{"webResults":[]}'
    elif change == "too-long":
        result["content"][0]["content"][0]["text"] = "x" * (MAX_PASSAGE_LENGTH + 1)
    elif change == "bad-source":
        result["content"][0]["source"] = "file:///private"
    elif change == "too-many":
        result["content"] *= MAX_RESULTS + 1
    else:
        result["is_error"] = True
    with pytest.raises(ResearchError):
        read_sources(message)
