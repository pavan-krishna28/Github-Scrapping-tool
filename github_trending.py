#!/usr/bin/env python3
"""
github_trending.py
Scrape GitHub Trending repositories — name, author, stars, forks, language,
description, today's star gains, and contributors.
Supports filtering by language and time range (daily / weekly / monthly).
Saves results to github_trending.csv and github_trending.json automatically.

Usage:
  python3 github_trending.py                        # all languages, daily
  python3 github_trending.py --language python       # filter by language
  python3 github_trending.py --since weekly          # weekly trending
  python3 github_trending.py --language javascript --since monthly
  python3 github_trending.py --top 10               # show only top 10
"""

import urllib.request
import urllib.parse
import json
import csv
import os
import argparse
from datetime import datetime
from html.parser import HTMLParser


# ─── Tiny HTML parser (no lxml needed) ───────────────────────────────────────

class TrendingParser(HTMLParser):
    """Parse GitHub trending page HTML into structured repo data."""

    def __init__(self):
        super().__init__()
        self.repos = []
        self._current = {}
        self._in_repo_box = False
        self._capture = None          # which field to capture next text into
        self._depth = 0               # nesting depth inside article
        self._article_depth = None

        # state flags
        self._in_h2 = False
        self._in_p_desc = False
        self._in_lang_span = False
        self._in_stars_total = False
        self._in_stars_today = False
        self._in_forks = False
        self._skip_next_text = False

    # helpers
    def _attr(self, attrs, name):
        return dict(attrs).get(name, "") or ""

    def handle_starttag(self, tag, attrs):
        cls = self._attr(attrs, "class")
        href = self._attr(attrs, "href")

        if tag == "article" and "Box-row" in cls:
            self._in_repo_box = True
            self._article_depth = self._depth
            self._current = {
                "repo_url": "",
                "author": "",
                "name": "",
                "description": "",
                "language": "",
                "total_stars": "",
                "forks": "",
                "stars_today": "",
                "contributors": [],
            }

        if self._in_repo_box:
            self._depth += 1

            # repo link — h2 > a
            if tag == "h2" and "h3" in cls:
                self._in_h2 = True
            if self._in_h2 and tag == "a" and href:
                full = "https://github.com" + href.strip()
                self._current["repo_url"] = full
                parts = href.strip().strip("/").split("/")
                if len(parts) >= 2:
                    self._current["author"] = parts[0]
                    self._current["name"] = parts[1]

            # description
            if tag == "p" and "col-9" in cls:
                self._in_p_desc = True

            # language
            if tag == "span" and 'itemprop="programmingLanguage"' in str(attrs):
                self._in_lang_span = True
            if tag == "span" and "d-inline-block" in cls and "ml-0" in cls:
                self._in_lang_span = True

            # total stars link
            if tag == "a" and "href" in dict(attrs):
                a_href = dict(attrs)["href"]
                if a_href.endswith("/stargazers"):
                    self._in_stars_total = True

            # forks link
            if tag == "a" and "href" in dict(attrs):
                a_href = dict(attrs)["href"]
                if a_href.endswith("/forks"):
                    self._in_forks = True

            # stars today
            if tag == "span" and "d-inline-block" in cls and "float-sm-right" in cls:
                self._in_stars_today = True

            # contributor avatars
            if tag == "img" and "avatar" in cls:
                alt = self._attr(attrs, "alt")
                if alt.startswith("@"):
                    name = alt[1:]
                    if name not in self._current["contributors"]:
                        self._current["contributors"].append(name)

    def handle_endtag(self, tag):
        if not self._in_repo_box:
            return

        if tag == "h2":
            self._in_h2 = False
        if tag == "p":
            self._in_p_desc = False
        if tag == "span":
            self._in_lang_span = False
            self._in_stars_today = False

        if tag == "article" and self._article_depth is not None:
            if self._depth <= self._article_depth + 1:
                self._in_repo_box = False
                if self._current.get("name"):
                    self._repos_append()

        self._depth -= 1

    def _repos_append(self):
        r = self._current
        r["contributors"] = ", ".join(r["contributors"]) if r["contributors"] else ""
        self.repos.append(dict(r))
        self._current = {}

    def handle_data(self, data):
        text = data.strip()
        if not text or not self._in_repo_box:
            return

        if self._in_p_desc and not self._current["description"]:
            self._current["description"] = text

        if self._in_lang_span and not self._current["language"]:
            if text and text not in ("·", ""):
                self._current["language"] = text

        if self._in_stars_total and not self._current["total_stars"]:
            clean = text.replace(",", "").replace(" ", "")
            if clean.isdigit() or (clean.replace(".", "").isdigit()):
                self._current["total_stars"] = text.replace(",", "").strip()

        if self._in_forks and not self._current["forks"]:
            clean = text.replace(",", "").replace(" ", "")
            if clean.isdigit():
                self._current["forks"] = text.replace(",", "").strip()

        if self._in_stars_today and "star" in text.lower():
            # e.g. "1,234 stars today"
            num = text.split()[0].replace(",", "")
            self._current["stars_today"] = num


# ─── Fetch & parse ────────────────────────────────────────────────────────────

def fetch_trending(language: str = "", since: str = "daily") -> list[dict]:
    params = {}
    if language:
        params["spoken_language_code"] = ""
        base = f"https://github.com/trending/{urllib.parse.quote(language.lower())}"
    else:
        base = "https://github.com/trending"

    url = f"{base}?since={since}"
    print(f"  Fetching: {url}")

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        html = resp.read().decode("utf-8", errors="replace")

    parser = TrendingParser()
    parser.feed(html)
    return parser.repos


# ─── Save ─────────────────────────────────────────────────────────────────────

CSV_FILE = "github_trending.csv"
JSON_FILE = "github_trending.json"

CSV_HEADERS = [
    "scraped_at", "since", "language_filter",
    "rank", "author", "name", "repo_url",
    "description", "language", "total_stars",
    "forks", "stars_today", "contributors",
]


def save_csv(records: list[dict]):
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()
        writer.writerows(records)
    print(f"\n  Saved {len(records)} rows → {CSV_FILE}")


def save_json(records: list[dict]):
    data = []
    if os.path.isfile(JSON_FILE):
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                data = []
    data.extend(records)
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  Saved {len(records)} entries → {JSON_FILE}")


# ─── Display ──────────────────────────────────────────────────────────────────

SINCE_LABELS = {"daily": "Today", "weekly": "This Week", "monthly": "This Month"}
LANG_COLORS = {
    "Python": "\033[34m", "JavaScript": "\033[33m", "TypeScript": "\033[36m",
    "Go": "\033[96m", "Rust": "\033[91m", "Java": "\033[35m",
    "C++": "\033[92m", "C": "\033[37m", "Ruby": "\033[31m",
    "Shell": "\033[32m", "Kotlin": "\033[95m", "Swift": "\033[93m",
}
RESET = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"


def lang_colored(lang: str) -> str:
    color = LANG_COLORS.get(lang, "\033[37m")
    return f"{color}{lang}{RESET}" if lang else f"{DIM}—{RESET}"


def display(records: list[dict], since: str, language: str):
    label = SINCE_LABELS.get(since, since.title())
    lang_label = f" [{language.title()}]" if language else ""
    total = len(records)

    print(f"\n{BOLD}{'═' * 62}{RESET}")
    print(f"{BOLD}  GitHub Trending — {label}{lang_label}  ({total} repos){RESET}")
    print(f"{BOLD}{'═' * 62}{RESET}\n")

    for r in records:
        stars_today = f"+{r['stars_today']} ⭐ today" if r["stars_today"] else ""
        total_stars = f"{int(r['total_stars']):,}" if r["total_stars"].isdigit() else r["total_stars"]
        forks = f"{int(r['forks']):,}" if r["forks"].isdigit() else r["forks"]

        print(f"  {BOLD}#{r['rank']:02d}  {r['author']}/{r['name']}{RESET}")
        if r["description"]:
            desc = r["description"][:72] + "…" if len(r["description"]) > 72 else r["description"]
            print(f"      {DIM}{desc}{RESET}")
        print(
            f"      {lang_colored(r['language'])}"
            f"  ⭐ {total_stars or '—'}"
            f"  🍴 {forks or '—'}"
            f"  {stars_today}"
        )
        if r["contributors"]:
            contribs = r["contributors"][:60] + "…" if len(r["contributors"]) > 60 else r["contributors"]
            print(f"      {DIM}Contributors: {contribs}{RESET}")
        print(f"      {DIM}{r['repo_url']}{RESET}")
        print()


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Scrape GitHub Trending repositories",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 github_trending.py
  python3 github_trending.py --language python
  python3 github_trending.py --since weekly
  python3 github_trending.py --language javascript --since monthly --top 10
        """,
    )
    parser.add_argument("--language", "-l", default="", help="Filter by language (e.g. python, javascript, go)")
    parser.add_argument("--since", "-s", default="daily", choices=["daily", "weekly", "monthly"], help="Time range")
    parser.add_argument("--top", "-t", type=int, default=25, help="How many repos to show (default: 25)")
    parser.add_argument("--no-save", action="store_true", help="Don't save to CSV/JSON")
    args = parser.parse_args()

    print(f"\n  GitHub Trending Scraper")
    print(f"  Language : {args.language or 'All'}")
    print(f"  Since    : {args.since}")
    print(f"  Top      : {args.top}\n")

    try:
        repos = fetch_trending(language=args.language, since=args.since)
    except Exception as e:
        print(f"  ❌ Failed to fetch: {e}")
        return

    if not repos:
        print("  ❌ No repos found. GitHub may have changed its HTML structure.")
        return

    repos = repos[: args.top]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    records = []
    for i, repo in enumerate(repos, 1):
        records.append({
            "scraped_at": now,
            "since": args.since,
            "language_filter": args.language or "all",
            "rank": i,
            **repo,
        })

    display(records, args.since, args.language)

    if not args.no_save:
        save_csv(records)
        save_json(records)


if __name__ == "__main__":
    main()
