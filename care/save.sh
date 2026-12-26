#!/bin/sh
# sh care/save.sh care/mazaya.txt care/papa-johns.txt   Saves the checked files, then sends them to the app.
# sh care/save.sh                                 Only sends the results of the reports.
set -e
cd "$(dirname "$0")/.."
git add care data/watch.json data/arabic.json data/logos.json data/sections.json data/names.json data/photos.json data/reports.json && { git diff --cached --quiet || git commit -qm "Check clinics, salons, spas and restaurants"; }
for try in 1 2 3; do
  git pull -q --rebase                       # the shop updater also saves here
  if [ $# -gt 0 ]; then python3 -m collector.care "$@"; fi
  python3 -m collector.reports apply
  git add data/offers.json && git commit -qm "Update clinic, salon and spa offers"
  if git push -q; then echo "Saved and sent"; exit 0; fi
  git reset -q --hard HEAD~1                 # someone saved first: take theirs and do it again
done
echo "Could not send the update"; exit 1
