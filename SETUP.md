# Setup Guide — Loveline Archive

Everything you need to run the indexers on your Mac.

---

## Step 1 — Install uv (Python package manager)

Open Terminal and run:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then restart Terminal (or run `source ~/.zshrc`).

---

## Step 2 — Install Python 3.12

The crawlers and swarm both need Python 3.12+.

```bash
uv python install 3.12
```

---

## Step 3 — Install bschleifer/swarm

```bash
uv tool install git+https://github.com/bschleifer/swarm.git
```

Then initialize it (this sets up the dashboard, hooks, and background service):

```bash
cd ~/Documents/Claude/Projects/Loveline\ Part\ 2/agents
swarm init
```

When asked to scan for projects, point it at `~/Documents/Claude/Projects`.

The dashboard will be live at **http://localhost:9090** immediately.

---

## Step 4 — Install Python dependencies for the crawlers

```bash
pip install requests tqdm
```

---

## Step 5 — Run the indexers

### Option A: Direct (simplest)

```bash
cd ~/Documents/Claude/Projects/Loveline\ Part\ 2
python crawlers/crawl_all.py
```

This runs both crawlers sequentially and then merges. Takes 10–30 minutes depending on how many episodes Archive.org has.

### Option B: Parallel via swarm (faster, more visible)

1. Open **http://localhost:9090** in your browser
2. Click **Launch Brood** → select `indexers` group
3. Watch gio-indexer and archive-indexer run simultaneously
4. When both finish, launch `catalog-builder`

---

## Step 6 — Read the results

Open `catalog/master_catalog.csv` in Excel or Numbers.

The console output from `crawl_all.py` will also print:

- Total episodes found
- Year-by-year breakdown with coverage %
- **Exact storage estimate in GB**
- Hard drive recommendation

---

## What the output looks like

```
LOVELINE ARCHIVE — MASTER INDEX REPORT
==========================================================

Total unique episodes indexed: 2,847
  With download URL:           2,391
  With known file size:        2,204

Episodes by year:
  Year     Found    Expected   Coverage
  ----------------------------------------
  1995     187      260        72% ~
  1996     241      260        93% ✓
  1997     253      260        97% ✓
  ...

STORAGE ESTIMATE
==========================================================
  Known files:         389.4 GB (2,204 files)
  Average per episode: 181 MB
  Estimated total:     515.3 GB

  RECOMMENDATION:
  A 2 TB external drive (~$70–90) is recommended.
```

---

## After the index: downloading

Once you know exactly what exists and how much space you need, come back to this project and we'll add a `downloader/` folder with scripts that batch-download from the best available source per episode, with resume support and checksums.

**Don't buy the drive until you've run the indexers.**
