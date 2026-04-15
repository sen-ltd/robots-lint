from robots_lint.linter import lint
from robots_lint.parser import parse


def _codes(findings):
    return {f.code for f in findings}


def test_wildcard_in_user_agent_is_flagged():
    ast = parse("User-agent: *bot\nDisallow: /\n")
    codes = _codes(lint(ast))
    assert "wildcard-ua" in codes


def test_plain_star_user_agent_is_not_flagged():
    ast = parse("User-agent: *\nDisallow: /\n")
    codes = _codes(lint(ast))
    assert "wildcard-ua" not in codes


def test_missing_trailing_slash_is_warning():
    ast = parse("User-agent: *\nDisallow: /admin\n")
    codes = _codes(lint(ast))
    assert "missing-trailing-slash" in codes


def test_file_like_path_not_flagged_for_trailing_slash():
    ast = parse("User-agent: *\nDisallow: /robots.txt\n")
    codes = _codes(lint(ast))
    assert "missing-trailing-slash" not in codes


def test_crawl_delay_is_info():
    ast = parse("User-agent: *\nDisallow: /\nCrawl-delay: 5\n")
    findings = lint(ast)
    crawl = [f for f in findings if f.code == "crawl-delay"]
    assert len(crawl) == 1
    assert crawl[0].severity == "info"


def test_host_directive_is_info():
    ast = parse("User-agent: *\nDisallow: /\nHost: example.com\n")
    codes = _codes(lint(ast))
    assert "host-directive" in codes


def test_unknown_directive_is_warning():
    ast = parse("User-agent: *\nDisallow: /\nRequestRate: 1/10s\n")
    findings = lint(ast)
    unk = [f for f in findings if f.code == "unknown-directive"]
    assert len(unk) == 1
    assert unk[0].severity == "warning"


def test_overlap_conflict_is_warning():
    ast = parse("User-agent: *\nDisallow: /x\nAllow: /x\n")
    codes = _codes(lint(ast))
    assert "overlap" in codes


def test_bom_is_warning():
    ast = parse("\ufeffUser-agent: *\nDisallow: /\n")
    codes = _codes(lint(ast))
    assert "bom" in codes


def test_parse_error_becomes_error_finding():
    ast = parse("User-agent *\nDisallow: /\n")
    findings = lint(ast)
    errs = [f for f in findings if f.severity == "error"]
    assert len(errs) >= 1
