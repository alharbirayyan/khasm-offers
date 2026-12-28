#!/bin/sh
# sh care/save-all.sh [care/mazaya.txt ...]   Saves everything of the full check: offers, reports, branches, logos, photos, names and flyer pages.
# The names are the care files that were fully checked in this run. It may be used after every part.
set -e
cd "$(dirname "$0")/.."
MINE="care data/fixes.json data/looked.json data/spelling.txt data/words-ar.txt data/arabic.json data/photos.json data/logos.json data/sections.json data/names.json data/reports.json data/watch.json"
git checkout -q -- data/branches.json data/offers.json data/items.json data/doubts.json data/news.json data/news-prices.json
git add $MINE && { git diff --cached --quiet || git commit -qm "Full check of the app"; }
sh care/save.sh "$@"
sh care/save-flyers.sh
