# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License.

import asyncio

from anthropic import AsyncAnthropic
import httpx
import pytest

from webiq_tool_adapters import cli
from webiq_tool_adapters.research import ResearchError


def configure(monkeypatch):
    monkeypatch.setenv("WEBIQ_API_KEY", "synthetic-webiq-secret")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-claude-secret")
    monkeypatch.setenv("ANTHROPIC_MODEL", "synthetic-model")
    for stream in (cli.sys.stdin, cli.sys.stdout, cli.sys.stderr):
        monkeypatch.setattr(stream, "isatty", lambda: True)


def test_help_needs_no_configuration(monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    with pytest.raises(SystemExit) as error:
        cli.main(["--help"])
    assert error.value.code == 0
    assert "--model" in capsys.readouterr().out


def test_redirected_output_is_rejected(monkeypatch, capsys):
    configure(monkeypatch)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: False)
    assert cli.main([]) == 2
    assert "interactive terminal" in capsys.readouterr().err


def test_missing_credentials_do_not_prompt(monkeypatch, capsys):
    configure(monkeypatch)
    monkeypatch.delenv("WEBIQ_API_KEY")
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("Must not prompt"))
    assert cli.main([]) == 2
    output = capsys.readouterr()
    assert "Set WEBIQ_API_KEY" in output.err
    assert "synthetic-claude-secret" not in output.err


@pytest.mark.parametrize("question", ["", "x" * 1001, "unsafe\x1bquestion"])
def test_invalid_question_never_calls_services(monkeypatch, capsys, question):
    configure(monkeypatch)
    monkeypatch.setattr("builtins.input", lambda _: question)
    monkeypatch.setattr(cli, "run", lambda *args: pytest.fail("Must not call services"))
    assert cli.main([]) == 2
    assert question not in capsys.readouterr().err or not question


def test_service_failure_shows_only_safe_error(monkeypatch, capsys):
    configure(monkeypatch)
    monkeypatch.setattr("builtins.input", lambda _: "Public question")

    async def fail(*args, **kwargs):
        raise ResearchError("Synthetic safe error")

    monkeypatch.setattr(cli, "run", fail)
    assert cli.main([]) == 1
    output = capsys.readouterr()
    assert "Error: Synthetic safe error" in output.err
    assert "synthetic-webiq-secret" not in output.err
    assert "synthetic-claude-secret" not in output.err


@pytest.mark.parametrize("show_uncited", [False, True])
def test_success_displays_validated_answer(monkeypatch, capsys, show_uncited):
    configure(monkeypatch)
    monkeypatch.setattr("builtins.input", lambda _: "Public question")

    async def succeed(*args, **kwargs):
        assert args[1] == "overridden-model"
        assert kwargs["show_uncited"] is show_uncited
        return "Synthetic answer\nSource: https://example.com/"

    monkeypatch.setattr(cli, "run", succeed)
    options = ["--model", "overridden-model"]
    if show_uncited:
        options.append("--show-uncited")
    assert cli.main(options) == 0
    assert "Synthetic answer\nSource:" in capsys.readouterr().out


@pytest.mark.parametrize("endpoint", [None, "https://gateway.example.com/anthropic"])
@pytest.mark.parametrize("show_uncited", [False, True])
def test_run_honors_sdk_endpoint_configuration(monkeypatch, endpoint, show_uncited):
    if endpoint is None:
        monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    else:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", endpoint)

    def create_client(**kwargs):
        def unexpected_request(request):
            pytest.fail("No network calls expected in endpoint configuration test")

        return AsyncAnthropic(
            **kwargs, http_client=httpx.AsyncClient(transport=httpx.MockTransport(unexpected_request)),
        )

    async def check_endpoint(claude, *args, **kwargs):
        assert str(claude.base_url).rstrip("/") == (endpoint or "https://api.anthropic.com")
        assert kwargs["show_uncited"] is show_uncited
        return "Synthetic answer"

    monkeypatch.setattr(cli, "AsyncAnthropic", create_client)
    monkeypatch.setattr(cli, "research", check_endpoint)
    assert asyncio.run(cli.run("Public question", "synthetic-model", "synthetic-webiq",
                               "synthetic-claude", 200, show_uncited=show_uncited)) == "Synthetic answer"
