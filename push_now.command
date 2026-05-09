#!/bin/bash
cd "/Users/philliproby/Documents/Claude/Projects/Loveline Part 2"
echo "=== Loveline Archive → GitHub ==="
git init
git config user.email "robysrh@gmail.com"
git config user.name "Phillip Roby"
git remote add origin https://github.com/robysrh-gif/loveline-archive.git
git add .
git commit -m "Initial commit — Loveline archive indexers, crawlers, and swarm config"
git branch -M main
git push -u origin main
echo ""
echo "=== Done! Check https://github.com/robysrh-gif/loveline-archive ==="
read -p "Press Enter to close..."
