#!/bin/sh
# sh care/save.sh care/mazaya.txt care/papa-johns.txt   Saves the checked files, then sends them to the app.
# sh care/save.sh                                 Only sends the results of the reports.
set -e
cd "$(dirname "$0")/.."
git add care data/watch.json data/arabic.json data/logos.json data/sections.json data/names.json data/photos.json data/reports.json data/looked.json && { git diff --cached --quiet || git commit -qm "Check of all sections"; }
for try in 1 2 3; do
  git pull -q --rebase                       # the shop updater also saves here
  python3 -m collector.branches hand > /dev/null
  if [ $# -gt 0 ]; then python3 -m collector.care "$@"; fi
  python3 -m collector.reports apply
  git add data/offers.json data/branches.json && git commit -qm "Update checked offers"
  if git push -q; then echo "Saved and sent"; exit 0; fi
  git reset -q --hard HEAD~1                 # someone saved first: take theirs and do it again
done
echo "Could not send the update"; exit 1
