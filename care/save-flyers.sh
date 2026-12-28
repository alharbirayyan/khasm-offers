#!/bin/sh
# sh care/save-flyers.sh   Puts the corrections of flyer pages, names and photos in the app's data and sends them.
set -e
cd "$(dirname "$0")/.."
python3 -m collector.doubts tidy
MINE="data/fixes.json data/looked.json data/spelling.txt data/words-ar.txt data/arabic.json data/photos.json"
git add $MINE && { git diff --cached --quiet || git commit -qm "Corrections of flyer pages, names and photos"; }
for try in 1 2 3; do
  git checkout -q -- data/items.json data/doubts.json data/offers.json data/news.json data/news-prices.json
  git pull -q --rebase
  python3 -c "
import json
from datetime import datetime
from collector import care
data = json.loads(care.OUT.read_text('utf-8'))
care.finish(data, datetime.fromisoformat(data['updated']))"
  python3 -m collector.items join
  git add data/items.json data/doubts.json data/offers.json data/news.json data/news-prices.json && { git diff --cached --quiet || git commit -qm "Corrected items of the flyers"; }
  if git push -q origin HEAD:main; then echo "Saved and sent"; exit 0; fi
  git reset -q --hard HEAD~1
done
echo "Could not send the corrections"; exit 1
