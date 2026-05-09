#!/usr/bin/env python3
"""
Loveline Archive — Master Crawler & Aggregator

Runs all source crawlers and merges results into a single master catalog.
Deduplicates across sources and outputs a storage estimate.

Usage:
    python crawl_all.py           # run everything
    python crawl_all.py --gio     # GIO only
    python crawl_all.py --archive # Archive.org only
    python crawl_all.py --merge   # just merge existing CSVs (no re-crawl)
"""

import argparse
import csv
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

CATALOG_DIR = Path(__file__).parent.parent / "catalog"
MASTER_FILE = CATALOG_DIR / "master_catalog.csv"

SOURCE_FILES = {
    "gio": CATALOG_DIR / "gio_index.csv",
    "archive": CATALOG_DIR / "archive_index.csv",
}

MASTER_FIELDS = [
    "episode_date",
    "year",
    "title",
    "duration",
    "sources",           # comma-separated list of sources that have this episode
    "best_file_url",     # preferred download URL
    "file_size_bytes",
    "file_size_mb",
    "guest",
    "completeness",
    "archive_identifier",
    "post_url",
    "notes",
]

# Expected Loveline run: ~5 nights/week, 1995–2005
EXPECTED_YEARS = list(range(1995, 2006))
APPROX_NIGHTS_PER_WEEK = 5
WEEKS_PER_YEAR = 52


def run_crawler(script_name):
    script = Path(__file__).parent / script_name
    print(f"\n{'='*60}")
    print(f"Running {script_name}...")
    print("=" * 60)
    result = subprocess.run([sys.executable, str(script)], check=False)
    if result.returncode != 0:
        print(f"WARNING: {script_name} exited with code {result.returncode}")


def load_csv(path):
    if not path.exists():
        print(f"  (skipping {path.name} — not found)")
        return []
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    print(f"  Loaded {len(rows)} rows from {path.name}")
    return rows


def normalize_date(date_str):
    """Normalize to YYYY-MM-DD or YYYY if only year known."""
    if not date_str:
        return ""
    date_str = date_str.strip()
    # Already YYYY-MM-DD
    if len(date_str) == 10 and date_str[4] == "-":
        return date_str
    # Just a year
    if len(date_str) == 4 and date_str.isdigit():
        return date_str
    return date_str


def merge_all(rows_by_source):
    """
    Merge rows from all sources.
    Group by episode_date; within a date prefer entries with actual file URLs.
    """
    # Group all rows by normalized episode_date
    by_date = defaultdict(list)

    for source, rows in rows_by_source.items():
        for row in rows:
            date = normalize_date(row.get("episode_date", ""))
            by_date[date].append((source, row))

    merged = []

    for date, source_rows in sorted(by_date.items()):
        # Build a merged record
        sources_present = sorted(set(s for s, _ in source_rows))

        # Pick the best row: prefer ones with file URL and known size
        def score_row(sr):
            _, r = sr
            return (
                bool(r.get("file_url")),
                bool(r.get("file_size_bytes")),
                bool(r.get("duration")),
                bool(r.get("guest")),
            )

        source_rows_sorted = sorted(source_rows, key=score_row, reverse=True)
        best_source, best_row = source_rows_sorted[0]

        # Collect all unique file URLs across sources
        all_urls = list(dict.fromkeys(
            r.get("file_url", "") for _, r in source_rows if r.get("file_url")
        ))

        rec = {
            "episode_date": date,
            "year": date[:4] if date else "",
            "title": best_row.get("title", ""),
            "duration": best_row.get("duration", ""),
            "sources": ", ".join(sources_present),
            "best_file_url": all_urls[0] if all_urls else "",
            "file_size_bytes": best_row.get("file_size_bytes", ""),
            "file_size_mb": best_row.get("file_size_mb", ""),
            "guest": best_row.get("guest", ""),
            "completeness": best_row.get("completeness", ""),
            "archive_identifier": best_row.get("identifier", ""),
            "post_url": best_row.get("post_url", ""),
            "notes": f"{len(source_rows)} source record(s)" if len(source_rows) > 1 else "",
        }
        merged.append(rec)

    return merged


def print_report(merged):
    print("\n" + "=" * 60)
    print("LOVELINE ARCHIVE — MASTER INDEX REPORT")
    print("=" * 60)

    total = len(merged)
    with_url = sum(1 for r in merged if r.get("best_file_url"))
    with_size = sum(1 for r in merged if r.get("file_size_bytes"))

    print(f"\nTotal unique episodes indexed: {total:,}")
    print(f"  With download URL:           {with_url:,}")
    print(f"  With known file size:        {with_size:,}")

    # Year breakdown
    year_counts = Counter(r.get("year", "?") for r in merged)
    expected_per_year = APPROX_NIGHTS_PER_WEEK * WEEKS_PER_YEAR  # ~260

    print("\nEpisodes by year:")
    print(f"  {'Year':<8} {'Found':<8} {'Expected':<10} {'Coverage'}")
    print(f"  {'-'*40}")
    for yr in [str(y) for y in EXPECTED_YEARS] + ["other"]:
        found = year_counts.get(yr, 0)
        if yr == "other":
            other = sum(v for k, v in year_counts.items() if k not in [str(y) for y in EXPECTED_YEARS])
            if other:
                print(f"  {'other':<8} {other:<8}")
        else:
            pct = f"{found/expected_per_year*100:.0f}%" if found else "0%"
            status = "✓" if found >= 200 else ("~" if found >= 50 else "✗")
            print(f"  {yr:<8} {found:<8} {expected_per_year:<10} {pct} {status}")

    # Storage estimate
    known_bytes = sum(
        int(r["file_size_bytes"]) for r in merged if r.get("file_size_bytes")
    )
    if with_size > 0:
        avg_bytes = known_bytes / with_size
        estimated_total_bytes = avg_bytes * total
        estimated_missing_bytes = avg_bytes * (total - with_size)

        print(f"\n{'='*60}")
        print("STORAGE ESTIMATE")
        print(f"{'='*60}")
        print(f"  Known files:        {known_bytes / (1024**3):.1f} GB ({with_size} files)")
        print(f"  Average per episode: {avg_bytes / (1024**2):.0f} MB")
        print(f"  Estimated total:    {estimated_total_bytes / (1024**3):.1f} GB")
        print(f"\n  RECOMMENDATION:")

        gb = estimated_total_bytes / (1024**3)
        if gb < 500:
            print(f"  A 1 TB external drive (~$50–70) is sufficient.")
        elif gb < 1000:
            print(f"  A 2 TB external drive (~$70–90) is recommended.")
        elif gb < 2000:
            print(f"  A 4 TB external drive (~$90–120) is recommended.")
        else:
            print(f"  Consider an 8 TB drive or NAS ({gb:.0f} GB estimated).")

        print(f"\n  NOTE: This is for audio files only. Add 20% for metadata,")
        print(f"  checksums, and working space.")

    # Multi-source coverage
    multi = sum(1 for r in merged if "," in r.get("sources", ""))
    print(f"\nEpisodes found in multiple sources: {multi} (useful for quality comparison)")

    # Gap analysis
    print(f"\n{'='*60}")
    print("GAP ANALYSIS — missing dates")
    print(f"{'='*60}")
    dated = {r["episode_date"] for r in merged if len(r.get("episode_date", "")) == 10}
    gaps_by_year = defaultdict(int)
    import datetime
    for yr in EXPECTED_YEARS:
        d = datetime.date(yr, 1, 1)
        end = datetime.date(yr, 12, 31)
        while d <= end:
            if d.weekday() < 5:  # Mon–Fri
                key = d.strftime("%Y-%m-%d")
                if key not in dated:
                    gaps_by_year[yr] += 1
            d += datetime.timedelta(days=1)

    for yr, gaps in sorted(gaps_by_year.items()):
        if gaps > 0:
            print(f"  {yr}: ~{gaps} weekdays not yet found")

    print(f"\nOutput: {MASTER_FILE}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Loveline Archive Master Crawler")
    parser.add_argument("--gio", action="store_true", help="Run GIO crawler only")
    parser.add_argument("--archive", action="store_true", help="Run Archive.org crawler only")
    parser.add_argument("--merge", action="store_true", help="Just merge existing CSVs, no re-crawl")
    args = parser.parse_args()

    CATALOG_DIR.mkdir(parents=True, exist_ok=True)

    run_gio = not args.merge and (args.gio or not any([args.gio, args.archive, args.merge]))
    run_archive = not args.merge and (args.archive or not any([args.gio, args.archive, args.merge]))

    if run_gio:
        run_crawler("crawl_gio.py")
    if run_archive:
        run_crawler("crawl_archive.py")

    print("\n\nMerging all sources into master catalog...")
    rows_by_source = {}
    for source, path in SOURCE_FILES.items():
        rows_by_source[source] = load_csv(path)

    merged = merge_all(rows_by_source)

    with open(MASTER_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=MASTER_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(merged)

    print_report(merged)


if __name__ == "__main__":
    main()
