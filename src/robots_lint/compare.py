"""Compare our RFC 9309 matcher against Python's stdlib urllib.robotparser.

The disagreement is the whole point: Python's stdlib parser is order-sensitive
(first-match-wins within a group) while RFC 9309 requires longest-match-wins
with Allow breaking ties. For any robots.txt where the Disallow is declared
before a more-specific Allow, the two parsers can disagree.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from urllib.robotparser import RobotFileParser

from robots_lint.matcher import Decision, decide
from robots_lint.parser import RobotsAST


@dataclass
class Comparison:
    rfc9309: Decision
    stdlib_allowed: bool
    agree: bool


def _stdlib_decide(robots_text: str, user_agent: str, url: str) -> bool:
    rp = RobotFileParser()
    rp.parse(robots_text.splitlines())
    # urllib.robotparser needs an absolute URL; synthesize one if we got a path.
    if not url.startswith(("http://", "https://")):
        url = "http://example.invalid" + (url if url.startswith("/") else "/" + url)
    return rp.can_fetch(user_agent, url)


def compare(
    ast: RobotsAST, robots_text: str, user_agent: str, url: str
) -> Comparison:
    rfc = decide(ast, user_agent, url)
    stdlib_allowed = _stdlib_decide(robots_text, user_agent, url)
    return Comparison(
        rfc9309=rfc,
        stdlib_allowed=stdlib_allowed,
        agree=(rfc.allowed == stdlib_allowed),
    )
