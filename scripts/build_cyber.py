#!/usr/bin/env python3
"""Build the Cyber archive from cyber/days.

Each day is a dated markdown file. This writes the index and one page
per day, then refreshes the sitemap and the Cyber part of llms-full.txt.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAYS = ROOT / "cyber" / "days"
ORIGIN = "https://www.ritchieng.com"
INDEX_TITLE = "Cyber | Ritchie Ng"
INDEX_INTRO = (
    "Daily notes on how defenders spot security failures, "
    "and what an AI agent can actually verify."
)
DATE_FILE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\.md$")
SECTION_ORDER = ("Morning lesson", "Evening lesson")
MAX_BODY_CHARS = 4000
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
BANNED_CHARS = "\u2014\u2013\u2018\u2019\u201c\u201d\u2026\u2192\u2212\u00b7"
BANNED_WORDS = ("notably", "delve", "game-changer", "game changer", "landscape")
BANNED_PHRASES = (
    "why it matters",
    "since_id",
    "next_token",
    "result_count",
    "stopped short",
    "coverage notes",
    "referenced_tweets",
    "saved pages",
)
INLINE = re.compile(
    r"`([^`]+)`"
    r"|\*\*([^*]+)\*\*"
    r"|\*([^*]+)\*"
    r"|\[([^\]]+)\]\(([^)\s]+)\)"
)


def fail(message: str) -> None:
    print(f"cyber: {message}", file=sys.stderr)
    raise SystemExit(1)


def esc(text: str, quote: bool = True) -> str:
    return html.escape(text, quote=quote)


def check_prose(label: str, text: str) -> None:
    for char in BANNED_CHARS:
        if char in text:
            fail(f"{label} contains a banned punctuation character {char!r}")
    lowered = text.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lowered:
            fail(f"{label} contains {phrase!r}")
    for word in BANNED_WORDS:
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            fail(f"{label} contains {word!r}")


def parse_front_matter(path: Path) -> tuple[dict[str, str], str]:
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not raw.startswith("---\n"):
        fail(f"{path.name} must start with front matter")
    end = raw.find("\n---\n", 4)
    if end == -1:
        fail(f"{path.name} front matter is not closed")
    meta: dict[str, str] = {}
    for line in raw[4:end].splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            fail(f"{path.name} has a front-matter line without a colon: {line}")
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    allowed = {"title", "date", "teaser"}
    extra = sorted(set(meta) - allowed)
    if extra:
        fail(f"{path.name} has unexpected front matter: {', '.join(extra)}")
    body = raw[end + 5 :].strip()
    return meta, body


def parse_sections(body: str) -> list[tuple[str, str]]:
    """Return (heading, markdown) pairs. Either lesson may be absent."""
    text = body.strip()
    if not text:
        return []
    if not text.startswith("## "):
        fail("day body must start with a section heading")
    found: list[tuple[str, str]] = []
    for part in re.split(r"(?m)^## ", text)[1:]:
        name, _, rest = part.partition("\n")
        name = name.strip()
        if name not in SECTION_ORDER:
            fail(f"unknown section {name!r}")
        if not rest.strip():
            fail(f"{name} is empty")
        found.append((name, rest.strip()))
    indexes = [SECTION_ORDER.index(name) for name, _ in found]
    if indexes != sorted(indexes) or len(indexes) != len(set(indexes)):
        fail("sections must be Morning lesson, then Evening lesson, with no repeats")
    return found


def safe_href(url: str) -> str:
    if url.startswith("/") or url.startswith("#") or url.startswith("mailto:"):
        return url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return url
    fail(f"link target is not allowed: {url}")
    return url


def external(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    return parsed.netloc.lower() not in {"www.ritchieng.com", "ritchieng.com"}


def inline_plain(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return next(group for group in match.groups() if group is not None)

    return INLINE.sub(repl, text)


def inline_html(text: str) -> str:
    if "![" in text:
        fail("images are not published on Cyber pages")
    parts: list[str] = []
    cursor = 0
    for match in INLINE.finditer(text):
        parts.append(esc(text[cursor : match.start()], quote=False))
        code, bold, emphasis, label, href = match.groups()
        if code is not None:
            parts.append(f"<code>{esc(code, quote=False)}</code>")
        elif bold is not None:
            parts.append(f"<strong>{esc(bold, quote=False)}</strong>")
        elif emphasis is not None:
            parts.append(f"<em>{esc(emphasis, quote=False)}</em>")
        else:
            target = safe_href(href)
            quoted = esc(target)
            body = esc(label, quote=False)
            if external(target):
                parts.append(
                    f'<a href="{quoted}" target="_blank" rel="noopener noreferrer">{body}</a>'
                )
            else:
                parts.append(f'<a href="{quoted}">{body}</a>')
        cursor = match.end()
    parts.append(esc(text[cursor:], quote=False))
    return "".join(parts)


FLOW_FENCE = "```flow"
FLOW_END = "```"


def parse_flow(lines: list[str], index: int) -> tuple[list[tuple[str, str]], int]:
    index += 1
    steps: list[tuple[str, str]] = []
    while index < len(lines) and lines[index].strip() != FLOW_END:
        step = lines[index].strip()
        index += 1
        if not step:
            continue
        if step.startswith("```"):
            fail("a flow step cannot open another fence")
        if "|" not in step:
            fail("a flow step needs Who | What")
        who, what = (part.strip() for part in step.split("|", 1))
        if not who or not what:
            fail("a flow step needs Who | What")
        steps.append((who, what))
    if index >= len(lines) or lines[index].strip() != FLOW_END:
        fail("a flow block is not closed")
    if not 2 <= len(steps) <= 6:
        fail(f"a flow needs 2 to 6 steps, got {len(steps)}")
    return steps, index + 1


def parse_blocks(markdown: str) -> list[tuple]:
    if "![" in markdown:
        fail("images are not published on Cyber pages")
    lines = markdown.splitlines()
    blocks: list[tuple] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue
        if stripped == FLOW_FENCE:
            steps, index = parse_flow(lines, index)
            blocks.append(("flow", steps))
            continue
        if stripped.startswith("```"):
            fail(f"unknown fence {stripped}")
        if line.startswith("## "):
            fail("a section cannot contain another ## heading")
        if line.startswith("### "):
            blocks.append(("h3", line[4:].strip()))
            index += 1
            continue
        if line.startswith("- "):
            items = []
            while index < len(lines) and lines[index].startswith("- "):
                items.append(lines[index][2:].strip())
                index += 1
            blocks.append(("ul", items))
            continue
        if re.match(r"\d+\. ", line):
            items = []
            while index < len(lines) and re.match(r"\d+\. ", lines[index]):
                items.append(re.sub(r"^\d+\. ", "", lines[index]).strip())
                index += 1
            blocks.append(("ol", items))
            continue
        paragraph = [stripped]
        index += 1
        while index < len(lines) and lines[index].strip() and not lines[index].startswith(
            ("- ", "### ", "## ")
        ) and not re.match(r"\d+\. ", lines[index]) and not lines[index].strip().startswith("```"):
            paragraph.append(lines[index].strip())
            index += 1
        blocks.append(("p", " ".join(paragraph)))
    if not blocks:
        fail("a section has no text")
    return blocks


def blocks_html(blocks: list[tuple]) -> str:
    chunks: list[str] = []
    for kind, value in blocks:
        if kind == "h3":
            chunks.append(f"          <h3>{inline_html(value)}</h3>")
        elif kind == "p":
            chunks.append(f"          <p>{inline_html(value)}</p>")
        elif kind == "ul":
            items = "\n".join(f"            <li>{inline_html(item)}</li>" for item in value)
            chunks.append(f"          <ul>\n{items}\n          </ul>")
        elif kind == "flow":
            rows = []
            last = len(value) - 1
            for step, (who, what) in enumerate(value):
                marker = ' class="is-stop"' if step == last else ""
                rows.append(
                    f"            <li{marker}>\n"
                    f'              <span class="cyber-flow-who">{inline_html(who)}</span>\n'
                    f'              <span class="cyber-flow-what">{inline_html(what)}</span>\n'
                    "            </li>"
                )
            chunks.append(
                '          <ol class="cyber-flow">\n' + "\n".join(rows) + "\n          </ol>"
            )
        else:
            items = "\n".join(f"            <li>{inline_html(item)}</li>" for item in value)
            chunks.append(f"          <ol>\n{items}\n          </ol>")
    return "\n".join(chunks)


def blocks_plain(blocks: list[tuple]) -> list[str]:
    lines: list[str] = []
    for kind, value in blocks:
        if kind in {"h3", "p"}:
            lines.append(inline_plain(value))
        elif kind == "flow":
            lines.extend(f"{inline_plain(who)}. {inline_plain(what)}" for who, what in value)
        else:
            lines.extend(inline_plain(item) for item in value)
    return lines


def long_date(iso: str) -> str:
    year, month, day = iso.split("-")
    return f"{int(day)} {MONTHS[int(month) - 1]} {year}"


def check_body_size(name: str, body: str) -> None:
    if len(body) > MAX_BODY_CHARS:
        fail(f"{name} body must be at most {MAX_BODY_CHARS} characters (got {len(body)})")


def load_days(folder: Path | None = None) -> list[dict]:
    folder = DAYS if folder is None else folder
    if not folder.is_dir():
        fail("missing cyber/days/")
    found = []
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):
            continue
        match = DATE_FILE.match(path.name)
        if not match or not path.is_file():
            fail(f"unexpected file in cyber/days: {path.name}")
        meta, body = parse_front_matter(path)
        for key in ("title", "date", "teaser"):
            if not meta.get(key):
                fail(f"{path.name} is missing {key}")
        if meta["date"] != path.stem:
            fail(f"{path.name} date is {meta['date']}, expected {path.stem}")
        try:
            dt.date.fromisoformat(meta["date"])
        except ValueError:
            fail(f"{path.name} date is not a calendar date")
        teaser = meta["teaser"]
        if not 50 <= len(teaser) <= 160:
            fail(f"{path.name} teaser must be 50 to 160 characters (got {len(teaser)})")
        if re.search(r"\bcounts?\b", teaser.lower()):
            fail(f"{path.name} teaser must not contain a count")
        check_body_size(path.name, body)
        sections = parse_sections(body)
        rendered = []
        prose = [meta["title"], teaser]
        for name, markdown in sections:
            blocks = parse_blocks(markdown)
            blocks_html(blocks)
            rendered.append((name, blocks))
            prose.append(name)
            prose.extend(blocks_plain(blocks))
        check_prose(path.name, "\n".join(prose))
        found.append(
            {
                "date": meta["date"],
                "title": meta["title"],
                "teaser": teaser,
                "sections": rendered,
            }
        )
    found.sort(key=lambda item: item["date"], reverse=True)
    return found


def nav(current: str | None) -> str:
    def link(href: str, label: str, key: str) -> str:
        if current == key:
            return f'<a href="{href}" aria-current="page">{label}</a>'
        return f'<a href="{href}">{label}</a>'

    return (
        '    <nav class="menu" aria-label="Pages">\n'
        '      <div class="bash-line">\n'
        '        <span class="prompt">ritchie@ai</span>:<span class="command">~</span>$ ls\n'
        "      </div>\n"
        '      <div class="output-text">\n'
        f'        {link("/", "/home", "home")}\n'
        f'        {link("/about/", "/about", "about")}\n'
        f'        {link("/insights/", "/insights", "insights")}\n'
        f'        {link("/cyber/", "/cyber", "cyber")}\n'
        "      </div>\n"
        "    </nav>"
    )


def page(title: str, description: str, canonical: str, current: str | None, main: str, graph: dict) -> str:
    payload = json.dumps(graph, ensure_ascii=False, indent=2).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">
  <meta name="author" content="Ritchie Ng">
  <meta name="theme-color" content="#101216">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
  <meta name="tdm-reservation" content="0">
  <meta property="og:site_name" content="Ritchie Ng">
  <meta property="og:locale" content="en_US">
  <link rel="me" href="https://github.com/ritchieng">
  <link rel="me" href="https://www.linkedin.com/in/ritchieng">
  <link rel="me" href="https://scholar.google.com/citations?user=-EJMOpYAAAAJ&amp;hl=en">
  <link rel="describedby" href="/llms.txt" type="text/markdown">
  <link rel="alternate" href="/llms-full.txt" type="text/markdown" title="Complete site text">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{esc(canonical)}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="preload" href="/fonts/fira-code-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/fonts/deck/IBMPlexSans-Regular.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/fonts/deck/IBMPlexMono-Regular.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="/css/styles.css">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'self'; form-action 'none'; object-src 'none'">
<script type="application/ld+json">
{payload}
</script>
</head>
<body>
  <canvas class="field" width="1" height="1" aria-hidden="true"></canvas>
  <a class="skip-link" href="#main">Skip to content</a>
  <div class="container">
{nav(current)}

    <main id="main" tabindex="-1">
{main}
    </main>
  </div>
  <script src="/js/field.js" defer></script>
</body>
</html>
"""


def render_index(days: list[dict]) -> tuple[str, list[str]]:
    days = sorted(days, key=lambda item: item["date"], reverse=True)
    plain = ["Cyber", INDEX_INTRO]
    items = []
    for day in days:
        plain.extend((day["date"], day["title"], day["teaser"]))
        items.append(
            "          <li>\n"
            f'            <a href="/cyber/{day["date"]}/">'
            f'<time datetime="{day["date"]}">{esc(day["date"], quote=False)}</time> '
            f'<span class="cyber-title">{esc(day["title"], quote=False)}</span></a>\n'
            f'            <p>{esc(day["teaser"], quote=False)}</p>\n'
            "          </li>"
        )
    listing = ""
    if items:
        listing = "\n        <ul class=\"digest-list cyber-days\">\n" + "\n".join(items) + "\n        </ul>"
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/cyber</span>$ ls -t
      </div>
      <div class="bash-output output-text">
        <div class="cyber-sheet">
          <h1 class="visually-hidden">Cyber</h1>{listing}
        </div>
      </div>
    </div>
    <div class="bash-line">
      <span class="prompt">ritchie@ai</span>:<span class="command">~/cyber</span>$ <span class="cursor" aria-hidden="true">|</span>
    </div>"""
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{ORIGIN}/cyber/#page",
                "url": f"{ORIGIN}/cyber/",
                "name": INDEX_TITLE,
                "description": INDEX_INTRO,
                "inLanguage": "en",
                "isPartOf": {"@id": f"{ORIGIN}/#website"},
                "about": {"@id": f"{ORIGIN}/#ritchie"},
                "mainEntity": {
                    "@type": "ItemList",
                    "itemListOrder": "https://schema.org/ItemListOrderDescending",
                    "numberOfItems": len(days),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": index,
                            "url": f"{ORIGIN}/cyber/{day['date']}/",
                            "name": day["title"],
                        }
                        for index, day in enumerate(days, 1)
                    ],
                },
            }
        ],
    }
    return page(INDEX_TITLE, INDEX_INTRO, f"{ORIGIN}/cyber/", "cyber", main, graph), plain


def render_day(day: dict) -> tuple[str, list[str]]:
    plain = [day["title"], long_date(day["date"])]
    sections = []
    for name, blocks in day["sections"]:
        plain.append(name)
        plain.extend(blocks_plain(blocks))
        sections.append(
            "        <section>\n"
            f"          <h2>{esc(name, quote=False)}</h2>\n"
            f"{blocks_html(blocks)}\n"
            "        </section>"
        )
    body = "\n".join(sections)
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/cyber</span>$ cat {day["date"]}.md
      </div>
      <div class="bash-output output-text">
        <article class="cyber-sheet">
          <h1>{esc(day["title"], quote=False)}</h1>
          <p class="cyber-kicker"><time datetime="{day["date"]}">{esc(long_date(day["date"]), quote=False)}</time></p>
{body}
        </article>
      </div>
    </div>
    <div class="bash-line">
      <span class="prompt">ritchie@ai</span>:<span class="command">~/cyber</span>$ <span class="cursor" aria-hidden="true">|</span>
    </div>"""
    url = f"{ORIGIN}/cyber/{day['date']}/"
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "@id": url + "#post",
                "headline": day["title"],
                "description": day["teaser"],
                "datePublished": day["date"],
                "inLanguage": "en",
                "url": url,
                "mainEntityOfPage": url,
                "author": {"@id": f"{ORIGIN}/#ritchie"},
                "publisher": {"@id": f"{ORIGIN}/#ritchie"},
                "isPartOf": {"@id": f"{ORIGIN}/#website"},
            }
        ],
    }
    return (
        page(f"{day['title']} | Ritchie Ng", day["teaser"], url, None, main, graph),
        plain,
    )


def clear_generated() -> None:
    public = ROOT / "cyber"
    public.mkdir(exist_ok=True)
    index = public / "index.html"
    if index.exists():
        index.unlink()
    for child in public.iterdir():
        if child.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", child.name):
            shutil.rmtree(child)


def insight_dates() -> list[str]:
    folder = ROOT / "insights" / "digests"
    if not folder.is_dir():
        return []
    return sorted(path.stem for path in folder.glob("????-??-??.md"))


def write_sitemap(days: list[dict]) -> None:
    locs = [f"{ORIGIN}/", f"{ORIGIN}/about/", f"{ORIGIN}/insights/"]
    locs.extend(f"{ORIGIN}/insights/{date}/" for date in insight_dates())
    locs.append(f"{ORIGIN}/cyber/")
    locs.extend(f"{ORIGIN}/cyber/{day['date']}/" for day in reversed(days))
    urls = "\n".join(f"  <url>\n    <loc>{loc}</loc>\n  </url>" for loc in locs)
    text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n"
    )
    (ROOT / "sitemap.xml").write_text(text, encoding="utf-8")


def write_llms_full(index_plain: list[str], days: list[dict], pages: list[list[str]]) -> None:
    path = ROOT / "llms-full.txt"
    existing = path.read_text(encoding="utf-8")
    if "I'm Ritchie Ng" not in existing or "About Ritchie Ng" not in existing:
        fail("llms-full.txt is missing the home or about copy")
    if "\n# Insights\n" not in existing:
        fail("llms-full.txt is missing the Insights section")
    base = existing.split("\n# Cyber\n", 1)[0].rstrip() + "\n"
    chunks = ["# Cyber", "", f"{ORIGIN}/cyber/", ""]
    chunks.extend(index_plain)
    chunks.append("")
    for day, blocks in zip(days, pages):
        chunks.append(f"# {day['title']}")
        chunks.append("")
        chunks.append(f"{ORIGIN}/cyber/{day['date']}/")
        chunks.append("")
        chunks.extend(blocks)
        chunks.append("")
    path.write_text(base + "\n" + "\n".join(chunks).rstrip() + "\n", encoding="utf-8")


def main() -> None:
    if not 50 <= len(INDEX_INTRO) <= 160:
        fail(f"index intro length {len(INDEX_INTRO)}")
    days = load_days()
    clear_generated()
    index_html, index_plain = render_index(days)
    (ROOT / "cyber" / "index.html").write_text(index_html, encoding="utf-8")
    page_plain: list[list[str]] = []
    for day in days:
        target = ROOT / "cyber" / day["date"]
        target.mkdir(parents=True)
        html_page, plain = render_day(day)
        (target / "index.html").write_text(html_page, encoding="utf-8")
        page_plain.append(plain)
    write_sitemap(days)
    write_llms_full(index_plain, days, page_plain)


if __name__ == "__main__":
    main()
