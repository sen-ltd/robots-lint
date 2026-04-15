"""Output formatters: human, json, github."""

from __future__ import annotations

import json
import os
import sys
from typing import Optional

from robots_lint.compare import Comparison
from robots_lint.linter import Finding, count_severity
from robots_lint.matcher import Decision


def _use_color(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


_COLORS = {
    "error": "\x1b[31m",
    "warning": "\x1b[33m",
    "info": "\x1b[36m",
    "reset": "\x1b[0m",
    "bold": "\x1b[1m",
}


def format_human(
    source: str,
    findings: list[Finding],
    *,
    color: Optional[bool] = None,
    stream=None,
) -> str:
    stream = stream or sys.stdout
    if color is None:
        color = _use_color(stream)

    def c(key: str) -> str:
        return _COLORS[key] if color else ""

    lines: list[str] = []
    for f in findings:
        lines.append(
            f"{source}:{f.line_no}: "
            f"{c(f.severity)}{f.severity}{c('reset')}: "
            f"{f.message} [{f.code}]"
        )
    counts = count_severity(findings)
    total = sum(counts.values())
    lines.append(
        f"{total} findings "
        f"({counts['error']} errors, {counts['warning']} warnings, {counts['info']} info)"
    )
    return "\n".join(lines)


def format_json(source: str, findings: list[Finding]) -> str:
    return json.dumps(
        {
            "source": source,
            "findings": [
                {
                    "line": f.line_no,
                    "severity": f.severity,
                    "code": f.code,
                    "message": f.message,
                }
                for f in findings
            ],
            "counts": count_severity(findings),
        },
        indent=2,
    )


def format_github(source: str, findings: list[Finding]) -> str:
    # GitHub Actions workflow commands.
    sev_map = {"error": "error", "warning": "warning", "info": "notice"}
    lines: list[str] = []
    for f in findings:
        kind = sev_map[f.severity]
        lines.append(
            f"::{kind} file={source},line={f.line_no}::{f.message} [{f.code}]"
        )
    return "\n".join(lines)


def format_decision(decision: Decision, user_agent: str, url: str) -> str:
    verdict = "ALLOWED" if decision.allowed else "DISALLOWED"
    return f"{user_agent} {verdict} {url}\n  {decision.reason}"


def format_comparison(cmp: Comparison, user_agent: str, url: str) -> str:
    rfc = "ALLOWED" if cmp.rfc9309.allowed else "DISALLOWED"
    std = "ALLOWED" if cmp.stdlib_allowed else "DISALLOWED"
    out = [
        f"RFC 9309 matcher:   {rfc}  ({cmp.rfc9309.reason})",
        f"urllib.robotparser: {std}",
    ]
    if cmp.agree:
        out.append(f"both parsers agree ({user_agent} {url})")
    else:
        out.append(
            f"⚠ disagreement — RFC 9309 says {rfc.lower()}, "
            f"stdlib says {std.lower()} for {user_agent} {url}"
        )
    return "\n".join(out)
