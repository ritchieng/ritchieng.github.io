#!/usr/bin/env python3
"""Build the Insights archive from insights/digests.

Each digest is a dated markdown file. This draws the deck, writes the
index and one slide page, and refreshes the sitemap and llms-full.txt.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_deck import launch, render_deck

ROOT = Path(__file__).resolve().parents[1]
DIGESTS = ROOT / "insights" / "digests"
ORIGIN = "https://www.ritchieng.com"
INDEX_TITLE = "Insights | Ritchie Ng"
INDEX_DESC = "Weekly slide decks from Ritchie Ng's X timeline. Each Monday."
DATE_FILE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})\.md$")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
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


def fail(message: str) -> None:
    print(f"insights: {message}", file=sys.stderr)
    raise SystemExit(1)


def esc(text: str) -> str:
    return html.escape(text, quote=True)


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
        if path.name in {"README.md", "SLIDES.md"} or path.name.startswith("."):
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
        teaser = meta["teaser"]
        if not 50 <= len(teaser) <= 160:
            fail(f"{path.name} teaser must be 50 to 160 characters (got {len(teaser)})")
        check_prose(path.name, f"{meta['title']}\n{meta['window']}\n{teaser}")
        found.append(
            {
                "date": meta["date"],
                "title": meta["title"],
                "window": meta["window"],
                "teaser": teaser,
                "markdown": path,
            }
        )
    if not found:
        fail("no digests in insights/digests/")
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
  <script src="/js/insights.js" defer></script>
</body>
</html>
"""


def render_index(digests: list[dict], plain: list[str]) -> str:
    items = []
    for digest in digests:
        href = f"/insights/{digest['date']}/"
        plain.append(digest["title"])
        items.append(f'        <li><a href="{href}">{esc(digest["title"])}</a></li>')
    listing = "\n".join(items)
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ ls -t
      </div>
      <div class="bash-output output-text">
        <h1 class="visually-hidden">Insights</h1>
        <ul class="digest-list">
{listing}
        </ul>
      </div>
    </div>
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


def download_name(date: str) -> str:
    year, month, day = date.split("-")
    return f"ritchieng-x-digest-{int(day)}-{MONTHS[int(month) - 1]}-{year}.pdf"


def render_digest(digest: dict, plain: list[str], pages: int, width: int, height: int) -> str:
    plain.append(digest["title"])
    url = f"{ORIGIN}/insights/{digest['date']}/"
    title = f"{digest['title']} | Ritchie Ng"
    pdf = f"/insights/{digest['date']}/slides.pdf"
    base = f"/insights/{digest['date']}/slide-"
    alt = f"Slide 1 of {pages}, {digest['title']}"
    main = f"""    <div class="bash-block">
      <div class="bash-line">
        <span class="prompt">ritchie@ai</span>:<span class="command">~/insights</span>$ open slides.pdf
      </div>
      <div class="bash-output output-text">
        <h1>{esc(digest['title'])}</h1>
        <div class="deck" data-count="{pages}" data-base="{base}" data-title="{esc(digest['title'])}">
          <div class="deck-stage">
            <img src="{base}01.png" width="{width}" height="{height}" alt="{esc(alt)}">
            <button type="button" class="deck-nav deck-prev" aria-label="Previous slide" disabled></button>
            <button type="button" class="deck-nav deck-next" aria-label="Next slide"></button>
          </div>
          <div class="deck-bar">
            <span class="deck-count" aria-live="polite">1 / {pages}</span>
            <span class="deck-tools">
              <button type="button" class="deck-expand deck-tool">Expand</button>
              <a class="deck-download deck-tool" href="{pdf}" download="{download_name(digest['date'])}">Download</a>
            </span>
          </div>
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
        chunks.extend(blocks)
        chunks.append("")
    path.write_text(base + "\n" + "\n".join(chunks).rstrip() + "\n", encoding="utf-8")


def main() -> None:
    digests = load_digests()
    if not 50 <= len(INDEX_DESC) <= 160:
        fail(f"index description length {len(INDEX_DESC)}")
    clear_generated()
    index_plain = ["Insights"]
    index_html = render_index(digests, index_plain)
    (ROOT / "insights" / "index.html").write_text(index_html, encoding="utf-8")
    page_plain: list[list[str]] = []
    manager, browser = launch()
    try:
        for digest in digests:
            plain: list[str] = []
            target = ROOT / "insights" / digest["date"]
            target.mkdir(parents=True)
            pages, image_w, image_h = render_deck(
                digest["markdown"],
                digest["markdown"].with_suffix(".pdf"),
                target,
                browser,
            )
            (target / "index.html").write_text(
                render_digest(digest, plain, pages, image_w, image_h),
                encoding="utf-8",
            )
            page_plain.append(plain)
    finally:
        browser.close()
        manager.stop()
    write_sitemap(digests)
    write_llms_full(digests, index_plain, page_plain)


if __name__ == "__main__":
    main()
