"""The hand-read check saved while the updater was running: keep its offers, and add the ones that the updater just found.

    python -m collector.join mine.json     (data/offers.json is the newest saved file, and gets the result)
"""
import json, pathlib, sys

from .run import OUT, pack


def join(saved, mine):
    hand = [o for o in saved["offers"] if o.get("hand")]
    offers = hand + [o for o in mine["offers"] if not o.get("hand")]
    offers.sort(key=lambda o: (o["shop"], o["now"] / (o["was"] or o["now"]), o["id"]))
    auto = {f["shop"] for f in mine["flyers"]} - {o["shop"] for o in hand}
    flyers = [f for f in saved["flyers"] if f["shop"] not in auto] + [f for f in mine["flyers"] if f["shop"] in auto]
    shops = {**mine["shops"], **{s: saved["shops"][s] for s in {o["shop"] for o in hand} if s in saved["shops"]}}
    for s in shops:
        shops[s]["count"] = sum(o["shop"] == s for o in offers)
    return {"version": 1, "updated": max(saved["updated"], mine["updated"]), "shops": shops, "flyers": flyers, "offers": offers}


if __name__ == "__main__":
    OUT.write_text(pack(join(json.loads(OUT.read_text("utf-8")), json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8")))), "utf-8")
