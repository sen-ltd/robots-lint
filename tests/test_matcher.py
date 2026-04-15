"""RFC 9309 matcher tests.

These are the core correctness tests for robots-lint. Many cases are lifted
from RFC 9309 section 2.2.2 and from Google's robots.txt documentation.
"""

from robots_lint.matcher import decide
from robots_lint.parser import parse


def _ast(text: str):
    return parse(text)


def test_default_allow_when_no_group_matches_and_no_star():
    ast = _ast("User-agent: Googlebot\nDisallow: /\n")
    d = decide(ast, "Bingbot", "/x")
    assert d.allowed is True
    assert d.rule is None


def test_star_group_is_fallback_for_unknown_ua():
    ast = _ast("User-agent: *\nDisallow: /private/\n")
    d = decide(ast, "RandomCrawler", "/private/a")
    assert d.allowed is False


def test_specific_ua_beats_star():
    ast = _ast(
        "User-agent: *\n"
        "Disallow: /\n"
        "\n"
        "User-agent: Googlebot\n"
        "Allow: /\n"
    )
    d = decide(ast, "Googlebot", "/anything")
    assert d.allowed is True


def test_longer_user_agent_prefix_wins():
    ast = _ast(
        "User-agent: Google\n"
        "Disallow: /\n"
        "\n"
        "User-agent: Googlebot\n"
        "Allow: /\n"
    )
    d = decide(ast, "Googlebot", "/anything")
    assert d.allowed is True


def test_longest_match_allow_wins_over_shorter_disallow():
    # RFC 9309: longest-match wins, regardless of source order.
    ast = _ast(
        "User-agent: *\n"
        "Disallow: /wiki/\n"
        "Allow: /wiki/public/\n"
    )
    d = decide(ast, "Googlebot", "/wiki/public/page")
    assert d.allowed is True
    assert d.rule is not None
    assert d.rule.path == "/wiki/public/"


def test_longest_match_disallow_wins_over_shorter_allow():
    ast = _ast(
        "User-agent: *\n"
        "Allow: /wiki/\n"
        "Disallow: /wiki/secret/\n"
    )
    d = decide(ast, "Googlebot", "/wiki/secret/x")
    assert d.allowed is False


def test_equivalent_length_allow_wins_tie():
    # RFC 9309 section 2.2.2: "If an Allow and Disallow rule is equivalent,
    # the Allow SHOULD be used."
    ast = _ast(
        "User-agent: *\n"
        "Disallow: /page\n"
        "Allow: /page\n"
    )
    d = decide(ast, "Googlebot", "/page")
    assert d.allowed is True


def test_wildcard_in_path_is_expanded():
    ast = _ast(
        "User-agent: *\n"
        "Disallow: /*.pdf\n"
    )
    d = decide(ast, "Googlebot", "/docs/file.pdf")
    assert d.allowed is False


def test_dollar_anchor_only_matches_end():
    ast = _ast(
        "User-agent: *\n"
        "Disallow: /\n"
        "Allow: /*.html$\n"
    )
    d1 = decide(ast, "Googlebot", "/index.html")
    assert d1.allowed is True
    # HTML in middle of path with extra segment shouldn't be allowed.
    d2 = decide(ast, "Googlebot", "/index.html?q=1")
    assert d2.allowed is False


def test_empty_disallow_means_allow_everything():
    ast = _ast("User-agent: *\nDisallow:\n")
    d = decide(ast, "Googlebot", "/any/path")
    assert d.allowed is True


def test_no_rule_matches_defaults_to_allow():
    ast = _ast("User-agent: *\nDisallow: /secret/\n")
    d = decide(ast, "Googlebot", "/open/")
    assert d.allowed is True
    assert d.rule is None


def test_absolute_url_and_path_give_same_result():
    ast = _ast("User-agent: *\nDisallow: /admin/\n")
    d1 = decide(ast, "Googlebot", "/admin/x")
    d2 = decide(ast, "Googlebot", "http://example.com/admin/x")
    assert d1.allowed == d2.allowed is False


def test_case_insensitive_user_agent_match():
    ast = _ast("User-agent: Googlebot\nDisallow: /x\n")
    d = decide(ast, "GOOGLEBOT", "/x")
    assert d.allowed is False


def test_user_agent_with_version_suffix_is_tokenised():
    # RFC 9309: compare the product token before the first slash.
    ast = _ast("User-agent: Googlebot\nDisallow: /x\n")
    d = decide(ast, "Googlebot/2.1 (+http://www.google.com/bot.html)", "/x")
    assert d.allowed is False
