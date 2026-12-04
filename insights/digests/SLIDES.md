# Slide deck

`python3 scripts/build_insights.py` draws every deck from the markdown in this folder. You do not export a PDF by hand.

Each file `YYYY-MM-DD.md` becomes a 16:9 PDF at `YYYY-MM-DD.pdf`, plus the slide images on the public page. The page is 1280 by 720 CSS pixels. The saved PNG is 2880 by 1620.

Palette:

- Background `#0e1014`
- Text `#f3f0e8`
- Muted text `#9b968c`
- Accent `#e8a54b`
- Second colour `#7eb8b0`

Type is IBM Plex Sans for the words and IBM Plex Mono for the labels. Both faces live in `fonts/deck/` under the SIL Open Font License. Nothing is loaded from the network.

Every slide draws its own footer. A hairline sits above it. The left side is `Ritchie Ng` in `#e8a54b`. The centre is the page count, `N / M`. The right side is `ritchieng.com` in `#7eb8b0`, a link to https://www.ritchieng.com/. There is no second footer, no walk stats, and no COVERAGE slide.

The deck opens with the date, the window, and the teaser. A section divider lists what is in that section. Content slides use the width: two or three related items on the left, and a number or a quote from those items on the right. Agents and research is a short list. Time-sensitive is a dated agenda. A deck should land around 15 to 20 slides. Source handles sit on one line. A repeated handle is one link, written `@KobeissiLetter x3`.

Do not invent a credential or a job title. The name on the slide is Ritchie Ng.
