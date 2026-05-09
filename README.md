# Loveline Archive Project

> Preserving every episode of the Loveline radio show (1995–2005 and beyond).

Loveline was the late-night alternative radio show on KROQ and nationally syndicated, hosted by Adam Carolla and Dr. Drew Pinsky. For millions of teenagers in the 90s and early 2000s, it was the only honest, non-judgmental source of information about sex, relationships, drugs, and mental health — delivered via a bedside radio in the dark.

This project indexes every episode across all known sources before committing to a download run.

---

## Phase 1 — Index First, Buy Storage Later

The index phase crawls all known sources and builds a catalog of what exists:
- Episode date, title, duration, file size, source URL
- Deduplication across sources
- Total storage estimate

**Run the indexers before buying any hard drives.**

---

## Project Structure

```
Loveline Part 2/
├── crawlers/
│   ├── crawl_gio.py          # GIO podcast feed (superfangiovanni.com)
│   ├── crawl_archive.py      # Archive.org Loveline collection
│   └── crawl_all.py          # Run all crawlers and merge results
├── catalog/
│   ├── gio_index.csv         # Output: all GIO episodes
│   ├── archive_index.csv     # Output: all Archive.org episodes
│   └── master_catalog.csv    # Output: merged, deduplicated, with size totals
├── agents/
│   └── swarm.yaml            # bschleifer/swarm config for parallel indexing
└── README.md
```

---

## Known Sources

| Source | Coverage | Notes |
|--------|----------|-------|
| [GIO Podcast (Superfan Giovanni)](https://superfangiovanni.com) | 1995–2005 | RSS feed, daily releases, ~170MB/episode |
| [Archive.org](https://archive.org/search?query=loveline) | Various | Fan uploads, some gaps |
| [The Love Between The Two Hosts (YouTube)](https://www.youtube.com/c/TheLoveBetweenTheTwoHosts) | Select | Video versions of some episodes |

---

## Setup

### 1. Install bschleifer/swarm (requires Python 3.12+ and uv)

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install Python 3.12 via uv
uv python install 3.12

# Install swarm
uv tool install git+https://github.com/bschleifer/swarm.git

# Initialize swarm (sets up dashboard, hooks, background service)
swarm init
```

Then open **http://localhost:9090** in your browser.

### 2. Install Python dependencies for the crawlers

```bash
cd "Loveline Part 2"
pip install requests feedparser tqdm
```

### 3. Run the indexers

**Option A — Direct (single machine):**
```bash
python crawlers/crawl_all.py
```

**Option B — Parallel via swarm (recommended for full run):**
```bash
cd agents
swarm start
# Then assign tasks from the swarm dashboard at http://localhost:9090
```

### 4. Check the storage estimate

After the crawl, open `catalog/master_catalog.csv` — the last row shows total episode count and estimated GB needed.

---

## Storage Estimate (preliminary)

Based on the GIO feed sample:
- Average episode: ~178 MB (MP3, ~92 minutes)
- Estimated total episodes: 2,000–3,500 (1995–2005, 5 nights/week)
- **Estimated storage: 350 GB – 620 GB minimum**

Run the indexers to get the exact number before purchasing storage.

---

## Philosophy

This is a preservation project, not piracy. The content is fan-sourced recordings of a radio show that ended in 2005. It exists nowhere officially. If it isn't preserved, it disappears.
