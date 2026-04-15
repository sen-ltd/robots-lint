"""Lint rules: pure function RobotsAST -> list[Finding]."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from robots_lint.parser import RobotsAST

Severity = Literal["error", "warning", "info"]


@dataclass
class Finding:
    line_no: int
    severity: Severity
    code: str
    message: str


def lint(ast: RobotsAST) -> list[Finding]:
    findings: list[Finding] = []

    if ast.had_bom:
        findings.append(
            Finding(
                line_no=1,
                severity="warning",
                code="bom",
                message="file starts with a UTF-8 BOM; some parsers choke on it",
            )
        )

    for err in ast.errors:
        findings.append(
            Finding(line_no=err.line_no, severity="error", code="parse", message=err.message)
        )

    for u in ast.unknown:
        findings.append(
            Finding(
                line_no=u.line_no,
                severity="warning",
                code="unknown-directive",
                message=f"unknown directive {u.name!r} — not part of RFC 9309",
            )
        )

    for group in ast.groups:
        for ua in group.user_agents:
            if "*" in ua and ua.strip() != "*":
                findings.append(
                    Finding(
                        line_no=group.start_line,
                        severity="warning",
                        code="wildcard-ua",
                        message=(
                            f'wildcard in User-agent line: "User-agent: {ua}" — '
                            "specific crawlers are preferred"
                        ),
                    )
                )
            if ua.strip() == "":
                findings.append(
                    Finding(
                        line_no=group.start_line,
                        severity="error",
                        code="empty-ua",
                        message="empty User-agent value",
                    )
                )

        if group.crawl_delay is not None:
            findings.append(
                Finding(
                    line_no=group.start_line,
                    severity="info",
                    code="crawl-delay",
                    message=(
                        "Crawl-delay is not part of RFC 9309 — not all crawlers honor it"
                    ),
                )
            )

        if group.host is not None:
            findings.append(
                Finding(
                    line_no=group.start_line,
                    severity="info",
                    code="host-directive",
                    message="Host directive is Yandex-only and deprecated",
                )
            )

        # Missing trailing slash heuristic.
        paths = [r.path for r in group.rules]
        for rule in group.rules:
            if rule.kind == "disallow" and rule.path and not rule.path.endswith("/"):
                if "*" in rule.path or "$" in rule.path or "." in rule.path.rsplit("/", 1)[-1]:
                    continue  # looks like a pattern or a file
                findings.append(
                    Finding(
                        line_no=rule.line_no,
                        severity="warning",
                        code="missing-trailing-slash",
                        message=(
                            f'"Disallow: {rule.path}" may not match "{rule.path}/" '
                            "(missing trailing slash)"
                        ),
                    )
                )

        # Overlapping allow/disallow with identical paths.
        seen: dict[str, list[str]] = {}
        for rule in group.rules:
            seen.setdefault(rule.path, []).append(rule.kind)
        for path, kinds in seen.items():
            if len(set(kinds)) > 1 and path:
                findings.append(
                    Finding(
                        line_no=group.start_line,
                        severity="warning",
                        code="overlap",
                        message=(
                            f"conflicting Allow and Disallow for path {path!r} — "
                            "Allow wins per RFC 9309"
                        ),
                    )
                )

    findings.sort(key=lambda f: (f.line_no, f.code))
    return findings


def count_severity(findings: list[Finding]) -> dict[Severity, int]:
    counts: dict[Severity, int] = {"error": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f.severity] += 1
    return counts
