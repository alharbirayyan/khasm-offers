# Check of the flyer pages by eye

The updater reads the flyers by itself and makes mistakes. This check looks at the pages that are most likely wrong and corrects them. Everything here is about what is printed on the shop's own flyer: copy it, never guess.

1. `pip install --break-system-packages -r requirements.txt`, then `python3 -m collector.doubts todo 10`: the worst pages that nobody looked at yet, offers without a photo, offers without an Arabic name.
2. For each page: `python3 -m collector.doubts show <flyer> <page>` gives every item: `at` (a point inside it), `box` (left, top, width, height), `name`, `ar`, `now` and `was`. Everything is a part of the page's width and height, from 0 to 1, from the top left corner. `now` 0 = the price was not read. `was` 0 = none, -1 = there is one but it was not read.
3. Get the pictures of all the pages, and of the offer pages of step 8, with one command (no browser and no approval is needed): `python3 -m collector.look ask <flyer>:<page> <flyer>:<page> "https://the offer's own page"` with at most 20 in one command. It takes 1 to 5 minutes (give the command 10 minutes) and prints what opened and the folder. Look at the pictures with the Read tool:
   - `<flyer>_<page>_places.jpg`: the whole page with the app's boxes drawn on it and a ruler from 0 to 1 at the edges. `<flyer>_<page>_whole.jpg`: the same page without them.
   - `<flyer>_<page>_part1.jpg`, `part2`, `part3`: the top, middle and lower third, sharp. Read prices and names here. `part1` shows 0 to 0.363 of the height, `part2` 0.303 to 0.697, `part3` 0.637 to 1.
   - For smaller text cut out a piece and enlarge it with Pillow, outside the repository.
   GitHub opens the pages by the rules of every update and hands the pictures over locked, because the repository is public. Never copy them into the repository. When a page is "not allowed" or "refused", leave it and say so.
4. Compare each item with the picture:
   - **place**: the box must hold the item's own photo, name and price and nothing of its neighbour. Work out a box from the picture: (x - left edge of the page) / page width, and the same for the height.
   - **missed item**: give a box and a point inside it. **Not an item** (a heading, a badge, the shop's logo): `"drop": true`.
   - **price**: the price everybody pays, not the one for card holders, not an instalment, not the crossed-out one. Arabic digits ٠١٢٣٤٥٦٧٨٩ = 0123456789. The small digits are the halalas.
   - **members only** (City Flower: "Exclusive Rewards Member Offers", "Only for loyalty customer", the small card "Offer 150 and more purchasing customer"): it is not the normal price. Write `"members": 150, "card": 3.95, "now": 0` (the least they must spend, then their price).
   - **own last day** ("4 days only, valid until 26/12/2026" on one item): `"ends": "2026-12-26"`. The days of the whole flyer and of a whole page are read by the program.
   - **old price**: the crossed-out one. It is always higher.
   - **English and Arabic name**: as printed, without spelling mistakes, with brand and size.
5. Write only what is different to `data/fixes.json`: `{"<flyer>": {"<page>": [{"at": [0.4, 0.388], "now": 12.99, "was": 26.95}, {"at": [0.1, 0.9], "box": [0.0, 0.8, 0.3, 0.19], "name": "Tea 100 Bags", "ar": "شاي 100 كيس", "now": 11}]}}`. Keep what is already there. A price that is not clear in the enlarged picture is not written.
   A word that is misread in the same way on many pages goes in `data/spelling.txt` (`wrong = Right`), and a missing Arabic product word or brand in `data/words-ar.txt`: then every flyer gets it. Only when it can mean nothing else.
6. `python3 -m collector.doubts done <flyer> <page>` for each page that was looked at, also when nothing was wrong.
7. The other branches of a shop often have nearly the same page, but prices can differ: look at their page too before a price is copied.
8. **Photos:** ask for the offer's own page in step 3. `pageN.jpg` shows it and `pageN.json` has its words and the address, size and place (`at`: left, top, width, height in `pageN.jpg`) of each picture. Put the address of the offer's main photo in `data/photos.json`: `{"<the offer's address>": "<the photo's address>"}`, or the offer's id in place of the address when many offers share a page. Never a logo, a guess, a copied picture from another site or another item's photo. When the page has none: `python3 -m collector.doubts nophoto "<address>"`, so that nobody looks again. When it did not open: `python3 -m collector.doubts refused "<address>"`, so that others come first for two weeks.
9. **Arabic names** of offers: `data/arabic.json`, the English name exactly as in the list = a natural Arabic name.
10. Save: `sh care/save-flyers.sh`. It must end with "Saved and sent".

## How prices are read (since 27 December 2026)

`collector/digits.py` finds the red labels (`tags`) and understands the number by the size of its digits (`tag_price`): big digits with small ones beside them are riyals and halalas, digits of one size are a whole price. An unclear label gives no price. In `data/items.json` an 11th value of 1 means that the size was seen, 2 that the point was read.
When the same mistake is on many pages, do not correct each page: write it in the summary with the flyer and page, so that the reader itself is changed. Known weak places: "Buy 1 @11, buy 2 @18" labels, suitcases with a price for each size (left without a price on purpose), prices in big outlined digits, televisions whose small red label lies far from the name.

## Labels, cards and pairs (December 2026)
- Nesto, Alwafa: every big red label is an item and its name stands right under it (`by_shelf`). Without this, clothes, toys and bags have no box of their own.
- Appliance pages: the blue label is the card price; the price for everybody is the small red label up and left of it (`by_pair`). They only match when red is a little more than blue.
- Danube home flyer: price at the top of a white card, name at its foot (`by_card`).
- City Flower: tilted tags; riyals and halalas are checked apart (`two_parts`). "150" on a sticker is the reward condition, not a price.
- After changing the reading, compare the pages before and after: more nameless items or a changed price means a look at the real page.
