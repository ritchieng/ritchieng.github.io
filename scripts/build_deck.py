#!/usr/bin/env python3
"""Draw a 16:9 Insights deck from a digest markdown file.

The footer is part of the slide, not a stamp added later. Run
`python3 scripts/build_insights.py` for the weekly publish.
"""

from __future__ import annotations

import base64
import html
import re
import shutil
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = ROOT / "fonts" / "deck"
CHROME = "/usr/bin/google-chrome"
ORIGIN = "https://www.ritchieng.com"
BODY_LIMIT = 40
SLIDE_W = 1280
SLIDE_H = 720
PNG_W = 2880
PNG_H = 1620
LINK = re.compile(r"\[([^\]]+)\]\((https://[^)\s]+)\)")
ABBREV = {
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "sept",
    "oct",
    "nov",
    "dec",
    "mr",
    "dr",
    "st",
    "vs",
    "no",
    "fig",
    "eq",
}


def fail(message: str) -> None:
    raise SystemExit(f"deck: {message}")


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def words(text: str) -> int:
    return len(text.split())


def font_css() -> str:
    faces = (
        ("Plex Sans", 400, "IBMPlexSans-Regular.woff2"),
        ("Plex Sans", 500, "IBMPlexSans-Medium.woff2"),
        ("Plex Mono", 400, "IBMPlexMono-Regular.woff2"),
        ("Plex Mono", 500, "IBMPlexMono-Medium.woff2"),
    )
    rules = []
    for family, weight, name in faces:
        path = FONT_DIR / name
        if not path.is_file():
            fail(f"missing font {path}")
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        rules.append(
            "@font-face {"
            f'font-family: "{family}";'
            "font-style: normal;"
            f"font-weight: {weight};"
            "font-display: block;"
            f'src: url("data:font/woff2;base64,{encoded}") format("woff2");'
            "}"
        )
    return "\n".join(rules)


def css() -> str:
    return font_css() + """
* { box-sizing: border-box; }
html, body { margin: 0; background: #0e1014; }
@page { size: 1280px 720px; margin: 0; }
.slide {
  width: 1280px;
  height: 720px;
  position: relative;
  overflow: hidden;
  background: #0e1014;
  color: #f3f0e8;
  font-family: "Plex Sans", sans-serif;
  font-weight: 400;
  break-after: page;
  page-break-after: always;
}
.slide:last-child { break-after: auto; page-break-after: auto; }
.pad {
  position: absolute;
  top: 64px;
  right: 72px;
  bottom: 78px;
  left: 72px;
  display: flex;
  flex-direction: column;
}
.kicker {
  font-family: "Plex Mono", monospace;
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: #e8a54b;
}
.kicker::after {
  content: "";
  display: block;
  width: 40px;
  height: 2px;
  margin-top: 14px;
  background: #e8a54b;
}
h1 {
  margin: 22px 0 0;
  font-weight: 500;
  letter-spacing: -0.025em;
  line-height: 1.08;
  max-width: 16em;
}
h1.xl { font-size: 64px; max-width: 14em; }
h1.lg { font-size: 46px; }
h1.md { font-size: 34px; max-width: 20em; }
h1.sm { font-size: 28px; max-width: 24em; line-height: 1.16; }
.body {
  margin: 26px 0 0;
  max-width: 34em;
  color: #f3f0e8;
  line-height: 1.38;
}
.body.roomy { font-size: 28px; max-width: 26em; }
.body.tight { font-size: 22px; }
.body.dense { font-size: 20px; max-width: 40em; line-height: 1.36; }
.handles {
  margin-top: auto;
  padding-top: 20px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  font-family: "Plex Mono", monospace;
  font-size: 15px;
  line-height: 1.4;
}
.handles a { color: #7eb8b0; text-decoration: none; }
.handles .times { color: #9b968c; }
.footer {
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 0;
  height: 52px;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  border-top: 1px solid rgba(243, 240, 232, 0.28);
  font-family: "Plex Mono", monospace;
  font-size: 14px;
  font-weight: 500;
}
.footer .name { color: #e8a54b; justify-self: start; }
.footer .count { color: #9b968c; justify-self: center; letter-spacing: 0.04em; }
.footer .site { color: #7eb8b0; justify-self: end; text-decoration: none; }
.cover .pad { top: 88px; }
.cover h1 { margin-top: 28px; font-size: 60px; max-width: none; line-height: 1.02; }
.window {
  margin: 22px 0 0;
  font-family: "Plex Mono", monospace;
  font-size: 18px;
  color: #9b968c;
}
.dek {
  margin: 36px 0 0;
  max-width: 16em;
  font-size: 26px;
  line-height: 1.35;
  color: #f3f0e8;
}
.divider .pad { justify-content: center; top: 64px; }
.divider .num {
  font-family: "Plex Mono", monospace;
  font-size: 18px;
  font-weight: 500;
  letter-spacing: 0.16em;
  color: #e8a54b;
}
.divider h1 { margin-top: 18px; font-size: 60px; max-width: none; }
"""


def plain_and_links(text: str) -> tuple[str, list[tuple[str, str]]]:
    found: list[tuple[str, str]] = []

    def repl(match: re.Match[str]) -> str:
        found.append((match.group(1), match.group(2)))
        return match.group(1)

    plain = LINK.sub(repl, text)
    plain = plain.replace("**", "")
    plain = re.sub(r"\s+", " ", plain).strip()
    return plain, found


def handle_name(label: str) -> str:
    match = re.search(r"@?[A-Za-z0-9_]+", label)
    if not match:
        return label
    name = match.group(0)
    if not name.startswith("@"):
        name = "@" + name
    return name


def collapse_handles(pairs: list[tuple[str, str]]) -> list[dict]:
    order: list[str] = []
    counts: dict[str, int] = {}
    first: dict[str, str] = {}
    for label, url in pairs:
        name = handle_name(label)
        if name not in counts:
            order.append(name)
            counts[name] = 0
            first[name] = url
        counts[name] += 1
    return [{"name": name, "url": first[name], "n": counts[name]} for name in order]


def split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for match in re.finditer(r"([.!?])(\s+)(?=[A-Z\"'])", text):
        token = text[start:match.start()].split()
        last = re.sub(r"[^A-Za-z0-9]+$", "", token[-1] if token else "").lower()
        if last in ABBREV or re.fullmatch(r"\d+", last):
            continue
        parts.append(text[start:match.end(1)].strip())
        start = match.end()
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts or [text.strip()]


def pack_words(text: str, limit: int = BODY_LIMIT) -> list[str]:
    sentences = split_sentences(text)
    groups: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in sentences:
        count_s = words(sentence)
        if count_s > limit:
            if current:
                groups.append(" ".join(current))
                current = []
                count = 0
            groups.append(sentence)
            continue
        if current and count + count_s > limit:
            groups.append(" ".join(current))
            current = [sentence]
            count = count_s
        else:
            current.append(sentence)
            count += count_s
    if current:
        groups.append(" ".join(current))
    return groups


def parse_front_matter(path: Path) -> tuple[dict[str, str], str]:
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---\n"):
        fail(f"{path.name} needs front matter")
    end = raw.find("\n---\n", 4)
    if end == -1:
        fail(f"{path.name} front matter is not closed")
    meta: dict[str, str] = {}
    for line in raw[4:end].splitlines():
        if not line.strip() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    for key in ("title", "date", "window", "teaser"):
        if not meta.get(key):
            fail(f"{path.name} is missing {key}")
    return meta, raw[end + 5 :].strip() + "\n"


def parse_body(body: str) -> tuple[list[dict], list[dict]]:
    """Return preamble items, then sections of beats."""
    lines = body.splitlines()
    preamble: list[dict] = []
    sections: list[dict] = []
    section: dict | None = None
    beat: dict | None = None
    index = 0

    def ensure_beat() -> dict:
        nonlocal beat
        if section is None:
            fail("a list appeared before a section")
        if beat is None:
            beat = {"title": None, "items": []}
            section["beats"].append(beat)
        return beat

    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith("## "):
            section = {"title": line[3:].strip(), "beats": []}
            sections.append(section)
            beat = None
            index += 1
            continue
        if line.startswith("### "):
            if section is None:
                fail("a heading appeared before a section")
            beat = {"title": line[4:].strip(), "items": []}
            section["beats"].append(beat)
            index += 1
            continue
        if line.startswith("- "):
            links: list[tuple[str, str]] = []
            while index < len(lines) and lines[index].startswith("- "):
                _, found = plain_and_links(lines[index][2:].strip())
                links.extend(found)
                index += 1
            target = preamble if section is None else ensure_beat()["items"]
            if section is None:
                if not preamble:
                    preamble.append({"text": "", "links": []})
                preamble[-1]["links"].extend(links)
            else:
                items = ensure_beat()["items"]
                if not items:
                    items.append({"text": "", "links": []})
                items[-1]["links"].extend(links)
            continue
        paragraph = [line.strip()]
        index += 1
        while index < len(lines) and lines[index].strip() and not lines[index].startswith(("## ", "### ", "- ")):
            paragraph.append(lines[index].strip())
            index += 1
        text, links = plain_and_links(" ".join(paragraph))
        item = {"text": text, "links": links}
        if section is None:
            preamble.append(item)
        else:
            ensure_beat()["items"].append(item)
    return preamble, sections


def headline_class(text: str) -> str:
    count = words(text)
    if count <= 8:
        return "lg"
    if count <= 16:
        return "md"
    return "sm"


def body_class(text: str) -> str:
    count = words(text)
    if count <= 18:
        return "roomy"
    if count <= 42:
        return "tight"
    return "dense"


def slides_for_item(kicker: str, title: str | None, item: dict) -> list[dict]:
    text = item["text"].strip()
    handles = collapse_handles(item["links"])
    if title:
        chunks = pack_words(text) if text else [""]
        return [
            {"kind": "content", "kicker": kicker, "title": title, "body": chunk, "handles": handles}
            for chunk in chunks
        ]
    if not text:
        return []
    if words(text) <= 28:
        return [{"kind": "content", "kicker": kicker, "title": text, "body": "", "handles": handles}]
    chunks = pack_words(text)
    return [
        {"kind": "content", "kicker": kicker, "title": "", "body": chunk, "handles": handles}
        for chunk in chunks
    ]


def plan(meta: dict[str, str], body: str) -> list[dict]:
    preamble, sections = parse_body(body)
    slides: list[dict] = [
        {
            "kind": "cover",
            "title": meta["title"],
            "window": meta["window"],
            "teaser": meta["teaser"],
        }
    ]
    for item in preamble:
        slides.extend(slides_for_item("This week", None, item))
    for number, section in enumerate(sections, 1):
        slides.append({"kind": "divider", "number": number, "title": section["title"]})
        for beat in section["beats"]:
            if not beat["items"]:
                slides.append(
                    {
                        "kind": "content",
                        "kicker": section["title"],
                        "title": beat["title"] or section["title"],
                        "body": "",
                        "handles": [],
                    }
                )
                continue
            for item in beat["items"]:
                slides.extend(slides_for_item(section["title"], beat["title"], item))
    if len(slides) > 99:
        fail(f"{meta['date']} plans {len(slides)} slides")
    return slides


def handle_html(handles: list[dict]) -> str:
    if not handles:
        return ""
    parts = []
    for item in handles:
        label = esc(item["name"])
        if item["n"] > 1:
            label += f' <span class="times">x{item["n"]}</span>'
        parts.append(f'<a href="{esc(item["url"])}">{label}</a>')
    return f'<p class="handles">{"".join(parts)}</p>'


def footer(number: int, total: int) -> str:
    return (
        '<footer class="footer">'
        '<span class="name">Ritchie Ng</span>'
        f'<span class="count">{number} / {total}</span>'
        f'<a class="site" href="{ORIGIN}/">ritchieng.com</a>'
        "</footer>"
    )


def slide_html(slide: dict, number: int, total: int) -> str:
    foot = footer(number, total)
    kind = slide["kind"]
    if kind == "cover":
        return (
            '<section class="slide cover"><div class="pad">'
            '<p class="kicker">Weekly X digest</p>'
            f'<h1>{esc(slide["title"])}</h1>'
            f'<p class="window">{esc(slide["window"])}</p>'
            f'<p class="dek">{esc(slide["teaser"])}</p>'
            "</div>"
            f"{foot}</section>"
        )
    if kind == "divider":
        return (
            '<section class="slide divider"><div class="pad">'
            f'<p class="num">{slide["number"]:02d}</p>'
            f'<h1>{esc(slide["title"])}</h1>'
            "</div>"
            f"{foot}</section>"
        )
    title = slide["title"]
    body = slide["body"]
    title_html = f'<h1 class="{headline_class(title)}">{esc(title)}</h1>' if title else ""
    body_html = f'<p class="body {body_class(body)}">{esc(body)}</p>' if body else ""
    return (
        '<section class="slide sheet"><div class="pad">'
        f'<p class="kicker">{esc(slide["kicker"])}</p>'
        f"{title_html}{body_html}{handle_html(slide['handles'])}"
        "</div>"
        f"{foot}</section>"
    )


def document(slides: list[dict], single: int | None = None) -> str:
    total = len(slides)
    chosen = slides if single is None else [slides[single - 1]]
    numbers = range(1, total + 1) if single is None else [single]
    body = "\n".join(slide_html(slide, number, total) for slide, number in zip(chosen, numbers))
    return (
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<style>{css()}</style></head><body>{body}</body></html>"
    )


def chrome_path() -> str:
    if Path(CHROME).is_file():
        return CHROME
    found = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    if not found:
        fail("google-chrome is not installed")
    return found


def render_deck(md_path: Path, pdf_path: Path, png_dir: Path, browser) -> tuple[int, int, int]:
    meta, body = parse_front_matter(md_path)
    slides = plan(meta, body)
    png_dir.mkdir(parents=True, exist_ok=True)
    for old in png_dir.glob("slide-*.png"):
        old.unlink()
    page = browser.new_page(
        viewport={"width": SLIDE_W, "height": SLIDE_H},
        device_scale_factor=2.25,
    )
    try:
        for number in range(1, len(slides) + 1):
            html_path = png_dir / f".slide-{number:02d}.html"
            html_path.write_text(document(slides, number), encoding="utf-8")
            page.goto(html_path.as_uri(), wait_until="networkidle")
            page.evaluate("() => document.fonts.ready")
            target = png_dir / f"slide-{number:02d}.png"
            page.screenshot(path=str(target), full_page=False, type="png")
            html_path.unlink()
            data = target.read_bytes()
            if data[12:16] != b"IHDR":
                fail(f"{target.name} is not a png")
            width, height = struct.unpack(">II", data[16:24])
            if (width, height) != (PNG_W, PNG_H):
                fail(f"{target.name} is {width}x{height}, expected {PNG_W}x{PNG_H}")
        pdf_html = png_dir / ".deck.html"
        pdf_html.write_text(document(slides), encoding="utf-8")
        page.goto(pdf_html.as_uri(), wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.pdf(
            path=str(pdf_path),
            width="1280px",
            height="720px",
            print_background=True,
            prefer_css_page_size=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
        pdf_html.unlink()
    finally:
        page.close()
    published = png_dir / "slides.pdf"
    shutil.copyfile(pdf_path, published)
    return len(slides), PNG_W, PNG_H


def launch():
    from playwright.sync_api import sync_playwright

    manager = sync_playwright().start()
    browser = manager.chromium.launch(
        executable_path=chrome_path(),
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"],
    )
    return manager, browser


def main() -> None:
    import sys

    digests = ROOT / "insights" / "digests"
    wanted = sys.argv[1:]
    paths = sorted(digests.glob("????-??-??.md"))
    if wanted:
        paths = [digests / f"{name}.md" for name in wanted]
    manager, browser = launch()
    try:
        for path in paths:
            if not path.is_file():
                fail(f"missing {path.name}")
            out = ROOT / "insights" / path.stem
            count, _, _ = render_deck(path, path.with_suffix(".pdf"), out, browser)
            print(f"{path.stem}: {count} slides")
    finally:
        browser.close()
        manager.stop()


if __name__ == "__main__":
    main()
