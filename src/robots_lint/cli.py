"""Command-line entry point for robots-lint.

Usage:
    robots-lint <source> [--format human|json|github]
                         [--fail-on error|warning|info]
                         [--test [USER-AGENT] URL]
                         [--compare-parsers [USER-AGENT] URL]

<source> is either a local file path or an http(s):// URL.
"""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from robots_lint.compare import compare
from robots_lint.fetcher import FetchError, load
from robots_lint.formatters import (
    format_comparison,
    format_decision,
    format_github,
    format_human,
    format_json,
)
from robots_lint.linter import count_severity, lint
from robots_lint.matcher import decide
from robots_lint.parser import parse

SEV_ORDER = {"error": 0, "warning": 1, "info": 2}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="robots-lint",
        description=(
            "Lint a robots.txt and optionally test whether a user-agent can fetch a URL "
            "under RFC 9309 (plus a --compare-parsers mode that shows where Python's "
            "stdlib urllib.robotparser disagrees)."
        ),
    )
    p.add_argument("source", help="file path or http(s):// URL")
    p.add_argument(
        "--format",
        choices=("human", "json", "github"),
        default="human",
        help="output format (default: human)",
    )
    p.add_argument(
        "--fail-on",
        choices=("error", "warning", "info"),
        default="warning",
        help="minimum severity that causes a non-zero exit (default: warning)",
    )
    p.add_argument(
        "--test",
        nargs="+",
        metavar="ARG",
        help="test a URL: --test URL or --test USER-AGENT URL",
    )
    p.add_argument(
        "--compare-parsers",
        nargs="+",
        metavar="ARG",
        help=(
            "compare RFC 9309 matcher vs urllib.robotparser: "
            "--compare-parsers URL or --compare-parsers USER-AGENT URL"
        ),
    )
    return p


def _split_ua_url(args: list[str]) -> tuple[str, str]:
    if len(args) == 1:
        return "*", args[0]
    if len(args) == 2:
        return args[0], args[1]
    raise SystemExit("error: --test / --compare-parsers take 1 or 2 arguments")


def _should_fail(findings, threshold: str) -> bool:
    limit = SEV_ORDER[threshold]
    for f in findings:
        if SEV_ORDER[f.severity] <= limit:
            return True
    return False


def main(argv: Optional[list[str]] = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    parser = _build_parser()

    try:
        ns = parser.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code != 0 else 0

    try:
        text = load(ns.source)
    except FetchError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    ast = parse(text)
    findings = lint(ast)

    if ns.format == "human":
        print(format_human(ns.source, findings))
    elif ns.format == "json":
        print(format_json(ns.source, findings))
    elif ns.format == "github":
        print(format_github(ns.source, findings))

    exit_code = 0
    if _should_fail(findings, ns.fail_on):
        exit_code = 1

    if ns.test:
        ua, url = _split_ua_url(ns.test)
        d = decide(ast, ua, url)
        print()
        print(format_decision(d, ua, url))
        if not d.allowed and exit_code == 0:
            exit_code = 1

    if ns.compare_parsers:
        ua, url = _split_ua_url(ns.compare_parsers)
        cmp = compare(ast, text, ua, url)
        print()
        print(format_comparison(cmp, ua, url))
        if not cmp.agree and exit_code == 0:
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
