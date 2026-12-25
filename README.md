# veille_data

My weekly watch on analytics engineering, data quality and reliable AI. A script reads six feeds every Monday and publishes their latest articles on a page (in French).

Live page: https://ricksan37.github.io/veille_data/

## How it works

1. `collect.py` reads the feeds listed in `sources.json` and keeps the last 90 days. A broken feed does not stop the others: its last known articles, saved in `last_articles.jsonl`, are shown with a notice.
2. `build_page.py` writes `site/index.html` from the latest collection: every article of the last 30 days, newest first.
3. `.github/workflows/weekly.yml` runs both every Monday and publishes the page with GitHub Pages.

No dependency: Python 3 and its standard library.

```sh
python3 collect.py
python3 build_page.py
```

## Why no AI sorting

I tested it. On two sets of 30 articles, it made the same choice as me 19 times, then 14. So the sorting happens earlier: I choose the sources.

## Content

Articles belong to their authors: only the title, the summary found in the feed and the link are published. The Inter typeface is under the SIL Open Font License (`site/fonts/inter-LICENSE.txt`).
