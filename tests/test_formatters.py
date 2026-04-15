import json

from robots_lint.compare import Comparison
from robots_lint.formatters import (
    format_comparison,
    format_decision,
    format_github,
    format_human,
    format_json,
)
from robots_lint.linter import Finding
from robots_lint.matcher import Decision
from robots_lint.parser import Rule


def _sample():
    return [
        Finding(3, "warning", "wildcard-ua", "wildcard in User-agent line"),
        Finding(8, "warning", "missing-trailing-slash", "missing /"),
        Finding(15, "info", "crawl-delay", "Crawl-delay is not RFC 9309"),
    ]


def test_human_format_contains_source_and_counts():
    out = format_human("sample.robots.txt", _sample(), color=False)
    assert "sample.robots.txt:3:" in out
    assert "3 findings" in out
    assert "2 warnings" in out
    assert "1 info" in out


def test_human_format_respects_no_color_flag():
    out = format_human("s.txt", _sample(), color=False)
    assert "\x1b[" not in out


def test_json_format_is_valid_json():
    out = format_json("s.txt", _sample())
    data = json.loads(out)
    assert data["source"] == "s.txt"
    assert len(data["findings"]) == 3
    assert data["counts"]["warning"] == 2


def test_github_format_emits_workflow_commands():
    out = format_github("s.txt", _sample())
    assert "::warning file=s.txt,line=3::" in out
    assert "::notice file=s.txt,line=15::" in out


def test_decision_format():
    rule = Rule(kind="allow", path="/x", line_no=4)
    d = Decision(allowed=True, rule=rule, group=None, reason="Allow: '/x' matched")
    out = format_decision(d, "Googlebot", "/x/y")
    assert "ALLOWED" in out
    assert "/x/y" in out


def test_comparison_format_marks_disagreement():
    rule = Rule(kind="allow", path="/a", line_no=1)
    d = Decision(allowed=True, rule=rule, group=None, reason="Allow matched")
    cmp = Comparison(rfc9309=d, stdlib_allowed=False, agree=False)
    out = format_comparison(cmp, "Googlebot", "/a")
    assert "disagreement" in out
    assert "RFC 9309" in out
