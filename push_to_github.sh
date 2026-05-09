#!/bin/bash
# Fixed push script — removes stale lock files first

cd "/Users/philliproby/Documents/Claude/Projects/Loveline Part 2"

# Remove stale lock files left by a previous git process
rm -f .git/index.lock
rm -f .git/config.lock
rm -f .git/HEAD.lock

# Remove any broken remote and re-add cleanly
git remote remove origin 2>/dev/null || true

# Stage everything
git add .

# Commit
git commit -m "Initial commit — Loveline archive indexers, crawlers, and swarm config"

# Set branch to main and push
git branch -M main
git remote add origin https://github.com/robysrh-gif/loveline-archive.git
git push -u origin main
