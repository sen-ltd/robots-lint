"""RFC 9309 longest-match matcher.

Pure function: (RobotsAST, user_agent, url) -> Decision.

Implements RFC 9309 section 2.2.2 ("The Allow and Disallow Lines"):

  The most specific match found MUST be used. The most specific match is
  the match that has the most octets. If an "allow" and "disallow" rule
  is equivalent, the "allow" SHOULD be used.

Plus section 2.2.1 (user-agent matching):

  The user-agent line is case-insensitive. The identifier MUST follow the
  rules in Section 2.2.1 of [RFC 9309]. The crawler MUST use the group
  with the most specific user-agent token. If no group matches, the
  crawler MUST obey the group with a user-agent of "*".

Pattern matching (section 2.2.3):
  '*' designates 0 or more instances of any character.
  '$' designates the end of the match pattern.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlsplit

from robots_lint.parser import Group, RobotsAST, Rule


@dataclass
class Decision:
    allowed: bool
    rule: Optional[Rule]  # the winning rule, or None if no rule matched
    group: Optional[Group]  # which group was selected
    reason: str


def _url_path(url: str) -> str:
    if url.startswith("/"):
        # already a path
        path = url
    else:
        parts = urlsplit(url)
        path = parts.path or "/"
        if parts.query:
            path = f"{path}?{parts.query}"
    if not path.startswith("/"):
        path = "/" + path
    return path


def _select_group(ast: RobotsAST, user_agent: str) -> Optional[Group]:
    """Pick the most specific group matching `user_agent`.

    RFC 9309 section 2.2.1: compare the token before any '/' (case-insensitive)
    and select the longest matching product token. Fall back to '*' group.
    """
    ua_token = user_agent.split("/", 1)[0].strip().lower()
    best: Optional[Group] = None
    best_len = -1
    star_group: Optional[Group] = None

    for group in ast.groups:
        for ua in group.user_agents:
            ua_l = ua.strip().lower()
            if ua_l == "*":
                if star_group is None:
                    star_group = group
                continue
            # substring/prefix match of product token
            if ua_token == ua_l or ua_token.startswith(ua_l):
                if len(ua_l) > best_len:
                    best = group
                    best_len = len(ua_l)

    return best or star_group


def _pattern_to_regex(pattern: str) -> re.Pattern[str]:
    """Translate an RFC 9309 pattern into a regex anchored at the path start."""
    i = 0
    out = ["^"]
    while i < len(pattern):
        ch = pattern[i]
        if ch == "*":
            out.append(".*")
        elif ch == "$" and i == len(pattern) - 1:
            out.append("$")
        else:
            out.append(re.escape(ch))
        i += 1
    return re.compile("".join(out))


def _match_length(rule: Rule, path: str) -> int:
    """Return the length of the match in octets, or -1 if no match.

    For RFC 9309 specificity we use the *pattern length* (number of octets in
    the rule path, excluding the trailing `$` if present), because that is how
    Google's reference implementation resolves ties: the longer, more specific
    rule wins.
    """
    pat = rule.path
    if pat == "":
        # Empty Disallow means "allow everything"; empty Allow has no effect.
        # Return 0 so it participates in matching only as a fallback.
        return 0
    regex = _pattern_to_regex(pat)
    if regex.match(path):
        specificity = len(pat)
        if pat.endswith("$"):
            specificity -= 1  # '$' is not an octet contributing specificity
        return specificity
    return -1


def decide(ast: RobotsAST, user_agent: str, url: str) -> Decision:
    """Return the RFC 9309 longest-match decision for (user_agent, url)."""
    group = _select_group(ast, user_agent)
    path = _url_path(url)

    if group is None:
        return Decision(
            allowed=True,
            rule=None,
            group=None,
            reason="no group matched and no '*' group present — default allow",
        )

    best_rule: Optional[Rule] = None
    best_len = -1
    best_is_allow = False

    for rule in group.rules:
        # An empty Disallow path means "allow everything". We treat it as a
        # zero-length Allow-all: it only wins if nothing else matches.
        if rule.kind == "disallow" and rule.path == "":
            if best_len < 0:
                best_rule = rule
                best_len = 0
                best_is_allow = True  # empty Disallow == allow
            continue

        m = _match_length(rule, path)
        if m < 0:
            continue
        is_allow = rule.kind == "allow"
        if m > best_len:
            best_rule = rule
            best_len = m
            best_is_allow = is_allow
        elif m == best_len and is_allow and not best_is_allow:
            # Allow wins ties per RFC 9309.
            best_rule = rule
            best_is_allow = True

    if best_rule is None:
        return Decision(
            allowed=True,
            rule=None,
            group=group,
            reason="no rule matched in the selected group — default allow",
        )

    verb = "Allow" if best_is_allow else "Disallow"
    reason = (
        f"{verb}: {best_rule.path!r} matched "
        f"(length {best_len}, line {best_rule.line_no})"
    )
    return Decision(
        allowed=best_is_allow,
        rule=best_rule,
        group=group,
        reason=reason,
    )
