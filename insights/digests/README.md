# Adding a digest

Put two files in this folder. The date is the Monday the note is published.

- `YYYY-MM-DD.md`
- `YYYY-MM-DD.pdf` (16:9 slides for that note)

```yaml
---
title: Monday 7 December 2026
date: 2026-12-07
window: 30 Nov-7 Dec 2026
teaser: One or two sentences, 50 to 160 characters, using facts from the note.
---
```

`date` must match the filename. `window` is the span the note covers, in the form `23-30 Nov 2026`. `teaser` is the line on the index. Do not put post counts, page counts, or cursors in it.

Then four sections, in this order:

```markdown
## What actually matters
## Notable threads and accounts
## Agents and research
## Time-sensitive
```

Leave out coverage notes, post counts, page counts, pagination, since_id, next_token, stopped-short lines, and error logs. If the slide export has a final COVERAGE slide, delete that slide before adding the PDF. The page-number footer on the earlier slides will still say N / M for the old total. That mismatch is left as printed.

From the repo root, regenerate the index and the pages:

```bash
python3 scripts/build_insights.py
```

`./test.sh` and `./scripts/assemble.sh` run the same build. Commit the markdown, the PDF, and the generated `insights/` pages. Do not hand-edit `insights/index.html` or `insights/YYYY-MM-DD/index.html`.

## Voice

- Write short declarative sentences. One claim, then a full stop.
- Name the person or the lab in the sentence, then what they said. No label, colon, and fragment.
- Keep numbers, dates, tickers, and handles inside the sentence. Do not add a reason he did not give.
- If it is a rumour, say rumour in that same sentence.
- Use periods, commas, and parentheses. No em-dashes. No "notably", "landscape", "delve", or "game-changer".
- Do not stack three adjectives in front of a noun, and do not hype a result.
- Match the about page: concrete nouns, an Oxford comma, no metaphor, no exclamation.
- Leave out how the timeline was collected.
