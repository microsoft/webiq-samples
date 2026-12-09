# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

"""Offline bounds and safe output-directory tests for explicit evaluations."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import evaluate_briefings as evaluation


class EvaluationTests(unittest.TestCase):
    def test_invalid_or_duplicate_company_batches_fail_before_starting_a_run(self):
        for companies in (
            ["Microsoft"] * 6,
            ["Microsoft", " microsoft "],
            [""],
            ["X" * 201],
            ["Micro\nsoft"],
            ["Micro\x1bsoft"],
        ):
            with self.subTest(companies=companies), tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
                root = Path(directory)
                with patch.object(evaluation, "SAMPLE_ROOT", root), patch.object(
                    evaluation.subprocess, "run",
                ) as run, redirect_stderr(io.StringIO()):
                    for stream in (evaluation.sys.stdin, evaluation.sys.stdout, evaluation.sys.stderr):
                        stack.enter_context(patch.object(stream, "isatty", return_value=True))
                    with self.assertRaises(SystemExit) as caught:
                        evaluation.main(["--round", "1", "--companies", *companies])
                    self.assertEqual(caught.exception.code, 2)
                    run.assert_not_called()
                    self.assertEqual(list(root.iterdir()), [])

    def test_explicit_batches_keep_paths_local_and_record_failures_without_retries(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            stack.enter_context(patch.object(evaluation, "SAMPLE_ROOT", root))
            stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(redirect_stderr(io.StringIO()))
            for stream in (evaluation.sys.stdin, evaluation.sys.stdout, evaluation.sys.stderr):
                stack.enter_context(patch.object(stream, "isatty", return_value=True))
            run = stack.enter_context(patch.object(
                evaluation.subprocess, "run",
                side_effect=[CompletedProcess([], 1), CompletedProcess([], 0)],
            ))
            stack.enter_context(patch.object(
                evaluation, "inspect_outputs", return_value={"issues": ["missing_report"]},
            ))
            code = evaluation.main(["--round", "1", "--companies", "../Microsoft", "Microsoft"])
            self.assertEqual(code, 1)
            self.assertEqual(run.call_count, 2)
            for call in run.call_args_list:
                folder = Path(call.args[0][-1]).resolve()
                self.assertTrue(folder.is_relative_to(root.resolve()))
            records = [
                json.loads(line) for line in next(root.rglob("results.jsonl")).read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual([row["exit_code"] for row in records], [1, 0])
            self.assertTrue(all(row["status"] == "needs_review" for row in records))


if __name__ == "__main__":
    unittest.main()
