# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Offline PDF layout, citation and content-budget tests using synthetic facts."""

from __future__ import annotations

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import pdfplumber
from pydantic import ValidationError

import company_briefing as briefing
from tear_sheet import PANEL_TITLES, Highlight, TearSheet, TearSheetError, render_pdf
from test_company_briefing import NOW, report_payload, with_tear_sheet


def synthetic_report():
    return briefing.Briefing.model_validate_json(json.dumps(with_tear_sheet(report_payload())), strict=True)


def showcase_report():
    payload = report_payload()
    payload["identity_note"] = (
        "Synthetic demonstration only. Example Industries and every fact below are fictional; no live research was performed."
    )
    content = {
        "snapshot": [
            "Privately held industrial-software company headquartered in Example City.",
            "Serves manufacturing customers through software subscriptions and implementation partners.",
        ],
        "history": [
            "2000: Founded in Example City to develop factory-planning software.",
            "2018: Expanded from local installations to a subscription-based cloud platform.",
        ],
        "business": [
            "Alex Example leads the company as CEO; management focuses on industrial automation.",
            "Products cover production planning, inventory visibility and analytics for manufacturing teams.",
        ],
        "valuation": [
            "Disclosed private-round equity valuation: USD 1B on 2025-01-02; a historical observation.",
            "Illustrative FY2025 revenue: USD 240M; revenue is not the same measure as valuation.",
        ],
        "news": [
            "Announced a synthetic product update focused on factory scheduling and inventory visibility.",
            "Started an illustrative manufacturing pilot with a channel partner; no financial terms were disclosed.",
        ],
        "risks": [
            "Long procurement cycles and reliance on implementation partners are disclosed operating risks.",
            "Watch for evidence on pilot adoption, customer concentration and the next financial disclosure.",
        ],
    }
    for index, (name, texts) in enumerate(content.items()):
        facts = [{"text": text, "source_ids": [index * 2 + offset + 1]} for offset, text in enumerate(texts)]
        if name == "news":
            for fact, day in zip(facts, ["2026-12-03", "2026-11-25"]):
                fact["event_date"] = day
        payload[name] = {"facts": facts, "gaps": []}
    payload["valuation"]["gaps"] = ["Current equity valuation is not established; the disclosed round is historical."]
    payload["risks"]["gaps"] = ["Independent corroboration of operating-risk claims remains incomplete."]
    payload["positioning"] = {"facts": [{
        "text": "Competes with fictional Factory Example and Planning Example through industry-specific software.",
        "source_ids": [1],
    }, {
        "text": "Its illustrative differentiation is integration with manufacturing workflows and partner services.",
        "source_ids": [2],
    }], "gaps": []}
    payload = with_tear_sheet(payload)
    sheet = payload["tear_sheet"]
    sheet["summary"]["text"] = (
        "SYNTHETIC PREVIEW. An illustrative industrial-software company; all facts and source links are fictional, not live research."
    )
    for card, ids in zip(sheet["cards"], [[1], [3], [5], [7]]):
        card["source_ids"] = ids
    sheet["cards"][2]["value"] = "Alex Example (CEO)"
    report = briefing.Briefing.model_validate_json(json.dumps(payload), strict=True)
    sources = [
        briefing.Source(index, f"Synthetic reference {index}", f"https://source-{index}.example.com/evidence")
        for index in range(1, 13)
    ]
    return report, sources


class TearSheetTests(unittest.TestCase):
    def render(self, report, sources=None):
        return render_pdf(
            report.tear_sheet, report.company_name, NOW,
            sources if sources is not None else [briefing.Source(1, "Synthetic source", "https://example.com/company")],
            markdown_name="example-industries-20261208T120000Z-12345678.md", search_count=12, model_count=1,
        )

    def test_pdf_is_one_page_with_all_panels_readable_text_and_clickable_citations(self):
        pdf = self.render(synthetic_report())
        with pdfplumber.open(BytesIO(pdf)) as document:
            self.assertEqual(len(document.pages), 1)
            page = document.pages[0]
            text = " ".join(page.extract_text(use_text_flow=True).split())
            self.assertIn("Example Industries", text)
            self.assertIn("RESEARCH DRAFT", text)
            self.assertIn("08 Dec 2026 UTC", text)
            self.assertIn("USD 1B (2025-01-02)", text)
            self.assertIn("Not established", text)
            self.assertIn("Unresolved:", text)
            self.assertIn("2026-12-01", text)
            self.assertIn("example-industries-20261208T120000Z-12345678.md", text)
            self.assertIn("Not investment advice", text)
            for title in PANEL_TITLES.values():
                self.assertIn(title.upper(), text)
            links = page.hyperlinks
            self.assertGreater(len(links), 6)
            self.assertEqual({link["uri"] for link in links}, {"https://example.com/company"})
            for char in page.chars:
                self.assertTrue(
                    0 <= char["x0"] <= char["x1"] <= page.width
                    and 0 <= char["top"] <= char["bottom"] <= page.height, char["text"],
                )
            for word in page.extract_words(extra_attrs=["size"]):
                if "synthetic" in word["text"].lower():
                    self.assertGreaterEqual(word["size"], 9)

    def test_each_output_renumbers_only_used_sources_in_first_appearance_order(self):
        report = synthetic_report()
        report.identity_source_ids = [30, 50, 30]
        for name in briefing.SECTION_TITLES:
            for fact in getattr(report, name).facts:
                fact.source_ids = [50]
        report.history.facts[0].source_ids = [11, 50, 11]
        report.tear_sheet.summary.source_ids = [11]
        for card in report.tear_sheet.cards:
            if card.source_ids:
                card.source_ids = [30]
        for name in PANEL_TITLES:
            for fact in getattr(report.tear_sheet, name).facts:
                fact.source_ids = [50]
        sources = [
            briefing.Source(99, "UNUSED SOURCE", "https://unused.example.com/"),
            briefing.Source(50, "Fifty", "https://fifty.example.com/"),
            briefing.Source(11, "Eleven", "https://eleven.example.com/"),
            briefing.Source(30, "Thirty", "https://thirty.example.com/"),
        ]
        original = report.model_dump()
        markdown = briefing.render_report(report, report.company_name, NOW, sources, search_count=12, model_count=1)
        self.assertIn("[1](<https://thirty.example.com/>) [2](<https://fifty.example.com/>)", markdown)
        self.assertIn("[3](<https://eleven.example.com/>) [2](<https://fifty.example.com/>)", markdown)
        source_list = markdown.split("## Sources\n")[1].split("## Research scope")[0]
        self.assertIn("- [1] [Thirty]", source_list)
        self.assertIn("- [2] [Fifty]", source_list)
        self.assertIn("- [3] [Eleven]", source_list)
        self.assertNotIn("unused", markdown.lower())
        with pdfplumber.open(BytesIO(self.render(report, sources))) as document:
            text = document.pages[0].extract_text(use_text_flow=True)
            self.assertIn("[1] eleven.example.com", text)
            self.assertIn("[2] thirty.example.com", text)
            self.assertIn("[3] fifty.example.com", text)
            self.assertNotIn("unused", text)
            self.assertEqual({link["uri"] for link in document.pages[0].hyperlinks},
                             {source.url for source in sources if source.id != 99})
        self.assertEqual(report.model_dump(), original)

    def test_pdf_news_sorts_dates_and_keeps_undated_items_explicit(self):
        report = synthetic_report()
        payload = report.tear_sheet.model_dump(mode="json")
        payload["news"]["facts"] = [
            {"event_date": None, "fact_index": 0, "text": "Undated development.", "source_ids": [1]},
            {"event_date": "2026-12-02", "fact_index": 1, "text": "Dated development.", "source_ids": [1]},
        ]
        report.tear_sheet = TearSheet.model_validate_json(json.dumps(payload), strict=True)
        with pdfplumber.open(BytesIO(self.render(report))) as document:
            text = document.pages[0].extract_text(use_text_flow=True)
            self.assertLess(text.index("Dated development."), text.index("Undated development."))
            self.assertIn("Date not established", text)

    def test_twelve_source_footer_fits_and_more_sources_are_rejected(self):
        report = synthetic_report()
        payload = report.tear_sheet.model_dump(mode="json")
        for index, name in enumerate(PANEL_TITLES):
            payload[name]["facts"] = [{
                "text": "A concise synthetic highlight.",
                "source_ids": [index * 2 + 1, index * 2 + 2],
            }]
        payload["news"]["facts"][0]["event_date"] = "2026-12-01"
        payload["news"]["facts"][0]["fact_index"] = 0
        report.tear_sheet = TearSheet.model_validate_json(json.dumps(payload), strict=True)
        sources = [
            briefing.Source(index, f"Synthetic source {index}", f"https://source-{index}.example.com/evidence")
            for index in range(1, 13)
        ]
        with pdfplumber.open(BytesIO(self.render(report, sources))) as document:
            self.assertEqual(len(document.pages), 1)
            self.assertIn("[12] source-12.example.com", document.pages[0].extract_text(use_text_flow=True))
            self.assertEqual(len({link["uri"] for link in document.pages[0].hyperlinks}), 12)
        payload["summary"]["source_ids"] = [13]
        with self.assertRaises(ValidationError):
            TearSheet.model_validate_json(json.dumps(payload), strict=True)

    def test_populated_panels_and_twelve_sources_fit_without_losing_material_gaps(self):
        report, sources = showcase_report()
        with pdfplumber.open(BytesIO(self.render(report, sources))) as document:
            self.assertEqual(len(document.pages), 1)
            text = " ".join(document.pages[0].extract_text(use_text_flow=True).split())
            self.assertIn("Current equity valuation is not established", text)
            self.assertIn("Independent corroboration of operating-risk claims remains incomplete", text)
            for panel in PANEL_TITLES:
                for fact in getattr(report.tear_sheet, panel).facts:
                    self.assertIn(fact.text, text)
            self.assertEqual(len({link["uri"] for link in document.pages[0].hyperlinks}), 12)

    def test_overview_rejects_unbounded_panels_uncited_cards_and_duplicate_card_labels(self):
        for mutation in (
            lambda value: value["history"].update(facts=[], gap=None),
            lambda value: value["history"]["facts"][0].update(text="X" * 181),
            lambda value: value["history"].update(
                facts=[{"text": "X" * 180, "source_ids": [1]}], gap="X" * 100,
            ),
            lambda value: value["cards"][0].update(source_ids=[]),
            lambda value: value["cards"][1].update(label="Headquarters"),
            lambda value: value["business"].update(context="An uncited company-specific assertion."),
        ):
            with self.subTest(mutation=mutation):
                payload = synthetic_report().tear_sheet.model_dump(mode="json")
                mutation(payload)
                with self.assertRaises(ValidationError):
                    TearSheet.model_validate_json(json.dumps(payload), strict=True)

    def test_dense_text_fails_instead_of_clipping_or_generating_a_second_page(self):
        report = synthetic_report()
        payload = report.tear_sheet.model_dump(mode="json")
        for name in PANEL_TITLES:
            payload[name] = {
                "facts": [
                    {"text": "W" * 180, "source_ids": [1]},
                    {"text": "W" * 80, "source_ids": [1]},
                ],
                "gap": None,
            }
        for index, fact in enumerate(payload["news"]["facts"]):
            fact["event_date"] = None
            fact["fact_index"] = index
        for card in payload["cards"]:
            card.update(value="W" * 90, source_ids=[1])
        report.tear_sheet = TearSheet.model_validate_json(json.dumps(payload), strict=True)
        with self.assertRaisesRegex(TearSheetError, "one-page"):
            self.render(report)

    def test_unbalanced_panels_reflow_without_shrinking_or_changing_first_use_source_order(self):
        report = synthetic_report()
        payload = report.tear_sheet.model_dump(mode="json")
        for source_id, name in enumerate(("news", "valuation", "risks"), 2):
            payload[name] = {
                "facts": [
                    {"text": "W" * 130, "source_ids": [source_id]},
                    {"text": "W" * 130, "source_ids": [source_id]},
                ],
                "gap": None,
            }
        for index, fact in enumerate(payload["news"]["facts"]):
            fact.update(event_date=None, fact_index=index)
        report.tear_sheet = TearSheet.model_validate_json(json.dumps(payload), strict=True)
        sources = [briefing.Source(index, f"Source {index}", f"https://source-{index}.example.com/")
                   for index in range(1, 5)]
        with pdfplumber.open(BytesIO(self.render(report, sources))) as document:
            self.assertEqual(len(document.pages), 1)
            page = document.pages[0]
            urls = list(dict.fromkeys(link["uri"] for link in page.hyperlinks))
            self.assertNotEqual(urls, [source.url for source in sources])
            text = page.extract_text(use_text_flow=True)
            for number, url in enumerate(urls, 1):
                self.assertIn(f"[{number}] {url.split('//')[1].rstrip('/')}", text)
            for char in page.chars:
                self.assertTrue(
                    0 <= char["x0"] <= char["x1"] <= page.width
                    and 0 <= char["top"] <= char["bottom"] <= page.height, char["text"],
                )
            for word in page.extract_words(extra_attrs=["size"]):
                if "WWW" in word["text"]:
                    self.assertGreaterEqual(word["size"], 9)

    def test_tall_card_reserves_its_top_offset_and_bottom_padding(self):
        report = synthetic_report()
        report.tear_sheet.cards[-1].value = "W" * 90
        with pdfplumber.open(BytesIO(self.render(report))) as document:
            self.assertEqual(len(document.pages), 1)
            self.assertIn("W" * 90, "".join(document.pages[0].extract_text(use_text_flow=True).split()))

    def test_pdf_treats_generated_markup_as_text_not_actions_or_links(self):
        report = synthetic_report()
        report.tear_sheet.summary.text = '<script>alert(1)</script> [click](javascript:alert(1))'
        with pdfplumber.open(BytesIO(self.render(report))) as document:
            self.assertIn("<script>alert(1)</script>", document.pages[0].extract_text(use_text_flow=True))
            self.assertEqual({link["uri"] for link in document.pages[0].hyperlinks}, {"https://example.com/company"})
            self.assertIsNone(document.doc.catalog.get("OpenAction"))

    def test_pdf_embeds_supported_unicode_and_rejects_missing_glyphs_explicitly(self):
        report = synthetic_report()
        report.company_name = "Soci\u00e9t\u00e9 G\u00e9n\u00e9rale (synthetic)"
        with pdfplumber.open(BytesIO(self.render(report))) as document:
            self.assertIn(report.company_name, document.pages[0].extract_text(use_text_flow=True))
        report.company_name = "\u793a\u4f8b\u516c\u53f8"
        with self.assertRaisesRegex(TearSheetError, "font does not support"):
            self.render(report)

    def test_listing_is_cited_and_model_counters_move_out_of_the_header(self):
        report = synthetic_report()
        report.tear_sheet.listing = Highlight(text="Private company", source_ids=[1])
        with pdfplumber.open(BytesIO(self.render(report))) as document:
            text = document.pages[0].extract_text(use_text_flow=True)
            self.assertLess(text.index("Private company"), text.index("A synthetic company"))
            self.assertGreater(text.index("12 searches"), text.index("SOURCES / OPEN TO VERIFY"))

    def test_evaluation_inspects_real_outputs_without_live_requests(self):
        from evaluate_briefings import inspect_outputs

        report = synthetic_report()
        sources = [briefing.Source(1, "Synthetic source", "https://example.com/company")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "company.md").write_text(briefing.render_report(
                report, report.company_name, NOW, sources, search_count=12, model_count=2,
            ), encoding="utf-8")
            (root / "company.pdf").write_bytes(self.render(report))
            result = inspect_outputs(root)
            self.assertEqual(result["issues"], [])
            self.assertEqual((result["searches"], result["model_requests"]), (12, 2))
            self.assertEqual((result["pages"], result["pdf_sources"]), (1, 1))
            (root / "company.pdf").unlink()
            self.assertIn("missing_or_multiple_pdf_files", inspect_outputs(root)["issues"])


if __name__ == "__main__":
    unittest.main()
