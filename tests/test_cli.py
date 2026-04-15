import json
import os
import pathlib
import subprocess
import sys

import httpx
import pytest

from robots_lint import cli, fetcher

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "sample.robots.txt"


def test_cli_help_exits_zero(capsys):
    rc = cli.main(["--help"])
    captured = capsys.readouterr()
    assert rc == 0
    assert "usage:" in captured.out


def test_cli_lints_fixture_and_exits_nonzero_on_warnings(capsys):
    rc = cli.main([str(FIXTURE)])
    captured = capsys.readouterr()
    assert "findings" in captured.out
    assert rc == 1  # fixture has warnings


def test_cli_exit_zero_with_fail_on_error_only(capsys):
    rc = cli.main([str(FIXTURE), "--fail-on", "error"])
    assert rc == 0  # fixture has no errors


def test_cli_missing_file_exits_two(capsys):
    rc = cli.main(["/nonexistent/path/robots.txt"])
    assert rc == 2


def test_cli_json_format_is_valid_json(capsys):
    cli.main([str(FIXTURE), "--format", "json", "--fail-on", "error"])
    captured = capsys.readouterr()
    # first line(s) are JSON
    data = json.loads(captured.out)
    assert "findings" in data
    assert isinstance(data["findings"], list)


def test_cli_test_mode_reports_decision(capsys):
    rc = cli.main([str(FIXTURE), "--fail-on", "error", "--test", "Googlebot", "/private/public/a"])
    captured = capsys.readouterr()
    # Googlebot group: /private/public/ is the longest Allow → ALLOWED
    assert "ALLOWED" in captured.out
    assert rc == 0


def test_cli_compare_parsers_detects_disagreement(tmp_path, capsys):
    # Write a robots.txt we know causes disagreement.
    p = tmp_path / "robots.txt"
    p.write_text(
        "User-agent: *\n"
        "Disallow: /admin/\n"
        "Allow: /admin/public/\n"
    )
    rc = cli.main(
        [str(p), "--fail-on", "error", "--compare-parsers", "Googlebot", "/admin/public/page"]
    )
    captured = capsys.readouterr()
    assert "RFC 9309" in captured.out
    assert "urllib.robotparser" in captured.out
    assert "disagreement" in captured.out
    assert rc == 1  # disagreement bumps exit code


def test_fetcher_with_mock_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/robots.txt"
        return httpx.Response(200, text="User-agent: *\nDisallow: /x\n")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        text = fetcher.load("http://example.com/robots.txt", client=client)
    assert "Disallow: /x" in text


def test_fetcher_http_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="not found")

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        with pytest.raises(fetcher.FetchError):
            fetcher.load("http://example.com/robots.txt", client=client)
