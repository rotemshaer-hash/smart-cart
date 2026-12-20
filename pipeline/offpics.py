"""תמונות מקוריות של מוצרים ארוזים, לפי ברקוד, מהמאגר הפתוח Open Food Facts (רישיון חופשי).
סינון קפדני: רק התמונה הראשית שנבחרה למוצר (front), רק כשהברקוד תואם בדיוק,
ורק כששם המוצר במאגר דומה לשם אצלנו (מילה משותפת). בכל ספק: בלי תמונה.
כל ברקוד נבדק פעם אחת (pipeline/offpics.json), מהמוצרים הנפוצים ביותר, וכל ריצה ממשיכה מאיפה שהקודמת עצרה.
פלט: docs/pics.json = {ברקוד: נתיב התמונה}"""
import glob, json, os, re, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE_P = os.path.join(HERE, "offpics.json")
OUT_P = os.path.join(ROOT, "docs", "pics.json")
PREFIX = "https://images.openfoodfacts.org/images/products/"
LIMIT = int(os.environ.get("PICS_LIMIT_SEC", 900))
UA = {"User-Agent": "SmartCartPWA/1.0 (price comparison app)"}
FIELDS = "code,product_name,product_name_he,generic_name_he,brands,selected_images"
STOP = {"גרם", "גר", "מל", "ליטר", "קג", "יח", "יחידות", "בטעם", "עם", "של", "ללא", "מארז", "שקית", "אריזה", "חדש"}


def words(s):
    s = re.sub(r"[^\w\s]", " ", str(s or "").lower())
    return {w for w in s.split() if len(w) >= 3 and not w.isdigit() and w not in STOP}


def pick(prod, code, name):
    """כתובת התמונה הקטנה (200 פיקסלים) של החזית, או '' אם לא בטוח שזה המוצר."""
    if not prod or str(prod.get("code", "")).lstrip("0") != code.lstrip("0"):
        return ""
    theirs = " ".join(str(prod.get(k, "")) for k in ("product_name_he", "generic_name_he", "product_name", "brands"))
    if not (words(name) & words(theirs)):
        return ""
    small = ((prod.get("selected_images") or {}).get("front") or {}).get("small") or {}
    url = small.get("he") or next(iter(small.values()), "")
    return url[len(PREFIX):] if url.startswith(PREFIX) else ""


def ask(code):
    url = f"https://world.openfoodfacts.org/api/v2/product/{code}.json?fields={FIELDS}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return d.get("product") if d.get("status") == 1 else None


def bulk(cache, pop, names):
    """פעם בשבוע: כל המוצרים של ישראל במאגר, בכמה עשרות בקשות גדולות במקום בקשה לכל ברקוד.
    מגבלת המאגר לחיפוש: 10 בקשות לדקה, ולכן 7 שניות בין עמוד לעמוד."""
    meta_p = os.path.join(HERE, "offpics-bulk.txt")
    last = open(meta_p).read().strip() if os.path.exists(meta_p) else ""
    if last and time.time() - float(last) < 6 * 86400:
        return
    t0, page, seen, hit = time.time(), 1, 0, 0
    while time.time() - t0 < LIMIT and page <= 400:
        url = ("https://world.openfoodfacts.org/api/v2/search?countries_tags_en=israel"
               f"&fields={FIELDS}&page_size=200&page={page}")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                prods = json.load(r).get("products") or []
        except Exception as e:
            print("pics bulk error:", page, e, flush=True)
            time.sleep(30)
            page += 1
            continue
        if not prods:
            break
        for prod in prods:
            code = str(prod.get("code", ""))
            seen += 1
            for c in (code, code.lstrip("0")):
                if c in pop:
                    cache[c] = pick(prod, c, names[c])
                    hit += bool(cache[c])
        page += 1
        time.sleep(7)
    else:
        print(f"pics bulk: stopped at page {page}", flush=True)
        return
    open(meta_p, "w").write(str(time.time()))
    print(f"pics bulk: {seen} Israeli products in the database, {hit} pictures matched", flush=True)


def main():
    pop, names = {}, {}
    for f in glob.glob(os.path.join(ROOT, "docs", "data-*.json")):
        for p in json.load(open(f, encoding="utf-8"))["p"]:
            code = str(p[0])
            if code.startswith("g:") or not code.isdigit() or len(code) < 8:
                continue
            pop[code] = max(pop.get(code, 0), sum(1 for x in p[4] if x))
            names[code] = p[1]
    cache = json.load(open(CACHE_P, encoding="utf-8")) if os.path.exists(CACHE_P) else {}
    bulk(cache, pop, names)
    todo = sorted((c for c in pop if c not in cache), key=lambda c: -pop[c])
    print(f"pics: {len(cache)} checked, {len(todo)} to check", flush=True)
    # המאגר עונה לאט (כמה שניות לבקשה), ולכן 3 בקשות במקביל, ועדיין מתחת ל-100 בקשות לדקה שהוא מבקש
    from concurrent.futures import ThreadPoolExecutor
    t0, n, errs = time.time(), 0, 0

    def job(code):
        time.sleep(0.2)
        return code, pick(ask(code), code, names[code])
    with ThreadPoolExecutor(3) as ex:
        for i in range(0, len(todo), 30):
            if time.time() - t0 > LIMIT or errs > 40:
                break
            t1 = time.time()
            for f in [ex.submit(job, c) for c in todo[i:i + 30]]:
                try:
                    code, url = f.result()
                    cache[code] = url
                    n += 1
                except Exception as e:
                    errs += 1
                    print("pics error:", e, flush=True)
            time.sleep(max(0, 20 - (time.time() - t1)))  # לכל היותר 30 בקשות ב-20 שניות = 90 לדקה
    json.dump(cache, open(CACHE_P, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    out = {c: u for c, u in cache.items() if u and c in pop}
    json.dump(out, open(OUT_P, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"pics: asked {n}, with picture {len(out)} of {len(cache)} checked", flush=True)


if __name__ == "__main__":
    main()
