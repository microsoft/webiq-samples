# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Company-report tests exercising LiteLLM and Web IQ SDK adapters with fake HTTP."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import warnings
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx

import company_briefing as briefing
from tear_sheet import PANEL_TITLES
from test_model import ENV, MODEL_KEY, WEB_KEY, model_response

NOW = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
FULL_PASSAGE = "Synthetic evidence. " * 125 + "FULL PASSAGE END"


def report_payload():
    return {
        "company_name": "Example Industries",
        "identity_status": "identified",
        "identity_note": "This briefing concerns the synthetic Example Industries company.",
        "identity_source_ids": [1],
        "snapshot": {"facts": [{"text": "Headquartered in Example City.", "source_ids": [1]}], "gaps": []},
        "history": {"facts": [{"text": "Founded in 2000 by an example founder.", "source_ids": [1]}], "gaps": []},
        "business": {"facts": [{"text": "Develops synthetic products.", "source_ids": [1]}], "gaps": []},
        "positioning": {"facts": [{
            "text": "Competes with Other Example through specialized factory software.", "source_ids": [1],
        }], "gaps": []},
        "valuation": {
            "facts": [{
                "text": "Its disclosed private equity valuation was USD 1 billion in a funding round on 2025-01-02.",
                "source_ids": [1],
            }],
            "gaps": ["A current valuation could not be established; the disclosed round is historical."],
        },
        "news": {"facts": [{
            "event_date": "2026-12-01",
            "text": "Announced a synthetic product.",
            "source_ids": [1],
        }], "gaps": []},
        "risks": {"facts": [], "gaps": ["No supported material-risk disclosure was found."]},
    }


def with_tear_sheet(payload):
    if "tear_sheet" in payload:
        return payload
    result = dict(payload)
    panels = {}
    for name in PANEL_TITLES:
        section = payload.get(name, {})
        facts = deepcopy(section.get("facts", [])[:2])
        if name == "news":
            indexed = sorted(enumerate(section.get("facts", [])),
                             key=lambda item: item[1].get("event_date") or "", reverse=True)[:2]
            facts = [{**deepcopy(fact), "fact_index": index} for index, fact in indexed]
        panels[name] = {
            "facts": facts,
            "gap": next(iter(section.get("gaps", [])), None),
        }
    result["tear_sheet"] = {
        "summary": {"text": "A synthetic company briefing for layout verification.", "source_ids": [1]},
        "listing": None,
        "cards": [
            {"label": "Headquarters", "value": "Example City", "source_ids": [1]},
            {"label": "Founded", "value": "2000", "source_ids": [1]},
            {"label": "Leadership", "value": None, "source_ids": []},
            {"label": "Valuation", "value": "Private round: USD 1B (2025-01-02)", "source_ids": [1]},
        ],
        **panels,
    }
    return result


class CompanyBriefingTests(unittest.TestCase):
    def run_briefing(
        self, root, *, payload=None, web_status=200, model_status=200,
        results=None, company="Example Industries", finish="stop", content=None,
        env=None, news_status=200, news_payload=None, news_timeout=False, repair_status=200,
    ):
        requests = []
        output, errors = io.StringIO(), io.StringIO()
        payload = report_payload() if payload is None else payload
        payloads = iter(payload if isinstance(payload, list) else [payload, payload])
        search_calls = 0

        def send(client, request, **kwargs):
            nonlocal search_calls
            requests.append(request)
            if request.url.host == "example.openai.azure.com":
                model_input = json.loads(json.loads(request.content)["messages"][1]["content"])
                status = repair_status if "full_briefing" in model_input else model_status
                model_payload = next(payloads) if content is None else None
                if isinstance(model_payload, dict) and "company_name" in model_payload:
                    model_payload = with_tear_sheet(model_payload)
                body = model_response(
                    answer=json.dumps(model_payload) if content is None else content, finish=finish
                )
                if status != 200:
                    body = {"error": {"message": f"private {WEB_KEY} {MODEL_KEY}", "code": "synthetic"}}
                return httpx.Response(status, json=body, request=request)
            self.assertIn(str(request.url), (
                "https://api.microsoft.ai/v3/search/web",
                "https://api.microsoft.ai/v3/search/news",
            ))
            is_news = request.url.path.endswith("/news")
            search_calls += 1
            if is_news and news_timeout:
                raise httpx.ReadTimeout(f"private {WEB_KEY} {MODEL_KEY}", request=request)
            body = {"newsResults" if is_news else "webResults": [{
                "title": "Synthetic source",
                "url": "https://example.com/company",
                "content": FULL_PASSAGE,
                "lastUpdatedAt": "2026-12-07T00:00:00Z",
                "source": "Synthetic Newswire",
            }] if results is None else results(search_calls) if callable(results) else results}
            status = news_status if is_news else web_status
            if is_news and news_payload is not None:
                if isinstance(news_payload, bytes):
                    return httpx.Response(status, content=news_payload, request=request)
                body = news_payload
            if status != 200:
                body = {"userMessage": f"private {WEB_KEY} {MODEL_KEY}"}
            return httpx.Response(status, json=body, request=request)

        with ExitStack() as stack:
            stack.enter_context(warnings.catch_warnings(record=True))
            stack.enter_context(patch.dict("os.environ", ENV if env is None else env))
            stack.enter_context(redirect_stdout(output))
            stack.enter_context(redirect_stderr(errors))
            for stream in (briefing.sys.stdin, briefing.sys.stdout, briefing.sys.stderr):
                stack.enter_context(patch.object(stream, "isatty", return_value=True))
            stack.enter_context(patch("builtins.input", return_value=company))
            stack.enter_context(patch.object(httpx.Client, "send", send))
            stack.enter_context(patch.object(briefing, "SAMPLE_ROOT", root))
            clock = stack.enter_context(patch.object(briefing, "datetime"))
            clock.now.return_value = NOW
            code = briefing.main([])
        return code, output.getvalue(), errors.getvalue(), requests

    def test_company_name_produces_cited_markdown_with_all_sections_and_no_raw_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, output, errors, requests = self.run_briefing(root)
            self.assertEqual((code, errors), (0, ""))
            self.assertEqual(len(requests), 14)
            self.assertTrue(all(request.url.host == "api.microsoft.ai" for request in requests[:12]))
            self.assertEqual(
                [request.url.path for request in requests[:12]],
                ["/v3/search/web"] * 7 + ["/v3/search/news"] * 3 + ["/v3/search/web"] * 2,
            )
            queries = [json.loads(request.content)["query"] for request in requests[:12]]
            self.assertEqual(
                queries, [task.query for task in briefing.research_queries("Example Industries", NOW)]
            )
            self.assertTrue(any("CEO latest news" in query for query in queries))
            self.assertTrue(any("CEO congressional testimony" in query for query in queries))
            self.assertTrue(all(len(query) < 200 for query in queries))
            for request in requests[:12]:
                body = json.loads(request.content)
                self.assertEqual(request.headers["x-apikey"], WEB_KEY)
                self.assertEqual(body["contentFormat"], "passage")
                self.assertEqual(body["maxResults"], 10)
                self.assertEqual(body["maxLength"], 3000)
                self.assertNotIn("freshness", body)
            completion = json.loads(requests[-1].content)
            self.assertEqual(requests[-1].headers["api-key"], MODEL_KEY)
            self.assertEqual(completion["response_format"], {"type": "json_object"})
            model_input = json.loads(completion["messages"][1]["content"])
            self.assertEqual(len(model_input["evidence"]), 12)
            self.assertNotIn("news_since", model_input)
            self.assertEqual(model_input["follow_up_budget"], 0)
            self.assertEqual(model_input["news_source_ids"], [1])
            initial = json.loads(json.loads(requests[12].content)["messages"][1]["content"])
            self.assertEqual(initial["follow_up_budget"], 4)
            self.assertIsNotNone(model_input["previous_draft"])
            for section in model_input["evidence"]:
                self.assertEqual(section["results"][0]["passage"], FULL_PASSAGE)
                self.assertEqual(section["results"][0]["last_updated"], "2026-12-07T00:00:00Z")
                if section["section"] == "news":
                    self.assertEqual(section["retriever"], "webiq_news_sdk")
                    self.assertEqual(section["results"][0]["publisher"], "Synthetic Newswire")
                else:
                    self.assertEqual(section["retriever"], "litellm_webiq_web")
            files = list(root.rglob("*.md"))
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].parent, root / "reports")
            self.assertTrue(files[0].with_suffix(".pdf").read_bytes().startswith(b"%PDF-"))
            self.assertEqual(len(list(root.rglob("*.*"))), 2)
            text = files[0].read_text(encoding="utf-8")
            for title in briefing.SECTION_TITLES.values():
                self.assertIn("## " + title, text)
            self.assertIn("[1](<https://example.com/company>)", text)
            self.assertEqual(text.count("- [1] [Synthetic source]"), 1)
            self.assertIn("**2026-12-01:**", text)
            self.assertIn("private equity valuation", text)
            self.assertIn("historical", text)
            self.assertIn("**Unresolved:**", text)
            self.assertIn("12 Web IQ Web/News searches; 2 Azure OpenAI request(s)", text)
            self.assertNotIn("90-day", text)
            self.assertNotIn("last 90 days", text)
            self.assertIn("Saved briefing:", output)
            self.assertNotIn(FULL_PASSAGE, text + output)
            self.assertNotIn(WEB_KEY, text + output + errors)
            self.assertNotIn(MODEL_KEY, text + output + errors)

    def test_missing_sections_unknown_citations_and_empty_briefing_fail_without_files(self):
        mutations = [
            lambda payload: payload.pop("business"),
            lambda payload: payload["history"]["facts"][0].update(source_ids=[999]),
            lambda payload: payload.update(identity_source_ids=[]),
            lambda payload: payload["snapshot"].update(facts=[], gaps=[]),
            lambda payload: payload["history"]["facts"][0].update(text="  "),
            lambda payload: payload["history"]["facts"][0].update(source_ids=[True]),
            lambda payload: payload.update(identity_status="ambiguous"),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                payload = report_payload()
                mutation(payload)
                root = Path(directory)
                code, _, errors, _ = self.run_briefing(root, payload=payload)
                self.assertEqual(code, 1)
                self.assertTrue(errors.strip())
                self.assertEqual(list(root.rglob("*.md")), [])

    def test_news_has_no_fixed_age_cutoff_and_supports_unestablished_dates(self):
        for day, expected_code in (
            ("2020-01-01", 0), ("2026-09-08", 0), ("2026-12-08", 0), (None, 0),
            ("2026-12-09", 1), ("unknown", 1),
        ):
            with self.subTest(day=day), tempfile.TemporaryDirectory() as directory:
                payload = report_payload()
                payload["news"]["facts"][0]["event_date"] = day
                root = Path(directory)
                code, _, _, _ = self.run_briefing(root, payload=payload)
                self.assertEqual(code, expected_code)
                self.assertEqual(len(list(root.rglob("*.md"))), int(expected_code == 0))

    def test_empty_research_skips_model_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, requests = self.run_briefing(root, results=[])
            self.assertEqual(code, 1)
            self.assertEqual(len(requests), 12)
            self.assertIn("No usable Web IQ evidence", errors)
            self.assertEqual(list(root.rglob("*")), [])

    def test_service_failures_stop_without_retry_or_file_and_hide_raw_errors(self):
        for kwargs, expected_requests in (
            ({"web_status": 403}, 1),
            ({"web_status": 429}, 1),
            ({"model_status": 401}, 13),
            ({"model_status": 500}, 13),
            ({"content": "not json"}, 13),
            ({"finish": "length"}, 13),
        ):
            with self.subTest(kwargs=kwargs), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                code, output, errors, requests = self.run_briefing(root, **kwargs)
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), expected_requests)
                self.assertNotIn(WEB_KEY, output + errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertNotIn("private", output + errors)
                self.assertEqual(list(root.rglob("*")), [])

    def test_source_links_and_generated_markdown_are_not_executable_markup(self):
        payload = report_payload()
        payload["company_name"] = "<script>alert(1)</script>"
        payload["history"]["facts"][0]["text"] = "[click](javascript:alert(1)) <script>x</script>"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, _ = self.run_briefing(root, payload=payload, company="../../CON")
            self.assertEqual((code, errors), (0, ""))
            path = next(root.rglob("*.md"))
            self.assertEqual(path.parent, root / "reports")
            self.assertTrue(path.name.startswith("con-"))
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("<script>", text)
            self.assertNotIn("[click](javascript:", text)
            self.assertIn(r"\[click\]", text)

    def test_generated_credentials_are_not_saved(self):
        for key in (WEB_KEY, MODEL_KEY):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as directory:
                payload = report_payload()
                payload["history"]["facts"][0]["text"] = "Unsafe generated text: " + key
                root = Path(directory)
                code, output, errors, _ = self.run_briefing(root, payload=payload)
                self.assertEqual(code, 1)
                self.assertIn("configured credential", errors)
                self.assertNotIn(key, output + errors)
                self.assertEqual(list(root.rglob("*")), [])

    def test_invalid_company_or_config_stops_before_requests(self):
        for kwargs in (
            {"company": " "}, {"company": "bad\nname"}, {"company": "x" * 201},
            {"env": {**ENV, "AZURE_OPENAI_API_KEY": ""}},
        ):
            with self.subTest(kwargs=kwargs), tempfile.TemporaryDirectory() as directory:
                code, _, errors, requests = self.run_briefing(Path(directory), **kwargs)
                self.assertEqual(code, 1)
                self.assertEqual(requests, [])
                self.assertTrue(errors.strip())

    def test_existing_reports_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = briefing.save_report("first", "../../Example", NOW, root)
            second = briefing.save_report("second", "../../Example", NOW, root)
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_text(encoding="utf-8"), "first")
            self.assertEqual(second.read_text(encoding="utf-8"), "second")
            fixed_id = unittest.mock.Mock(hex="0" * 32)
            with patch.object(briefing, "uuid4", return_value=fixed_id):
                path = briefing.save_report("existing", "Example", NOW, root)
                with self.assertRaises(FileExistsError):
                    briefing.save_report("replacement", "Example", NOW, root)
            self.assertEqual(path.read_text(encoding="utf-8"), "existing")

    def test_partial_report_is_removed_on_write_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_open = Path.open

            def failing_open(path, *args, **kwargs):
                stream = real_open(path, *args, **kwargs)
                stream.write = unittest.mock.Mock(side_effect=OSError("synthetic disk failure"))
                return stream

            with patch.object(Path, "open", failing_open):
                with self.assertRaises(OSError):
                    briefing.save_report("generated summary", "Example", NOW, root)
            self.assertEqual(list(root.iterdir()), [])

    def test_follow_up_resolves_leadership_gap_and_adds_original_testimony_reporting(self):
        draft = report_payload()
        draft["business"] = {"facts": [], "gaps": ["The current CEO could not be established."]}
        draft["news"] = {"facts": [], "gaps": ["Original reporting on a recent hearing is missing."]}
        draft["follow_ups"] = [
            {"section": "business", "question": "Alex Example CEO official leadership"},
            {"section": "news", "question": "CEO congressional testimony December 2026 company response"},
        ]
        final = report_payload()
        final["business"] = {
            "facts": [{"text": "Alex Example is CEO.", "source_ids": [2]}],
            "gaps": [],
        }
        final["news"] = {
            "facts": [{
                "event_date": "2026-12-03",
                "text": "At a synthetic hearing, lawmakers questioned the CEO; the company disputed their characterization.",
                "source_ids": [3],
            }],
            "gaps": [],
        }

        def results(call):
            suffix = "company" if call <= 12 else "leadership" if call == 13 else "testimony"
            return [{
                "title": f"Synthetic {suffix} source",
                "url": f"https://example.com/{suffix}",
                "content": FULL_PASSAGE + suffix,
                "lastUpdatedAt": "2026-12-07T00:00:00Z",
            }]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, output, errors, requests = self.run_briefing(root, payload=[draft, final], results=results)
            self.assertEqual((code, errors), (0, ""))
            self.assertEqual(len(requests), 16)
            self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), 14)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 2)
            self.assertIn("Researching 2 focused follow-up", output)
            revision = json.loads(json.loads(requests[-1].content)["messages"][1]["content"])
            self.assertEqual(revision["follow_up_budget"], 0)
            self.assertEqual(revision["evidence"][-2]["results"][0]["source_id"], 2)
            self.assertEqual(revision["evidence"][-1]["results"][0]["source_id"], 3)
            self.assertEqual(revision["evidence"][-1]["results"][0]["passage"], FULL_PASSAGE + "testimony")
            self.assertIn("current CEO", revision["previous_draft"]["business"]["gaps"][0])
            text = next(root.rglob("*.md")).read_text(encoding="utf-8")
            self.assertIn("Alex Example is CEO", text)
            self.assertIn("lawmakers questioned", text)
            self.assertIn("[3](<https://example.com/testimony>)", text)
            self.assertNotIn("current CEO could not", text)
            self.assertIn("14 Web IQ Web/News searches; 2 Azure OpenAI request(s)", text)
            self.assertEqual(requests[-3].url.path, "/v3/search/web")
            self.assertEqual(requests[-2].url.path, "/v3/search/news")
            self.assertEqual(len(list(root.rglob("*.*"))), 2)

    def test_four_follow_ups_reach_approved_cap_without_a_third_search_round(self):
        draft = report_payload()
        draft["follow_ups"] = [
            {"section": "news", "question": f"original article on synthetic event {index}"}
            for index in range(4)
        ]
        with tempfile.TemporaryDirectory() as directory:
            code, _, errors, requests = self.run_briefing(
                Path(directory), payload=[draft, report_payload()]
            )
            self.assertEqual((code, errors), (0, ""))
            self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), 16)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 2)

    def test_excessive_or_final_pass_follow_ups_fail_without_extra_searches(self):
        draft = report_payload()
        draft["follow_ups"] = [{"section": "news", "question": "original company news article"}]
        oversized = report_payload()
        oversized["follow_ups"] = draft["follow_ups"] * 5
        for payloads, expected_web_calls in (([oversized], 12), ([draft, draft], 13)):
            with self.subTest(payloads=payloads), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                code, _, errors, requests = self.run_briefing(root, payload=payloads)
                self.assertEqual(code, 1)
                self.assertTrue(errors.strip())
                self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), expected_web_calls)
                self.assertEqual(list(root.rglob("*.md")), [])

    def test_notes_are_not_mislabeled_as_missing_information(self):
        payload = report_payload()
        payload["valuation"]["gaps"] = []
        payload["valuation"]["notes"] = ["Market capitalization changes with the share price."]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, _ = self.run_briefing(root, payload=payload)
            self.assertEqual((code, errors), (0, ""))
            text = next(root.rglob("*.md")).read_text(encoding="utf-8")
            self.assertIn("**Context:** Market capitalization changes", text)
            self.assertNotIn("**Unresolved:** Market capitalization changes", text)

    def test_news_failures_stop_without_web_fallback_or_raw_error_details(self):
        for kwargs in (
            {"news_status": 403}, {"news_status": 429}, {"news_status": 500},
            {"news_timeout": True}, {"news_payload": b"not-json"},
            {"news_payload": {}}, {"news_payload": {"newsResults": None}},
            {"news_payload": {"newsResults": [{"title": "Missing URL and passage"}]}},
            {"news_payload": {"newsResults": [{
                "title": "Unsafe link", "url": "javascript:alert(1)", "content": "Untrusted",
            }]}},
        ):
            with self.subTest(kwargs=kwargs), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                code, output, errors, requests = self.run_briefing(root, **kwargs)
                self.assertEqual(code, 1)
                self.assertEqual(len(requests), 8)
                self.assertEqual(requests[-1].url.path, "/v3/search/news")
                self.assertIn("News", errors)
                self.assertNotIn("private", output + errors)
                self.assertNotIn(WEB_KEY, output + errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertEqual(list(root.rglob("*")), [])

    def test_news_cannot_silently_substitute_web_sources_when_news_is_empty(self):
        for has_news_fact in (False, True):
            with self.subTest(has_news_fact=has_news_fact), tempfile.TemporaryDirectory() as directory:
                payload = report_payload()
                if not has_news_fact:
                    payload["news"] = {"facts": [], "gaps": ["No relevant News results were returned."]}
                root = Path(directory)
                code, _, errors, _ = self.run_briefing(
                    root, payload=payload, news_payload={"newsResults": []}
                )
                self.assertEqual(code, int(has_news_fact))
                if has_news_fact:
                    self.assertIn("News API source", errors)
                    self.assertEqual(list(root.rglob("*.md")), [])
                else:
                    text = next(root.rglob("*.md")).read_text(encoding="utf-8")
                    self.assertIn("No relevant News results", text)

    def test_dated_news_sorts_newest_first_and_undated_news_remains_cited(self):
        payload = report_payload()
        payload["news"]["facts"] = [
            {"event_date": None, "text": "Undated synthetic article.", "source_ids": [1]},
            {"event_date": "2025-01-01", "text": "Older synthetic article.", "source_ids": [1]},
            {"event_date": "2026-12-01", "text": "Latest synthetic article.", "source_ids": [1]},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, _ = self.run_briefing(root, payload=payload)
            self.assertEqual((code, errors), (0, ""))
            text = next(root.rglob("*.md")).read_text(encoding="utf-8")
            news = text.split("## Recent news\n")[1].split("## Risks and watchlist")[0]
            self.assertLess(news.index("Latest synthetic"), news.index("Older synthetic"))
            self.assertLess(news.index("Older synthetic"), news.index("Undated synthetic"))
            self.assertIn("**Date not established:** Undated synthetic article.", news)
            self.assertIn("[1](<https://example.com/company>)", news)

    def test_pdf_news_must_reference_the_full_story_and_include_the_freshest_date(self):
        payload = report_payload()
        payload["news"]["facts"].append({
            "text": "A fresher synthetic announcement.", "source_ids": [1], "event_date": "2026-12-07",
        })
        report = briefing.FullBriefing.model_validate_json(json.dumps(payload), strict=True)
        sheet = with_tear_sheet(payload)["tear_sheet"]
        for mutate, message in (
            (lambda value: value["news"].update(facts=[value["news"]["facts"][1]]), "freshest"),
            (lambda value: value["news"]["facts"][0].update(fact_index=7), "invalid or repeated"),
            (lambda value: value["news"]["facts"][0].update(event_date="2026-12-06"), "must match"),
            (lambda value: value["news"].update(facts=[value["news"]["facts"][0]] * 2), "invalid or repeated"),
        ):
            with self.subTest(message=message):
                invalid = deepcopy(sheet)
                mutate(invalid)
                with self.assertRaisesRegex(briefing.TearSheetError, message):
                    briefing.validate_tear_sheet(invalid, report, NOW, {1})
        self.assertEqual(briefing.validate_tear_sheet(sheet, report, NOW, {1}).news.facts[0].fact_index, 1)

    def test_canonical_urls_remove_only_tracking_and_preserve_signed_or_functional_queries(self):
        self.assertEqual(
            briefing.canonical_source_url("https://example.com/results?id=42&utm_source=feed&lang=en#q3"),
            "https://example.com/results?id=42&lang=en#q3",
        )
        self.assertEqual(
            briefing.canonical_source_url("https://example.com/?q=a%20b&ref=report"),
            "https://example.com/?q=a%20b&ref=report",
        )
        self.assertEqual(
            briefing.canonical_source_url("https://example.com/?q=a%20b&tag=x&tag=y&utm_medium=feed"),
            "https://example.com/?q=a%20b&tag=x&tag=y",
        )
        signed = "https://example.com/?id=42&utm_source=feed&sig=123"
        self.assertEqual(briefing.canonical_source_url(signed), signed)
        with self.assertRaises(ValueError):
            briefing.canonical_source_url("javascript:alert(1)")

    def test_tracking_variants_deduplicate_without_losing_original_urls_or_passages(self):
        def results(call):
            return [{
                "title": "Synthetic source", "url": f"https://example.com/company?utm_source=query{call}",
                "content": FULL_PASSAGE,
            }]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, requests = self.run_briefing(root, results=results)
            self.assertEqual((code, errors), (0, ""))
            request = json.loads(json.loads(requests[-1].content)["messages"][1]["content"])
            self.assertEqual({
                source["source_id"] for item in request["evidence"] for source in item["results"]
            }, {1})
            for index, item in enumerate(request["evidence"], 1):
                source = item["results"][0]
                self.assertEqual(source["source_id"], 1)
                self.assertEqual(source["retrieved_url"], f"https://example.com/company?utm_source=query{index}")
                self.assertEqual(source["passage"], FULL_PASSAGE)
            self.assertNotIn("utm_source", next(root.rglob("*.md")).read_text(encoding="utf-8"))

    def test_shortened_links_remain_research_leads_but_cannot_be_published_citations(self):
        results = [
            {"title": "Direct source", "url": "https://example.com/company", "content": FULL_PASSAGE},
            {"title": "Shortened source", "url": "https://t.co/example", "content": FULL_PASSAGE},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, requests = self.run_briefing(root, results=results)
            self.assertEqual((code, errors), (0, ""))
            request = json.loads(json.loads(requests[-1].content)["messages"][1]["content"])
            self.assertEqual(request["citable_source_ids"], [1])
            self.assertEqual(request["evidence"][0]["results"][1]["passage"], FULL_PASSAGE)
            self.assertTrue(request["evidence"][0]["results"][1]["shortened_url"])
            payload = report_payload()
            payload["history"]["facts"][0]["source_ids"] = [2]
            code, _, errors, _ = self.run_briefing(root / "rejected", results=results, payload=payload)
            self.assertEqual(code, 1)
            self.assertIn("unsupported citations", errors)
            self.assertEqual(list((root / "rejected").rglob("*.md")), [])

    def test_planned_final_pass_corrects_draft_coverage_and_news_provenance_without_extra_requests(self):
        draft = report_payload()
        draft["history"] = {"facts": [], "gaps": []}
        final = report_payload()
        final["news"]["facts"][0]["source_ids"] = [2]

        def results(call):
            return [{
                "title": "Synthetic source",
                "url": "https://example.com/news" if 8 <= call <= 10 else "https://example.com/company",
                "content": FULL_PASSAGE,
            }]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, output, errors, requests = self.run_briefing(root, payload=[draft, final], results=results)
            self.assertEqual((code, errors), (0, ""))
            self.assertIn("2 coverage/provenance issue(s)", output)
            self.assertEqual(len(requests), 14)
            review = json.loads(json.loads(requests[-1].content)["messages"][1]["content"])
            self.assertEqual(review["news_source_ids"], [2])
            self.assertEqual(len(review["review_issues"]), 2)
            self.assertIn("history:", review["review_issues"][0])
            self.assertIn("news:", review["review_issues"][1])
            self.assertTrue(next(root.rglob("*.md")).with_suffix(".pdf").exists())

    def test_pdf_failure_keeps_the_complete_markdown_and_reports_partial_success(self):
        for error in (
            briefing.TearSheetError("The overview exceeds the one-page layout."),
            briefing.TearSheetError("The PDF font does not support some characters.", repairable=False),
        ):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                with patch.object(briefing, "render_pdf", side_effect=error):
                    code, output, errors, requests = self.run_briefing(
                        root, payload=[report_payload(), report_payload(), with_tear_sheet(report_payload())["tear_sheet"]],
                    )
                self.assertEqual(code, 1)
                self.assertIn("Saved briefing:", output)
                self.assertIn("Markdown was saved, but PDF generation failed", errors)
                self.assertEqual(len(list(root.rglob("*.md"))), 1)
                self.assertEqual(list(root.rglob("*.pdf")), [])
                self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests),
                                 3 if error.repairable else 2)

    def test_pdf_only_credentials_are_rejected_before_saving(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = with_tear_sheet(report_payload())
            payload["tear_sheet"]["summary"]["text"] = "Unsafe generated text: " + MODEL_KEY
            code, output, errors, _ = self.run_briefing(root, payload=payload)
            self.assertEqual(code, 1)
            self.assertIn("configured credential", errors)
            self.assertNotIn(MODEL_KEY, output + errors)
            self.assertEqual(list(root.rglob("*")), [])

    def test_invalid_pdf_citations_and_dates_preserve_markdown_if_repair_also_fails(self):
        for mutate in (
            lambda sheet: sheet["summary"].update(source_ids=[999]),
            lambda sheet: sheet["news"]["facts"][0].update(event_date="2026-12-09"),
        ):
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                payload = with_tear_sheet(report_payload())
                mutate(payload["tear_sheet"])
                code, output, errors, requests = self.run_briefing(
                    root, payload=[payload, payload, payload["tear_sheet"]],
                )
                self.assertEqual(code, 1)
                self.assertIn("Markdown was saved", errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertEqual(len(list(root.rglob("*.md"))), 1)
                self.assertEqual(list(root.rglob("*.pdf")), [])
                self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 3)

    def test_overview_budget_failure_is_repaired_without_repeating_research(self):
        payload = with_tear_sheet(report_payload())
        payload["tear_sheet"]["history"]["facts"] = [
            {"text": "X" * 170, "source_ids": [1]},
            {"text": "Y" * 170, "source_ids": [1]},
        ]
        repaired = with_tear_sheet(report_payload())["tear_sheet"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, output, errors, requests = self.run_briefing(root, payload=[payload, payload, repaired])
            self.assertEqual((code, errors), (0, ""))
            self.assertIn("tear_sheet.history: panel_character_budget", output)
            self.assertIn("no searches are repeated", output)
            self.assertNotIn("X" * 100, output)
            self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), 12)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 3)
            repair = json.loads(json.loads(requests[-1].content)["messages"][1]["content"])
            self.assertIn("full_briefing", repair)
            self.assertNotIn("evidence", repair)
            self.assertNotIn("tear_sheet", repair["full_briefing"])
            self.assertEqual(repair["news_source_ids"], [1])
            markdown = next(root.rglob("*.md"))
            self.assertIn("3 Azure OpenAI request(s)", markdown.read_text(encoding="utf-8"))
            self.assertTrue(markdown.with_suffix(".pdf").exists())

    def test_pdf_news_diagnostics_distinguish_empty_panels_from_character_budgets(self):
        report = briefing.FullBriefing.model_validate_json(json.dumps(report_payload()), strict=True)
        for panel, expected in (
            ({"facts": [], "gap": None}, "panel_empty"),
            ({"facts": [{
                "text": "X" * 180, "source_ids": [1], "fact_index": 0, "event_date": "2026-12-01",
            }], "gap": "Y" * 81}, "panel_character_budget"),
        ):
            with self.subTest(expected=expected):
                sheet = with_tear_sheet(report_payload())["tear_sheet"]
                sheet["news"] = panel
                with self.assertRaises(briefing.TearSheetError) as caught:
                    briefing.validate_tear_sheet(sheet, report, NOW, {1})
                self.assertIn(f"tear_sheet.news: {expected}", str(caught.exception))
                self.assertNotIn("X" * 40, str(caught.exception))
                self.assertNotIn("Y" * 40, str(caught.exception))

    def test_missing_overview_can_be_repaired_within_three_calls_after_follow_ups(self):
        draft = report_payload()
        draft["follow_ups"] = [
            {"section": "history", "question": f"official founding milestone {index}"} for index in range(4)
        ]
        final = with_tear_sheet(report_payload())
        final["tear_sheet"] = None
        repaired = with_tear_sheet(report_payload())["tear_sheet"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, _, errors, requests = self.run_briefing(root, payload=[draft, final, repaired])
            self.assertEqual((code, errors), (0, ""))
            self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), 16)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 3)
            markdown = next(root.rglob("*.md"))
            self.assertIn("3 Azure OpenAI request(s)", markdown.read_text(encoding="utf-8"))
            self.assertTrue(markdown.with_suffix(".pdf").exists())

    def test_bad_initial_overview_waits_for_the_research_revision_before_repairing(self):
        draft = with_tear_sheet(report_payload())
        draft["tear_sheet"] = None
        draft["follow_ups"] = [{"section": "history", "question": "official founding milestone"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, output, errors, requests = self.run_briefing(root, payload=[draft, report_payload()])
            self.assertEqual((code, errors), (0, ""))
            self.assertNotIn("PDF overview needs repair", output)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 2)
            self.assertEqual(len(list(root.rglob("*.pdf"))), 1)

    def test_pdf_repair_service_failure_does_not_retry_searches_or_lose_markdown(self):
        payload = with_tear_sheet(report_payload())
        payload["tear_sheet"] = None
        for status in (429, 500):
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                code, output, errors, requests = self.run_briefing(
                    root, payload=[payload, payload, {}], repair_status=status,
                )
                self.assertEqual(code, 1)
                self.assertIn("Markdown was saved", errors)
                self.assertIn(f"HTTP {status}", errors)
                self.assertNotIn(WEB_KEY, output + errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertNotIn("private", output + errors)
                self.assertEqual(sum(r.url.host == "api.microsoft.ai" for r in requests), 12)
                self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 3)
                self.assertEqual(len(list(root.rglob("*.md"))), 1)
                self.assertEqual(list(root.rglob("*.pdf")), [])

    def test_markdown_is_saved_before_pdf_repair_can_be_interrupted(self):
        payload = with_tear_sheet(report_payload())
        payload["tear_sheet"] = None
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def cancel_repair(*args, **kwargs):
                self.assertEqual(len(list(root.rglob("*.md"))), 1)
                raise KeyboardInterrupt

            with patch.object(briefing, "repair_tear_sheet", side_effect=cancel_repair):
                code, output, errors, _ = self.run_briefing(root, payload=payload)
            self.assertEqual(code, 130)
            self.assertIn("Saved briefing", output)
            self.assertIn("cancelled", errors)
            self.assertEqual(len(list(root.rglob("*.md"))), 1)

    def test_factual_validation_diagnostics_show_paths_without_raw_values_or_unknown_field_names(self):
        for mutate, expected in (
            (lambda value: value.pop("history"), "$.history: missing"),
            (lambda value: value["snapshot"]["facts"][0].update(text="X" * 1001),
             "$.snapshot.facts[0].text: string_too_long"),
            (lambda value: value.update({MODEL_KEY: WEB_KEY}), "$.<unexpected field>: extra_forbidden"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                payload = report_payload()
                mutate(payload)
                code, output, errors, requests = self.run_briefing(root, payload=payload)
                self.assertEqual(code, 1)
                self.assertIn(expected, errors)
                self.assertNotIn(MODEL_KEY, output + errors)
                self.assertNotIn(WEB_KEY, output + errors)
                self.assertNotIn("X" * 100, output + errors)
                self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 1)
                self.assertEqual(list(root.rglob("*")), [])

    def test_a_layout_overflow_is_repaired_once_and_both_outputs_count_the_extra_call(self):
        from tear_sheet import render_pdf

        calls = 0

        def overflow_once(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise briefing.TearSheetError("The overview exceeds the one-page layout.")
            return render_pdf(*args, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(briefing, "render_pdf", side_effect=overflow_once):
                code, _, errors, requests = self.run_briefing(
                    root, payload=[report_payload(), report_payload(), with_tear_sheet(report_payload())["tear_sheet"]],
                )
            self.assertEqual((code, errors), (0, ""))
            self.assertEqual(calls, 2)
            self.assertEqual(sum(r.url.host == "example.openai.azure.com" for r in requests), 3)
            self.assertIn("3 Azure OpenAI request(s)", next(root.rglob("*.md")).read_text(encoding="utf-8"))

    def test_binary_file_write_failure_is_cleaned_up_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.pdf"
            original_open = Path.open

            def failing_open(target, *args, **kwargs):
                stream = original_open(target, *args, **kwargs)
                stream.write = unittest.mock.Mock(side_effect=OSError("synthetic disk failure"))
                return stream

            with patch.object(Path, "open", failing_open):
                with self.assertRaises(OSError):
                    briefing.write_report_file(path, b"%PDF-partial")
            self.assertFalse(path.exists())
            briefing.write_report_file(path, b"%PDF-original")
            with self.assertRaises(FileExistsError):
                briefing.write_report_file(path, b"%PDF-replacement")
            self.assertEqual(path.read_bytes(), b"%PDF-original")


if __name__ == "__main__":
    unittest.main()
