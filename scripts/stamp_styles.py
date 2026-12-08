#!/usr/bin/env python3
"""Stamp the deployed stylesheet with a content hash.

GitHub Pages caches /css/styles.css for four hours. A new HTML page can go
live while that cached file is still the previous stylesheet.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

LINK = 'href="/css/styles.css"'


def version_for(css: bytes) -> str:
    return hashlib.sha256(css).hexdigest()[:12]


def stamp(html: str, version: str) -> str:
    token = f'href="/css/styles.css?v={version}"'
    if token in html:
        return html
    if LINK not in html:
        raise SystemExit("html is missing the stylesheet link")
    return html.replace(LINK, token)


def stamp_site(site: Path) -> str:
    css_path = site / "css" / "styles.css"
    version = version_for(css_path.read_bytes())
    pages = sorted(site.rglob("*.html"))
    if not pages:
        raise SystemExit(f"no html under {site}")
    for page in pages:
        text = page.read_text(encoding="utf-8")
        page.write_text(stamp(text, version), encoding="utf-8")
    return version


def main() -> None:
    site = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
    print(stamp_site(site))


if __name__ == "__main__":
    main()
