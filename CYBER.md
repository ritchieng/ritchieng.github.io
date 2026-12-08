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

The body is plain markdown with links. Paragraphs, lists, a flow, `inline code`, `**bold**`, `*emphasis*`, and `[label](https://example.com)` links are published. Images are not.

A flow is how a note shows the path. Two to six steps. Each step is `Who | What`. The last step is the outcome.

````
```flow
Ava | Hits "Connect my docs."
Provider | Sends the browser back
Leo | Already signed in
```
````

The body has up to two sections, in this order. Either section may be absent. A file can start with the morning section and gain the evening section later the same day.

```markdown
## Morning lesson

What the defender should notice. Plain words.

## Evening lesson

What a read-only agent can check.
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

Write like a post on X. Punchy. Someone should be able to retell it after one read.

- Lead with the collision in a sentence a reader gets on the first pass. "A valid response can still belong to the wrong person."
- Name the people and the click. Ask one question, then answer it.
- End on the test. Say what to mock, and what must not happen.
- The page date is enough. Do not add a clock time or a city.
- Keep the references. Put the spec or RFC on its own line.
- Periods, commas, and parentheses. No em dashes.
- No "notably", "landscape", "delve", or "game-changer".
- The build rejects those words, and a teaser outside 50 to 160 characters. It does not grade tone.
