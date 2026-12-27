"""Every region of Saudi Arabia with its cities and towns. An offer is for all branches, for some cities, or for whole regions ("Eastern Region")."""
import re

REGIONS = {
    "Riyadh Region": ("منطقة الرياض", "Riyadh=الرياض, Diriyah=الدرعية, Al Kharj=الخرج, Al Majmaah=المجمعة, Al Zulfi=الزلفي, Al Dawadmi=الدوادمي, Afif=عفيف, Shaqra=شقراء, Al Quwayiyah=القويعية, Wadi Al Dawasir=وادي الدواسر, Al Aflaj=الأفلاج, Hotat Bani Tamim=حوطة بني تميم, Al Hariq=الحريق, As Sulayyil=السليل, Thadiq=ثادق, Huraymila=حريملاء, Rumah=رماح, Al Muzahimiyah=المزاحمية, Al Ghat=الغاط, Dhurma=ضرما, Marat=مرات, Al Dilam=الدلم, Hotat Sudair=حوطة سدير, Al Bijadiyah=البجادية, Sajir=ساجر"),
    "Makkah Region": ("منطقة مكة المكرمة", "Jeddah=جدة, Makkah=مكة المكرمة, Taif=الطائف, Rabigh=رابغ, Al Qunfudhah=القنفذة, Al Lith=الليث, Khulais=خليص, Al Jumum=الجموم, Al Kamil=الكامل, Ranyah=رنية, Turubah=تربة, Al Khurmah=الخرمة, Bahrah=بحرة, Al Ardiyat=العرضيات, Maysan=ميسان, Adham=أضم, Al Muwayh=المويه, King Abdullah Economic City=مدينة الملك عبدالله الاقتصادية, Thuwal=ثول"),
    "Madinah Region": ("منطقة المدينة المنورة", "Madinah=المدينة المنورة, Yanbu=ينبع, AlUla=العلا, Badr=بدر, Khaybar=خيبر, Al Mahd=المهد, Al Hinakiyah=الحناكية, Al Ais=العيص, Wadi Al Fara=وادي الفرع"),
    "Eastern Region": ("المنطقة الشرقية", "Dammam=الدمام, Al Khobar=الخبر, Dhahran=الظهران, Al Ahsa=الأحساء, Jubail=الجبيل, Qatif=القطيف, Hafr Al Batin=حفر الباطن, Al Khafji=الخفجي, Ras Tanura=رأس تنورة, Abqaiq=بقيق, An Nuayriyah=النعيرية, Safwa=صفوى, Saihat=سيهات, Qaryat Al Ulya=قرية العليا, Al Udayd=العديد"),
    "Qassim Region": ("منطقة القصيم", "Buraidah=بريدة, Unaizah=عنيزة, Al Rass=الرس, Al Bukayriyah=البكيرية, Al Mithnab=المذنب, Al Badai=البدائع, Riyadh Al Khabra=رياض الخبراء, Uyun Al Jiwa=عيون الجواء, Al Asyah=الأسياح, An Nabhaniyah=النبهانية, Ash Shimasiyah=الشماسية, Uqlat Al Suqur=عقلة الصقور, Dariyah=ضرية"),
    "Asir Region": ("منطقة عسير", "Abha=أبها, Khamis Mushait=خميس مشيط, Bisha=بيشة, Muhayil Asir=محايل عسير, Ahad Rafidah=أحد رفيدة, An Namas=النماص, Sarat Abidah=سراة عبيدة, Rijal Almaa=رجال ألمع, Tathlith=تثليث, Balqarn=بلقرن, Al Majaridah=المجاردة, Dhahran Al Janub=ظهران الجنوب, Tanomah=تنومة, Al Barak=البرك, Tarib=طريب, Bariq=بارق"),
    "Tabuk Region": ("منطقة تبوك", "Tabuk=تبوك, Umluj=أملج, Al Wajh=الوجه, Duba=ضباء, Haql=حقل, Tayma=تيماء, Al Bad=البدع, NEOM=نيوم"),
    "Hail Region": ("منطقة حائل", "Hail=حائل, Baqaa=بقعاء, Al Ghazalah=الغزالة, Ash Shinan=الشنان, Ash Shamli=الشملي, Mawqaq=موقق, Al Hait=الحائط, As Sulaymi=السليمي, Samira=سميراء"),
    "Northern Borders": ("منطقة الحدود الشمالية", "Arar=عرعر, Rafha=رفحاء, Turaif=طريف, Al Uwayqilah=العويقيلة"),
    "Al Jouf Region": ("منطقة الجوف", "Sakaka=سكاكا, Al Qurayyat=القريات, Dumat Al Jandal=دومة الجندل, Tabarjal=طبرجل, Suwayr=صوير"),
    "Jazan Region": ("منطقة جازان", "Jazan=جازان, Sabya=صبيا, Abu Arish=أبو عريش, Samtah=صامطة, Baish=بيش, Ad Darb=الدرب, Farasan=فرسان, Ahad Al Masarihah=أحد المسارحة, Damad=ضمد, Al Aridhah=العارضة, Al Dair=الدائر, Fayfa=فيفاء, Al Idabi=العيدابي, Al Harth=الحرث, Ar Rayth=الريث"),
    "Najran Region": ("منطقة نجران", "Najran=نجران, Sharurah=شرورة, Habuna=حبونا, Badr Al Janub=بدر الجنوب, Yadamah=يدمة, Thar=ثار, Khubash=خباش"),
    "Al Baha Region": ("منطقة الباحة", "Al Baha=الباحة, Baljurashi=بلجرشي, Al Mandaq=المندق, Al Makhwah=المخواة, Al Aqiq=العقيق, Qilwah=قلوة, Al Qara=القرى, Bani Hasan=بني حسن, Ghamid Al Zinad=غامد الزناد"),
}
REGIONS = {r: (ar, [tuple(x.strip().split("=")) for x in names.split(", ")]) for r, (ar, names) in REGIONS.items()}
CITY = {en: ar for _, cities in REGIONS.values() for en, ar in cities}
# Cities that are one place for shopping: a person in one of them also sees the offers of the others.
NEAR = [["Dammam", "Al Khobar", "Dhahran", "Qatif", "Saihat", "Safwa"], ["Abha", "Khamis Mushait", "Ahad Rafidah"], ["Riyadh", "Diriyah"], ["Buraidah", "Unaizah"], ["Jazan", "Abu Arish", "Sabya"]]
# The big parts of the country that shops name on their flyers.
PARTS = {"central": ["Riyadh Region", "Qassim Region"], "western": ["Makkah Region", "Madinah Region"], "eastern": ["Eastern Region"],
         "southern": ["Asir Region", "Jazan Region", "Najran Region", "Al Baha Region"], "northern": ["Hail Region", "Northern Borders", "Al Jouf Region", "Tabuk Region"]}
OTHER = {"Buraydah": "Buraidah", "Hofuf": "Al Ahsa", "Al Hofuf": "Al Ahsa", "Al Hassa": "Al Ahsa", "Al Hasa": "Al Ahsa", "Ar Rass": "Al Rass", "Majmah": "Al Majmaah", "Al Mubarraz": "Al Ahsa", "Mecca": "Makkah", "Medina": "Madinah", "Khobar": "Al Khobar", "Alkhobar": "Al Khobar", "Gizan": "Jazan", "Jizan": "Jazan",
         "Onaizah": "Unaizah", "Hafar Al Batin": "Hafr Al Batin", "Khafji": "Al Khafji", "Skaka": "Sakaka", "Tabouk": "Tabuk", "Al Hufuf": "Al Ahsa", "Hufuf": "Al Ahsa", "Ahsa": "Al Ahsa", "Dawadmi": "Al Dawadmi", "Qurayyat": "Al Qurayyat", "Al Batha": "Riyadh", "Batha": "Riyadh", "Hafar Albatin": "Hafr Al Batin", "Kharj": "Al Kharj", "Nairyah": "An Nuayriyah", "Al Bahah": "Al Baha", "Al Jubail": "Jubail", "Ha'il": "Hail"}


ANY = {k.lower(): v for k, v in {**{c: c for c in CITY}, **{r: r for r in REGIONS}, **{ar: en for en, ar in CITY.items()}, **OTHER}.items()}


def known(name):
    """The name that the app uses, or None."""
    return ANY.get(re.sub(r"\s+", " ", name).strip().lower())


def of(parts):
    """The regions of the big parts of the country: of(["western"]) -> ["Makkah Region", "Madinah Region"]."""
    return [r for p in parts for r in PARTS[p]]


def read(text):
    """'Riyadh,Abha' -> ['Riyadh', 'Abha']. 'All' or nothing -> None. Raises ValueError for a place that is not in the list."""
    if text.strip() in ("", "All"):
        return None
    out = []
    for x in text.split(","):
        if not known(x):
            raise ValueError(f"unknown city {x.strip()!r}, see collector/cities.py")
        out.append(known(x))
    return list(dict.fromkeys(out))


def for_app():
    return {"near": NEAR, "regions": [[r, ar, [list(c) for c in cities]] for r, (ar, cities) in REGIONS.items()]}


def main(args):
    print(len(REGIONS), "regions,", len(CITY), "cities and towns")
    if "count" in args:
        import json
        from .run import OUT
        data, home = json.loads(OUT.read_text("utf-8")), {c: r for r, (_, cs) in REGIONS.items() for c, _ in cs}
        near = lambda c: next((g for g in NEAR if c in g), [c]) + [home[c]]
        rows = [(sum(bool(o.get("cities")) and any(x in o["cities"] for x in near(c)) for o in data["offers"]), sum(bool(f.get("cities")) and any(x in f["cities"] for x in near(c)) for f in data["flyers"]), c) for c in CITY]
        for n, f, c in sorted(rows):
            print(f"{c} ({home[c]}): {n} offers of its own, {f} flyers")


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
