#!/usr/bin/env python3
"""
GIO Podcast Crawler — Superfan Giovanni's Loveline Archive
https://superfangiovanni.com / https://feeds.feedburner.com/GioGetItOn

Crawls all RSS feed pages across all known year-based feeds and the main feed.
Outputs: catalog/gio_index.csv

The GIO podcast releases episodes day-by-day. The main feed only shows ~30 recent
episodes. To get older episodes we need to either:
  1. Paginate the WordPress RSS feed (?paged=N)
  2. Use the WordPress JSON API
  3. Check year-specific category feeds (GLL1995, GLL1996, etc.)

This script tries all three approaches.
"""

import csv
import json
import re
import time
from datetime import datetime
from pathlib import Path

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print("ERROR: requests not installed. Run: pip install requests")
    raise

OUTPUT_DIR = Path(__file__).parent.parent / "catalog"
OUTPUT_FILE = OUTPUT_DIR / "gio_index.csv"

BASE_URL = "https://superfangiovanni.com"
MAIN_FEED = "https://feeds.feedburner.com/GioGetItOn"

# Known year-based category slugs on superfangiovanni.com
# Each maps to a category feed URL
YEAR_CATEGORIES = {
    "GLL1995": "gll1995",
    "GLL1996": "gll1996",
    "GLL1997": "gll1997",
    "GLL1998": "gll1998",
    "GLL1999": "gll1999",
    "GLL2000": "gll2000",
    "GLL2001": "gll2001",
    "GLL2002": "gll2002",
    "GLL2003": "gll2003",
    "GLL2004": "gll2004",
    "GLL2005": "gll2005",
}

FIELDNAMES = [
    "source",
    "episode_date",
    "title",
    "duration",
    "file_url",
    "file_size_bytes",
    "file_size_mb",
    "post_url",
    "pub_date",
    "guest",
    "completeness",
    "year",
]


def make_session():
    session = requests.Session()
    retry = Retry(total=5, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "LovelineArchiveBot/1.0 (preservation project)"})
    return session


def parse_rss_feed(xml_text, source_label):
    """Parse RSS XML and return list of episode dicts."""
    episodes = []

    # Extract all <item> blocks
    items = re.findall(r"<item>(.*?)</item>", xml_text, re.DOTALL)
    print(f"  Found {len(items)} items in feed chunk")

    for item in items:
        ep = {"source": source_label}

        # Title
        title_m = re.search(r"<title>(.*?)</title>", item, re.DOTALL)
        ep["title"] = _strip_cdata(title_m.group(1)).strip() if title_m else ""

        # Post URL
        link_m = re.search(r"<link>(.*?)</link>", item, re.DOTALL)
        ep["post_url"] = link_m.group(1).strip() if link_m else ""

        # Published date
        pub_m = re.search(r"<pubDate>(.*?)</pubDate>", item)
        ep["pub_date"] = pub_m.group(1).strip() if pub_m else ""

        # Audio file URL and size
        enc_m = re.search(r'<enclosure[^>]+url="([^"]+)"[^>]*length="([^"]*)"', item)
        if enc_m:
            ep["file_url"] = enc_m.group(1).strip()
            try:
                size_bytes = int(enc_m.group(2))
                ep["file_size_bytes"] = size_bytes
                ep["file_size_mb"] = round(size_bytes / (1024 * 1024), 1)
            except (ValueError, TypeError):
                ep["file_size_bytes"] = ""
                ep["file_size_mb"] = ""
        else:
            ep["file_url"] = ""
            ep["file_size_bytes"] = ""
            ep["file_size_mb"] = ""

        # Duration
        dur_m = re.search(r"<itunes:duration>(.*?)</itunes:duration>", item)
        ep["duration"] = dur_m.group(1).strip() if dur_m else ""

        # Parse episode date from title or URL
        ep["episode_date"] = _extract_episode_date(ep["title"], ep["file_url"], ep["post_url"])
        ep["year"] = ep["episode_date"][:4] if ep["episode_date"] else ""

        # Guest from description
        desc_m = re.search(r"<description>(.*?)</description>", item, re.DOTALL)
        desc = _strip_cdata(desc_m.group(1)) if desc_m else ""
        ep["guest"] = _extract_guest(desc)

        # Completeness from description
        ep["completeness"] = _extract_completeness(desc)

        if ep["file_url"] or ep["title"]:
            episodes.append(ep)

    return episodes


def _strip_cdata(text):
    text = re.sub(r"<!\[CDATA\[", "", text)
    text = re.sub(r"\]\]>", "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return text.strip()


def _extract_episode_date(title, file_url, post_url):
    """Try to parse YYYY-MM-DD from title, file URL, or post URL."""
    # From file URL like LLAD12222005.mp3 → 12/22/2005
    url_m = re.search(r"LLAD(\d{2})(\d{2})(\d{4})", file_url or "")
    if url_m:
        month, day, year = url_m.groups()
        return f"{year}-{month}-{day}"

    # From title like "LoveLine 12.22.2005"
    title_m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", title or "")
    if title_m:
        month, day, year = title_m.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"

    # From post URL like /2025/12/22/loveline-12-22-2005/
    post_m = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", post_url or "")
    if post_m:
        # Note: the post year is the upload year, not the episode year
        # Extract from slug instead
        slug_m = re.search(r"loveline-(\d{2})-(\d{2})-(\d{4})", post_url or "")
        if slug_m:
            month, day, year = slug_m.groups()
            return f"{year}-{month}-{day}"

    return ""


def _extract_guest(desc):
    """Extract guest name from description text like 'feat. Tom Arnold'."""
    m = re.search(r"feat\.\s+([^)]+?)\s*[)\n<]", desc, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return ""


def _extract_completeness(desc):
    """Check if episode is marked complete."""
    if re.search(r"100%\s+complete", desc, re.IGNORECASE):
        return "complete"
    if re.search(r"partial|incomplete|missing", desc, re.IGNORECASE):
        return "partial"
    return ""


def crawl_category_feed(session, category_slug, year_label):
    """Crawl all pages of a WordPress category RSS feed."""
    episodes = []
    page = 1

    while True:
        if page == 1:
            url = f"{BASE_URL}/category/{category_slug}/feed/"
        else:
            url = f"{BASE_URL}/category/{category_slug}/feed/?paged={page}"

        print(f"  Fetching {year_label} page {page}: {url}")
        try:
            resp = session.get(url, timeout=30)
            if resp.status_code == 404 or resp.status_code == 400:
                print(f"  No more pages for {year_label} (got {resp.status_code})")
                break
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"  ERROR fetching {url}: {e}")
            break

        xml = resp.text
        page_episodes = parse_rss_feed(xml, f"GIO/{year_label}")
        if not page_episodes:
            print(f"  No episodes on page {page}, stopping")
            break

        episodes.extend(page_episodes)
        print(f"  Got {len(page_episodes)} episodes (total so far: {len(episodes)})")

        # WordPress RSS feeds cap at 10–100 items/page; if we got a full page, try the next
        if len(page_episodes) < 5:
            break

        page += 1
        time.sleep(0.5)  # be polite

    return episodes


def crawl_wp_json_api(session, category_slug, year_label):
    """
    Alternative: use WordPress REST API to get all posts for a category.
    Returns episode dicts (partial — no audio URL, just post metadata).
    """
    episodes = []
    page = 1
    per_page = 100

    # First get the category ID
    cat_url = f"{BASE_URL}/wp-json/wp/v2/categories?slug={category_slug}"
    try:
        resp = session.get(cat_url, timeout=20)
        resp.raise_for_status()
        cats = resp.json()
        if not cats:
            return episodes
        cat_id = cats[0]["id"]
    except Exception as e:
        print(f"  Could not get category ID for {category_slug}: {e}")
        return episodes

    while True:
        posts_url = f"{BASE_URL}/wp-json/wp/v2/posts?categories={cat_id}&per_page={per_page}&page={page}&_fields=id,title,date,link,slug"
        print(f"  WP API {year_label} page {page}")
        try:
            resp = session.get(posts_url, timeout=30)
            if resp.status_code == 400:
                break
            resp.raise_for_status()
            posts = resp.json()
        except Exception as e:
            print(f"  ERROR: {e}")
            break

        if not posts:
            break

        for post in posts:
            ep = {
                "source": f"GIO-API/{year_label}",
                "title": post.get("title", {}).get("rendered", ""),
                "post_url": post.get("link", ""),
                "pub_date": post.get("date", ""),
                "file_url": "",  # not in API response
                "file_size_bytes": "",
                "file_size_mb": "",
                "duration": "",
                "guest": "",
                "completeness": "",
            }
            ep["episode_date"] = _extract_episode_date(ep["title"], "", ep["post_url"])
            ep["year"] = ep["episode_date"][:4] if ep["episode_date"] else ""
            episodes.append(ep)

        if len(posts) < per_page:
            break
        page += 1
        time.sleep(0.3)

    return episodes


def deduplicate(episodes):
    """Deduplicate by episode_date + file_url. Prefer entries with file_url."""
    seen = {}
    for ep in episodes:
        key = ep.get("episode_date") or ep.get("title") or ep.get("post_url")
        if key not in seen:
            seen[key] = ep
        else:
            # Prefer the entry that has a file URL
            if ep.get("file_url") and not seen[key].get("file_url"):
                seen[key] = ep
    return list(seen.values())


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    session = make_session()
    all_episodes = []

    print("=" * 60)
    print("GIO Podcast Crawler — Loveline Archive")
    print("=" * 60)

    # Crawl each year category
    for label, slug in YEAR_CATEGORIES.items():
        print(f"\n[{label}] Crawling RSS feed...")
        eps = crawl_category_feed(session, slug, label)

        if not eps:
            print(f"  RSS returned nothing, trying WP JSON API...")
            eps = crawl_wp_json_api(session, slug, label)

        print(f"  [{label}] Total: {len(eps)} episodes")
        all_episodes.extend(eps)
        time.sleep(1)

    # Also hit the main feedburner feed (catches anything missed)
    print(f"\n[MAIN FEED] Crawling {MAIN_FEED}...")
    try:
        resp = session.get(MAIN_FEED, timeout=30)
        resp.raise_for_status()
        main_eps = parse_rss_feed(resp.text, "GIO/MAIN")
        print(f"  Main feed: {len(main_eps)} episodes")
        all_episodes.extend(main_eps)
    except Exception as e:
        print(f"  ERROR on main feed: {e}")

    # Deduplicate
    print(f"\nDeduplicating {len(all_episodes)} raw records...")
    all_episodes = deduplicate(all_episodes)
    all_episodes.sort(key=lambda x: x.get("episode_date") or "")

    # Write CSV
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_episodes)

    # Summary
    print("\n" + "=" * 60)
    print(f"DONE — {len(all_episodes)} unique GIO episodes indexed")
    print(f"Output: {OUTPUT_FILE}")

    total_bytes = sum(
        ep.get("file_size_bytes") or 0
        for ep in all_episodes
        if ep.get("file_size_bytes")
    )
    eps_with_size = sum(1 for ep in all_episodes if ep.get("file_size_bytes"))
    eps_without_size = len(all_episodes) - eps_with_size

    if eps_with_size:
        avg_bytes = total_bytes / eps_with_size
        estimated_total = avg_bytes * len(all_episodes)
        print(f"\nStorage estimate ({eps_with_size} episodes with known size):")
        print(f"  Known: {total_bytes / (1024**3):.1f} GB")
        print(f"  Estimated total (incl. {eps_without_size} unknown): {estimated_total / (1024**3):.1f} GB")

    years = sorted(set(ep["year"] for ep in all_episodes if ep.get("year")))
    print(f"\nYears covered: {years[0] if years else '?'} – {years[-1] if years else '?'}")
    print(f"Episodes by year:")
    from collections import Counter
    year_counts = Counter(ep.get("year", "unknown") for ep in all_episodes)
    for yr in sorted(year_counts):
        print(f"  {yr}: {year_counts[yr]} episodes")

    print("=" * 60)


if __name__ == "__main__":
    main()
