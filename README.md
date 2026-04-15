# robots-lint

A `robots.txt` linter and **RFC 9309** tester — catches the edge cases nobody lints before they show up in Google Search Console a week later, and flags where Python's stdlib `urllib.robotparser` **disagrees with the spec**.

![screenshot](assets/screenshot.png)

## Why

`robots.txt` looks simple. Then you hit wildcard user-agents, the `$` end-of-path anchor, conflicting Allow/Disallow pairs, missing trailing slashes, a BOM, CRLF line endings, mixed-case directives, and a `Crawl-delay` that half the crawlers ignore. The canonical reference is [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html), but most people discover their mistakes only after a production page has been deindexed for days.

`robots-lint` is a pre-deploy linter for `robots.txt`, plus an interactive tester:

- `robots-lint robots.txt` — lint a local file
- `robots-lint https://example.com/robots.txt` — fetch and lint a live URL
- `robots-lint robots.txt --test Googlebot /admin/secret` — ask "can this UA fetch this URL?" under RFC 9309
- `robots-lint robots.txt --compare-parsers Googlebot /admin/public/page` — run the same question through **both** our RFC 9309 matcher **and** Python's `urllib.robotparser`, and flag any disagreement

The `--compare-parsers` mode is the educational payload. Python's stdlib parser is **order-sensitive** (first-match-wins within a group), while RFC 9309 requires **longest-match-wins** with Allow breaking ties. That means any `robots.txt` where a broad `Disallow` precedes a more-specific `Allow` can give you different answers depending on which crawler's parser you ask.

## Install

```sh
pip install robots-lint   # once published
# or for local dev:
pip install -e ".[dev]"
```

Or use the Docker image:

```sh
docker build -t robots-lint .
docker run --rm -v "$(pwd):/work" robots-lint robots.txt
```

## CLI

```
robots-lint <source> [options]

positional:
  source                file path or http(s):// URL

options:
  --format {human,json,github}   output format (default: human)
  --fail-on {error,warning,info} minimum severity that causes a non-zero exit
                                 (default: warning)
  --test [UA] URL                test a single URL fetch against RFC 9309
  --compare-parsers [UA] URL     run UA/URL through both matchers and report
                                 disagreement
```

Exit codes:

| code | meaning                                                   |
|------|-----------------------------------------------------------|
| 0    | clean (no findings at or above `--fail-on` severity)      |
| 1    | findings at or above threshold, or `--test` says disallowed, or `--compare-parsers` disagrees |
| 2    | config / IO error (bad arguments, unreadable file, HTTP failure) |

## Lint rules

| code                     | severity | what it catches                                                                 |
|--------------------------|----------|----------------------------------------------------------------------------------|
| `parse`                  | error    | directive without `:`, `Allow`/`Disallow` before any `User-agent`, bad values    |
| `empty-ua`               | error    | `User-agent:` line with no value                                                 |
| `bom`                    | warning  | UTF-8 BOM at file start                                                          |
| `wildcard-ua`            | warning  | wildcard inside a `User-agent` line other than bare `*` (e.g. `*bot`)            |
| `missing-trailing-slash` | warning  | `Disallow: /admin` where `/admin/` is probably what you meant                    |
| `overlap`                | warning  | same path listed as both `Allow` and `Disallow` within one group                 |
| `unknown-directive`      | warning  | directive not in RFC 9309 (e.g. `RequestRate`, `Visit-time`)                     |
| `crawl-delay`            | info     | `Crawl-delay` is not RFC 9309 and not all crawlers honor it                      |
| `host-directive`         | info     | `Host:` is Yandex-only and deprecated                                            |

## RFC 9309 matcher

The matcher in [`src/robots_lint/matcher.py`](src/robots_lint/matcher.py) implements RFC 9309 §2.2.1 (user-agent token selection) and §2.2.2 (longest-match with Allow breaking ties) in about 120 lines of pure Python. It's a pure function:

```python
from robots_lint.parser import parse
from robots_lint.matcher import decide

ast = parse(open("robots.txt").read())
d = decide(ast, "Googlebot", "/admin/public/page")
print(d.allowed, d.rule.path, d.rule.line_no)
```

## Try it in 30 seconds

```sh
docker build -t robots-lint .
# lint a fixture:
docker run --rm -v "$(pwd)/tests/fixtures:/work" robots-lint sample.robots.txt
# test a fetch decision:
docker run --rm -v "$(pwd)/tests/fixtures:/work" robots-lint sample.robots.txt \
  --fail-on error --test Googlebot /private/public/page
# watch Python's stdlib disagree with the spec:
docker run --rm -v "$(pwd)/tests/fixtures:/work" robots-lint sample.robots.txt \
  --fail-on error --compare-parsers Googlebot /private/public/page
```

## Run the tests

```sh
pytest -q
# or inside Docker:
docker run --rm --entrypoint pytest robots-lint -q
```

## License

MIT © 2026 SEN 合同会社

<!-- sen-publish:links -->
## Links

- 📝 dev.to: https://dev.to/sendotltd/pythons-urllibrobotparser-is-subtly-wrong-and-why-that-matters-for-seo-41kn
<!-- /sen-publish:links -->
