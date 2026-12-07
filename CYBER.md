# Cyber

Each day is a page at `/cyber/YYYY-MM-DD/`, built from `cyber/days/YYYY-MM-DD.md`. The index is `/cyber/`. It lists the date, the title, and the teaser, newest first.

The index intro is: Daily notes on how defenders spot security failures, and what an AI agent can actually verify.

## File

```yaml
---
title: Short title
date: YYYY-MM-DD
teaser: One sentence, 50 to 160 characters. It is the page description. Do not put a count in it.
---
```

`date` must match the filename. `title` and `teaser` are required. `teaser` is the page description, 50 to 160 characters, with no count.

The body is plain markdown with links. Paragraphs, lists, `inline code`, `**bold**`, `*emphasis*`, and `[label](https://example.com)` links are published. Images are not.

The body has up to two sections, in this order. Either section may be absent. A file can start with the morning section and gain the evening section later the same day.

```markdown
## Morning lesson

8:30am Sydney. A pentest concept from the defender's side.

## Evening lesson

5pm Sydney. How a read-only agent verifies a control.
```

There is no slide deck. Do not add a third section.

## Build

From the repo root, a daily PR runs:

```bash
python3 scripts/build_cyber.py
```

`./test.sh` and `./scripts/assemble.sh` run that command after the Insights build. Commit the markdown and the generated `cyber/` pages. Do not hand-edit `cyber/index.html` or `cyber/YYYY-MM-DD/index.html`.

## Design

The page shell matches Insights: the same nav, terminal prompt, and stylesheet. The reading surface uses IBM Plex Sans and IBM Plex Mono from `fonts/deck/` under the SIL Open Font License. Nothing is loaded from the network.

- Background `#0e1014`
- Text `#f3f0e8`
- Muted text `#9b968c`
- Gold `#e8a54b`
- Teal `#7eb8b0`

## Voice

- Write short declarative sentences. One claim, then a full stop.
- Use periods, commas, and parentheses. No em dashes.
- No "notably", "landscape", "delve", or "game-changer".
- The build rejects those, and it rejects a teaser outside 50 to 160 characters.
