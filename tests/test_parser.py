from robots_lint.parser import parse


def test_empty_input_yields_empty_ast():
    ast = parse("")
    assert ast.groups == []
    assert ast.sitemaps == []
    assert ast.errors == []


def test_basic_group_is_captured():
    ast = parse("User-agent: Googlebot\nDisallow: /admin/\n")
    assert len(ast.groups) == 1
    g = ast.groups[0]
    assert g.user_agents == ["Googlebot"]
    assert len(g.rules) == 1
    assert g.rules[0].kind == "disallow"
    assert g.rules[0].path == "/admin/"
    assert g.rules[0].line_no == 2


def test_mixed_case_directive_names():
    ast = parse("USER-AGENT: *\nDISALLOW: /x\nAllow: /x/y\n")
    assert len(ast.groups) == 1
    g = ast.groups[0]
    assert g.user_agents == ["*"]
    assert {r.kind for r in g.rules} == {"allow", "disallow"}


def test_crlf_line_endings():
    ast = parse("User-agent: *\r\nDisallow: /a\r\n")
    assert len(ast.groups) == 1
    assert ast.groups[0].rules[0].path == "/a"


def test_bom_is_stripped_and_flagged():
    ast = parse("\ufeffUser-agent: *\nDisallow: /\n")
    assert ast.had_bom is True
    assert len(ast.groups) == 1


def test_multiple_user_agents_in_one_group():
    ast = parse("User-agent: A\nUser-agent: B\nDisallow: /x\n")
    assert len(ast.groups) == 1
    assert ast.groups[0].user_agents == ["A", "B"]


def test_separate_groups_by_new_user_agent_after_rules():
    ast = parse(
        "User-agent: A\n"
        "Disallow: /a\n"
        "User-agent: B\n"
        "Disallow: /b\n"
    )
    assert len(ast.groups) == 2
    assert ast.groups[0].user_agents == ["A"]
    assert ast.groups[1].user_agents == ["B"]


def test_sitemap_is_global_not_in_group():
    ast = parse("Sitemap: https://x/s.xml\nUser-agent: *\nDisallow: /\n")
    assert ast.sitemaps == [(1, "https://x/s.xml")]
    assert len(ast.groups) == 1


def test_unknown_directive_is_recorded():
    ast = parse("User-agent: *\nDisallow: /\nRequestRate: 1/10s\n")
    assert len(ast.unknown) == 1
    assert ast.unknown[0].name == "requestrate"


def test_crawl_delay_parsed():
    ast = parse("User-agent: *\nDisallow: /\nCrawl-delay: 10\n")
    assert ast.groups[0].crawl_delay == 10.0


def test_host_directive_parsed():
    ast = parse("User-agent: *\nDisallow: /\nHost: example.com\n")
    assert ast.groups[0].host == "example.com"


def test_inline_comment_is_stripped():
    ast = parse("User-agent: * # global\nDisallow: /x # admin\n")
    assert ast.groups[0].user_agents == ["*"]
    assert ast.groups[0].rules[0].path == "/x"


def test_missing_colon_is_parse_error():
    ast = parse("User-agent *\nDisallow: /\n")
    assert len(ast.errors) >= 1
    assert ast.errors[0].line_no == 1
