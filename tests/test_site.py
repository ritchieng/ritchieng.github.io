#!/usr/bin/env python3
"""Contracts for the static site. These fail if a page, asset, or deploy check drifts."""

from __future__ import annotations

import contextlib
import html
import io
import json
import os
import re
import stat
import struct
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://www.ritchieng.com"
FONT = ROOT / "fonts" / "fira-code-latin.woff2"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}

BANNED_HOSTS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdnjs.cloudflare.com",
    "cdn.tailwindcss.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "fontawesome",
    "tailwind-cdn",
)

HOME_DESCRIPTION = (
    "Ritchie Ng builds scalable agentic generative AI systems and leads "
    "generative AI teams across engineering and applied research."
)
ABOUT_DESCRIPTION = (
    "Ritchie Ng is CEO Technical Advisor and Distinguished AI Scientist at "
    "Commonwealth Bank of Australia, and co-founder of Gloqo AI."
)

ABOUT_FACTS = (
    "CEO Technical Advisor and Distinguished AI Scientist",
    "Commonwealth Bank of Australia (CBA)",
    "Australia's largest bank",
    "co-founder of Gloqo AI",
    "NVIDIA Inception Partner",
    "former NVIDIA deep learning engineers",
    "a member on Singtel Group's Technology Advisory Committee (TAC)",
    "an AI advisor to a multi-billion-dollar family office in Singapore",
    "Visiting Research Scholar at the National University of Singapore's NExT++ lab",
    "Head of Data & AI at Eastspring Investments",
    "USD 250 billion",
    "NVIDIA's Deep Learning Institute",
    "mid-frequency trading",
    "the fund was later acquired",
    "postgraduate degree from Imperial College London",
    "undergraduate degree from the National University of Singapore (NUS)",
    "The Incredible PyTorch",
    "Deep Learning Wizard",
    "African Institute for Mathematical Sciences",
    "lived, studied, and worked in London, Milan, Chicago, Seoul, Singapore, and Sydney",
    "bat industry.md",
    "bat academia.md",
    "bat education.md",
    "bat fun_facts.md",
)


def iter_text_files():
    skip = {".git", "node_modules", "fonts", "_site"}
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if skip.intersection(path.parts):
            continue
        if path.suffix.lower() not in {".html", ".css", ".js", ".sh", ".yml", ".md", ".xml", ".txt", ".svg"}:
            continue
        yield path


class Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.ids = []
        self.anchors = []
        self.assets = []
        self.metas = []
        self.links = []
        self.h1 = []
        self.nav_hrefs = []
        self.nav_current = []
        self._capture = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs, void=tag in VOID_TAGS)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, void=True)

    def _start(self, tag, attrs, void):
        attr = {key: value or "" for key, value in attrs}
        if "id" in attr:
            self.ids.append(attr["id"])
        if tag == "a" and "href" in attr:
            self.anchors.append(attr)
            if "nav" in self.stack:
                self.nav_hrefs.append(attr["href"])
                if attr.get("aria-current"):
                    self.nav_current.append(attr)
        if tag in {"script", "img", "source"} and attr.get("src"):
            self.assets.append(attr["src"])
        if tag == "link":
            self.links.append(attr)
            if attr.get("rel") in {"stylesheet", "preload", "icon"} and attr.get("href"):
                self.assets.append(attr["href"])
        if tag == "meta":
            self.metas.append(attr)
        if tag == "h1":
            self._capture = "h1"
            self._buf = []
        if any(name.startswith("on") for name in attr):
            self.errors.append(f"inline handler on <{tag}>")
        if "style" in attr:
            self.errors.append(f"inline style on <{tag}>")
        if not void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            self.errors.append(f"end tag for void element </{tag}>")
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"mismatched </{tag}>; open={self.stack[-4:]}")
            return
        self.stack.pop()
        if tag == "h1" and self._capture == "h1":
            self.h1.append(" ".join("".join(self._buf).split()))
            self._capture = None
            self._buf = []

    def handle_data(self, data):
        if self._capture:
            self._buf.append(data)

    def meta(self, name=None, prop=None):
        for item in self.metas:
            if name is not None and item.get("name") == name:
                return item.get("content", "")
            if prop is not None and item.get("property") == prop:
                return item.get("content", "")
        return None


def parse(path: Path) -> Document:
    doc = Document()
    doc.feed(path.read_text(encoding="utf-8"))
    doc.close()
    if doc.stack:
        doc.errors.append(f"unclosed tags: {doc.stack}")
    return doc


def resolve(page: Path, url: str) -> Path | None:
    if url.startswith(("http://", "https://", "mailto:", "data:")):
        return None
    path = url.split("#", 1)[0]
    if path == "":
        return None
    if path.startswith("/"):
        relative = path.lstrip("/")
        if relative == "" or relative.endswith("/"):
            return ROOT / relative / "index.html"
        return ROOT / relative
    return (page.parent / path).resolve()


class SiteContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(
            ["python3", str(ROOT / "scripts" / "build_insights.py")],
            check=True,
            cwd=ROOT,
        )
        subprocess.run(
            ["python3", str(ROOT / "scripts" / "build_cyber.py")],
            check=True,
            cwd=ROOT,
        )
        cls.pages = sorted(
            path
            for path in ROOT.rglob("*.html")
            if not any(part in {"node_modules", ".git", "_site"} for part in path.parts)
        )
        cls.docs = {path: parse(path) for path in cls.pages}

    def test_expected_pages_exist(self):
        expected = {
            ROOT / "index.html",
            ROOT / "about" / "index.html",
            ROOT / "404.html",
            ROOT / "insights" / "index.html",
            ROOT / "cyber" / "index.html",
        }
        for path in (ROOT / "insights" / "digests").glob("????-??-??.md"):
            expected.add(ROOT / "insights" / path.stem / "index.html")
        for path in (ROOT / "cyber" / "days").glob("????-??-??.md"):
            expected.add(ROOT / "cyber" / path.stem / "index.html")
        self.assertEqual(set(self.pages), expected)

    def test_documents_are_well_formed(self):
        for path, doc in self.docs.items():
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("<!DOCTYPE html>"), path)
            self.assertIn('<html lang="en">', text, path)
            self.assertEqual(doc.errors, [], path)
            self.assertEqual(len(doc.ids), len(set(doc.ids)), path)
            self.assertEqual(text.count('<script src="/js/field.js" defer></script>'), 1, path)
            insights_page = "insights" in path.relative_to(ROOT).parts
            if insights_page:
                self.assertEqual(text.count('<script src="/js/insights.js" defer></script>'), 1, path)
            else:
                self.assertNotIn("/js/insights.js", text, path)
            scripts = re.findall(r"<script\b([^>]*)>", text, flags=re.I)
            others = [
                attrs
                for attrs in scripts
                if 'src="/js/field.js"' not in attrs and 'src="/js/insights.js"' not in attrs
            ]
            for attrs in others:
                self.assertIn('type="application/ld+json"', attrs, path)
                self.assertNotIn("src=", attrs.lower(), path)
            if path.name == "404.html":
                self.assertEqual(others, [], path)
            else:
                self.assertEqual(len(others), 1, path)
            self.assertNotIn("<base", text.lower(), path)
            self.assertLess(text.find("charset"), 512, path)

    def test_each_page_has_one_main_heading_and_nav(self):
        for path, doc in self.docs.items():
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text.count("<main"), 1, path)
            self.assertEqual(text.count('id="main"'), 1, path)
            self.assertIn('<main id="main" tabindex="-1">', text, path)
            self.assertEqual(len(doc.h1), 1, path)
            self.assertIn('href="#main"', text, path)
            self.assertEqual(doc.nav_hrefs, ["/", "/about/", "/insights/", "/cyber/"], path)
            self.assertNotIn("generated agentically", text, path)
            self.assertNotIn("colophon", text, path)
            self.assertNotIn("dx/dt", text, path)
            self.assertNotIn("mathjax", text.lower(), path)
            if path != ROOT / "index.html":
                self.assertEqual(text.count('class="field-note"'), 0, path)
                self.assertNotIn("background equation", text, path)
                continue
            self.assertEqual(text.count('class="field-note"'), 1, path)
            note_at = text.find('<div class="field-note">')
            note = text[note_at:text.find("</div>\n  </div>", note_at)]
            self.assertIn("<span>background equation</span><span>ML-KEM</span>", note, path)
            self.assertIn("R sub q = Z sub q[X] / (X to the n + 1)", note, path)
            self.assertEqual(note.count('class="field-eq"'), 1, path)
            self.assertEqual(note.count('<math display="block"'), 3, path)
            self.assertEqual(note.count('stretchy="false"'), 2, path)
            self.assertLess(note.find("<mi>t</mi>"), note.find("<msub><mi>R</mi><mi>q</mi></msub>"), path)
            self.assertLess(
                note.find("<msub><mi>R</mi><mi>q</mi></msub>"),
                note.find('<mi mathvariant="normal">ek</mi>'),
                path,
            )
            self.assertIn("<mo>∈</mo>", note, path)
            self.assertIn("<msubsup><mi>R</mi><mi>q</mi><mi>k</mi></msubsup>", note, path)
            self.assertIn("<mfrac>", note, path)
            self.assertIn('<mi mathvariant="normal">ℤ</mi>', note, path)
            self.assertIn("<msup><mi>X</mi><mi>n</mi></msup>", note, path)
            self.assertIn('<mi mathvariant="normal">seed</mi>', note, path)
            self.assertNotIn("<mtext>", note, path)
            self.assertIn(
                ">n = 256, q = 3329, k = 2, 3, or 4.</span><span>A lattice point plus a small error.</span></div>",
                note,
                path,
            )
            self.assertNotIn("field-eqs", note, path)
            self.assertNotIn("field-row", note, path)
            self.assertNotIn("(mod q)", note, path)
            self.assertNotIn("module-LWE", note, path)
            self.assertNotIn("PQXDH", note, path)
            self.assertNotIn("Signal", note, path)
            self.assertNotIn("<p", note, path)
            self.assertLess(text.find("</main>"), note_at, path)

    def test_current_page_is_marked(self):
        home = self.docs[ROOT / "index.html"]
        about = self.docs[ROOT / "about" / "index.html"]
        insights = self.docs[ROOT / "insights" / "index.html"]
        cyber = self.docs[ROOT / "cyber" / "index.html"]
        missing = self.docs[ROOT / "404.html"]
        self.assertEqual([item["href"] for item in home.nav_current], ["/"])
        self.assertEqual([item["href"] for item in about.nav_current], ["/about/"])
        self.assertEqual([item["href"] for item in insights.nav_current], ["/insights/"])
        self.assertEqual([item["href"] for item in cyber.nav_current], ["/cyber/"])
        self.assertEqual(missing.nav_current, [])
        for path, doc in self.docs.items():
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.parent.name):
                self.assertEqual(doc.nav_current, [], path)
        for item in home.nav_current + about.nav_current + cyber.nav_current:
            self.assertEqual(item["aria-current"], "page")

    def test_identity_copy(self):
        home = html.unescape((ROOT / "index.html").read_text(encoding="utf-8"))
        about = html.unescape((ROOT / "about" / "index.html").read_text(encoding="utf-8"))
        missing = html.unescape((ROOT / "404.html").read_text(encoding="utf-8"))
        self.assertEqual(self.docs[ROOT / "index.html"].h1, ["I'm Ritchie Ng"])
        self.assertIn("cat welcome.txt", home)
        self.assertIn("ls socials", home)
        self.assertIn("millions of users", home)
        self.assertIn("trillions of transaction value", home)
        self.assertEqual(about.count("bat industry.md"), 1)
        self.assertEqual(about.count("bat academia.md"), 1)
        self.assertEqual(about.count("bat education.md"), 1)
        self.assertEqual(about.count("bat fun_facts.md"), 1)
        for fact in ABOUT_FACTS:
            self.assertIn(fact, about)
        self.assertIn("No such file or directory", missing)
        self.assertEqual(self.docs[ROOT / "404.html"].h1, ["Page not found"])

    def test_social_links_are_hardened(self):
        home = self.docs[ROOT / "index.html"]
        external = [item for item in home.anchors if item["href"].startswith("http")]
        hrefs = [item["href"] for item in external]
        self.assertEqual(
            hrefs,
            [
                "https://github.com/ritchieng",
                "https://www.linkedin.com/in/ritchieng",
                "https://scholar.google.com/citations?user=-EJMOpYAAAAJ&hl=en",
            ],
        )
        for item in external:
            self.assertEqual(item.get("target"), "_blank", item["href"])
            rel = set(item.get("rel", "").split())
            self.assertTrue({"noopener", "noreferrer", "me"} <= rel, item["href"])
        home_text = (ROOT / "index.html").read_text(encoding="utf-8")
        svgs = re.findall(r"<svg\b[^>]*>", home_text)
        self.assertEqual(len(svgs), 3)
        for svg in svgs:
            self.assertIn('width="16"', svg)
            self.assertIn('height="16"', svg)
            self.assertIn('viewBox="0 0 24 24"', svg)
        css = (ROOT / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertIn(
            ".social-link svg {\n"
            "  display: block;\n"
            "  width: 1em;\n"
            "  height: 1em;\n"
            "  max-width: 1em;\n"
            "  max-height: 1em;\n"
            "  flex: 0 0 1em;\n"
            "}",
            css,
        )

    def test_local_assets_and_fragments_resolve(self):
        for path, doc in self.docs.items():
            ids = set(doc.ids)
            for anchor in doc.anchors:
                href = anchor["href"]
                if href.startswith("#"):
                    self.assertIn(href[1:], ids, f"{path} missing {href}")
                    continue
                target = resolve(path, href)
                if target is None:
                    continue
                self.assertTrue(target.is_file(), f"{path} -> {href} ({target})")
            for asset in doc.assets:
                if asset.startswith(("http://", "https://", "data:")):
                    self.fail(f"{path} loads third-party asset {asset}")
                target = resolve(path, asset)
                self.assertIsNotNone(target)
                self.assertTrue(target.is_file(), f"{path} -> {asset}")

    def test_metadata_and_security_headers(self):
        expectations = {
            ROOT / "index.html": ("Ritchie Ng", HOME_DESCRIPTION, f"{ORIGIN}/", False),
            ROOT / "about" / "index.html": (
                "About | Ritchie Ng",
                ABOUT_DESCRIPTION,
                f"{ORIGIN}/about/",
                False,
            ),
            ROOT / "404.html": ("Not found | Ritchie Ng", None, None, True),
        }
        for path, (title, description, canonical, noindex) in expectations.items():
            doc = self.docs[path]
            text = path.read_text(encoding="utf-8")
            self.assertIn(f"<title>{title}</title>", text)
            self.assertEqual(doc.meta(prop="og:title"), title)
            self.assertEqual(doc.meta(prop="og:type"), "website")
            self.assertEqual(doc.meta(name="author"), "Ritchie Ng")
            self.assertEqual(doc.meta(name="theme-color"), "#101216")
            self.assertEqual(doc.meta(name="referrer"), "strict-origin-when-cross-origin")
            self.assertEqual(doc.meta(name="twitter:card"), "summary")
            csp_meta = next(
                item for item in doc.metas if item.get("http-equiv", "").lower() == "content-security-policy"
            )
            policy = csp_meta["content"]
            self.assertIn("default-src 'self'", policy)
            self.assertIn("script-src 'self'", policy)
            self.assertNotIn("script-src 'none'", policy)
            self.assertNotIn("unsafe-inline", policy)
            self.assertNotIn("unsafe-eval", policy)
            icons = [item for item in doc.links if item.get("rel") == "icon"]
            self.assertEqual(icons[0]["href"], "/favicon.svg")
            styles = [item for item in doc.links if item.get("rel") == "stylesheet"]
            self.assertEqual([item["href"] for item in styles], ["/css/styles.css"])
            preloads = [item for item in doc.links if item.get("rel") == "preload"]
            self.assertEqual(preloads[0]["href"], "/fonts/fira-code-latin.woff2")
            self.assertIn("crossorigin", preloads[0])
            if noindex:
                self.assertEqual(doc.meta(name="robots"), "noindex")
                self.assertNotIn('rel="canonical"', text)
            else:
                self.assertEqual(
                    doc.meta(name="robots"),
                    "index, follow, max-snippet:-1, max-image-preview:large",
                )
                self.assertEqual(doc.meta(name="tdm-reservation"), "0")
                self.assertEqual(doc.meta(name="twitter:title"), title)
                self.assertEqual(doc.meta(name="twitter:description"), description)
                self.assertEqual(doc.meta(prop="og:site_name"), "Ritchie Ng")
                self.assertEqual(doc.meta(prop="og:locale"), "en_US")
                described = next(item for item in doc.links if item.get("rel") == "describedby")
                self.assertEqual(described["href"], "/llms.txt")
                self.assertEqual(doc.meta(name="description"), description)
                self.assertLessEqual(len(description), 160)
                self.assertGreaterEqual(len(description), 50)
                self.assertEqual(doc.meta(prop="og:description"), description)
                self.assertEqual(doc.meta(prop="og:url"), canonical)
                canonical_link = next(item for item in doc.links if item.get("rel") == "canonical")
                self.assertEqual(canonical_link["href"], canonical)

    def test_css_and_font(self):
        css = (ROOT / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertIn('@font-face', css)
        self.assertIn('url("/fonts/fira-code-latin.woff2")', css)
        self.assertIn("font-display: swap", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn(":focus-visible", css)
        self.assertIn(".skip-link {\n  position: absolute;\n  width: 1px;", css)
        self.assertIn(".skip-link:focus {\n  clip-path: none;", css)
        self.assertNotIn("translateY(-200%)", css)
        self.assertIn("main:focus {\n  outline: none;", css)
        self.assertIn(".bash-line {\n  margin-bottom: 0.25rem;\n}", css)
        self.assertNotIn(".bash-line {\n  display: flex;", css)
        mobile = css.split("@media (max-width: 600px)", 1)[1].split("@media", 1)[0]
        self.assertIn("body:has(.skip-link:focus) .container", mobile)
        self.assertIn("min-height: 44px", mobile)
        self.assertIn("color-scheme: dark", css)
        self.assertIn("Fira Code", css)
        self.assertNotIn("bg.svg", css)
        self.assertNotIn("field-drift", css)
        self.assertNotIn("background-attachment: fixed", css)
        self.assertIn(
            ".field {\n"
            "  position: fixed;\n"
            "  z-index: -1;\n"
            "  inset: 0;\n",
            css,
        )
        reduced = css.split("@media (prefers-reduced-motion: reduce)", 1)[1]
        self.assertIn(".cursor", reduced)
        self.assertIn("animation: none", reduced)
        self.assertIn("rgba(16, 18, 22, 0.74) 15%", css)
        self.assertIn("rgba(16, 18, 22, 0.74) 85%", css)
        self.assertNotIn(".field-note::before", css)
        self.assertIn(".field-kicker {\n  display: flex;\n", css)
        self.assertIn(
            ":root {\n"
            "  color-scheme: dark;\n"
            "  --bg: #101216;\n"
            "  --fg: #00ff88;\n"
            "  --text: #f4f4f5;\n"
            "  --prompt: #00ccff;\n"
            "  --command: #f1c40f;\n"
            "  --link: #cccccc;\n"
            "  --muted: #989898;\n"
            "  --danger: #ff5577;\n"
            "}",
            css,
        )
        self.assertIn(
            ".output-text {\n"
            "  color: var(--text);\n"
            "  margin-top: 0.25rem;\n"
            "  margin-bottom: 1rem;\n"
            "  overflow-wrap: break-word;\n"
            "  font-weight: 400;\n"
            "  -webkit-font-smoothing: antialiased;\n"
            "}",
            css,
        )
        self.assertNotIn("font-weight: 500", css)
        self.assertIn(".output-text.prose {\n  line-height: 1.65;\n}", css)
        self.assertIn("color: var(--text)", css)
        self.assertIn("color: var(--command)", css)
        self.assertIn("color: var(--muted)", css)
        self.assertNotIn("#b7bdc7", css)
        self.assertNotIn("#d5e38a", css)
        self.assertNotIn("font-size: 1em", css)
        self.assertIn("text-align: center", css)
        self.assertIn(
            ".field-caption {\n"
            "  color: var(--muted);\n"
            "  font-family: inherit;\n"
            "  font-size: 0.9rem;\n"
            "  font-weight: 400;\n"
            "  line-height: 1.55;\n"
            "  text-align: center;\n"
            "}",
            css,
        )
        self.assertIn(".field-caption span {\n  display: block;\n  text-wrap: balance;\n}", css)
        self.assertIn(
            ".field-eq {\n"
            "  display: flex;\n"
            "  flex-wrap: wrap;\n"
            "  justify-content: center;\n",
            css,
        )
        math_css = css.split(".field-note math {", 1)[1].split("}", 1)[0]
        self.assertIn("display: block;", math_css)
        self.assertIn("width: fit-content;", math_css)
        self.assertIn("margin: 0;", math_css)
        self.assertIn("font-size: 1rem;", math_css)
        self.assertNotIn("font-family", math_css)
        self.assertIn(".field-note math {\n    font-size: 0.9rem;\n  }", mobile)
        self.assertNotIn(".field-eqs", css)
        field = (ROOT / "js" / "field.js").read_text(encoding="utf-8")
        self.assertIn("t = As + e", field)
        self.assertIn("ERR = 8", field)
        self.assertIn("rgba(217, 249, 157, 0.59)", field)
        self.assertNotIn("rgba(217, 249, 157, 0.62)", field)
        self.assertIn("prefers-reduced-motion", field)
        self.assertNotIn("eval(", field)
        self.assertNotIn("fetch(", field)
        self.assertNotIn("three", field.lower())
        self.assertLess(len(field.encode()), 6_000, len(field.encode()))
        data = FONT.read_bytes()
        self.assertTrue(data.startswith(b"wOF2"), "font is not woff2")
        self.assertGreater(len(data), 10_000)
        self.assertLess(len(data), 80_000)
        license_text = (ROOT / "fonts" / "OFL.txt").read_text(encoding="utf-8")
        self.assertIn("SIL Open Font License", license_text)
        payload = len(data) + len(css.encode()) + (ROOT / "index.html").stat().st_size
        payload += (ROOT / "favicon.svg").stat().st_size + (ROOT / "js" / "field.js").stat().st_size
        self.assertLess(payload, 90_000, payload)

    def test_no_third_party_runtime_and_no_dead_blog(self):
        for path in iter_text_files():
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for host in BANNED_HOSTS:
                self.assertNotIn(host, text, f"{path} mentions {host}")
        self.assertFalse((ROOT / "lib").exists())
        self.assertFalse((ROOT / "js" / "menu.js").exists())
        self.assertFalse((ROOT / "scripts" / "performance.js").exists())
        manage = (ROOT / "manage.sh").read_text(encoding="utf-8")
        self.assertNotIn("aigc", manage.lower())
        self.assertNotIn("building-agents", manage)
        self.assertNotIn("puppeteer", manage)

    def test_crawl_files(self):
        self.assertEqual((ROOT / "CNAME").read_text(encoding="utf-8").strip(), "www.ritchieng.com")
        robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assertIn(f"Sitemap: {ORIGIN}/sitemap.xml", robots)
        self.assertIn(f"{ORIGIN}/llms.txt", robots)
        for agent in (
            "GPTBot",
            "OAI-SearchBot",
            "ChatGPT-User",
            "ClaudeBot",
            "Claude-SearchBot",
            "Claude-User",
            "PerplexityBot",
            "Google-Extended",
            "Applebot-Extended",
        ):
            self.assertIn(f"User-agent: {agent}\nAllow: /", robots)
        root = ET.parse(ROOT / "sitemap.xml").getroot()
        locs = {node.text for node in root.findall("sm:url/sm:loc", SITEMAP_NS)}
        expected_locs = {f"{ORIGIN}/", f"{ORIGIN}/about/", f"{ORIGIN}/insights/", f"{ORIGIN}/cyber/"}
        for path in (ROOT / "insights" / "digests").glob("????-??-??.md"):
            expected_locs.add(f"{ORIGIN}/insights/{path.stem}/")
        for path in (ROOT / "cyber" / "days").glob("????-??-??.md"):
            expected_locs.add(f"{ORIGIN}/cyber/{path.stem}/")
        self.assertEqual(locs, expected_locs)
        svg = (ROOT / "favicon.svg").read_text(encoding="utf-8")
        self.assertIn("<svg", svg)
        self.assertNotIn("<script", svg.lower())
        self.assertNotIn("<text", svg.lower())
        self.assertIn('fill="#101216"', svg)
        self.assertIn('stroke="#00ff88"', svg)
        self.assertNotIn('fill="#00ccff"', svg)

    def test_deploy_runs_checks_first(self):
        workflow = (ROOT / ".github" / "workflows" / "static.yml").read_text(encoding="utf-8")
        check_at = workflow.index("python3 tests/test_site.py")
        assemble_at = workflow.index("./scripts/assemble.sh")
        self.assertNotIn("ghostscript", workflow)
        self.assertNotIn("google-chrome-stable", workflow)
        self.assertNotIn("allow-downgrades", workflow)
        self.assertIn("actions/checkout@v6", workflow)
        self.assertLess(workflow.index("playwright==1.65.3"), check_at)
        self.assertLess(workflow.index("playwright install --with-deps chromium"), check_at)
        self.assertLess(workflow.index("pypdf==7.2.0"), check_at)
        upload_at = workflow.index("path: _site")
        deploy_at = workflow.index("actions/deploy-pages")
        self.assertLess(check_at, assemble_at)
        self.assertLess(assemble_at, upload_at)
        self.assertLess(upload_at, deploy_at)
        assemble = (ROOT / "scripts" / "assemble.sh").read_text(encoding="utf-8")
        local = (ROOT / "scripts" / "test_local.sh").read_text(encoding="utf-8")
        self.assertLess(assemble.index("build_insights.py"), assemble.index("build_cyber.py"))
        self.assertLess(assemble.index("cp -R about css js"), assemble.index("stamp_styles.py"))
        self.assertLess(local.index("build_insights.py"), local.index("build_cyber.py"))
        self.assertLess(local.index("set -euo pipefail"), local.index("build_insights.py"))
        for script in ("manage.sh", "test.sh", "scripts/test_local.sh", "scripts/assemble.sh"):
            completed = subprocess.run(["bash", "-n", str(ROOT / script)], check=False, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_publish_tree_is_only_the_site(self):
        subprocess.run(["bash", str(ROOT / "scripts" / "assemble.sh")], check=True, cwd=ROOT)
        site = ROOT / "_site"
        expected = {
            "index.html",
            "404.html",
            "favicon.svg",
            "js/field.js",
            "js/insights.js",
            "robots.txt",
            "sitemap.xml",
            "llms.txt",
            "llms-full.txt",
            "CNAME",
            "about/index.html",
            "css/styles.css",
            "fonts/fira-code-latin.woff2",
            "fonts/OFL.txt",
            "insights/index.html",
            "cyber/index.html",
            "fonts/deck/IBMPlexSans-Regular.woff2",
            "fonts/deck/IBMPlexMono-Regular.woff2",
            "fonts/deck/OFL.txt",
        }
        for path in (ROOT / "cyber" / "days").glob("????-??-??.md"):
            expected.add(f"cyber/{path.stem}/index.html")
        for path in (ROOT / "insights" / "digests").glob("????-??-??.md"):
            expected.add(f"insights/{path.stem}/index.html")
            expected.add(f"insights/{path.stem}/slides.pdf")
            for slide in (ROOT / "insights" / path.stem).glob("slide-*.png"):
                expected.add(f"insights/{path.stem}/{slide.name}")
        found = {
            path.relative_to(site).as_posix()
            for path in site.rglob("*")
            if path.is_file()
        }
        self.assertEqual(found, expected)
        stamped = (site / "cyber" / "index.html").read_text(encoding="utf-8")
        hrefs = re.findall(r'href="([^"]*styles\.css[^"]*)"', stamped)
        self.assertEqual(len(hrefs), 1)
        self.assertRegex(hrefs[0], r"^/css/styles\.css\?v=[0-9a-f]{12}$")
        self.assertFalse((site / "test.sh").exists())
        self.assertFalse((site / "tests").exists())

    def test_agent_record_matches_visible_copy(self):
        home_blocks = visible_blocks(ROOT / "index.html")
        about_blocks = visible_blocks(ROOT / "about" / "index.html")
        full = (ROOT / "llms-full.txt").read_text(encoding="utf-8")
        for block in home_blocks + about_blocks:
            self.assertIn(block, full)
        for block in visible_blocks(ROOT / "insights" / "index.html"):
            self.assertIn(block, full)
        for path in sorted((ROOT / "insights").glob("????-??-??/index.html")):
            for block in visible_blocks(path):
                self.assertIn(block, full, path)
        index = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertTrue(index.startswith("# Ritchie Ng\n"))
        self.assertIn("\n> ", index)
        self.assertIn("Base URL: https://www.ritchieng.com\n", index)
        self.assertIn("](/):", index)
        self.assertIn("](/about/):", index)
        self.assertIn("](/insights/):", index)
        self.assertIn("](/cyber/):", index)
        for block in visible_blocks(ROOT / "cyber" / "index.html"):
            self.assertIn(block, full)
        for path in sorted((ROOT / "cyber").glob("????-??-??/index.html")):
            for block in visible_blocks(path):
                self.assertIn(block, full, path)
        self.assertIn("](/llms-full.txt):", index)
        self.assertIn("CEO Technical Advisor", index)
        self.assertNotIn("Chief Executive Officer", index)

        home_person = person_node(ROOT / "index.html")
        about_person = person_node(ROOT / "about" / "index.html")
        self.assertEqual(home_person, about_person)
        self.assertEqual(home_person["@id"], f"{ORIGIN}/#ritchie")
        self.assertEqual(home_person["name"], "Ritchie Ng")
        self.assertEqual(
            home_person["jobTitle"],
            [
                "CEO Technical Advisor and Distinguished AI Scientist",
                "Co-founder",
            ],
        )
        self.assertNotIn("CEO", home_person["jobTitle"])
        self.assertNotIn("Chief Executive Officer", json.dumps(home_person))
        self.assertNotIn("dx/dt", home_person["description"])
        self.assertNotIn("b = As", home_person["description"])
        self.assertNotIn("t = As", home_person["description"])
        self.assertNotIn("PQXDH", home_person["description"])
        same_as = set(home_person["sameAs"])
        socials = {
            item["href"]
            for item in self.docs[ROOT / "index.html"].anchors
            if item["href"].startswith("http")
        }
        self.assertEqual(same_as, socials)
        for block in about_blocks:
            if block == "About Ritchie Ng":
                continue
            self.assertIn(block, home_person["description"])

        about_html = (ROOT / "about" / "index.html").read_text(encoding="utf-8")
        headings = [
            " ".join(re.sub(r"<[^>]+>", "", html.unescape(raw)).split())
            for raw in re.findall(r"<h2\b[^>]*>(.*?)</h2>", about_html, flags=re.S)
        ]
        self.assertEqual(len(headings), 4)
        for name in ("bat industry.md", "bat academia.md", "bat education.md", "bat fun_facts.md"):
            self.assertTrue(any(name in heading for heading in headings), name)
        self.assertEqual((ROOT / "index.html").read_text(encoding="utf-8").count("<h2"), 0)

    def test_insights_archive(self):
        index = (ROOT / "insights" / "index.html").read_text(encoding="utf-8")
        order = re.findall(r'href="(/insights/\d{4}-\d{2}-\d{2}/)"', index)
        self.assertEqual(
            order,
            [
                "/insights/2026-12-28/",
                "/insights/2026-12-21/",
                "/insights/2026-12-07/",
                "/insights/2026-11-30/",
                "/insights/2026-11-23/",
                "/insights/2026-11-16/",
                "/insights/2026-11-09/",
                "/insights/2026-11-02/",
            ],
        )
        main = index.split("<main", 1)[1].split("</main>", 1)[0]
        for window in (
            "23-30 Nov 2026",
            "16-23 Nov 2026",
            "9-16 Nov 2026",
            "2-9 Nov 2026",
            "5 Oct-2 Nov 2026",
        ):
            self.assertNotIn(window, main)
        self.assertIn('<h1 class="visually-hidden">Insights</h1>', main)
        self.assertNotIn("<h1>Insights</h1>", main)
        self.assertIn('class="digest-list"', main)
        self.assertNotIn('class="is-pending"', main)
        self.assertNotIn("cat latest.md", main)
        self.assertNotIn("cat readme.txt", main)
        self.assertNotIn("Nvidia put Jensen Huang", main)
        self.assertNotIn("What actually matters", main)
        self.assertEqual(main.count("<p"), 0)
        banned = (
            "since_id",
            "next_token",
            "result_count",
            "stopped short",
            "Coverage notes",
            "referenced_tweets",
            "saved pages",
            "21,966",
            "5,415",
            "3,906",
            "4,645",
            "3,533",
            "\u2014",
            "notably",
            "delve",
            "game-changer",
            "landscape",
        )
        pages = [ROOT / "insights" / "index.html"]
        pages.extend(sorted((ROOT / "insights").glob("????-??-??/index.html")))
        self.assertEqual(len(pages), 9)
        for path in pages:
            text = path.read_text(encoding="utf-8")
            lowered = text.lower()
            for phrase in banned:
                self.assertNotIn(phrase.lower(), lowered, path)
            doc = self.docs[path]
            description = doc.meta(name="description")
            self.assertGreaterEqual(len(description), 50, path)
            self.assertLessEqual(len(description), 160, path)
            if path.name == "index.html" and path.parent.name == "insights":
                continue
            page_main = text.split("<main", 1)[1].split("</main>", 1)[0]
            for heading in (
                "What actually matters",
                "Notable threads and accounts",
                "Agents and research",
                "Time-sensitive",
            ):
                self.assertNotIn(heading, page_main, path)
            self.assertNotIn("https://x.com/", page_main, path)
            slug = path.parent.name
            source = (ROOT / "insights" / "digests" / f"{slug}.md").read_text(encoding="utf-8")
            window = re.search(r"(?m)^window: (.+)$", source).group(1)
            self.assertNotIn(window, page_main, path)
            self.assertNotIn("All insights", page_main, path)
            self.assertGreater(
                len(re.findall(r"https://x\.com/[A-Za-z0-9_]+/status/\d+", source)),
                10,
                slug,
            )
            self.assertNotIn("<iframe", page_main, path)
            self.assertEqual(page_main.count(f'href="/insights/{slug}/slides.pdf"'), 1, path)
            self.assertIn("deck-expand", page_main, path)
            self.assertIn(">Expand</button>", page_main, path)
            self.assertIn("deck-download", page_main, path)
            self.assertIn(">Download</a>", page_main, path)
            self.assertNotIn("Download PDF", page_main, path)
            year, month, day = slug.split("-")
            months = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
            saved = f"ritchieng-x-digest-{int(day)}-{months[int(month) - 1]}-{year}.pdf"
            self.assertIn(f'download="{saved}"', page_main, path)
            self.assertIn(f'src="/insights/{slug}/slide-01.png"', page_main, path)
            self.assertNotIn(".jpg", page_main, path)
            self.assertEqual(page_main.count("<img"), 1, path)
            slides = sorted(path.parent.glob("slide-*.png"))
            numbers = [int(slide.stem.split("-")[1]) for slide in slides]
            self.assertEqual(numbers, list(range(1, len(slides) + 1)), slug)
            self.assertIn(f'data-count="{len(slides)}"', page_main, path)
            self.assertEqual(png_size(slides[0].read_bytes()), (2880, 1620), slides[0])
            pdf = path.parent / "slides.pdf"
            self.assertTrue(pdf.is_file(), pdf)
            published = pdf.read_bytes()
            self.assertTrue(published.startswith(b"%PDF-"), pdf)
            source_pdf = (ROOT / "insights" / "digests" / f"{slug}.pdf").read_bytes()
            self.assertEqual(source_pdf, published, slug)
            self.assertTrue(pdf_contains(published, b"https://www.ritchieng.com/"), slug)
            self.assertFalse(pdf_contains(published, b"COVERAGE"), slug)
            self.assertNotIn(b"ghostscript", published)
            first = pdf_page_text(pdf, 0)
            self.assertIn("Ritchie Ng", first, slug)
            self.assertIn("ritchieng.com", first, slug)
            self.assertIn("1 / ", first, slug)
            self.assertIn(ORIGIN + "/", pdf_page_links(pdf, 0), slug)
        script = (ROOT / "js" / "insights.js").read_text(encoding="utf-8")
        self.assertIn("var BATCH = 12;", script)
        self.assertIn("IntersectionObserver", script)
        self.assertIn("ArrowRight", script)
        self.assertIn("is-pending", script)
        self.assertIn("requestFullscreen", script)
        self.assertIn('".png"', script)
        self.assertNotIn("eval(", script)
        self.assertNotIn("fetch(", script)
        self.assertLess(len(script.encode()), 6_000)
        css = (ROOT / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".deck-tool {\n", css)
        self.assertIn(".deck:fullscreen", css)
        self.assertIn(".deck.is-expanded", css)
        self.assertNotIn(".slides iframe", css)
        self.assertNotIn(".digest-kicker", css)
        self.assertNotIn("Download PDF", css)
        builder = (ROOT / "scripts" / "build_insights.py").read_text(encoding="utf-8")
        deck = (ROOT / "scripts" / "build_deck.py").read_text(encoding="utf-8")
        self.assertIn("render_deck", builder)
        self.assertNotIn("stamp_pdf", builder)
        self.assertNotIn("ghostscript", builder)
        self.assertNotIn("ghostscript", deck)
        for token in ("#e8a54b", "#7eb8b0", "#0e1014", "Ritchie Ng", "https://www.ritchieng.com"):
            self.assertIn(token, deck)
        brief = (ROOT / "insights" / "digests" / "SLIDES.md").read_text(encoding="utf-8")
        for token in ("#0e1014", "#e8a54b", "#7eb8b0", "Ritchie Ng", "https://www.ritchieng.com/"):
            self.assertIn(token, brief)
        self.assertNotIn("#00ff88", brief)
        self.assertIn("python3 scripts/build_insights.py", brief)

    def test_deck_lines_start_on_sentences(self):
        import sys

        sys.path.insert(0, str(ROOT / "scripts"))
        from build_deck import parse_front_matter, plan, starts_clean

        dangling = re.compile(r"\b(and|or|but|than|then|with|to)$", re.I)
        for path in sorted((ROOT / "insights" / "digests").glob("????-??-??.md")):
            meta, body = parse_front_matter(path)
            for index, slide in enumerate(plan(meta, body), 1):
                if slide["kind"] == "content":
                    for item in slide["items"]:
                        if item["lead"]:
                            self.assertTrue(
                                starts_clean(item["lead"]),
                                f"{path.stem} slide {index} lead starts mid-sentence: {item['lead'][:80]}",
                            )
                    anchor = slide.get("anchor")
                    if anchor and anchor.get("type") == "number":
                        caption = anchor["caption"]
                        self.assertTrue(starts_clean(caption), f"{path.stem} slide {index} caption: {caption}")
                        self.assertIn(anchor["figure"], caption, path.stem)
                        self.assertIsNone(dangling.search(caption), caption)
                if slide["kind"] == "agenda":
                    for row in slide["rows"]:
                        self.assertTrue(
                            starts_clean(row["what"]),
                            f"{path.stem} slide {index} row starts mid-sentence: {row['when']} | {row['what'][:80]}",
                        )

    def test_cyber_archive(self):
        import sys

        sys.path.insert(0, str(ROOT / "scripts"))
        from build_cyber import (
            INDEX_INTRO,
            SECTION_ORDER,
            parse_blocks,
            parse_sections,
            render_day,
            render_index,
        )

        self.assertEqual(SECTION_ORDER, ("Morning lesson", "Evening lesson"))
        self.assertNotIn("Cyber Daily", SECTION_ORDER)
        morning = parse_sections("## Morning lesson\n\nCheck aud.\n")
        self.assertEqual([name for name, _ in morning], ["Morning lesson"])
        evening = parse_sections("## Evening lesson\n\nRead the log.\n")
        self.assertEqual([name for name, _ in evening], ["Evening lesson"])
        both = parse_sections("## Morning lesson\n\nOne.\n\n## Evening lesson\n\nTwo.\n")
        self.assertEqual([name for name, _ in both], ["Morning lesson", "Evening lesson"])
        self.assertEqual(parse_sections(""), [])
        for body in (
            "## Evening lesson\n\nTwo.\n\n## Morning lesson\n\nOne.\n",
            "## Cyber Daily\n\nA note.\n",
            "Loose line.\n\n## Morning lesson\n\nOne.\n",
            "## Morning lesson\n\n",
            "## Morning lesson\n\nOne.\n\n## Morning lesson\n\nAgain.\n",
        ):
            with self.assertRaises(SystemExit):
                parse_sections(body)

        index_html, _plain = render_index(
            [
                {"date": "2026-11-02", "title": "Older day", "teaser": "o" * 60, "sections": []},
                {"date": "2026-12-07", "title": "Newer day", "teaser": "n" * 60, "sections": []},
            ]
        )
        self.assertLess(index_html.index("/cyber/2026-12-07/"), index_html.index("/cyber/2026-11-02/"))
        self.assertIn(INDEX_INTRO, index_html)
        self.assertNotIn("cyber-intro", index_html)
        index_main = index_html.split("<main", 1)[1].split("</main>", 1)[0]
        self.assertNotIn(INDEX_INTRO, index_main)
        self.assertNotIn("Cyber Daily", index_html)
        self.assertEqual(len(INDEX_INTRO), 94)

        day_html, plain = render_day(
            {
                "date": "2026-12-07",
                "title": "Valid token, wrong app",
                "teaser": (
                    "A good signature doesn't mean the token was meant for you. "
                    "How to check the audience, and how an agent verifies it."
                ),
                "sections": [
                    (
                        "Morning lesson",
                        [
                            ("p", "Check `aud`, `iss`, and `exp`."),
                            (
                                "p",
                                "See [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).",
                            ),
                        ],
                    ),
                    (
                        "Evening lesson",
                        [
                            (
                                "p",
                                "`auth.login ok sub=8812 aud=app-billing client=app-portal`",
                            ),
                            (
                                "p",
                                "See [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.3).",
                            ),
                        ],
                    ),
                ],
            }
        )
        self.assertLess(day_html.index("<h2>Morning lesson</h2>"), day_html.index("<h2>Evening lesson</h2>"))
        self.assertNotIn("Cyber Daily", day_html)
        self.assertNotIn("/js/insights.js", day_html)
        self.assertIn('href="/cyber/">/cyber</a>', day_html)
        self.assertNotIn('aria-current="page"', day_html)
        self.assertIn("auth.login ok sub=8812 aud=app-billing client=app-portal", day_html)
        self.assertIn('rel="noopener noreferrer"', day_html)
        self.assertIn('target="_blank"', day_html)
        self.assertIn("Check aud, iss, and exp.", plain)
        self.assertIn("Valid token, wrong app", plain)

        flow = parse_blocks(
            "Both can be true.\n\n```flow\nAva | Connect my docs\nLeo | Already signed in\n```\n"
        )
        self.assertEqual(flow[0], ("p", "Both can be true."))
        self.assertEqual(
            flow[1],
            ("flow", [("Ava", "Connect my docs"), ("Leo", "Already signed in")]),
        )
        flow_html = render_day(
            {
                "date": "2026-12-07",
                "title": "Valid OAuth response. Wrong user.",
                "teaser": "If Ava's callback lands in Leo's session, save nothing and start over.",
                "sections": [("Morning lesson", flow)],
            }
        )[0]
        self.assertIn('<ol class="cyber-flow">', flow_html)
        self.assertLess(flow_html.index("Connect my docs"), flow_html.index("Already signed in"))
        self.assertEqual(flow_html.count('class="is-stop"'), 1)
        stop = flow_html.split('class="is-stop"', 1)[1].split("</li>", 1)[0]
        self.assertIn("Already signed in", stop)
        self.assertNotIn("Connect my docs", stop)
        for broken in (
            "```flow\nAva | Connect my docs\n```\n",
            "```flow\nAva | Connect my docs\nLeo | Already signed in\n",
            "```flow\nOnly one line\n```\n",
            "```\nAva | Connect my docs\n```\n",
        ):
            with self.assertRaises(SystemExit):
                parse_blocks(broken)

        page = ROOT / "cyber" / "index.html"
        text = page.read_text(encoding="utf-8")
        doc = self.docs[page]
        self.assertIn(INDEX_INTRO, text)
        self.assertNotIn("cyber-intro", text)
        self.assertNotIn(INDEX_INTRO, text.split("<main", 1)[1])
        self.assertEqual(doc.meta(name="description"), INDEX_INTRO)
        self.assertGreaterEqual(len(doc.meta(name="description")), 50)
        self.assertLessEqual(len(doc.meta(name="description")), 160)
        self.assertIn('class="cyber-sheet"', text)
        self.assertNotIn("Cyber Daily", text)
        self.assertNotIn("/js/insights.js", text)
        guide = (ROOT / "CYBER.md").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/build_cyber.py", guide)
        self.assertIn("## Morning lesson", guide)
        self.assertIn("## Evening lesson", guide)
        self.assertIn("Write like a post on X", guide)
        self.assertIn("Keep the references", guide)
        self.assertIn("A valid response can still belong to the wrong person.", guide)
        self.assertIn("```flow", guide)
        self.assertIn("Who | What", guide)
        self.assertNotIn("8:30", guide)
        self.assertNotIn("Sydney", guide)
        self.assertNotIn("Cyber Daily", guide)
        self.assertNotRegex(guide.lower(), r"\bbrief\b")
        for token in ("#0e1014", "#f3f0e8", "#9b968c", "#e8a54b", "#7eb8b0", "IBM Plex"):
            self.assertIn(token, guide)
            self.assertIn(token, (ROOT / "css" / "styles.css").read_text(encoding="utf-8"))
        css = (ROOT / "css" / "styles.css").read_text(encoding="utf-8")
        self.assertIn('url("/fonts/deck/IBMPlexSans-Regular.woff2")', css)
        self.assertIn('url("/fonts/deck/IBMPlexMono-Regular.woff2")', css)

    def test_cyber_body_is_capped(self):
        import sys

        sys.path.insert(0, str(ROOT / "scripts"))
        from build_cyber import MAX_BODY_CHARS, load_days, parse_front_matter

        self.assertEqual(MAX_BODY_CHARS, 4000)
        _meta, body = parse_front_matter(ROOT / "cyber" / "days" / "2026-12-09.md")
        self.assertGreater(len(body), 0)
        self.assertLessEqual(len(body), MAX_BODY_CHARS)
        guide = (ROOT / "CYBER.md").read_text(encoding="utf-8")
        self.assertIn("4000 characters", guide)

        prefix = "## Morning lesson\n\n"
        teaser = "A valid lesson stays short enough to read in one sitting today."
        self.assertGreaterEqual(len(teaser), 50)
        self.assertLessEqual(len(teaser), 160)

        def source(date: str, lesson: str) -> str:
            return (
                "---\n"
                "title: Sized day\n"
                f"date: {date}\n"
                f"teaser: {teaser}\n"
                "---\n"
                f"{lesson}"
            )

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            exact = prefix + ("x" * (MAX_BODY_CHARS - len(prefix)))
            self.assertEqual(len(exact), MAX_BODY_CHARS)
            (folder / "2026-12-09.md").write_text(source("2026-12-09", exact), encoding="utf-8")
            loaded = load_days(folder)
            self.assertEqual([day["date"] for day in loaded], ["2026-12-09"])

            over = prefix + ("x" * (MAX_BODY_CHARS - len(prefix) + 1))
            self.assertEqual(len(over), MAX_BODY_CHARS + 1)
            (folder / "2026-12-10.md").write_text(source("2026-12-10", over), encoding="utf-8")
            error = io.StringIO()
            with contextlib.redirect_stderr(error):
                with self.assertRaises(SystemExit):
                    load_days(folder)
            self.assertIn("4001", error.getvalue())
            self.assertIn("2026-12-10.md", error.getvalue())

    def test_local_preview_stops_when_the_build_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "python3"
            stub.write_text("#!/bin/sh\necho forced-build-failure >&2\nexit 1\n", encoding="utf-8")
            stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
            completed = subprocess.run(
                ["bash", str(ROOT / "scripts" / "test_local.sh")],
                cwd=ROOT,
                env={**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ.get('PATH', '')}"},
                capture_output=True,
                text=True,
                timeout=15,
            )
        self.assertNotEqual(completed.returncode, 0)
        self.assertNotIn("Starting local development server", completed.stdout)
        self.assertNotIn("http.server", completed.stdout + completed.stderr)


def pdf_page_text(pdf: Path, index: int) -> str:
    from pypdf import PdfReader

    return PdfReader(str(pdf)).pages[index].extract_text() or ""


def pdf_page_links(pdf: Path, index: int) -> set[str]:
    from pypdf import PdfReader

    page = PdfReader(str(pdf)).pages[index]
    found = set()
    for annot in page.get("/Annots") or []:
        action = annot.get_object().get("/A")
        if action and action.get("/URI"):
            found.add(str(action.get("/URI")))
    return found


def png_size(data: bytes) -> tuple[int, int]:
    if data[12:16] != b"IHDR":
        raise AssertionError("slide is not a png")
    return struct.unpack(">II", data[16:24])


def pdf_contains(data: bytes, needle: bytes) -> bool:
    if needle in data:
        return True
    for match in re.finditer(rb"stream\r?\n", data):
        raw = data[match.end() : data.find(b"endstream", match.end())]
        if raw.endswith(b"\n"):
            raw = raw[:-1]
        if raw.endswith(b"\r"):
            raw = raw[:-1]
        try:
            if needle in zlib.decompress(raw):
                return True
        except zlib.error:
            continue
    return False


def visible_blocks(path: Path) -> list[str]:
    class Grab(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.depth = 0
            self.buf = []
            self.out = []

        def handle_starttag(self, tag, attrs):
            if tag in {"p", "h1"} and self.depth == 0:
                self.depth = 1
                self.buf = []
            elif self.depth:
                self.depth += 1

        def handle_endtag(self, tag):
            if not self.depth:
                return
            self.depth -= 1
            if self.depth == 0:
                text = " ".join("".join(self.buf).split())
                if text:
                    self.out.append(text)

        def handle_data(self, data):
            if self.depth:
                self.buf.append(data)

    grab = Grab()
    grab.feed(path.read_text(encoding="utf-8"))
    grab.close()
    return grab.out


def person_node(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', text, flags=re.S)
    data = json.loads(blocks[0])
    people = [node for node in data["@graph"] if node["@type"] == "Person"]
    return people[0]


if __name__ == "__main__":
    unittest.main(verbosity=2)
