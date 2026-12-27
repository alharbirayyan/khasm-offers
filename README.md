# Khasm offer collector

Reads the public offers pages of 14 shops (IKEA, eXtra, Panda, Tamimi Markets, BlackBox, Almanea, Alkhunaizan, Whites, Faces, Arabian Oud, Reef, Decathlon, Sun & Sand Sports, Burger King) twice a day, at about 4 am and 4 pm in Riyadh, and writes `data/offers.json`, which the Khasm app shows.

## Run it free on GitHub

1. Create a **public** GitHub repository and upload everything in this folder, the `.github` folder included.
2. Open **Actions**, choose **Collect offers**, then **Run workflow**.
3. When it turns green, `data/offers.json` holds the offers. The app reads it from
   `https://raw.githubusercontent.com/YOUR-NAME/YOUR-REPO/main/data/offers.json`

It then runs by itself. GitHub may start a run late when it is busy.

## Run it on a computer

    pip install -r requirements.txt
    playwright install chromium
    python -m collector.run

## Rules it follows

- Reads each shop's `robots.txt` on every run and skips any page that it does not allow.
- Names itself (`KhasmOffersBot`), waits 6 seconds between pages, and stops if a shop refuses it.
- Saves only the product name, prices, end date, link and the address of the shop's own photo. It copies no pictures: the app loads each one from the shop.
- Drops an offer whose prices do not add up, whose end date has passed, or that has not been seen for two days.
- Keeps the earlier offers if a shop cannot be read.

## Flyers

Othaim's website refuses GitHub's servers (error 403), so its flyers are not updated by the scheduled job. The collector does not try to get round that. Items can be tapped only where `data/offers.json` holds an offer with that flyer's `flyer`, `page` and `box`. These were read by hand for 23 to 29 December 2026. A new flyer needs its items read again.

## Before a public launch

Ask each shop for written permission, and have a lawyer check. IKEA's delivery terms say its online services may not be used for commercial purposes.

## Latest posts
The app has a button that opens each shop's official accounts (Instagram, X, TikTok, Snapchat, Facebook). The addresses are in `data/social.json`. For a new shop: `gh workflow run try-shops.yml -f "urls=social:https://the-shop.sa/"` prints the accounts that its own website links to. Check that they belong to the Saudi shop (Tamimi's website links to accounts of someone else), then add them. Never read or copy posts: the rules of these sites do not allow it, so do not write a collector for them.
