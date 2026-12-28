# The full check, twice a day

The owner decided this on 28 December 2026: one check of the whole app, twice a day, after the automatic update, in place of the two older ones. It looks at all shops and all sections, in every city. Do the parts in this order. Save after each part with `sh care/save-all.sh`, so that nothing is lost if the run stops early.

`python3 -m collector.full` shows everything at a glance. Run it at the start and at the end.

| Part | What | How |
|---|---|---|
| 1 | Is the update there? | "LATE" in line 1: `gh run list -R alharbirayyan/khasm-offers -w collect.yml -L 3`. If the last one failed, start it once: `gh workflow run collect.yml -R alharbirayyan/khasm-offers --ref main`, and do the other parts meanwhile |
| 2 | Reports from people | `care/README.md`, "Reports from people who use the app" |
| 3 | New flyers | The lines "ALL ENDED", "look for the next one" and "not seen for 2 days" under FLYERS. Ask the updater to look at these shops again, all in one start: `gh workflow run collect.yml -R alharbirayyan/khasm-offers --ref main -f only="City Flower,Danube"` (the names as in the list, with commas). It takes 2 to 15 minutes, then "Read flyers" reads the new pages by itself. Not for Othaim (the owner sends its PDF) and not for Chiffon Salon and Carrefour (their pages are looked at by eye). A shop whose next flyer is not out yet is not a mistake |
| 4 | Items and flyers that cannot be tapped | `python3 -m collector.full taps`. A wrong place or a page without items: look at the page as in `care/FLYER-CHECK.md` and write the boxes in `data/fixes.json`. A cover, a page with only a picture or a page of conditions has nothing to tap: leave it. An offer without an address or with a double id: correct its `care/*.txt` line, or name the shop in the message |
| 5 | Flyer pages: places, prices, names | `care/FLYER-CHECK.md`, the 10 worst pages |
| 6 | Offers of all sections: price, name, section, city, still there | `care/README.md`, "Every section", 40 offers. Look also at every line under STRANGE PRICES that was not looked at before |
| 7 | New offers | The pages under "These open" in `care/PAGES.md`, compared with their `care/*.txt` files |
| 8 | Locations | `care/BRANCHES.md`, "The check, in every run" |
| 9 | Logos and photos | At most 5 shops without a logo (`care/README.md`, step 5) and the photos in the list of `python3 -m collector.doubts todo 10` (`care/FLYER-CHECK.md`, step 8). Only the shop's own logo and the item's own photo |

Anything that needs the owner's permission waits for "check now".
