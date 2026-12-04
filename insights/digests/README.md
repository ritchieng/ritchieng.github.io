# Adding a digest

Add one markdown file to this folder. The date is the Monday the deck is published.

- `YYYY-MM-DD.md`

```yaml
---
title: Monday 7 December 2026
date: 2026-12-07
window: 30 Nov-7 Dec 2026
teaser: One sentence, 50 to 160 characters. It is the page description, not a paragraph on the page.
---
```

`date` must match the filename. `window` is the span the deck covers, in the form `23-30 Nov 2026`.

The published page is the date, then one slide at a time, with a Download button. A markdown body is not published. Leave coverage notes, post counts, and collection logs out of the teaser. There is no COVERAGE slide.

From the repo root, one command draws the PDF, the slide images, and the index:

```bash
python3 scripts/build_insights.py
```

`./test.sh` and `./scripts/assemble.sh` run the same build. Commit the markdown, the PDF, and the generated `insights/` pages. Do not hand-edit `insights/index.html` or `insights/YYYY-MM-DD/index.html`.

`SLIDES.md` is the palette, the type, and the footer. The footer is drawn on every slide. Ghostscript is not used.

## Voice

- Write short declarative sentences. One claim, then a full stop.
- Name the person or the lab in the sentence, then what they said. No label, colon, and fragment.
- Keep numbers, dates, tickers, and handles inside the sentence. Do not add a reason he did not give.
- If it is a rumour, say rumour in that same sentence.
- Use periods, commas, and parentheses. No em-dashes. No "notably", "landscape", "delve", or "game-changer".
- Do not stack three adjectives in front of a noun, and do not hype a result.
- Match the about page: concrete nouns, an Oxford comma, no metaphor, no exclamation.
- Leave out how the timeline was collected.
