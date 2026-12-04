#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

python3 - << 'PY'
import shutil
from pathlib import Path
shutil.rmtree("_site", ignore_errors=True)
Path("_site").mkdir()
PY

python3 scripts/build_insights.py

cp index.html 404.html favicon.svg robots.txt sitemap.xml llms.txt llms-full.txt CNAME _site/
cp -R about css js _site/
mkdir -p _site/fonts
cp fonts/fira-code-latin.woff2 fonts/OFL.txt _site/fonts/
mkdir -p _site/insights
cp insights/index.html _site/insights/
for dir in insights/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]; do
  [ -d "$dir" ] || continue
  cp -R "$dir" _site/insights/
done
