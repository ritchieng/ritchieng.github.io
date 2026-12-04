#!/usr/bin/env python3
"""Build the Insights archive from insights/digests.

Each digest is a dated markdown file plus a PDF. This writes the index,
one page per digest, copies the PDF, and refreshes the sitemap and the
insights section of llms-full.txt.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGESTS = ROOT / "insights" / "digests"
ORIGIN = "https://www.ritchieng.com"
INDEX_TITLE = "Insights | Ritchie Ng"
INDEX_DESC = (
    "Weekly notes from Ritchie Ng's X timeline: models, agents, markets, "
    "and what is still ahead."
)
INDEX_INTRO = (
    "Weekly notes from my X timeline. Names, numbers, and links stay as they were posted."
)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DATE_FILE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\.md$")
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
    r"\[([^\]]+)\]\((https://[^)\s]+)\)|\*\*([^*]+)\*\*|(https://[^\s)<]+)"
)


def fail(message: str) -> None:
    print(f"insights: {message}", file=sys.stderr)
    raise SystemExit(1)


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def fmt_date(iso: str) -> str:
    year, month, day = iso.split("-")
    return f"{int(day)} {MONTHS[int(month) - 1]} {year}"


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
    raw = path.read_text(encoding="utf-8")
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
    body = raw[end + 5 :].strip() + "\n"
    return meta, body


def load_digests() -> list[dict]:
    if not DIGESTS.is_dir():
        fail("missing insights/digests/")
    found = []
    for path in sorted(DIGESTS.iterdir()):
        if path.name == "README.md" or path.name.startswith("."):
            continue
        if path.suffix.lower() == ".pdf":
            continue
        match = DATE_FILE.match(path.name)
        if not match or not path.is_file():
            fail(f"unexpected file in insights/digests: {path.name}")
        meta, body = parse_front_matter(path)
        for key in ("title", "date", "window", "teaser"):
            if not meta.get(key):
                fail(f"{path.name} is missing {key}")
        if meta["date"] != path.stem:
            fail(f"{path.name} date is {meta['date']}, expected {path.stem}")
        pdf = path.with_suffix(".pdf")
        if not pdf.is_file():
            fail(f"{path.name} needs {pdf.name} in the same folder")
        teaser = meta["teaser"]
        if not 50 <= len(teaser) <= 160:
            fail(f"{path.name} teaser must be 50 to 160 characters (got {len(teaser)})")
        check_prose(path.name, f"{meta['title']}\n{meta['window']}\n{teaser}\n{body}")
        if re.search(r"(?m)^# ", body):
            fail(f"{path.name} body should start at ## so the page has one title")
        found.append(
            {
                "date": meta["date"],
                "title": meta["title"],
                "window": meta["window"],
                "teaser": teaser,
                "body": body,
                "pdf": pdf,
            }
        )
    if not found:
        fail("no digests in insights/digests/")
    found.sort(key=lambda item: item["date"], reverse=True)
    return found


def inline(text: str, as_html: bool) -> str:
    parts: list[str] = []
    cursor = 0
    for match in INLINE.finditer(text):
        parts.append(esc(text[cursor : match.start()]) if as_html else text[cursor : match.start()])
        if match.group(1) is not None:
            label, url = match.group(1), match.group(2)
            if as_html:
                parts.append(
                    f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'
                )
            else:
                parts.append(label)
        elif match.group(3) is not None:
            label = match.group(3)
            parts.append(f"<strong>{esc(label)}</strong>" if as_html else label)
        else:
            url = match.group(4)
            if as_html:
                parts.append(
                    f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(url)}</a>'
                )
            else:
                parts.append(url)
        cursor = match.end()
    tail = text[cursor:]
    parts.append(esc(tail) if as_html else tail)
    return "".join(parts)


def list_depth(line: str) -> int | None:
    match = re.match(r"^( *)- ", line)
    if not match:
        return None
    indent = len(match.group(1))
    if indent % 2:
        fail(f"list indent must be a multiple of 2: {line}")
    return indent // 2


def render_markdown(body: str, plain: list[str]) -> str:
    lines = body.split("\n")
    html_parts: list[str] = []
    index = 0

    def render_list(start: int) -> int:
        items: list[tuple[int, str]] = []
        while start < len(lines) and lines[start].strip() and list_depth(lines[start]) is not None:
            depth = list_depth(lines[start])
            assert depth is not None
            text = re.sub(r"^ *- ", "", lines[start]).strip()
            items.append((depth, text))
            start += 1
        root: dict = {"children": []}
        stack: list[tuple[int, dict]] = [(-1, root)]
        for depth, text in items:
            node = {"text": text, "children": []}
            while stack[-1][0] >= depth:
                stack.pop()
            stack[-1][1]["children"].append(node)
            stack.append((depth, node))

        def walk(nodes: list[dict]) -> str:
            chunks = ["<ul>"]
            for node in nodes:
                chunks.append(f"<li>{inline(node['text'], True)}")
                plain.append("- " + " ".join(inline(node["text"], False).split()))
                if node["children"]:
                    chunks.append(walk(node["children"]))
                chunks.append("</li>")
            chunks.append("</ul>")
            return "".join(chunks)

        html_parts.append(walk(root["children"]))
        return start

    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            if level not in {2, 3}:
                fail(f"unsupported heading: {line}")
            text = line[level:].strip()
            tag = "h2" if level == 2 else "h3"
            html_parts.append(f"<{tag}>{esc(text)}</{tag}>")
            plain.append(text)
            index += 1
            continue
        if list_depth(line) is not None:
            index = render_list(index)
            continue
        paragraph = [line.strip()]
        index += 1
        while index < len(lines) and lines[index].strip() and not lines[index].startswith("#") and list_depth(lines[index]) is None:
            paragraph.append(lines[index].strip())
            index += 1
        text = " ".join(paragraph)
        html_parts.append(f"<p>{inline(text, True)}</p>")
        plain.append(" ".join(inline(text, False).split()))
    return "\n".join(html_parts)


def field_block() -> str:
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    start = home.index('    <div class="field-note">')
    end = home.index('  <script src="/js/field.js" defer></script>')
    return home[start:end].rstrip() + "\n"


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
{field_block()}  <script src="/js/field.js" defer></script>
</body>
</html>
"""


def card(digest: dict, featured: bool) -> tuple[str, list[str]]:
    href = f"/insights/{digest['date']}/"
    klass = "digest-latest" if featured else "digest-item"
    plain = [
        f"{fmt_date(digest['date'])} {digest['window']}",
        " ".join(digest["teaser"].split()),
    ]
    block = f"""      <article class="{klass}">
        <p class="digest-meta"><span class="digest-date">{esc(fmt_date(digest['date']))}</span> <span>{esc(digest['window'])}</span></p>
        <h2><a href="{href}">{esc(digest['title'])}</a></h2>
        <p>{esc(digest['teaser'])}</p>
      </article>"""
    return block, plain


def render_index(digests: list[dict], plain: list[str]) -> str:
    latest, latest_plain = card(digests[0], True)
    plain.extend(latest_plain)
    older = []
    if len(digests) > 1:
        items = []
        for digest in digests[1:]:
            block, bits = card(digest, False)
            items.append(block)
            plain.extend(bits)
        older_html = "\n".join(items)
        older.append(
            f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ ls -t
      </div>
      <div class="bash-output output-text">
{older_html}
      </div>
    </div>"""
        )
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ cat readme.txt
      </div>
      <div class="bash-output output-text prose">
        <h1>Insights</h1>
        <p>{esc(INDEX_INTRO)}</p>
      </div>
    </div>

    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ cat latest.md
      </div>
      <div class="bash-output output-text">
{latest}
      </div>
    </div>

{chr(10).join(older)}
    <div class="bash-line">
      <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ <span class="cursor" aria-hidden="true">|</span>
    </div>"""
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{ORIGIN}/insights/#page",
                "url": f"{ORIGIN}/insights/",
                "name": INDEX_TITLE,
                "description": INDEX_DESC,
                "inLanguage": "en",
                "isPartOf": {"@id": f"{ORIGIN}/#website"},
                "about": {"@id": f"{ORIGIN}/#ritchie"},
                "mainEntity": {
                    "@type": "ItemList",
                    "itemListOrder": "https://schema.org/ItemListOrderDescending",
                    "numberOfItems": len(digests),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": index,
                            "url": f"{ORIGIN}/insights/{digest['date']}/",
                            "name": digest["title"],
                        }
                        for index, digest in enumerate(digests, 1)
                    ],
                },
            }
        ],
    }
    return page(INDEX_TITLE, INDEX_DESC, f"{ORIGIN}/insights/", "insights", main, graph)


def render_digest(digest: dict, plain: list[str]) -> str:
    body_plain: list[str] = []
    body_html = render_markdown(digest["body"], body_plain)
    kicker = f"All insights {digest['window']}"
    plain.append(kicker)
    plain.extend(body_plain)
    plain.append("Download the slides (PDF)")
    url = f"{ORIGIN}/insights/{digest['date']}/"
    title = f"{digest['title']} | Ritchie Ng"
    pdf = f"/insights/{digest['date']}/slides.pdf"
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ cat {digest['date']}.md
      </div>
      <div class="bash-output output-text prose digest-body">
        <h1>{esc(digest['title'])}</h1>
        <p class="digest-kicker"><a href="/insights/">All insights</a> <span>{esc(digest['window'])}</span></p>
        {body_html}
      </div>
    </div>

    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ open slides.pdf
      </div>
      <div class="bash-output output-text">
        <div class="slides">
          <iframe src="{pdf}" title="{esc('Slides, ' + digest['window'])}"></iframe>
          <p><a href="{pdf}">Download the slides (PDF)</a></p>
        </div>
      </div>
    </div>

    <div class="bash-line">
      <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ <span class="cursor" aria-hidden="true">|</span>
    </div>"""
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "BlogPosting",
                "@id": url + "#post",
                "headline": digest["title"],
                "description": digest["teaser"],
                "datePublished": digest["date"],
                "inLanguage": "en",
                "url": url,
                "mainEntityOfPage": url,
                "author": {"@id": f"{ORIGIN}/#ritchie"},
                "publisher": {"@id": f"{ORIGIN}/#ritchie"},
                "isPartOf": {"@id": f"{ORIGIN}/#website"},
            }
        ],
    }
    return page(title, digest["teaser"], url, None, main, graph)


def clear_generated() -> None:
    public = ROOT / "insights"
    index = public / "index.html"
    if index.exists():
        index.unlink()
    for child in public.iterdir():
        if child.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", child.name):
            shutil.rmtree(child)


def write_sitemap(digests: list[dict]) -> None:
    locs = [f"{ORIGIN}/", f"{ORIGIN}/about/", f"{ORIGIN}/insights/"]
    locs.extend(f"{ORIGIN}/insights/{digest['date']}/" for digest in reversed(digests))
    urls = "\n".join(f"  <url>\n    <loc>{loc}</loc>\n  </url>" for loc in locs)
    text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n"
        "</urlset>\n"
    )
    (ROOT / "sitemap.xml").write_text(text, encoding="utf-8")


def write_llms_full(digests: list[dict], index_plain: list[str], pages: list[list[str]]) -> None:
    path = ROOT / "llms-full.txt"
    existing = path.read_text(encoding="utf-8")
    base = existing.split("\n# Insights\n", 1)[0].rstrip() + "\n"
    if "I'm Ritchie Ng" not in base or "About Ritchie Ng" not in base:
        fail("llms-full.txt is missing the home or about copy")
    chunks = ["# Insights", "", f"{ORIGIN}/insights/", ""]
    chunks.extend(index_plain)
    chunks.append("")
    for digest, blocks in zip(digests, pages):
        chunks.append(f"# {digest['title']}")
        chunks.append("")
        chunks.append(f"{ORIGIN}/insights/{digest['date']}/")
        chunks.append("")
        chunks.append(digest["title"])
        chunks.extend(blocks)
        chunks.append("")
    path.write_text(base + "\n" + "\n".join(chunks).rstrip() + "\n", encoding="utf-8")


def main() -> None:
    digests = load_digests()
    if not 50 <= len(INDEX_DESC) <= 160:
        fail(f"index description length {len(INDEX_DESC)}")
    check_prose("index", INDEX_INTRO)
    clear_generated()
    index_plain = ["Insights", " ".join(INDEX_INTRO.split())]
    index_html = render_index(digests, index_plain)
    (ROOT / "insights" / "index.html").write_text(index_html, encoding="utf-8")
    page_plain: list[list[str]] = []
    for digest in digests:
        plain: list[str] = []
        target = ROOT / "insights" / digest["date"]
        target.mkdir(parents=True)
        shutil.copyfile(digest["pdf"], target / "slides.pdf")
        (target / "index.html").write_text(render_digest(digest, plain), encoding="utf-8")
        page_plain.append(plain)
    write_sitemap(digests)
    write_llms_full(digests, index_plain, page_plain)


if __name__ == "__main__":
    main()
