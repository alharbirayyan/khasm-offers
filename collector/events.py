"""Special days with offers: Eid, National Day, Foundation Day, Coffee Day and others.
An offer joins an event only when the shop itself names the event (in the name, the condition, the address or the flyer's title)
and only inside the event's own weeks, because old pages keep words such as "Eid" for months."""
import re
from datetime import date, timedelta

AR = lambda words: rf"(?<!\w)[وبل]?(?:ال)?(?:{words})(?!\w)"
EN = lambda words: rf"(?<![a-z])(?:{words})(?![a-z])"
# id, English, Arabic, words of the shops
KIND = {
    "year-end": ("Year-end and New Year", "نهاية العام ورأس السنة", EN(r"(?:year[ -]?end|end[ -]of[ -](?:the[ -])?year|new[ -]year(?:'?s)?(?:[ -]eve)?|festive)") + "|" + AR("نهاية (?:العام|السنة)|رأس السنة|السنة الجديدة|العام الجديد")),
    "ramadan": ("Ramadan", "رمضان", EN(r"rama?dh?an|iftar|suhoor|sohour|gergean|qarqian") + "|" + AR("رمضان|رمضانية?|إفطار|افطار|سحور|قرقيعان")),
    "foundation": ("Foundation Day", "يوم التأسيس", EN(r"found(?:ing|ation)[ -]day|1727") + "|" + AR("يوم التأسيس|يوم التاسيس|التأسيس")),
    "flag": ("Flag Day", "يوم العلم", EN(r"flag[ -]day") + "|" + AR("يوم العلم")),
    "mother": ("Mother's Day", "يوم الأم", EN(r"mother'?s?[ -]day") + "|" + AR("يوم الأم|يوم الام|عيد الأم|عيد الام")),
    "eid-fitr": ("Eid al-Fitr", "عيد الفطر", EN(r"eid|eidiya") + "|" + AR("عيد|العيدية|عيدية")),
    "eid-adha": ("Eid al-Adha", "عيد الأضحى", EN(r"eid|adha|hajj offers?") + "|" + AR("عيد|الأضحى|الاضحى|أضاحي|اضاحي")),
    "school": ("Back to school", "العودة للمدارس", EN(r"back[ -]to[ -]school") + "|" + AR("العودة (?:للمدارس|إلى المدارس|الى المدارس)|عودة المدارس")),
    "national": ("National Day", "اليوم الوطني", EN(r"(?:saudi[ -])?national[ -]day|ksa[ -]day") + "|" + AR("اليوم الوطني|يوم الوطن|يوم وطني")),
    "coffee": ("Coffee Day", "يوم القهوة", EN(r"coffee[ -]day") + "|" + AR("يوم القهوة|اليوم العالمي للقهوة")),
    "singles": ("11.11 sale", "تخفيضات 11.11", r"(?<![\d.])11[./]11(?![\d.])|" + EN(r"singles'?[ -]day")),
    "white-friday": ("White Friday", "الجمعة البيضاء", EN(r"(?:white|black|yellow|green|blue|super)[ -]friday|cyber[ -]monday") + "|" + AR("الجمعة (?:البيضاء|السوداء|الصفراء|الخضراء)|جمعة (?:بيضاء|سوداء)")),
}
# The same date each year: month and day, days before and after in which shops give offers.
FIXED = {"year-end": (12, 31, 16, 7), "foundation": (2, 22, 12, 6), "flag": (3, 11, 3, 1), "mother": (3, 21, 11, 1), "national": (9, 23, 14, 7), "coffee": (10, 1, 6, 4), "singles": (11, 11, 10, 2)}
# Dates that follow the moon, or that the ministry sets. They are expected dates: correct them when the official date is out.
MOVING = {
    "ramadan": [("2027-02-08", 24, 28), ("2028-01-28", 24, 28)],
    "eid-fitr": [("2027-03-09", 15, 7), ("2028-02-26", 15, 7)],
    "eid-adha": [("2027-05-16", 15, 6), ("2028-05-05", 15, 6)],
    "school": [("2027-08-22", 21, 14)],
}


def white_friday(year):
    d = date(year, 11, 30)
    while d.weekday() != 4:
        d -= timedelta(1)
    return d


def calendar(today):
    """Every event that is on now or comes in the next year, the nearest first."""
    out = []
    def add(kind, day, before, after, sure=True):
        start, end = day - timedelta(before), day + timedelta(after)
        if end >= today and (day - today).days <= 366 and kind not in {e["id"] for e in out}:
            out.append({"id": kind, "name": KIND[kind][0], "ar": KIND[kind][1], "day": day.isoformat(), "from": start.isoformat(), "to": end.isoformat(), **({} if sure else {"about": True})})
    for y in (today.year - 1, today.year, today.year + 1):
        for kind, (m, d, before, after) in FIXED.items():
            add(kind, date(y, m, d), before, after)
        add("white-friday", white_friday(y), 14, 4)
    for kind, days in MOVING.items():
        for day, before, after in days:
            add(kind, date.fromisoformat(day), before, after, False)
    return sorted(out, key=lambda e: e["day"])


def fill(data, today):
    """Marks the offers and flyers of the events that are on, and gives the app the list of events."""
    events = calendar(today)
    on = [(e["id"], re.compile(KIND[e["id"]][2], re.I)) for e in sorted(events, key=lambda e: abs((date.fromisoformat(e["day"]) - today).days)) if e["from"] <= today.isoformat() <= e["to"]]
    find = lambda text: next((i for i, r in on if r.search(text)), None)
    books = {}
    for f in data.get("flyers", []):
        f.pop("event", None)
        if e := find(" ".join(str(f.get(k) or "") for k in ("title", "ar", "titleAr"))):
            f["event"] = books[f["id"]] = e
    for o in data["offers"]:
        o.pop("event", None)
        text = " ".join(str(o.get(k) or "") for k in ("name", "raw", "ar", "note", "noteAr")) + " " + str(o.get("url") or "").split("?")[0].split("/", 3)[-1]
        if e := books.get(o.get("flyer")) or find(text):
            o["event"] = e
    data["events"] = events


def main():
    import json
    from .run import OUT
    data = json.loads(OUT.read_text("utf-8"))
    for e in data.get("events", []):
        n = sum(o.get("event") == e["id"] for o in data["offers"])
        print(e["name"], e["day"], "about" if e.get("about") else "", "| offers from", e["from"], "to", e["to"], "|", n, "offers")


if __name__ == "__main__":
    main()
