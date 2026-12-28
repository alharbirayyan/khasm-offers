"""A new shop gave its permission: show it in the app from the next update on.

    python3 -m collector.allow "Shop name" ["Another shop"]      (the name as it stands under "waiting" in data/offers.json, or as in collector/shops.py)
    python3 -m collector.allow                                   (shows who waits)
Only after the owner of the app said yes, or set the shop to "Approved" in the owner's own list.
"""
import json
import sys

from .run import ALLOWED, LEFT_OUT, OUT


def main(names):
    if not names:
        for w in json.loads(OUT.read_text("utf-8")).get("waiting", []):
            print(f"{w['shop']} | {w['cat']} | {w['url']} | since {w['since']}")
        return
    bad = [n for n in names if n.strip().lower() in LEFT_OUT]
    if bad:
        sys.exit(f"never in the app, the owner decided: {bad}")
    have = json.loads(ALLOWED.read_text("utf-8"))
    ALLOWED.write_text(json.dumps(sorted({*have, *(n.strip() for n in names)}), ensure_ascii=False, indent=0) + "\n", "utf-8")
    print("allowed:", ", ".join(names))


if __name__ == "__main__":
    main(sys.argv[1:])
