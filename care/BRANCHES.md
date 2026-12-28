# The list of the branches: `data/branches.json`

The map button of the app opens only what is in this list. A shop or a city that is not in it gets no button: the app then only names the city. So a missing branch is a small problem, and a wrong one is a big problem. The user asked for this on 2026-12-28 because the old button searched on Google Maps and opened wrong places.

**Every branch comes from the shop's own website.** Never from a search on a map, a directory, a newspaper, Cobone, Ninja or memory. If it is not clear which place is right, leave it out.

GitHub reads the pages in `SOURCES` of `collector/branches.py` every Friday night (workflow `branches.yml`) and compares each point with the city that the shop names. A point that is in another city is left out. A page that does not answer keeps its old list.

## The check, in every run

1. `python3 -m collector.branches todo 6` prints the notes of the last reading, shops that have offers but no list, and six shops to compare, with up to three branches each.
2. Open the page of those six shops with `python3 -m collector.look ask "raw:Shop name" ...` (for a shop from `care/branches.txt`: its page address). Compare: is each branch still there, in this city, with this link or point? `rawN.json` holds the page's words, links and lists.
3. For at most three of the shops without a list: look on the shop's own website for its branches (`python3 -m collector.look ask "branches:https://the-shop.sa/"`). One or two places: write them in `care/branches.txt`, only with a map link or a point that the page itself gives. If the page names the shop's cities but gives no map link, write the cities in `care/branch-cities.txt`: the app then shows only those cities. A longer list needs a change in the program: name the shop in the message.
4. A report with the reason `place` means that the branch or the map was wrong: compare that shop first, correct it as in step 5, then close the report with `python3 -m collector.reports close ID fixed` (or `still` if the list was right).
5. A branch that is wrong: if the shop's page now shows something else, read that shop again: `gh workflow run branches.yml -R alharbirayyan/khasm-offers --ref main -f shops="Shop one;Shop two"`. If the shop's own page is wrong (for example two branches with the same point), write it in `care/branches-out.txt` as `Shop|branch exactly as in the list|why|day`, and it leaves the list.
6. Write each shop you looked at in `care/branch-log.txt`: `Shop|day|what you saw` (one line for each shop, replace its old line). Names only, nothing private.
7. Save with `sh care/save.sh`, which also saves these files.

Shops whose websites refuse GitHub, or places without a website (most Cobone places), wait for "check now". Then their own website can be opened with WebFetch, and one or two places go in `care/branches.txt`.

## Tried on 2026-12-28

- Their websites refuse GitHub or do not answer it: Shake Shack, Subway, Refine Clinics, Abraj Hypermarket, Mobily, stc, Al Tazaj, Hardee's, Mama Noura, Shawarma House, Piatto. They wait for "check now".
- No list with map links on their own page: Nesto, Al Raya, Burger King, Kudu, Burgerizzr, Wingstop, Java Cafe, Charleys, Astra Markets (names only), Petzone (only Kuwait), Electroon (only "Jeddah"), Layan Hyper and Gold's Gym Jeddah (their link only searches for a name).
- Othaim: its website is never opened.
- Offers in the Ninja app are delivery only: the app shows the city and no map button, also for a restaurant that has a list.
- IKEA is written by hand in `care/branches.txt`, from its own store pages. Panda and Carrefour stand in `care/branch-cities.txt`: their pages name the cities only (Panda does not allow programs on its store page, and it says 43 cities, so its list is not complete).
