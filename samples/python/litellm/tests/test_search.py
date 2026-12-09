# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Offline tests exercising the installed LiteLLM Web IQ provider."""

from __future__ import annotations

import io
import json
import unittest
import warnings
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest.mock import patch

import httpx

import search

KEY = "synthetic-webiq-key"


class SearchTests(unittest.TestCase):
    def run_cli(
        self, status=200, payload=None, *, question="A synthetic public question",
        raw=None, timeout=False, argv=None,
    ):
        requests = []
        output, errors = io.StringIO(), io.StringIO()

        def send(client, request, **kwargs):
            requests.append(request)
            self.assertEqual(str(request.url), "https://api.microsoft.ai/v3/search/web")
            if timeout:
                raise httpx.ReadTimeout("private " + KEY, request=request)
            return httpx.Response(
                status,
                content=raw if raw is not None else json.dumps(payload).encode(),
                headers={"content-type": "application/json"},
                request=request,
            )

        with ExitStack() as stack:
            stack.enter_context(warnings.catch_warnings(record=True))
            stack.enter_context(patch.dict("os.environ", {"WEBIQ_API_KEY": KEY}))
            stack.enter_context(redirect_stdout(output))
            stack.enter_context(redirect_stderr(errors))
            for stream in (search.sys.stdin, search.sys.stdout, search.sys.stderr):
                stack.enter_context(patch.object(stream, "isatty", return_value=True))
            stack.enter_context(patch("builtins.input", return_value=question))
            stack.enter_context(patch.object(httpx.Client, "send", send))
            code = search.main(argv or [])
        return code, output.getvalue(), errors.getvalue(), requests

    def test_released_provider_maps_request_and_response(self):
        code, output, errors, requests = self.run_cli(
            payload={
                "webResults": [{
                    "title": "Synthetic source",
                    "url": "https://example.com/source",
                    "content": "Synthetic passage " * 30,
                    "lastUpdatedAt": "2026-11-01T00:00:00Z",
                }]
            }
        )
        self.assertEqual(code, 0)
        self.assertEqual(errors, "")
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].method, "POST")
        self.assertEqual(requests[0].headers["x-apikey"], KEY)
        self.assertEqual(json.loads(requests[0].content), {
            "query": "A synthetic public question",
            "contentFormat": "passage",
            "maxLength": 3000,
            "maxResults": 10,
            "region": "US",
        })
        self.assertIn("https://example.com/source", output)
        self.assertIn("Last updated (not publication date): 2026-11-01T00:00:00Z", output)
        excerpt = next(line for line in output.splitlines() if line.startswith("Excerpt: "))
        self.assertLessEqual(len(excerpt.removeprefix("Excerpt: ")), 200)
        self.assertIn("540 returned; 200 displayed", output)

    def test_empty_results_are_not_an_error(self):
        code, output, errors, requests = self.run_cli(payload={"webResults": []})
        self.assertEqual(code, 0)
        self.assertIn("No web results", output)
        self.assertEqual(errors, "")
        self.assertEqual(len(requests), 1)

    def test_http_errors_do_not_leak_bodies_or_retry(self):
        for status in (401, 403, 429, 500):
            with self.subTest(status=status):
                code, output, errors, requests = self.run_cli(
                    status, {"error": f"private response body {KEY}"}
                )
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), 1)
                self.assertNotIn(KEY, output + errors)
                self.assertNotIn("private response body", output + errors)
                self.assertTrue(errors.strip())
                if status in (401, 403, 429):
                    self.assertIn(str(status), errors)

    def test_invalid_responses_are_not_treated_as_empty_results(self):
        for payload, raw in (
            ({"unexpected": KEY}, None),
            (None, b"not-json"),
            ({"webResults": [{"title": KEY}]}, None),
            ({"webResults": [{
                "title": KEY, "url": "javascript:alert(1)", "content": "untrusted"
            }]}, None),
        ):
            with self.subTest(payload=payload, raw=raw):
                code, output, errors, requests = self.run_cli(payload=payload, raw=raw)
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), 1)
                self.assertNotIn(KEY, output + errors)
                self.assertNotIn("No web results", output)
                self.assertTrue(errors.strip())

    def test_output_escapes_control_characters_and_redacts_before_trimming(self):
        code, output, errors, _ = self.run_cli(payload={"webResults": [{
            "title": "Source \x1b[31m" + KEY,
            "url": "https://example.com/",
            "content": "x" * 190 + KEY + "\x1b[31m",
        }]})
        self.assertEqual(code, 0)
        self.assertEqual(errors, "")
        self.assertNotIn(KEY, output)
        self.assertNotIn("synthetic-", output)
        self.assertNotIn("\x1b", output)
        self.assertIn("[REDACTED]", output)
        self.assertIn("unknown", output)

    def test_bad_input_makes_no_request(self):
        for question in ("", " ", "x" * 1001):
            with self.subTest(length=len(question)):
                code, _, errors, requests = self.run_cli(question=question)
                self.assertEqual(code, 1)
                self.assertEqual(requests, [])
                self.assertIn("1,000", errors)

    def test_missing_key_and_redirected_output_stop_before_search(self):
        with patch.dict("os.environ", {"WEBIQ_API_KEY": ""}), patch.object(
            search.litellm, "search"
        ) as call, patch("builtins.input") as prompt, redirect_stderr(io.StringIO()):
            with patch.object(search.sys.stdin, "isatty", return_value=True), patch.object(
                search.sys.stdout, "isatty", return_value=True
            ), patch.object(search.sys.stderr, "isatty", return_value=True):
                self.assertEqual(search.main([]), 1)
            self.assertEqual(search.main([]), 1)
            call.assert_not_called()
            prompt.assert_not_called()

    def test_timeout_is_safe_and_not_retried(self):
        code, output, errors, requests = self.run_cli(timeout=True)
        self.assertEqual(code, 1)
        self.assertEqual(len(requests), 1)
        self.assertNotIn(KEY, output + errors)
        self.assertNotIn("private", output + errors)
        self.assertTrue(errors.strip())

    def test_selected_result_limit_reaches_provider(self):
        code, _, errors, requests = self.run_cli(
            payload={"webResults": []}, argv=["--max-results", "2"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(errors, "")
        self.assertEqual(json.loads(requests[0].content)["maxResults"], 2)


if __name__ == "__main__":
    unittest.main()
