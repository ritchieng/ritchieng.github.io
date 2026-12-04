#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."

python3 - << 'PY'
import shutil
from pathlib import Path
shutil.rmtree("_site", ignore_errors=True)
Path("_site").mkdir()
PY

cp index.html 404.html favicon.svg robots.txt sitemap.xml llms.txt llms-full.txt CNAME _site/
cp -R about css fonts js _site/
