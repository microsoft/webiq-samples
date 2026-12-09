# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Run one explicitly requested company evaluation round in an interactive terminal."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pdfplumber

from company_briefing import SAMPLE_ROOT, SHORT_LINK_HOSTS
from tear_sheet import PANEL_TITLES

def inspect_outputs(directory: Path) -> dict:
    markdown_files = list(directory.glob("*.md"))
    pdf_files = list(directory.glob("*.pdf"))
    result = {"markdown": None, "pdf": None, "issues": [], "searches": None, "model_requests": None}
    if len(markdown_files) != 1:
        result["issues"].append("missing_or_multiple_markdown_files")
        return result
    markdown = markdown_files[0]
    text = markdown.read_text(encoding="utf-8")
    result["markdown"] = str(markdown)
    counts = re.search(r"(\d+) Web IQ Web/News searches; (\d+) Azure OpenAI request", text)
    if counts:
        result["searches"], result["model_requests"] = map(int, counts.groups())
    references = re.findall(r"^- \[(\d+)\] \[.*?\]\(<([^>]+)>\)$", text, re.MULTILINE)
    if not references or [int(number) for number, _ in references] != list(range(1, len(references) + 1)):
        result["issues"].append("nonconsecutive_markdown_sources")
    shortened = [url for _, url in references if urlsplit(url).hostname in SHORT_LINK_HOSTS]
    if shortened:
        result["issues"].append("shortened_source_links")
    result["used_sources"] = len(references)
    result["shortened_sources"] = len(shortened)
    if result["searches"] is None or result["model_requests"] is None:
        result["issues"].append("missing_request_counts")
    elif result["searches"] > 16 or result["model_requests"] > 3:
        result["issues"].append("request_budget_exceeded")
    if "## Competitive positioning" not in text:
        result["issues"].append("missing_competitive_positioning")
    if len(pdf_files) != 1:
        result["issues"].append("missing_or_multiple_pdf_files")
        return result
    result["pdf"] = str(pdf_files[0])
    with pdfplumber.open(pdf_files[0]) as document:
        result["pages"] = len(document.pages)
        if len(document.pages) != 1:
            result["issues"].append("pdf_not_one_page")
        pdf_text = "\n".join(page.extract_text(use_text_flow=True) or "" for page in document.pages)
        if "Context:" in pdf_text:
            result["issues"].append("uncited_pdf_context_field")
        if "COMPETITIVE POSITION" not in pdf_text:
            result["issues"].append("missing_pdf_positioning")
        for page in document.pages:
            if any(not (
                0 <= char["x0"] <= char["x1"] <= page.width
                and 0 <= char["top"] <= char["bottom"] <= page.height
            ) for char in page.chars):
                result["issues"].append("pdf_text_outside_page")
        news_text = text.split("## Recent news\n", 1)[-1].split("\n## ", 1)[0]
        dates = re.findall(r"\*\*(\d{4}-\d{2}-\d{2}):\*\*", news_text)
        next_headings = [title.upper() for name, title in PANEL_TITLES.items() if name != "news"]
        pdf_news = re.split(
            r"\n(?:" + "|".join(re.escape(title) for title in [*next_headings, "SOURCES / OPEN TO VERIFY"]) + r")\n",
            pdf_text.split("RECENT NEWS", 1)[-1], maxsplit=1,
        )[0]
        if dates and max(dates) not in pdf_news:
            result["issues"].append("pdf_omits_freshest_news")
        result["latest_news"] = max(dates) if dates else None
        result["pdf_sources"] = len({link["uri"] for page in document.pages for link in page.hyperlinks})
        if not 1 <= result["pdf_sources"] <= 12:
            result["issues"].append("invalid_pdf_source_count")
    result["issues"] = sorted(set(result["issues"]))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", type=int, required=True, help="Positive label for this explicitly requested round.")
    parser.add_argument("--companies", nargs="+", default=["Microsoft"],
                        help="One to five public company names; defaults to Microsoft only.")
    args = parser.parse_args(argv)
    if args.round < 1:
        parser.error("Use a positive round number.")
    args.companies = [name.strip() for name in args.companies]
    if not 1 <= len(args.companies) <= 5:
        parser.error("Choose one to five company names per round.")
    if any(not 1 <= len(name) <= 200 or any(ord(char) < 32 or ord(char) == 127 for char in name)
           for name in args.companies):
        parser.error("Company names must contain 1-200 characters, without control characters.")
    if len({name.casefold() for name in args.companies}) != len(args.companies):
        parser.error("Choose each company only once per round.")
    if not all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr)):
        parser.error("Use an interactive terminal; do not capture or redirect retrieved content.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = SAMPLE_ROOT / "reports" / "evaluations" / f"{stamp}-round-{args.round}-{uuid4().hex[:6]}"
    root.mkdir(parents=True, exist_ok=False)
    count = len(args.companies)
    print(f"Evaluation round {args.round}: {count} companies; "
          f"up to {count * 16} searches and {count * 3} model requests.")
    print(f"Evaluation folder: {root}", flush=True)
    failed = False
    for index, company in enumerate(args.companies, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")[:60] or "company"
        folder = root / f"{index:02d}-{slug}"
        print(f"\n=== {company} ===", flush=True)
        completed = subprocess.run([
            sys.executable, "-u", str(SAMPLE_ROOT / "company_briefing.py"),
            "--company", company, "--output-dir", str(folder),
        ], check=False)
        result = {"company": company, "round": args.round, "exit_code": completed.returncode, **inspect_outputs(folder)}
        result["status"] = "ok" if completed.returncode == 0 and not result["issues"] else "needs_review"
        failed |= result["status"] != "ok"
        with (root / "results.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(result) + "\n")
        print(f"Evaluation result: {company}: {result['status']}; {', '.join(result['issues']) or 'no structural issues'}",
              flush=True)
    print(f"\nRound complete. Review reports and metadata: {root}", flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
