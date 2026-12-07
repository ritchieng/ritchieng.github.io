# Introduction

This repository contains the source code for [ritchieng.com](https://www.ritchieng.com), a static site served by GitHub Pages.

## Check and preview

```bash
./test.sh
./manage.sh dev start
```

`./test.sh` checks page structure, internal links, the font payload, and that deploy runs the same check before publishing. The workflow then builds `_site` from the public files and deploys only that directory.

`/llms.txt` is the index for answer engines. `/llms-full.txt` repeats the page copy without the terminal chrome. Both must match the visible sentences.

Daily cyber notes live under `/cyber/`. The format and the build command are in `CYBER.md`.

## Legacy site

The previous version of the website has been archived: [ritchieng.github.io/archive-pre2024](https://github.com/ritchieng/ritchieng.github.io/releases/tag/archive-pre2024).
