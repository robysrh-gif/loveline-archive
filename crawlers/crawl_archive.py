#!/usr/bin/env python3
"""
Archive.org Loveline Crawler

Searches the Internet Archive for all Loveline-related audio uploads.
Uses the Archive.org Advanced Search API (Scraping API) — no key required.

Outputs: catalog/archive_index.csv
"""

import csv
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, quote_plus

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
except ImportError:
    print("ERROR: requests not installed. Run: pip install requests")
    raise

OUTPUT_DIR = Path(__file__).parent.parent / "catalog"
OUTPUT_FILE = OUTPUT_DIR / "archive_index.csv"

# Archive.org Scraping API — returns JSON
SCRAPE_API = "https://archive.org/services/search/v1/scrape"
METADATA_API = "https://archive.org/metadata"
DETAILS_BASE = "https://archive.org/details"
DOWNLOAD_BASE = "https://archive.org/download"

# Search queries to try — cast a wide net
SEARCH_QUERIES = [
    'subject:"loveline" mediatype:audio',
    'title:"loveline" mediatype:audio',
    'creator:"adam carolla" mediatype:audio loveline',
    'creator:"dr. drew" mediatype:audio loveline',
    'subject:"loveline" subject:"adam carolla"',
    'title:"LLAD" mediatype:audio',
    'title:"loveline" date:[1995-01-01 TO 2005-12-31] mediatype:audio',
    'collection:loveline',
    'subject:"KROQ" loveline mediatype:audio',
]

FIELDNAMES = [
    "source",
    "episode_date",
    "title",
    "duration",
    "file_url",
    "file_size_bytes",
    "file_size_mb",
    "post_url",
    "identifier",
    "uploader",
    "description",
    "year",
    "collection",
]


def make_session():
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.headers.update({"User-Agent": "LovelineArchiveBot/1.0 (preservation)"})
    return session


def scrape_search(session, query, fields=None):
    """
    Use Archive.org scraping API to get all results for a query.
    Returns list of item dicts.
    """
    if fields is None:
        fields = "identifier,title,creator,date,description,subject,mediatype,collection,item_size"

    items = []
    cursor = None

    while True:
        params = {
            "q": query,
            "fields": fields,
            "count": 500,
        }
        if cursor:
            params["cursor"] = cursor

        url = f"{SCRAPE_API}?{urlencode(params)}"
        print(f"    Fetching: {url[:120]}...")

        try:
            resp = session.get(url, timeout=60)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"    ERROR: {e}")
            break

        batch = data.get("items", [])
        items.extend(batch)
        print(f"    Got {len(batch)} items (total: {len(items)})")

        cursor = data.get("cursor")
        if not cursor or not batch:
            break

        time.sleep(1)

    return items


def get_item_files(session, identifier):
    """
    Fetch the metadata for a specific archive.org item and return audio files.
    """
    url = f"{METADATA_API}/{identifier}"
    try:
        resp = session.get(url, timeout=30)
        resp.raise_for_status()
        meta = resp.json()
    except Exception as e:
        print(f"    ERROR getting metadata for {identifier}: {e}")
        return [], {}

    files = meta.get("files", [])
    item_meta = meta.get("metadata", {})

    # Filter to audio files
    audio_exts = {".mp3", ".ogg", ".flac", ".m4a", ".wav", ".aac"}
    audio_files = [
        f for f in files
        if Path(f.get("name", "")).suffix.lower() in audio_exts
        and f.get("source") != "derivative"  # skip auto-generated derivatives
    ]

    return audio_files, item_meta


def parse_episode_date(text):
    """Try to extract a YYYY-MM-DD from a string."""
    if not text:
        return ""

    # ISO date
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return m.group(0)

    # MM/DD/YYYY or MM-DD-YYYY
    m = re.search(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})", text)
    if m:
        month, day, year = m.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"

    # Month DD YYYY
    months = {"january": "01", "february": "02", "march": "03", "april": "04",
              "may": "05", "june": "06", "july": "07", "august": "08",
              "september": "09", "october": "10", "november": "11", "december": "12"}
    m = re.search(r"(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{1,2}),?\s+(\d{4})", text, re.IGNORECASE)
    if m:
        month_name, day, year = m.groups()
        return f"{year}-{months[month_name.lower()]}-{day.zfill(2)}"

    # Just a year
    m = re.search(r"\b(199[0-9]|200[0-5])\b", text)
    if m:
        return m.group(1)

    return ""


def normalize_item(item_dict, audio_files, item_meta, source_query):
    """Convert an archive.org item + its audio files into episode rows."""
    episodes = []

    identifier = item_dict.get("identifier", "")
    title = item_dict.get("title", "")
    date_str = item_dict.get("date", "")
    description = str(item_meta.get("description", item_dict.get("description", "")))
    collection = item_dict.get("collection", "")
    if isinstance(collection, list):
        collection = ", ".join(collection)

    ep_date = (
        parse_episode_date(title) or
        parse_episode_date(date_str) or
        parse_episode_date(description[:200])
    )

    if audio_files:
        for af in audio_files:
            fname = af.get("name", "")
            size_bytes = int(af.get("size", 0)) if af.get("size") else ""
            size_mb = round(int(size_bytes) / (1024 * 1024), 1) if size_bytes else ""

            # Try to get date from filename too
            file_date = parse_episode_date(fname)
            final_date = file_date or ep_date

            ep = {
                "source": f"archive.org",
                "episode_date": final_date,
                "title": title,
                "duration": af.get("length", ""),
                "file_url": f"{DOWNLOAD_BASE}/{identifier}/{fname}",
                "file_size_bytes": size_bytes,
                "file_size_mb": size_mb,
                "post_url": f"{DETAILS_BASE}/{identifier}",
                "identifier": identifier,
                "uploader": item_meta.get("uploader", item_meta.get("creator", "")),
                "description": description[:300].replace("\n", " "),
                "year": final_date[:4] if final_date else "",
                "collection": collection,
            }
            episodes.append(ep)
    else:
        # No audio files found (maybe needs deeper lookup) — record the item itself
        ep = {
            "source": "archive.org",
            "episode_date": ep_date,
            "title": title,
            "duration": "",
            "file_url": "",
            "file_size_bytes": "",
            "file_size_mb": "",
            "post_url": f"{DETAILS_BASE}/{identifier}",
            "identifier": identifier,
            "uploader": item_meta.get("uploader", ""),
            "description": description[:300].replace("\n", " "),
            "year": ep_date[:4] if ep_date else "",
            "collection": collection,
        }
        episodes.append(ep)

    return episodes


def is_loveline_related(item):
    """Filter out obvious non-Loveline hits."""
    title = str(item.get("title", "")).lower()
    desc = str(item.get("description", "")).lower()
    subject = str(item.get("subject", "")).lower()
    combined = f"{title} {desc} {subject}"

    # Must mention loveline, adam carolla, or dr drew
    keywords = ["loveline", "adam carolla", "dr. drew", "dr drew", "llad"]
    if not any(kw in combined for kw in keywords):
        return False

    # Skip obvious false positives
    false_positives = ["love line dance", "loveline records"]
    if any(fp in combined for fp in false_positives):
        return False

    return True


def deduplicate(episodes):
    """Deduplicate by identifier + file_url."""
    seen = set()
    unique = []
    for ep in episodes:
        key = ep.get("file_url") or ep.get("identifier") or ep.get("title")
        if key not in seen:
            seen.add(key)
            unique.append(ep)
    return unique


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    session = make_session()
    all_items = {}  # identifier → item dict

    print("=" * 60)
    print("Archive.org Loveline Crawler")
    print("=" * 60)

    # Run all search queries
    for query in SEARCH_QUERIES:
        print(f"\nQuery: {query}")
        items = scrape_search(session, query)
        for item in items:
            identifier = item.get("identifier", "")
            if identifier and identifier not in all_items:
                if is_loveline_related(item):
                    all_items[identifier] = item
        print(f"  Unique items so far: {len(all_items)}")
        time.sleep(2)

    print(f"\n{len(all_items)} unique Archive.org items to process")
    print("Fetching file details for each item...")

    all_episodes = []
    for i, (identifier, item_dict) in enumerate(all_items.items(), 1):
        print(f"  [{i}/{len(all_items)}] {identifier}")
        audio_files, item_meta = get_item_files(session, identifier)
        episodes = normalize_item(item_dict, audio_files, item_meta, "")
        all_episodes.extend(episodes)
        time.sleep(0.5)

    # Deduplicate
    all_episodes = deduplicate(all_episodes)
    all_episodes.sort(key=lambda x: x.get("episode_date") or "")

    # Write CSV
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_episodes)

    # Summary
    print("\n" + "=" * 60)
    print(f"DONE — {len(all_episodes)} Archive.org episode files indexed")
    print(f"Output: {OUTPUT_FILE}")

    total_bytes = sum(
        int(ep["file_size_bytes"])
        for ep in all_episodes
        if ep.get("file_size_bytes")
    )
    eps_with_size = sum(1 for ep in all_episodes if ep.get("file_size_bytes"))
    print(f"Known storage: {total_bytes / (1024**3):.1f} GB ({eps_with_size} files with known size)")

    from collections import Counter
    year_counts = Counter(ep.get("year", "unknown") for ep in all_episodes)
    print("\nEpisodes by year:")
    for yr in sorted(year_counts):
        print(f"  {yr}: {year_counts[yr]}")

    print("=" * 60)


if __name__ == "__main__":
    main()
