"""robots.txt parser producing a structured AST.

Pure function: str -> RobotsAST. No IO.

Understands: User-agent, Allow, Disallow, Sitemap, Crawl-delay, Host.
Unknown directives are collected so the linter can flag them.

Handles:
- CRLF / LF / mixed line endings
- UTF-8 BOM
- Mixed-case directives (case-insensitive per RFC 9309 section 2.1)
- Inline comments (`#`)
- Empty lines separating groups
- Consecutive User-agent lines forming a single group
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

RuleKind = Literal["allow", "disallow"]


@dataclass
class Rule:
    kind: RuleKind
    path: str
    line_no: int


@dataclass
class Group:
    user_agents: list[str] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    crawl_delay: Optional[float] = None
    host: Optional[str] = None
    start_line: int = 0


@dataclass
class ParseError:
    line_no: int
    message: str


@dataclass
class UnknownDirective:
    line_no: int
    name: str
    value: str


@dataclass
class RobotsAST:
    groups: list[Group] = field(default_factory=list)
    sitemaps: list[tuple[int, str]] = field(default_factory=list)
    unknown: list[UnknownDirective] = field(default_factory=list)
    errors: list[ParseError] = field(default_factory=list)
    had_bom: bool = False


_KNOWN_GROUP_DIRECTIVES = {"user-agent", "allow", "disallow", "crawl-delay", "host"}
_NON_GROUP_DIRECTIVES = {"sitemap"}


def parse(text: str) -> RobotsAST:
    ast = RobotsAST()

    if text.startswith("\ufeff"):
        ast.had_bom = True
        text = text.lstrip("\ufeff")

    # Normalise line endings but preserve line numbers via splitlines.
    lines = text.splitlines()

    current: Optional[Group] = None
    # A fresh User-agent after non-UA group content opens a new group.
    just_saw_rule = False

    for idx, raw in enumerate(lines, start=1):
        line = raw

        # Strip inline comments.
        if "#" in line:
            line = line.split("#", 1)[0]

        line = line.strip()
        if not line:
            continue

        if ":" not in line:
            ast.errors.append(ParseError(idx, f"missing ':' in directive: {raw!r}"))
            continue

        name, _, value = line.partition(":")
        name = name.strip().lower()
        value = value.strip()

        if name == "user-agent":
            if current is None or just_saw_rule:
                current = Group(start_line=idx)
                ast.groups.append(current)
                just_saw_rule = False
            current.user_agents.append(value)
            continue

        if name == "sitemap":
            ast.sitemaps.append((idx, value))
            continue

        if name in ("allow", "disallow"):
            if current is None or not current.user_agents:
                ast.errors.append(
                    ParseError(idx, f"{name.capitalize()} before any User-agent")
                )
                continue
            # An empty Disallow means "allow everything" per RFC 9309.
            current.rules.append(Rule(kind=name, path=value, line_no=idx))  # type: ignore[arg-type]
            just_saw_rule = True
            continue

        if name == "crawl-delay":
            if current is None or not current.user_agents:
                ast.errors.append(
                    ParseError(idx, "Crawl-delay before any User-agent")
                )
                continue
            try:
                current.crawl_delay = float(value)
            except ValueError:
                ast.errors.append(
                    ParseError(idx, f"invalid Crawl-delay value: {value!r}")
                )
            just_saw_rule = True
            continue

        if name == "host":
            if current is None or not current.user_agents:
                ast.errors.append(ParseError(idx, "Host before any User-agent"))
                continue
            current.host = value
            just_saw_rule = True
            continue

        ast.unknown.append(UnknownDirective(line_no=idx, name=name, value=value))

    return ast
