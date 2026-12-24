"""Build the public page of the watch from the latest collection.

Every recent article of the chosen sources is listed, newest first, with its
title, its link and the summary found in the feed.

Run: python3 build_page.py
"""

import json
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAYS_SHOWN = 30
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def text(value):
    return escape(value.replace("'", "’"))


def french_date(iso, year=False):
    day = date.fromisoformat(iso[:10])
    number = "1er" if day.day == 1 else day.day
    return f"{number} {MONTHS[day.month - 1]}" + (f" {day.year}" if year else "")


def safe_url(url):
    """Feeds are written by others: only web links are accepted."""
    return escape(url) if url.startswith(("https://", "http://")) else "#"


def recent(article):
    """A line opens on the summary; without a summary, it links to the article."""
    url, source = safe_url(article["url"]), text(article["source"])
    line = (f'<span class="title" lang="en">{text(article["title"])}</span>'
            f'<span class="side">{source}<time datetime="{article["published"]}">'
            f'{french_date(article["published"])}</time></span>')
    if not article["excerpt"] or article["excerpt"] in repeated:
        return f'<li><a class="line" href="{url}">{line}</a></li>'
    return (f'<li><details><summary class="line">{line}</summary><div class="more">'
            f'<p class="abstract" lang="en">{text(article["excerpt"].replace("**", ""))}</p>'
            f'<a class="go" href="{url}">Lire sur {source}</a></div></details></li>')


collection = max(path for path in (HERE / "data" / "raw").iterdir() if path.is_dir())
manifest = read_json(collection / "manifest.json")
today = date.fromisoformat(manifest["collected_at"][:10])
since = (today - timedelta(days=DAYS_SHOWN)).isoformat()

sources = read_json(HERE / "sources.json")
# A source removed since the last collection disappears from the page at once
names = {source["name"] for source in sources}
articles = [json.loads(line) for line in (collection / "articles.jsonl").read_text(encoding="utf-8").splitlines()]
# Some feeds give every issue the same sentence, which says nothing about it
counts = Counter(article["excerpt"] for article in articles)
repeated = {excerpt for excerpt, count in counts.items() if count > 1}
articles = [article for article in articles if article["published"] >= since and article["source"] in names]
articles.sort(key=lambda article: article["published"], reverse=True)

shown = {article["source"] for article in articles}
failed = [report["source"] + (" (articles d'une lecture précédente)" if report["source"] in shown else "")
          for report in manifest["sources"] if report["error"] and report["source"] in names]
values = {
    "UPDATED": french_date(manifest["collected_at"], year=True),
    "WARNING": f'<p class="note">Non lu au dernier passage : {text(", ".join(failed))}.</p>' if failed else "",
    "RECENT": "\n".join(recent(article) for article in articles),
    "RECENT_COUNT": str(len(articles)),
    "SOURCES": "\n".join(f'<li><span class="title">{text(s["name"])}</span><span class="side">{text(s["why"])}</span></li>' for s in sources),
    "SOURCE_COUNT": {4: "quatre", 5: "cinq", 6: "six", 7: "sept"}.get(len(sources), str(len(sources))),
}
page = (HERE / "page_template.html").read_text(encoding="utf-8")
for name, value in values.items():
    page = page.replace("{{" + name + "}}", value)
(HERE / "site" / "index.html").write_text(page, encoding="utf-8")
print(f"site/index.html: {len(articles)} articles since {since}, collection of {today}")
