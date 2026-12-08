# Scripts

`test_local.sh` serves the site from the repository root at http://localhost:8003.

`assemble.sh` rebuilds the Insights pages from `insights/digests/` and the Cyber pages from `cyber/days/`, then copies the public files into `_site` for GitHub Pages.

From the repository root:

```bash
./test.sh
./manage.sh dev start
```
