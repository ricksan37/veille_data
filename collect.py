"""Collect recent articles from the feeds listed in sources.json.

Nothing is filtered by topic: the choice of the sources is the only sorting.
Each run writes a new folder in data/raw/,
with articles.jsonl and manifest.json (counts and errors per source), and adds
one line to collections.csv, the history of the runs.

Run: python3 collect.py [--days 90]
"""

import argparse
import csv
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from textwrap import shorten

HERE = Path(__file__).resolve().parent
ATOM = "{http://www.w3.org/2005/Atom}"
# Longer than most summaries: only feeds that send the whole article are cut
EXCERPT_LENGTH = 500


def clean(text):
    """Remove HTML tags and extra spaces."""
    without_tags = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(html.unescape(without_tags).split())


def parse_date(text):
    """Read an RSS or Atom date. Return None when it is missing or unreadable."""
    # Before Python 3.11, fromisoformat rejects the final Z
    text = re.sub(r"Z$", "+00:00", (text or "").strip())
    for reader in (datetime.fromisoformat, parsedate_to_datetime):
        try:
            date = reader(text)
        except (TypeError, ValueError):
            continue
        return date if date.tzinfo else date.replace(tzinfo=timezone.utc)
    return None


def read_feed(xml):
    """Return the entries of an RSS or Atom feed as (title, url, date, text)."""
    root = ET.fromstring(xml)
    entries = []
    for item in root.iter("item"):
        entries.append((
            item.findtext("title"),
            item.findtext("link"),
            item.findtext("pubDate"),
            item.findtext("description"),
        ))
    for entry in root.iter(f"{ATOM}entry"):
        links = {link.get("rel", "alternate"): link.get("href") for link in entry.iter(f"{ATOM}link")}
        entries.append((
            entry.findtext(f"{ATOM}title"),
            links.get("alternate"),
            entry.findtext(f"{ATOM}published") or entry.findtext(f"{ATOM}updated"),
            entry.findtext(f"{ATOM}summary") or entry.findtext(f"{ATOM}content"),
        ))
    return entries


def download(url):
    # Some sites reject the default Python user agent
    request = urllib.request.Request(url, headers={"User-Agent": "veille-data/1.0 (weekly feed reader)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def collect(source, since):
    """Return the recent articles of a source and its line in the manifest."""
    report = {"source": source["name"], "url": source["url"], "read": 0, "undated": 0, "kept": 0, "error": None}
    try:
        entries = read_feed(download(source["url"]))
    except (OSError, ET.ParseError) as error:
        # One broken feed must not stop the others
        report["error"] = f"{type(error).__name__}: {error}"
        return [], report

    articles = []
    report["read"] = len(entries)
    for title, url, date_text, text in entries:
        date = parse_date(date_text)
        if date is None or not url:
            report["undated"] += 1
            continue
        if date < since:
            continue
        url = url.strip()
        articles.append({
            "id": hashlib.sha256(url.encode()).hexdigest()[:12],
            "source": source["name"],
            "title": clean(title),
            "url": url,
            "published": date.date().isoformat(),
            "excerpt": shorten(clean(text), EXCERPT_LENGTH, placeholder="…"),
        })
    report["kept"] = len(articles)
    return articles, report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=90, help="how far back to look")
    days = parser.parse_args().days

    now = datetime.now(timezone.utc)
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    articles, reports = {}, []
    for source in sources:
        found, report = collect(source, now - timedelta(days=days))
        articles.update({article["id"]: article for article in found})
        reports.append(report)
        print(f"{report['source']:<25} read {report['read']:>3}  kept {report['kept']:>3}  undated {report['undated']:>3}  {report['error'] or 'ok'}")
        time.sleep(1)

    # The time in the name keeps an earlier run of the same day intact
    folder = HERE / "data" / "raw" / now.strftime("%Y-%m-%d_%H%M%S")
    folder.mkdir(parents=True)
    lines = [json.dumps(article, ensure_ascii=False) for article in articles.values()]
    (folder / "articles.jsonl").write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    manifest = {"collected_at": now.isoformat(timespec="seconds"), "days": days, "articles": len(articles), "sources": reports}
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    history = HERE / "collections.csv"
    is_first = not history.exists()
    with history.open("a", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        if is_first:
            writer.writerow(["collected_at", "articles", "failed_sources"])
        failed = "; ".join(report["source"] for report in reports if report["error"])
        writer.writerow([manifest["collected_at"], len(articles), failed])

    print(f"\n{len(articles)} articles in {folder.relative_to(HERE)}")
    # A missing source is shown on the page; an empty collection must not replace it
    return 0 if articles else 1


if __name__ == "__main__":
    sys.exit(main())
