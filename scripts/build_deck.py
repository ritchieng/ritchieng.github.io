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
    # "10-Q" should not break after the hyphen. Leave other hyphens alone.
    text = text.replace("10-Q", "10\u2011Q")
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
  top: 56px;
  right: 72px;
  bottom: 92px;
  left: 72px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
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
  padding-top: 12px;
  flex: 0 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  font-family: "Plex Mono", monospace;
  font-size: 15px;
  line-height: 1.4;
}
.handles.long { flex-wrap: nowrap; font-size: 13px; gap: 4px 12px; }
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
.divider h1 { margin-top: 12px; font-size: 52px; max-width: none; }
.divider ul { margin: 28px 0 0; padding: 0; list-style: none; }
.divider li {
  margin-top: 12px;
  font-size: 22px;
  line-height: 1.3;
  color: #f3f0e8;
}
.sheet .kicker::after { margin-top: 10px; }
.sheet h1 { margin-top: 12px; font-size: 30px; line-height: 1.12; max-width: 20em; }
.grid {
  display: grid;
  grid-template-columns: 1.2fr 0.8fr;
  gap: 32px;
  margin-top: 16px;
  flex: 1;
  min-height: 0;
}
.grid.wide { grid-template-columns: 1fr; }
.grid.cards { grid-template-columns: 1fr 1fr; align-items: stretch; }
.grid.crowded { margin-top: 8px; gap: 22px; }
.grid.crowded .item + .item { margin-top: 8px; }
.grid.crowded .lead { font-size: 16px; line-height: 1.22; }
.grid.crowded .detail { font-size: 14px; line-height: 1.28; }
.item + .item { margin-top: 14px; }
.lead { font-weight: 500; font-size: 18px; line-height: 1.28; }
.detail { margin-top: 4px; font-size: 16px; line-height: 1.36; color: #f3f0e8; }
.card {
  border-top: 2px solid #e8a54b;
  padding-top: 12px;
}
.grid, .stack, .anchor { min-width: 0; }
.anchor {
  border-left: 2px solid #e8a54b;
  padding: 8px 0 8px 22px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.figure {
  font-weight: 500;
  letter-spacing: -0.03em;
  line-height: 0.95;
  color: #e8a54b;
}
.figure.s { font-size: 40px; }
.figure.m { font-size: 52px; }
.figure.l { font-size: 68px; }
.caption { margin-top: 14px; font-size: 16px; line-height: 1.35; color: #9b968c; overflow-wrap: anywhere; }
.agenda-note { margin-top: 14px; color: #9b968c; }
.pull { font-size: 26px; font-weight: 500; line-height: 1.28; }
.by {
  margin-top: 14px;
  font-family: "Plex Mono", monospace;
  font-size: 14px;
  color: #7eb8b0;
}
.agenda { margin-top: 18px; }
.row {
  display: grid;
  grid-template-columns: 148px 1fr;
  gap: 16px;
  padding: 9px 0;
  border-top: 1px solid rgba(243, 240, 232, 0.18);
  align-items: baseline;
}
.when {
  font-family: "Plex Mono", monospace;
  font-size: 14px;
  font-weight: 500;
  color: #e8a54b;
}
.what { font-size: 18px; line-height: 1.3; }
.note {
  margin-top: 28px;
  max-width: 36em;
  font-family: "Plex Mono", monospace;
  font-size: 14px;
  line-height: 1.4;
  color: #9b968c;
}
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


FUNCTION_WORDS = {
    "a",
    "an",
    "and",
    "as",
    "at",
    "because",
    "but",
    "by",
    "for",
    "from",
    "had",
    "he",
    "her",
    "his",
    "if",
    "in",
    "into",
    "it",
    "not",
    "of",
    "on",
    "or",
    "she",
    "so",
    "than",
    "that",
    "the",
    "their",
    "then",
    "they",
    "this",
    "to",
    "we",
    "when",
    "while",
    "with",
}
ABBREV = {
    "mr",
    "mrs",
    "ms",
    "dr",
    "prof",
    "sr",
    "jr",
    "st",
    "vs",
    "etc",
    "fig",
    "eq",
    "no",
    "nos",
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
    "sen",
    "rep",
    "gov",
    "gen",
    "col",
    "sgt",
    "lt",
    "inc",
    "ltd",
    "co",
    "corp",
    "us",
    "u.s",
}


def is_abbrev(word: str) -> bool:
    raw = word.strip("\"'()[]")
    if raw.lower().rstrip(".") in ABBREV:
        return True
    if re.fullmatch(r"[A-Za-z]", raw):
        return True
    if re.fullmatch(r"\d+", raw):
        return True
    return False


def is_sentence_start(text: str) -> bool:
    if text.startswith("@"):
        return True
    word = re.match(r"[A-Za-z0-9_]+", text)
    if not word:
        return False
    token = word.group(0)
    if token[:1].isupper():
        return True
    return token.lower() not in FUNCTION_WORDS


def starts_clean(text: str) -> bool:
    stripped = text.strip().lstrip("\"'")
    if not stripped:
        return False
    if re.match(
        r"^(and|or|but|than|then|as|with|from|of|to|for|had|down|up|above|below|over|under|after|before|adding|including|about)\b",
        stripped,
        re.I,
    ):
        return False
    return is_sentence_start(stripped)


def split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    index = 0
    in_quote = False
    length = len(text)

    def boundary_at(punct_at: int) -> int | None:
        word_end = punct_at - 1
        while word_end >= start and text[word_end] in "\"'":
            word_end -= 1
        word_start = word_end
        while word_start >= start and not text[word_start].isspace():
            word_start -= 1
        if is_abbrev(text[word_start + 1 : word_end + 1]):
            return None
        cursor = punct_at + 1
        if cursor < length and text[cursor] in "\"'":
            cursor += 1
        if cursor >= length or not text[cursor].isspace():
            return None
        while cursor < length and text[cursor].isspace():
            cursor += 1
        if cursor < length and is_sentence_start(text[cursor:]):
            return cursor
        return None

    while index < length:
        char = text[index]
        if char == '"':
            in_quote = not in_quote
            if not in_quote and index > 0 and text[index - 1] in ".!?":
                nxt = boundary_at(index - 1)
                if nxt is not None:
                    parts.append(text[start : index + 1].strip())
                    start = nxt
                    index = nxt
                    continue
            index += 1
            continue
        if char in ".!?" and not in_quote:
            nxt = boundary_at(index)
            if nxt is not None:
                end = index + 1
                if end < length and text[end] in "\"'":
                    end += 1
                parts.append(text[start:end].strip())
                start = nxt
                index = nxt
                continue
        index += 1
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return [part for part in parts if part] or [text.strip()]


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


FIGURE = re.compile(
    r"(?<![A-Za-z0-9-])(?:"
    r"[+\-]\d[\d,]*(?:\.\d+)?%"
    r"|\d[\d,]*(?:\.\d+)?%"
    r"|\$\d[\d,]*(?:\.\d+)?(?:\s*(?:billion|million|trillion)|[BMTbm])?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:billion|million|trillion)"
    r"|\d[\d,]*(?:\.\d+)?[BMTbm](?![A-Za-z])"
    r"|[+\-]\d{1,3}(?:,\d{3})+"
    r"|\d{3,}(?:,\d{3})*(?![A-Za-z%.\d])"
    r")"
)
QUOTE = re.compile(r'"([A-Z][^"]{11,140})"')
WHEN = re.compile(
    r"^(?P<when>(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?:day)?\s+\d{1,2}\s+[A-Za-z]+"
    r"|Next month|This week|The week of\s+\d{1,2}\s+\w+|Before December"
    r"|Soon|Later|Until\s+\w+\s+\d{1,2}\s+\w+"
    r"|\d{1,2}(?:-\d{1,2})?\s+Dec\w*"
    r"|December|November)"
    r"(?:[.,:]|\s)",
    re.I,
)


def section_mode(title: str) -> str:
    lowered = title.lower()
    if "time-sensitive" in lowered or "time sensitive" in lowered:
        return "agenda"
    if "agent" in lowered:
        return "list"
    return "stories"


TRAILING_CITE = re.compile(r"\s*\((?:@[A-Za-z0-9_]+)(?:\s*,\s*@[A-Za-z0-9_]+)*\)(?=\s*[.!?]?$)")


def strip_trailing_cites(text: str) -> str:
    return TRAILING_CITE.sub("", text).strip()


def condense(text: str) -> tuple[str, str]:
    sentences = [strip_trailing_cites(part) for part in split_sentences(text) if part]
    if not sentences:
        return "", ""
    usable = [part for part in sentences if starts_clean(part)]
    sentences = usable or sentences
    lead = sentences[0]
    if words(lead) > 36 or len(sentences) == 1:
        return lead, ""
    detail = sentences[1]
    if words(lead) + words(detail) > 52:
        return lead, ""
    return lead, detail


def beat_items(beat: dict) -> list[dict]:
    items = []
    title = (beat.get("title") or "").strip()
    raws = [raw for raw in beat["items"] if raw["text"].strip()]
    # A story told as one long paragraph still needs two or three lines on the slide.
    # Older digests already split those lines into separate paragraphs.
    if len(raws) == 1:
        text = raws[0]["text"].strip()
        sentences = [strip_trailing_cites(part) for part in split_sentences(text) if starts_clean(part)]
        if len(sentences) >= 3:
            for index, sentence in enumerate(sentences[:3]):
                items.append(
                    {
                        "lead": sentence,
                        "detail": "",
                        "links": raws[0]["links"] if index == 0 else [],
                        "source": sentence,
                    }
                )
            return items
    for raw in raws:
        text = raw["text"].strip()
        lead, detail = condense(text)
        if title and lead == title:
            lead, detail = detail, ""
        items.append({"lead": lead, "detail": detail, "links": raw["links"], "source": text})
    if title and not items:
        lead, detail = condense(title)
        items.append({"lead": lead, "detail": detail, "links": [], "source": title})
    return items


def beat_label(beat: dict) -> str:
    title = (beat.get("title") or "").strip()
    if title:
        return split_sentences(title)[0]
    for raw in beat["items"]:
        text = raw["text"].strip()
        if not text:
            continue
        for sentence in split_sentences(text):
            if re.fullmatch(r"(Later|Soon)\.?", sentence.strip()):
                continue
            return strip_trailing_cites(sentence)
    return ""


def plain_dollar_magnitude(token: str) -> float:
    """Larger plain prices beat smaller ones. Leave percents and '$N billion' on the old tie-break."""
    if not token.startswith("$"):
        return 0.0
    if re.search(r"billion|million|trillion|[BMTbm]$", token, re.I):
        return 0.0
    return figure_magnitude(token)


def figure_magnitude(token: str) -> float:
    digits = re.sub(r"[^\d.]", "", token)
    if not digits:
        return 0.0
    value = float(digits)
    if re.search(r"trillion|[Tt]$", token, re.I):
        value *= 1_000_000_000_000
    elif re.search(r"billion|[Bb]$", token, re.I):
        value *= 1_000_000_000
    elif re.search(r"million|[Mm]$", token, re.I):
        value *= 1_000_000
    return value


def figure_score(token: str) -> int:
    if token.startswith("$") and re.search(r"billion|trillion", token, re.I):
        return 5
    if token.endswith("%"):
        return 4
    if token.startswith("$"):
        # A trailing M/B/T is part of the figure, but a small base number
        # stays a small number so older decks keep the anchor they had.
        digits = re.sub(r"[^\d.]", "", token)
        if digits and float(digits) < 20:
            return 1
        return 3
    if re.search(r"billion|trillion|[BMTbm]$", token):
        return 3
    if re.match(r"[+\-]\d", token):
        return 3
    return 2


def date_number(text: str, match: re.Match[str]) -> bool:
    prefix = text[max(0, match.start() - 16) : match.start()].lower()
    if re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|day)\s*$", prefix):
        return True
    if re.fullmatch(r"20\d\d", match.group(0).strip()):
        return True
    return False


def tidy(text: str) -> str:
    return re.sub(r"\s+([,.;:])", r"\1", text).strip(" ,;")


def caption_for(sentence: str, token: str) -> str:
    sentence = sentence.strip()
    if token not in sentence:
        return ""
    if words(sentence) <= 18 and starts_clean(sentence):
        return tidy(sentence).rstrip(".")
    chunks = re.split(r"(?<=[,;])\s+", sentence)
    index = next((i for i, chunk in enumerate(chunks) if token in chunk), 0)
    start = index
    while start > 0 and (
        not starts_clean(chunks[start]) or words(chunks[start]) < 4
    ):
        start -= 1
    phrase = tidy(" ".join(chunks[start : index + 1]))
    if not starts_clean(phrase) or token not in phrase:
        phrase = tidy(sentence)
    if words(phrase) > 18 and starts_clean(phrase):
        phrase = tidy(chunks[start])
        if token not in phrase:
            phrase = tidy(sentence)
    if re.search(r"\b(and|or|but|than|then|with|to)$", phrase, re.I):
        phrase = tidy(sentence)
    return phrase.rstrip(".")


def quote_in(text: str) -> dict | None:
    match = QUOTE.search(text)
    if not match:
        return None
    sentence = next((part for part in split_sentences(text) if match.group(0) in part), text)
    by = ""
    named = re.search(
        r"([A-Z@][\w'.@-]*(?:\s+[A-Z@][\w'.@-]*){0,3})\s+(?:said|wrote|posted|called|reports|reported)",
        sentence,
    )
    if named and named.group(1) in sentence:
        by = named.group(1)
    else:
        via = re.search(r"\bvia\s+([A-Z][\w]+)", sentence)
        if via:
            by = via.group(1)
    return {"type": "quote", "text": match.group(1), "by": by}


def salient_figures(sentence: str) -> list[str]:
    found = []
    for match in FIGURE.finditer(sentence):
        if date_number(sentence, match):
            continue
        token = match.group(0).strip()
        if figure_score(token) >= 3 and token in sentence:
            found.append(token)
    return found


def best_figure(sentence: str) -> str | None:
    figures = salient_figures(sentence)
    if not figures:
        return None
    return max(figures, key=figure_score)


def number_in(text: str) -> dict | None:
    sentences = [strip_trailing_cites(part) for part in split_sentences(text) if part]
    ranked = []
    for index, sentence in enumerate(sentences):
        if re.search(r"\bintraday\b", sentence, re.I):
            continue
        token = best_figure(sentence)
        if token:
            ranked.append((figure_score(token), plain_dollar_magnitude(token), -words(sentence), index, token, sentence))
    if not ranked:
        for index, sentence in enumerate(sentences):
            token = best_figure(sentence)
            if token:
                ranked.append((figure_score(token), plain_dollar_magnitude(token), -words(sentence), index, token, sentence))
    if not ranked:
        return None
    _score, _magnitude, _length, _index, token, sentence = max(ranked)
    caption = caption_for(sentence, token)
    if not caption or not starts_clean(caption) or token not in caption:
        return None
    return {"type": "number", "figure": token, "caption": caption}


def anchor_for(texts: list[str]) -> dict | None:
    blob = " ".join(texts)
    number = number_in(blob)
    if number and figure_score(number["figure"]) >= 3:
        return number
    quote = quote_in(blob)
    if quote:
        return quote
    return number


def pack_groups(items: list[dict], max_items: int, max_words: int) -> list[list[dict]]:
    groups: list[list[dict]] = []
    current: list[dict] = []
    weight = 0
    for item in items:
        item_words = words(item["lead"]) + words(item["detail"])
        # Word budget only breaks a slide that would be a wall of text.
        if current and (len(current) >= max_items or weight + item_words > max_words):
            groups.append(current)
            current = []
            weight = 0
        current.append(item)
        weight += item_words
    if current:
        groups.append(current)
    return groups


def content_slide(kicker: str, title: str, items: list[dict], layout: str) -> dict:
    links: list[tuple[str, str]] = []
    texts = []
    for item in items:
        links.extend(item["links"])
        texts.append(item["source"])
    anchor = None if layout == "cards" else anchor_for(texts)
    if anchor is None and layout == "split":
        layout = "cards" if len(items) == 2 else "wide"
    if anchor and layout == "wide":
        layout = "split"
    return {
        "kind": "content",
        "layout": layout,
        "kicker": kicker,
        "title": title,
        "items": [{"lead": item["lead"], "detail": item["detail"]} for item in items],
        "anchor": anchor,
        "handles": collapse_handles(links),
    }


def agenda_rows(items: list[dict]) -> list[dict]:
    rows = []
    for item in items:
        text = item["source"]
        match = WHEN.match(text)
        if match:
            when = match.group("when")
            rest = text[match.end() :].strip(" .")
        else:
            when = ""
            rest = text
        sentences = []
        for part in split_sentences(rest):
            tokens = re.findall(r"[A-Za-z0-9@]+", part)
            if tokens and tokens[0].lower() in {"claimed", "rumour", "rumor", "later", "official", "unconfirmed"} and len(tokens) <= 2:
                continue
            if starts_clean(part):
                sentences.append(part)
        what = strip_trailing_cites(sentences[0] if sentences else rest)
        if what.lower().startswith("official ") and "@" in what:
            # Keep the word only when the source sentence itself starts with it.
            if not rest.lower().startswith("official "):
                what = what[9:]
        rows.append({"when": when, "what": what, "links": item["links"], "source": text})
    return rows


def build_sections(sections: list[dict], story_max: int, list_max: int, agenda_max: int, dividers: bool) -> list[dict]:
    slides: list[dict] = []
    for number, section in enumerate(sections, 1):
        labels = []
        for beat in section["beats"]:
            label = beat_label(beat)
            if not label:
                continue
            labels.append(split_sentences(label)[0])
        labels = labels[:4]
        mode = section_mode(section["title"])
        items: list[dict] = []
        titled: list[tuple[str, list[dict]]] = []
        for beat in section["beats"]:
            beat_list = beat_items(beat)
            if not beat_list:
                continue
            title = (beat.get("title") or "").strip()
            if title:
                titled.append((split_sentences(title)[0], beat_list))
            else:
                items.extend(beat_list)
        if dividers:
            slides.append(
                {
                    "kind": "divider",
                    "number": number,
                    "title": section["title"],
                    "lines": labels,
                }
            )
        if mode == "agenda":
            pooled = items + [item for _title, group in titled for item in group]
            rows = []
            for row in agenda_rows(pooled):
                if re.match(r"^(Dates and times|Only dates still|Rumoured or unconfirmed|All displayed)", row["source"], re.I):
                    continue
                rows.append(row)
            for chunk in pack_groups(
                [{"lead": row["what"], "detail": "", "links": row["links"], "source": row["source"], "when": row["when"]} for row in rows],
                agenda_max,
                220,
            ):
                links: list[tuple[str, str]] = []
                for row in chunk:
                    links.extend(row["links"])
                slides.append(
                    {
                        "kind": "agenda",
                        "kicker": section["title"],
                        "rows": [{"when": row["when"], "what": row["lead"]} for row in chunk],
                        "handles": collapse_handles(links),
                    }
                )
            continue
        max_items = list_max if mode == "list" else story_max
        max_words = 280 if mode == "list" else 220
        if titled:
            for title, group in titled:
                for chunk in pack_groups(group, max_items, max_words):
                    slides.append(content_slide(section["title"], title, chunk, "split"))
        if items:
            for chunk in pack_groups(items, max_items, max_words):
                slides.append(content_slide(section["title"], "", chunk, "split" if mode == "stories" else "wide"))
    return slides


def plan(meta: dict[str, str], body: str) -> list[dict]:
    preamble, sections = parse_body(body)
    note = ""
    for item in preamble:
        if "not an independent check" in item["text"] or "Rumours are labelled" in item["text"]:
            note = item["text"]
            break
    cover = {
        "kind": "cover",
        "title": meta["title"],
        "window": meta["window"],
        "teaser": meta["teaser"],
        "note": note,
    }

    def assemble(story_max: int, list_max: int, agenda_max: int, dividers: bool) -> list[dict]:
        return [cover, *build_sections(sections, story_max, list_max, agenda_max, dividers)]

    slides = assemble(3, 5, 5, True)
    if len(slides) > 20:
        slides = assemble(3, 6, 5, True)
    if len(slides) > 99:
        fail(f"{meta['date']} plans {len(slides)} slides")
    return slides


def handle_html(handles: list[dict], long: bool = False) -> str:
    if not handles:
        return ""
    parts = []
    for item in handles:
        label = esc(item["name"])
        if item["n"] > 1:
            label += f' <span class="times">x{item["n"]}</span>'
        parts.append(f'<a href="{esc(item["url"])}">{label}</a>')
    klass = "handles long" if long else "handles"
    return f'<p class="{klass}">{"".join(parts)}</p>'


def footer(number: int, total: int) -> str:
    return (
        '<footer class="footer">'
        '<span class="name">Ritchie Ng</span>'
        f'<span class="count">{number} / {total}</span>'
        f'<a class="site" href="{ORIGIN}/">ritchieng.com</a>'
        "</footer>"
    )


def items_html(items: list[dict], card: bool) -> str:
    parts = []
    for item in items:
        detail = f'<p class="detail">{esc(item["detail"])}</p>' if item["detail"] else ""
        klass = "card" if card else "item"
        parts.append(f'<article class="{klass}"><p class="lead">{esc(item["lead"])}</p>{detail}</article>')
    return "".join(parts)


def anchor_html(anchor: dict) -> str:
    if anchor["type"] == "number":
        size = "l" if len(anchor["figure"]) <= 6 else "m" if len(anchor["figure"]) <= 12 else "s"
        caption = f'<p class="caption">{esc(anchor["caption"])}</p>' if anchor["caption"] else ""
        return (
            f'<aside class="anchor"><p class="figure {size}">{esc(anchor["figure"])}</p>{caption}</aside>'
        )
    by = f'<p class="by">{esc(anchor["by"])}</p>' if anchor["by"] else ""
    return f'<aside class="anchor"><p class="pull">"{esc(anchor["text"])}"</p>{by}</aside>'


def slide_html(slide: dict, number: int, total: int) -> str:
    foot = footer(number, total)
    kind = slide["kind"]
    if kind == "cover":
        note = f'<p class="note">{esc(slide["note"])}</p>' if slide.get("note") else ""
        return (
            '<section class="slide cover"><div class="pad">'
            '<p class="kicker">Weekly X digest</p>'
            f'<h1>{esc(slide["title"])}</h1>'
            f'<p class="window">{esc(slide["window"])}</p>'
            f'<p class="dek">{esc(slide["teaser"])}</p>'
            f"{note}</div>{foot}</section>"
        )
    if kind == "divider":
        lines = "".join(f"<li>{esc(line)}</li>" for line in slide["lines"])
        listing = f"<ul>{lines}</ul>" if lines else ""
        return (
            '<section class="slide divider"><div class="pad">'
            f'<p class="num">{slide["number"]:02d}</p>'
            f'<h1>{esc(slide["title"])}</h1>'
            f"{listing}</div>{foot}</section>"
        )
    if kind == "agenda":
        rows = []
        for row in slide["rows"]:
            if row["when"]:
                rows.append(
                    f'<div class="row"><p class="when">{esc(row["when"])}</p><p class="what">{esc(row["what"])}</p></div>'
                )
            else:
                rows.append(f'<p class="detail agenda-note">{esc(row["what"])}</p>')
        rows = "".join(rows)
        return (
            '<section class="slide sheet"><div class="pad">'
            f'<p class="kicker">{esc(slide["kicker"])}</p>'
            f'<div class="agenda">{rows}</div>'
            f'{handle_html(slide["handles"])}</div>{foot}</section>'
        )
    title = f'<h1>{esc(slide["title"])}</h1>' if slide["title"] else ""
    layout = slide["layout"]
    cards = layout == "cards"
    crowded = len(slide["items"]) >= 5 and slide.get("anchor")
    crowd = " crowded" if crowded else ""
    if cards:
        grid = f'<div class="grid cards">{items_html(slide["items"], True)}</div>'
    else:
        aside = anchor_html(slide["anchor"]) if slide.get("anchor") else ""
        grid = (
            f'<div class="grid {layout}{crowd}">'
            f'<div class="stack">{items_html(slide["items"], False)}</div>'
            f"{aside}</div>"
        )
    return (
        '<section class="slide sheet"><div class="pad">'
        f'<p class="kicker">{esc(slide["kicker"])}</p>'
            f"{title}{grid}{handle_html(slide['handles'], long=bool(crowded))}"
        f"</div>{foot}</section>"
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


def assert_footer_clear(page, label: str) -> None:
    offenders = page.evaluate(
        """() => {
          const footer = document.querySelector('.footer');
          const pad = document.querySelector('.pad');
          if (!footer || !pad) return ['missing footer'];
          const limit = footer.getBoundingClientRect().top;
          const bad = [];
          const nodes = [pad, ...pad.querySelectorAll('*')];
          for (const el of nodes) {
            const rect = el.getBoundingClientRect();
            if (rect.width < 1 || rect.height < 1) continue;
            if (rect.bottom > limit + 0.5) {
              bad.push((el.className || el.tagName) + ' bottom ' + Math.round(rect.bottom) + ' > ' + Math.round(limit));
            }
          }
          return bad.slice(0, 6);
        }"""
    )
    if offenders:
        fail(f"{label} crosses the footer rule: {offenders}")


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
            assert_footer_clear(page, f"{md_path.stem} slide {number}")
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
    # Playwright's own Chromium, pinned by the playwright package. Do not use the
    # runner's Chrome: its version moves and a pinned .deb can refuse to downgrade.
    browser = manager.chromium.launch(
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
