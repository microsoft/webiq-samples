# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Model/tool interaction tests using real LiteLLM adapters and mocked HTTP."""

from __future__ import annotations

import io
import json
import unittest
import warnings
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest.mock import patch

import httpx

import search

WEB_KEY = "synthetic-web-key"
MODEL_KEY = "synthetic-model-key"
ENV = {
    "WEBIQ_API_KEY": WEB_KEY,
    "AZURE_OPENAI_API_KEY": MODEL_KEY,
    "AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com",
    "AZURE_OPENAI_DEPLOYMENT": "synthetic-deployment",
    "AZURE_OPENAI_API_VERSION": "2024-10-21",
}


def tool_call(call_id="call_1", arguments=None, name="webiq_search"):
    return {
        "id": call_id,
        "type": "function",
        "function": {
            "name": name,
            "arguments": json.dumps({"query": "synthetic focused question"}) if arguments is None else arguments,
        },
    }


def model_response(*, calls=None, answer=None, finish=None):
    return {
        "id": "chatcmpl-synthetic",
        "object": "chat.completion",
        "created": 1,
        "model": "synthetic-model",
        "choices": [{
            "index": 0,
            "finish_reason": finish or ("tool_calls" if calls else "stop"),
            "message": {"role": "assistant", "content": answer, "tool_calls": calls},
        }],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
    }


class ModelTests(unittest.TestCase):
    def run_model(self, responses, *, web_status=200, web_results=None, env=None, model_status=200):
        requests = []
        models = iter(responses)
        output, errors = io.StringIO(), io.StringIO()

        def send(client, request, **kwargs):
            requests.append(request)
            if request.url.host == "example.openai.azure.com":
                if model_status != 200:
                    return httpx.Response(
                        model_status,
                        json={"error": {"message": f"private {WEB_KEY} {MODEL_KEY}", "code": "synthetic"}},
                        request=request,
                    )
                return httpx.Response(200, json=next(models), request=request)
            self.assertEqual(str(request.url), "https://api.microsoft.ai/v3/search/web")
            return httpx.Response(
                web_status,
                json={
                    "webResults": [{
                        "title": "Synthetic source",
                        "url": "https://example.com/source",
                        "content": "Synthetic passage " * 30 + "END OF FULL PASSAGE",
                        "lastUpdatedAt": "2026-12-01T00:00:00Z",
                    }] if web_results is None else web_results,
                } if web_status == 200 else {"error": f"private {WEB_KEY} {MODEL_KEY}"},
                request=request,
            )

        with ExitStack() as stack:
            stack.enter_context(warnings.catch_warnings(record=True))
            stack.enter_context(patch.dict("os.environ", ENV if env is None else env))
            stack.enter_context(redirect_stdout(output))
            stack.enter_context(redirect_stderr(errors))
            for stream in (search.sys.stdin, search.sys.stdout, search.sys.stderr):
                stack.enter_context(patch.object(stream, "isatty", return_value=True))
            stack.enter_context(patch("builtins.input", return_value="A synthetic public question"))
            stack.enter_context(patch.object(httpx.Client, "send", send))
            code = search.main(["--with-model", "--max-results", "2"])
        return code, output.getvalue(), errors.getvalue(), requests

    def test_model_search_answer_uses_full_evidence_and_matching_call_id(self):
        answer = "Synthetic answer. [Source](https://example.com/source)"
        code, output, errors, requests = self.run_model([
            model_response(calls=[tool_call()]),
            model_response(answer=answer),
        ])
        self.assertEqual((code, errors), (0, ""))
        self.assertEqual(
            [request.url.host for request in requests],
            ["example.openai.azure.com", "api.microsoft.ai", "example.openai.azure.com"],
        )
        first = json.loads(requests[0].content)
        self.assertEqual(requests[0].headers["api-key"], MODEL_KEY)
        self.assertIn("/deployments/synthetic-deployment/chat/completions", str(requests[0].url))
        self.assertEqual(requests[0].url.params["api-version"], "2024-10-21")
        self.assertEqual(first["tools"][0]["function"]["name"], "webiq_search")
        self.assertEqual(first["tool_choice"], "auto")
        self.assertEqual(json.loads(requests[1].content)["maxResults"], 2)
        second = json.loads(requests[2].content)
        self.assertEqual(second["messages"][-2]["tool_calls"][0]["id"], "call_1")
        self.assertEqual(second["messages"][-1]["tool_call_id"], "call_1")
        evidence = json.loads(second["messages"][-1]["content"])
        self.assertTrue(evidence["results"][0]["snippet"].endswith("END OF FULL PASSAGE"))
        self.assertNotIn("END OF FULL PASSAGE", output)
        self.assertIn(answer, output)
        self.assertIn("1 Web IQ search(es); 2 model request(s)", output)
        self.assertIn("input=200, output=40", output)
        self.assertNotIn(WEB_KEY, output + errors)
        self.assertNotIn(MODEL_KEY, output + errors)

    def test_followup_search_receives_previous_evidence(self):
        code, output, errors, requests = self.run_model([
            model_response(calls=[tool_call()]),
            model_response(calls=[tool_call("call_2")]),
            model_response(answer="Synthetic final answer."),
        ])
        self.assertEqual((code, errors), (0, ""))
        self.assertEqual(len(requests), 5)
        last = json.loads(requests[-1].content)["messages"]
        self.assertEqual(last[-1]["tool_call_id"], "call_2")
        self.assertIn("2 Web IQ search(es); 3 model request(s)", output)

    def test_no_evidence_suppresses_model_answer(self):
        for responses, results in (
            ([model_response(answer="Unsupported answer")], None),
            ([model_response(calls=[tool_call()]), model_response(answer="Unsupported answer")], []),
        ):
            with self.subTest(results=results):
                code, output, errors, _ = self.run_model(responses, web_results=results)
                self.assertEqual(code, 1)
                self.assertNotIn("Unsupported answer", output)
                self.assertIn("without usable Web IQ evidence", errors)

    def test_bad_tool_calls_stop_before_web_request(self):
        for call in (
            tool_call(arguments="not-json"),
            tool_call(arguments='{"query": ""}'),
            tool_call(arguments='{"query": "valid", "extra": true}'),
            tool_call(name="unknown_tool"),
        ):
            with self.subTest(call=call):
                code, _, errors, requests = self.run_model([model_response(calls=[call])])
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), 1)
                self.assertTrue(errors.strip())

    def test_search_budget_disables_tools_on_last_model_request(self):
        responses = [
            model_response(calls=[tool_call(f"call_{index}")])
            for index in range(search.MAX_SEARCHES)
        ]
        code, output, errors, requests = self.run_model(
            responses + [model_response(answer="Synthetic final answer.")]
        )
        self.assertEqual((code, errors), (0, ""))
        self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), search.MAX_SEARCHES)
        self.assertEqual(json.loads(requests[-1].content)["tool_choice"], "none")
        self.assertIn("4 Web IQ search(es)", output)

    def test_oversized_batch_is_rejected_without_searching(self):
        calls = [tool_call(f"call_{index}") for index in range(search.MAX_SEARCHES + 1)]
        code, _, errors, requests = self.run_model([model_response(calls=calls)])
        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 1)
        self.assertIn("remaining budget", errors)

    def test_web_failure_stops_loop_without_model_followup(self):
        code, output, errors, requests = self.run_model(
            [model_response(calls=[tool_call()])], web_status=403
        )
        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 2)
        self.assertIn("403", errors)
        self.assertNotIn("private", output + errors)
        self.assertNotIn(WEB_KEY, output + errors)
        self.assertNotIn(MODEL_KEY, output + errors)

    def test_missing_model_settings_and_invalid_endpoint_stop_before_requests(self):
        for overrides in (
            {"AZURE_OPENAI_API_KEY": ""},
            {"AZURE_OPENAI_ENDPOINT": "http://example.openai.azure.com"},
            {"AZURE_OPENAI_ENDPOINT": "https://example.com"},
            {"AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com/extra"},
        ):
            with self.subTest(overrides=overrides):
                code, _, errors, requests = self.run_model([], env={**ENV, **overrides})
                self.assertEqual(code, 1)
                self.assertEqual(requests, [])
                self.assertIn("AZURE_OPENAI", errors)

    def test_incomplete_model_response_does_not_display_partial_answer(self):
        code, output, errors, requests = self.run_model([
            model_response(answer="Partial answer", finish="length")
        ])
        self.assertEqual(code, 1)
        self.assertNotIn("Partial answer", output)
        self.assertIn("did not complete", errors)

    def test_model_errors_are_distinguished_from_web_errors_and_not_retried(self):
        for status in (401, 429, 500):
            with self.subTest(status=status):
                code, output, errors, requests = self.run_model([], model_status=status)
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), 1)
                self.assertIn("Azure OpenAI request failed", errors)
                self.assertIn(str(status), errors)
                self.assertNotIn(WEB_KEY, output + errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertNotIn("private", output + errors)

    def test_missing_usage_is_not_reported_as_zero(self):
        final = model_response(answer="Synthetic final answer.")
        final.pop("usage")
        code, output, errors, _ = self.run_model([
            model_response(calls=[tool_call()]), final
        ])
        self.assertEqual((code, errors), (0, ""))
        self.assertIn("Model tokens: unavailable", output)

    def test_final_answer_escapes_terminal_controls_and_redacts_both_keys(self):
        code, output, errors, _ = self.run_model([
            model_response(calls=[tool_call()]),
            model_response(answer=f"Synthetic \x1b[31m{WEB_KEY}\n{MODEL_KEY}"),
        ])
        self.assertEqual((code, errors), (0, ""))
        self.assertNotIn("\x1b", output)
        self.assertNotIn(WEB_KEY, output)
        self.assertNotIn(MODEL_KEY, output)
        self.assertIn("[REDACTED]", output)


if __name__ == "__main__":
    unittest.main()
