# Adding a digest

Put two files in this folder. The date is the Monday the deck is published.

- `YYYY-MM-DD.md`
- `YYYY-MM-DD.pdf` (16:9 slides for that week)

```yaml
---
title: Monday 7 December 2026
date: 2026-12-07
window: 30 Nov-7 Dec 2026
teaser: One sentence, 50 to 160 characters. It is the page description, not a paragraph on the page.
---
```

`date` must match the filename. `window` is the span the deck covers, in the form `23-30 Nov 2026`.

The published page is the date, then one slide at a time, with a Download PDF button. A markdown body is not published. Leave coverage notes, post counts, and collection logs out of the teaser. If the slide export has a final COVERAGE slide, delete that slide before adding the PDF.

`SLIDES.md` is the brief for the bot that draws the deck: the orange palette, and a clear band at the bottom for the Ritchie Ng stamp. The build renders each page to a jpeg, so Ghostscript (`gs`) has to be installed.

From the repo root:

```bash
python3 scripts/build_insights.py
```

`./test.sh` and `./scripts/assemble.sh` run the same build. Commit the markdown, the PDF, and the generated `insights/` pages. Do not hand-edit `insights/index.html` or `insights/YYYY-MM-DD/index.html`.
