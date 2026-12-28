"""Reports from people who use the app. A report never removes an offer by itself: only a new look at the shop does.

    python3 -m collector.reports read rows.csv            the rows of the report sheet, as CSV. Settles what it can and lists the rest
    python3 -m collector.reports apply                    puts the results on data/offers.json (care/save.sh does it)
    python3 -m collector.reports close ID still           looked at the shop's page: the offer is there at the same price. The report was false
    python3 -m collector.reports close ID gone            looked: the offer is not there. It is removed for everyone
    python3 -m collector.reports close ID price 45 90     looked: the price is now 45, before 90 (leave the old price out if there is none)
    python3 -m collector.reports close ID fixed           the section, photo or name was corrected
    python3 -m collector.reports close ID unknown         the page could not be read. The offer stays, marked "not confirmed"

The app sends one line for each report: 1|offer id|reason|price it showed. Anything else in the sheet is ignored: anyone can write there.
"""
import csv, json, pathlib, re, sys
from datetime import datetime, timedelta

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "reports.json"
LINE = re.compile(r"1\|([\w.-]{3,160})\|(ended|price|section|photo|place|other)\|(\d{1,6}(?:\.\d{1,2})?)\Z")
MOST = 300  # in one reading, so that a flood of rows cannot stop the check


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {"rows": 0, "open": {}, "confirmed": {}, "gone": {}, "price": {}, "log": []}


def rows(text):
    """The valid reports in the sheet, in order, as (row number, id, reason, price)."""
    out = []
    for no, row in enumerate(list(csv.reader(text.splitlines()))[1:], 1):
        m = LINE.fullmatch(row[1].strip()) if len(row) > 1 else None
        out.append((no, *m.groups()) if m else (no, None, None, None))
    return out


def fill(data, state=None):
    """Puts the results on the offers. A result counts until the shop's page is read again after it, which knows better."""
    state = state if state is not None else listed()
    data["offers"] = [o for o in data["offers"] if o["seen"] > state["gone"].get(o["id"], "")]
    for o in data["offers"]:
        now, was, at = state["price"].get(o["id"], (0, 0, ""))
        if at >= o["seen"]:
            o["now"], o["was"] = now, was
    for o in data["offers"]:
        o.pop("confirmed", None), o.pop("doubt", None)
        if o["id"] in state["confirmed"]:
            o["confirmed"] = state["confirmed"][o["id"]]
        if state["open"].get(o["id"], {}).get("unknown"):
            o["doubt"] = True
    return data


def settle(data, state, i, what, stamp, prices=()):
    o = next((x for x in data["offers"] if x["id"] == i), None)
    info = state["open"].pop(i, {})
    if what == "unknown" and o:
        state["open"][i] = {**info, "unknown": info.get("unknown", 0) + 1}
        return
    if what == "gone" and o:
        state["gone"][i] = stamp
    elif what == "price" and o:
        now, was = prices[0], prices[1] if len(prices) > 1 else None
        if not 0 < now < 100000 or (was is not None and not now < was < now * 13):
            state["open"][i] = info
            raise ValueError("these prices do not make sense")
        state["price"][i] = [now, was, stamp]
    if what in ("still", "price", "fixed") and o:
        state["confirmed"][i] = stamp
    state["log"] = (state["log"] + [{"id": i, "why": info.get("why"), "count": info.get("count", 1), "result": what, "at": stamp}])[-300:]


def read(text, data, state, now, automatic=()):
    """Adds the new rows and settles the clear cases. Returns the offers that must be looked at."""
    all_rows, stamp = rows(text), now.isoformat(timespec="seconds")
    if len(all_rows) < state["rows"]:  # the sheet was emptied
        state["rows"] = 0
    known = {o["id"]: o for o in data["offers"]}
    new = [r for r in all_rows if r[0] > state["rows"]][:MOST]
    for no, i, why, price in new:
        state["rows"] = no
        if i in known:
            r = state["open"].setdefault(i, {"why": [], "count": 0, "price": float(price), "at": stamp})
            r["count"] += 1
            r["why"] = sorted({*r["why"], why})
    old = (now - timedelta(days=30)).isoformat()
    state["confirmed"] = {i: t for i, t in state["confirmed"].items() if t > old}
    state["gone"] = {i: t for i, t in state["gone"].items() if t > old}
    state["price"] = {i: v for i, v in state["price"].items() if v[2] > old}
    look = []
    for i, r in list(state["open"].items()):
        o = known.get(i)
        if not o:
            settle(data, state, i, "gone", stamp)  # it left the app since then
        elif float(o["now"]) != r["price"] and not {*r["why"]} & {"section", "photo", "place", "other"}:
            settle(data, state, i, "fixed", stamp)  # the updater has corrected the price since then
        else:
            fresh = o["shop"] in automatic and not o.get("flyer") and datetime.fromisoformat(o["seen"]) > datetime.fromisoformat(r["at"]) - timedelta(minutes=40)
            look.append({**o, "why": r["why"], "count": r["count"], "tries": r.get("unknown", 0), "fresh": fresh})
    return look


def show(look):
    for o in look:
        where = f"flyer {o['flyer']} page {o.get('page')}" if o.get("flyer") else o["url"]
        note = " (the updater has just seen it on the shop's list at this price)" if o["fresh"] else ""
        print(f"{o['id']}\n   {o['shop']} | {o['name']} | {o['now']} was {o['was']} | section {o['cat']} | ends {o['ends']}\n   reported {o['count']}x: {', '.join(o['why'])}{note}\n   {where}" + (f"\n   could not be read {o['tries']}x before" if o["tries"] else ""))
    print(f"{len(look)} to look at.")


def main(args):
    from .run import OUT, RIYADH, pack
    from .shops import SHOPS
    now, state, data = datetime.now(RIYADH), listed(), json.loads(OUT.read_text("utf-8"))
    if args[:1] == ["read"] and len(args) == 2:
        show(read(pathlib.Path(args[1]).read_text("utf-8"), data, state, now, {s["name"] for s in SHOPS}))
    elif args[:1] == ["close"] and len(args) > 2 and args[2] in ("still", "gone", "price", "fixed", "unknown"):
        if args[1] not in state["open"]:
            sys.exit("There is no open report for this offer.")
        if args[2] == "price" and len(args) < 4:
            sys.exit("Give the new price.")
        settle(data, state, args[1], args[2], now.isoformat(timespec="seconds"), [int(x) if float(x) == int(float(x)) and "." not in x else float(x) for x in args[3:5]])
        print(args[1], "->", args[2])
    elif args == ["apply"]:
        fill(data, state)
        for s in data["shops"]:
            data["shops"][s]["count"] = sum(o["shop"] == s for o in data["offers"])
        data["updated"] = now.isoformat(timespec="seconds")
        return OUT.write_text(pack(data), "utf-8")
    else:
        sys.exit(__doc__)
    LIST.write_text(json.dumps(state, ensure_ascii=False, indent=0) + "\n", "utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
