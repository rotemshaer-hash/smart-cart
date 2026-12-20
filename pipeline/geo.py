"""מיקום סניפים לפי עיר: שם עיר -> קואורדינטות (מתוך GeoNames), וקוד עיר של הלמ"ס -> שם עיר
(נלמד מהנתונים עצמם: שמות הסניפים מכילים בדרך כלל את שם העיר)."""
import json, os, re
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CITIES = json.load(open(os.path.join(HERE, "cities.json"), encoding="utf-8"))
CFG = json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8"))
# שמות שכדאי להכיר גם בכתיב מקוצר
ALIAS = {"ת א": "תל אביב", "תא": "תל אביב", "ת\"א": "תל אביב", "פ ת": "פתח תקוה", "פ\"ת": "פתח תקוה",
         "ראשל\"צ": "ראשון לציון", "ראשלצ": "ראשון לציון", "ראשל צ": "ראשון לציון", "ב ש": "באר שבע",
         "ב\"ש": "באר שבע", "ק גת": "קרית גת", "ק ביאליק": "קרית ביאליק", "ק מוצקין": "קרית מוצקין",
         "ק אתא": "קרית אתא", "ק ים": "קרית ים", "ק שמונה": "קרית שמונה", "ק אונו": "קרית אונו",
         "ר ג": "רמת גן", "ר\"ג": "רמת גן", "רמה\"ש": "רמת השרון", "הוד השרון": "הוד השרון",
         "מודיעין": "מודיעין מכבים רעות", "יפו": "תל אביב", "גבעת זאב": "גבעת זאב"}


def norm(s):
    s = re.sub(r"[֑-ׇ]", "", s or "")
    s = s.replace("קריית", "קרית").replace("״", '"').replace("׳", "'")
    s = re.sub(r"[\"'`\-–_.,()/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_NAMES = sorted((k for k in CITIES if len(k) >= 3), key=len, reverse=True)


def find_city(text):
    """שם העיר הארוך ביותר שמופיע בטקסט (כמילים שלמות)."""
    t = " " + norm(text) + " "
    for a, full in ALIAS.items():
        if " " + norm(a) + " " in t:
            return full if full in CITIES else None
    for n in _NAMES:
        if " " + n + " " in t:
            return n
    return None


def learn_codes(all_stores):
    """קוד למ"ס -> שם עיר, בהצבעה לפי שמות הסניפים, וגם לפי ההגדרות (ערים וקודים באותו סדר)."""
    votes = defaultdict(Counter)
    for reg in CFG["regions"]:
        for city, code in zip(reg.get("cities", []), reg.get("codes", [])):
            c = find_city(city)
            if c:
                votes[str(code)][c] += 5
    for s in all_stores:
        code = str(s.get("city", "")).strip().lstrip("0")
        if code.isdigit():
            c = find_city(s.get("name", "")) or find_city(s.get("address", ""))
            if c:
                votes[code][c] += 1
    return {code: v.most_common(1)[0][0] for code, v in votes.items()}


def locate(store, codes):
    """(עיר, lat, lon) או None"""
    raw = str(store.get("city", "")).strip()
    code = raw.lstrip("0")
    c = None
    if code.isdigit():
        c = codes.get(code)
    elif raw:
        c = find_city(raw)
    c = c or find_city(store.get("name", "")) or find_city(store.get("address", ""))
    if not c:
        return None
    lat, lon, _ = CITIES[c]
    # מיקום מדויק לפי רחוב, אם כבר אותר (geocode.py), ורק אם הוא באמת באותה עיר
    hit = STREET.get(street_key(c, store.get("address", "")))
    if hit and isinstance(hit, list) and abs(hit[0] - lat) < 0.2 and abs(hit[1] - lon) < 0.2:
        return c, hit[0], hit[1]
    return c, lat, lon


STREET_P = os.path.join(HERE, "geocache.json")
STREET = json.load(open(STREET_P, encoding="utf-8")) if os.path.exists(STREET_P) else {}


def clean_addr(a):
    """כתובת בלי שם העיר ובלי 'ישראל', בלי סוגריים ומספרי סניף."""
    a = re.sub(r"\(.*?\)", " ", str(a or ""))
    a = re.sub(r",?\s*ישראל\s*$", "", a)
    a = a.split(",")[0]
    return re.sub(r"\s+", " ", a).strip()


def street_key(city, addr):
    return city + "|" + clean_addr(addr)
