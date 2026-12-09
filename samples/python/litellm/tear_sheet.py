# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Bounded overview content and a local, single-page company PDF renderer."""

from __future__ import annotations

import html
from collections.abc import Sequence
from datetime import date, datetime
from io import BytesIO
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit

import reportlab
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic_core import PydanticCustomError
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

if TYPE_CHECKING:
    from company_briefing import Source

PANEL_TITLES = {
    "positioning": "Competitive position",
    "history": "Founding & history",
    "business": "Business & leadership",
    "news": "Recent news",
    "valuation": "Financial context",
    "risks": "Risks & watchlist",
}
INK = "#173541"
TEAL = "#087F73"
MUTED = "#586D75"
ORANGE = "#D45D37"
LIGHT = "#F0F6F5"
RULE = "#D6E4E1"
MAX_PANEL_CHARACTERS = 260
MAX_SOURCES = 12


class TearSheetError(ValueError):
    """Content cannot be safely rendered as a readable, single-page PDF."""

    def __init__(self, message: str, *, repairable: bool = True):
        super().__init__(message)
        self.repairable = repairable


class SheetModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Highlight(SheetModel):
    text: str = Field(min_length=1, max_length=180)
    source_ids: list[int] = Field(min_length=1, max_length=2)


class NewsHighlight(Highlight):
    fact_index: int = Field(ge=0, le=7, description="Zero-based index of this story in the full briefing's news.facts.")
    event_date: date | None


class SnapshotCard(SheetModel):
    label: Literal["Headquarters", "Founded", "Leadership", "Valuation"]
    value: str | None = Field(max_length=90)
    source_ids: list[int] = Field(max_length=2)

    @model_validator(mode="after")
    def check_citations(self) -> SnapshotCard:
        if (self.value is not None and not self.value) or bool(self.value) != bool(self.source_ids):
            raise PydanticCustomError(
                "snapshot_citations", "A known snapshot value must have citations; an unknown value must be null and uncited.",
            )
        return self


def _check_panel(facts: Sequence[Highlight], gap: str | None) -> None:
    if not facts and not gap:
        raise PydanticCustomError("panel_empty", "An empty tear-sheet panel must explain its coverage gap.")
    if sum(len(fact.text) for fact in facts) + len(gap or "") > MAX_PANEL_CHARACTERS:
        raise PydanticCustomError(
            "panel_character_budget", "Tear-sheet panels allow at most {limit} text characters in total.",
            {"limit": MAX_PANEL_CHARACTERS},
        )


class Panel(SheetModel):
    """All fact texts plus the gap must total at most 260 characters; aim for 220."""

    facts: list[Highlight] = Field(max_length=2)
    gap: str | None = Field(max_length=110)

    @model_validator(mode="after")
    def check_budget(self) -> Panel:
        _check_panel(self.facts, self.gap)
        return self


class NewsPanel(SheetModel):
    """All news fact texts plus the gap must total at most 260 characters; aim for 220."""

    facts: list[NewsHighlight] = Field(max_length=2)
    gap: str | None = Field(max_length=110)

    @model_validator(mode="after")
    def check_budget(self) -> NewsPanel:
        _check_panel(self.facts, self.gap)
        return self


class TearSheet(SheetModel):
    """One-page overview: six panels, four cards and at most 12 distinct sources."""

    summary: Highlight
    listing: Highlight | None = Field(description="Cited ticker/exchange or private-company status, when established.")
    cards: list[SnapshotCard] = Field(min_length=4, max_length=4)
    positioning: Panel
    history: Panel
    business: Panel
    news: NewsPanel
    valuation: Panel
    risks: Panel

    @model_validator(mode="after")
    def check_overview(self) -> TearSheet:
        if len({card.label for card in self.cards}) != 4:
            raise PydanticCustomError("duplicate_card_labels", "Each snapshot-card label must appear exactly once.")
        if len(self.citation_ids()) > MAX_SOURCES:
            raise PydanticCustomError(
                "overview_source_budget", "The tear sheet allows at most {limit} distinct sources.",
                {"limit": MAX_SOURCES},
            )
        return self

    def citation_ids(self, panel_order: Sequence[str] | None = None) -> list[int]:
        ids = list(self.listing.source_ids) if self.listing else []
        ids.extend(self.summary.source_ids)
        for card in self.cards:
            ids.extend(card.source_ids)
        for name in PANEL_TITLES if panel_order is None else panel_order:
            panel = getattr(self, name)
            facts = sorted(panel.facts, key=lambda fact: fact.event_date or date.min, reverse=True) \
                if isinstance(panel, NewsPanel) else panel.facts
            for fact in facts:
                ids.extend(fact.source_ids)
        return list(dict.fromkeys(ids))


def _fonts() -> None:
    directory = Path(reportlab.__file__).resolve().parent / "fonts"
    for name, filename in (("Briefing", "Vera.ttf"), ("BriefingBold", "VeraBd.ttf")):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(directory / filename)))
    pdfmetrics.registerFontFamily(
        "Briefing", normal="Briefing", bold="BriefingBold", italic="Briefing", boldItalic="BriefingBold",
    )


def _text(value: str) -> str:
    value = " ".join(value.split())
    supported = pdfmetrics.getFont("Briefing").face.charToGlyph
    if any(ord(character) not in supported for character in value):
        raise TearSheetError(
            "The PDF font does not support some characters. The full Markdown is preserved.", repairable=False,
        )
    return html.escape(value, quote=True)


def _paragraph(markup: str, *, size: float = 9.5, color: str = INK, bold: bool = False) -> Paragraph:
    return Paragraph(markup, ParagraphStyle(
        "briefing",
        fontName="BriefingBold" if bold else "Briefing",
        fontSize=size,
        leading=size * 1.28,
        textColor=colors.HexColor(color),
        alignment=TA_LEFT,
        splitLongWords=True,
    ))


def render_pdf(
    sheet: TearSheet, company_name: str, now: datetime, sources: list[Source],
    *, markdown_name: str, search_count: int, model_count: int,
) -> bytes:
    """Try bounded column/spacing arrangements without changing facts or font sizes."""
    if not set(sheet.citation_ids()) <= {source.id for source in sources}:
        raise TearSheetError("The PDF references an unknown source.")
    failure = None
    remaining = ("history", "business", "valuation", "risks")
    for compact in (False, True):
        for left in combinations(remaining, 2):
            columns = (("positioning", *left), ("news", *(name for name in remaining if name not in left)))
            try:
                return _render_pdf(
                    sheet, company_name, now, sources, markdown_name=markdown_name,
                    search_count=search_count, model_count=model_count, columns=columns, compact=compact,
                )
            except TearSheetError as error:
                if not error.repairable:
                    raise
                failure = error
    if failure is not None:
        raise failure
    raise AssertionError("The bounded PDF layout plan is empty.")


def _render_pdf(
    sheet: TearSheet, company_name: str, now: datetime, sources: list[Source],
    *, markdown_name: str, search_count: int, model_count: int,
    columns: tuple[tuple[str, ...], tuple[str, ...]], compact: bool,
) -> bytes:
    _fonts()
    by_id = {source.id: source for source in sources}
    ids = sheet.citation_ids(tuple(name for column in columns for name in column))
    numbers = {source_id: index for index, source_id in enumerate(ids, 1)}

    def citations(source_ids: list[int]) -> str:
        return " ".join(
            f'<link href="{html.escape(by_id[source_id].url, quote=True)}" color="{TEAL}">'
            f'[{numbers[source_id]}]</link>'
            for source_id in dict.fromkeys(source_ids)
        )

    def fact_markup(fact: Highlight) -> str:
        return _text(fact.text) + " " + citations(fact.source_ids)

    stream = BytesIO()
    page_width, page_height = A4
    margin = 32.0
    width = page_width - 2 * margin
    gutter = 18.0
    column_width = (width - gutter) / 2
    canvas = Canvas(stream, pagesize=A4, pageCompression=1)
    canvas.setTitle(company_name + " | Company briefing")
    canvas.setAuthor("Web IQ company briefing sample")

    def draw(paragraph: Paragraph, x: float, top: float, available_width: float, floor: float) -> float:
        _, height = paragraph.wrap(available_width, page_height)
        if top - height < floor:
            raise TearSheetError("The overview exceeds the one-page layout. The full Markdown is preserved.")
        paragraph.drawOn(canvas, x, top - height)
        return top - height

    footer_columns: list[list[Paragraph]] = [[], []]
    for index, source_id in enumerate(ids):
        source = by_id[source_id]
        host = urlsplit(source.url).hostname or source.url
        label = f"[{numbers[source_id]}] " + _text(host.removeprefix("www."))
        footer_columns[index % 2].append(_paragraph(
            f'<link href="{html.escape(source.url, quote=True)}" color="{TEAL}">{label}</link>', size=7.5,
        ))
    footer_heights = [
        sum(paragraph.wrap(column_width, page_height)[1] + 3 for paragraph in column)
        for column in footer_columns
    ]
    companion = _paragraph("Full detail and source titles: " + _text(markdown_name), size=7.5, color=MUTED)
    companion_height = companion.wrap(width, page_height)[1]
    footer_top = margin + 30 + companion_height + max(footer_heights) + 19
    top = page_height - margin
    draw(_paragraph("WEB IQ  /  COMPANY BRIEFING", size=8, bold=True, color=TEAL), margin, top, width, footer_top)
    canvas.setFillColor(colors.HexColor(ORANGE))
    canvas.roundRect(page_width - margin - 105, top - 12, 105, 17, 4, fill=1, stroke=0)
    draw(_paragraph("RESEARCH DRAFT", size=7.5, color="#FFFFFF", bold=True),
         page_width - margin - 97, top, 97, footer_top)
    top = draw(_paragraph(_text(company_name), size=22, bold=True), margin, top - 27, width, footer_top) - 8
    listing = "  |  " + fact_markup(sheet.listing) if sheet.listing else ""
    top = draw(_paragraph(f"As of {now.strftime('%d %b %Y')} UTC" + listing, size=8, color=MUTED),
               margin, top, width, footer_top) - 12
    top = draw(_paragraph(fact_markup(sheet.summary), size=10), margin, top, width, footer_top) - 12

    card_gap = 8.0
    card_width = (width - 3 * card_gap) / 4
    card_values = [
        _paragraph(_text(card.value) + " " + citations(card.source_ids) if card.value is not None
                   else "Not established", size=9)
        for card in sheet.cards
    ]
    card_height = max(72.0, max(p.wrap(card_width - 18, page_height)[1] for p in card_values) + 35)
    for index, (card, paragraph) in enumerate(zip(sheet.cards, card_values)):
        x = margin + index * (card_width + card_gap)
        canvas.setFillColor(colors.HexColor(LIGHT))
        canvas.roundRect(x, top - card_height, card_width, card_height, 5, fill=1, stroke=0)
        draw(_paragraph(_text(card.label.upper()), size=7, bold=True, color=TEAL),
             x + 9, top - 10, card_width - 18, top - card_height + 8)
        draw(paragraph, x + 9, top - 27, card_width - 18, top - card_height + 7)
    top -= card_height + (12 if compact else 16)

    for column, names in enumerate(columns):
        x = margin + column * (column_width + gutter)
        y = top
        for name in names:
            panel = getattr(sheet, name)
            content: list[tuple[Paragraph, bool]] = []
            facts = sorted(panel.facts, key=lambda fact: fact.event_date or date.min, reverse=True) \
                if isinstance(panel, NewsPanel) else panel.facts
            for fact in facts:
                markup = fact_markup(fact)
                if isinstance(fact, NewsHighlight):
                    stamp = fact.event_date.isoformat() if fact.event_date else "Date not established"
                    markup = f'<font size="8" color="{TEAL}">{stamp}</font><br/>' + markup
                content.append((_paragraph(markup), name == "history"))
            if panel.gap:
                content.append((_paragraph("<b>Unresolved:</b> " + _text(panel.gap), color=ORANGE), False))
            required = (25 if compact else 30) + sum(
                p.wrap(column_width - (13 if timeline else 0), page_height)[1] + 6
                for p, timeline in content
            )
            if y - required < footer_top + 12:
                raise TearSheetError(
                    f"The overview exceeds the one-page layout ({name} needs {required:.0f} pt; "
                    f"{max(0, y - footer_top - 12):.0f} pt available). The full Markdown is preserved."
                )
            if name == "news":
                canvas.setFillColor(colors.HexColor(LIGHT))
                canvas.roundRect(x - 7, y - required + 5, column_width + 14, required + 3,
                                 5, fill=1, stroke=0)
            canvas.setFillColor(colors.HexColor(TEAL))
            canvas.rect(x, y - 11, 3, 10, fill=1, stroke=0)
            y = draw(_paragraph(PANEL_TITLES[name].upper(), size=8.5, bold=True),
                     x + 10, y, column_width - 10, footer_top + 12) - (5 if compact else 7)
            previous_node = None
            for paragraph, timeline in content:
                if timeline:
                    if previous_node is not None:
                        canvas.setStrokeColor(colors.HexColor(RULE))
                        canvas.line(x + 3, previous_node, x + 3, y - 5)
                    canvas.setFillColor(colors.HexColor(ORANGE))
                    canvas.circle(x + 3, y - 5, 2.5, fill=1, stroke=0)
                    previous_node = y - 5
                y = draw(paragraph, x + (13 if timeline else 0), y,
                         column_width - (13 if timeline else 0), footer_top + 12) - 6
            y -= 8 if compact else 11
    canvas.setStrokeColor(colors.HexColor(RULE))
    canvas.line(margin, footer_top, page_width - margin, footer_top)
    draw(_paragraph("SOURCES / OPEN TO VERIFY", size=7.5, bold=True, color=TEAL),
         margin, footer_top - 8, width, margin)
    for index, column in enumerate(footer_columns):
        y = footer_top - 25
        for paragraph in column:
            y = draw(paragraph, margin + index * (column_width + gutter), y, column_width, margin) - 3
    draw(companion, margin, margin + 27 + companion_height, width, margin)
    draw(_paragraph(f"Research: {search_count} searches | {model_count} model request(s). "
                    "AI draft. Verify facts. Not investment advice.",
                    size=7.5, color=MUTED), margin, margin + 16, width, margin)
    canvas.showPage()
    canvas.save()
    return stream.getvalue()
