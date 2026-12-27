"""The hand-read check saved while the updater was running: keep its offers, and add the ones that the updater just found.

    python -m collector.join mine.json     (data/offers.json is the newest saved file, and gets the result)
"""
import json, pathlib, sys

from .run import OUT, pack


def freshest(saved, mine):
    """Two visits can run side by side (a full one, and a quick one to a few shops): each shop keeps its later reading."""
    out = {**mine, "shops": dict(mine["shops"])}
    for kind in ("offers", "flyers"):
        auto = lambda d: [x for x in d.get(kind, []) if not x.get("hand")]
        last = lambda d: {s: max(x.get("seen") or "" for x in auto(d) if x["shop"] == s) for s in {x["shop"] for x in auto(d)}}
        theirs, ours = last(saved), last(mine)
        later = {s for s in theirs if theirs[s] > ours.get(s, "")}
        out[kind] = [x for x in mine.get(kind, []) if x.get("hand") or x["shop"] not in later] + [x for x in auto(saved) if x["shop"] in later]
        out["shops"].update({s: dict(saved["shops"][s]) for s in later if s in saved["shops"]})
    return out


def join(saved, mine):
    mine = freshest(saved, mine)
    newest = lambda d: {s: max(o.get("seen", "") for o in d["offers"] if o.get("hand") and o.get("src") == s) for s in {o.get("src") for o in d["offers"] if o.get("hand")}}
    theirs, ours = newest(saved), newest(mine)  # collector/watch.py renews some of the care files too: the later reading of each file counts
    late = {s for s in ours if ours[s] > theirs.get(s, "")}
    hand = [o for o in saved["offers"] if o.get("hand") and o.get("src") not in late] + [o for o in mine["offers"] if o.get("hand") and o.get("src") in late]
    offers = hand + [o for o in mine["offers"] if not o.get("hand")]
    offers.sort(key=lambda o: (o["shop"], o["now"] / (o["was"] or o["now"]), o["id"]))
    auto = {f["shop"] for f in mine["flyers"]} - {o["shop"] for o in hand}
    have, run = {f["id"] for f in saved["flyers"]}, max((f.get("seen") or "" for f in mine["flyers"]), default="")
    new = [f for f in mine["flyers"] if f["shop"] not in auto and f["id"] not in have and run and f.get("seen") == run]  # a shop with a hand-read flyer can have other flyers too
    flyers = [f for f in saved["flyers"] if f["shop"] not in auto] + new + [f for f in mine["flyers"] if f["shop"] in auto]
    shops = {**mine["shops"], **{s: saved["shops"][s] for s in {o["shop"] for o in hand if o.get("src") not in late} if s in saved["shops"]}}
    for s in shops:
        shops[s]["count"] = sum(o["shop"] == s for o in offers)
    return {**saved, **mine, "version": 1, "updated": max(saved["updated"], mine["updated"]), "shops": shops, "flyers": flyers, "offers": offers, **({"perks": saved["perks"]} if "perks" in saved else {})}


if __name__ == "__main__":
    OUT.write_text(pack(join(json.loads(OUT.read_text("utf-8")), json.loads(pathlib.Path(sys.argv[1]).read_text("utf-8")))), "utf-8")
