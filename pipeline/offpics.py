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
# המאגרים האחיים, באותו רישיון חופשי: טיפוח (Open Beauty Facts) ומוצרי בית (Open Products Facts)
DBS = {"": ("world.openfoodfacts.org", PREFIX),
       "b:": ("world.openbeautyfacts.org", "https://images.openbeautyfacts.org/images/products/"),
       "p:": ("world.openproductsfacts.org", "https://images.openproductsfacts.org/images/products/")}
NONFOOD = {11, 12, 13, 14, 18}
VERSION = "3"  # כשמשנים את כללי הבחירה: כל הברקודים שנשארו בלי תמונה נבדקים שוב
LIMIT = int(os.environ.get("PICS_LIMIT_SEC", 1500))
UA = {"User-Agent": "SmartCartPWA/1.0 (price comparison app)"}
FIELDS = "code,product_name,product_name_he,generic_name_he,brands,selected_images,image_front_url"
STOP = {"גרם", "גר", "מל", "ליטר", "קג", "יח", "יחידות", "בטעם", "עם", "של", "ללא", "מארז", "שקית", "אריזה", "חדש"}


def words(s):
    s = re.sub(r"[^\w\s]", " ", str(s or "").lower())
    return {w for w in s.split() if len(w) >= 3 and not w.isdigit() and w not in STOP}


def pick(prod, code, name, mark=""):
    """התמונה של חזית המוצר בגודל 400 פיקסלים, או '' אם לא בטוח שזה המוצר.
    הברקוד חייב להיות זהה. אם במאגר יש שם בעברית או מותג, לפחות מילה אחת צריכה להיות משותפת לשם אצלנו."""
    if not prod or str(prod.get("code", "")).lstrip("0") != code.lstrip("0"):
        return ""
    he = " ".join(str(prod.get(k, "")) for k in ("product_name_he", "generic_name_he", "brands"))
    if words(he) and not (words(name) & words(he + " " + str(prod.get("product_name", "")))):
        return ""  # יש שם בעברית והוא לא דומה בכלל: כנראה ברקוד שמוחזר על מוצר אחר
    pre = DBS[mark][1]
    front = (prod.get("selected_images") or {}).get("front") or {}
    disp = front.get("display") or front.get("small") or {}
    url = disp.get("he") or next(iter(disp.values()), "") or prod.get("image_front_url") or ""
    return mark + url[len(pre):] if url.startswith(pre) else ""


def ask(code, mark=""):
    host = DBS[mark][0]
    url = f"https://{host}/api/v2/product/{code}.json?fields={FIELDS}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            d = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return d.get("product") if d.get("status") == 1 else None


def find(code, name, dept):
    """מוצרי טיפוח וניקיון: קודם במאגרים שלהם, ואז במאגר המזון"""
    for mark in (("b:", "p:", "") if dept in NONFOOD else ("",)):
        u = pick(ask(code, mark), code, name, mark)
        if u:
            return u
    return ""


def bulk(cache, pop, names):
    """פעם בשבוע: כל המוצרים של ישראל במאגר, בכמה עשרות בקשות גדולות במקום בקשה לכל ברקוד.
    מגבלת המאגר לחיפוש: 10 בקשות לדקה, ולכן 7 שניות בין עמוד לעמוד."""
    meta_p = os.path.join(HERE, "offpics-bulk.txt")
    meta = (open(meta_p).read().split() if os.path.exists(meta_p) else []) + ["0", "1"]
    last, page = float(meta[0] or 0), int(meta[1] or 1)
    if page == 1 and time.time() - last < 6 * 86400:
        return
    t0, seen, hit = time.time(), 0, 0  # ממשיכים מהעמוד שבו הריצה הקודמת עצרה
    while time.time() - t0 < LIMIT / 3 and page <= 400:
        url = ("https://world.openfoodfacts.org/api/v2/search?countries_tags_en=israel"
               f"&fields={FIELDS}&page_size=200&page={page}")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                prods = json.load(r).get("products") or []
        except Exception as e:
            # המאגר עמוס או חוסם: לא מדלגים על העמוד ולא לוחצים עליו, ממשיכים ממנו בריצה הבאה
            open(meta_p, "w").write(f"{last} {page}")
            print("pics bulk: stopped at page", page, e, flush=True)
            return
        if not prods:
            break
        for prod in prods:
            code = str(prod.get("code", ""))
            seen += 1
            for c in (code, code.lstrip("0")):
                if c in pop and not cache.get(c):
                    cache[c] = pick(prod, c, names[c])
                    hit += bool(cache[c])
        page += 1
        time.sleep(7)
    else:
        open(meta_p, "w").write(f"{last} {page}")
        print(f"pics bulk: stopped at page {page}, will continue next run", flush=True)
        return
    open(meta_p, "w").write(f"{time.time()} 1")
    print(f"pics bulk: {seen} Israeli products in the database, {hit} pictures matched", flush=True)


def export(cache, pop, names):
    """פעם בשבוע: הקובץ המלא של כל המאגר (בערך 1GB דחוס), ומחפשים בו בבת אחת את כל הברקודים שלנו.
    בלי מגבלת בקשות ובלי לחכות שבועות. גם למאגרי הטיפוח ומוצרי הבית."""
    import csv, gzip, io, sys
    meta_p = os.path.join(HERE, "offpics-export.txt")
    meta = (open(meta_p).read().split() if os.path.exists(meta_p) else []) + ["0", "0"]
    last, seen = float(meta[0]), int(float(meta[1]))
    # פעם בשבוע, או מיד כשנוספו הרבה מוצרים חדשים (רשת חדשה נכנסה): אחרת הם מחכים שבוע לתמונה
    if time.time() - last < 6 * 86400 and len(pop) < seen * 1.15:
        return
    csv.field_size_limit(sys.maxsize)
    want = {c.lstrip("0"): c for c in pop}
    hit = 0
    for mark, url in (("", "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"),
                      ("b:", "https://static.openbeautyfacts.org/data/en.openbeautyfacts.org.products.csv"),
                      ("p:", "https://static.openproductsfacts.org/data/en.openproductsfacts.org.products.csv")):
        pre = DBS[mark][1]
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120)
            raw = gzip.GzipFile(fileobj=r) if url.endswith(".gz") else r
            rd = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline=""), delimiter="\t")
            n = 0
            for row in rd:
                code = want.get(str(row.get("code", "")).lstrip("0"))
                if not code or cache.get(code):
                    continue
                img = row.get("image_url") or ""
                if not img.startswith(pre):
                    continue
                he = " ".join(row.get(k) or "" for k in ("product_name", "generic_name", "brands"))
                if re.search(r"[א-ת]", he) and not (words(names[code]) & words(he)):
                    continue  # שם בעברית שלא דומה בכלל: כנראה ברקוד של מוצר אחר
                cache[code] = mark + img[len(pre):]
                n += 1
            hit += n
            print(f"pics export {mark or 'food'}: {n} new pictures", flush=True)
        except Exception as e:
            print("pics export error:", url, type(e).__name__, e, flush=True)
            return
    open(meta_p, "w").write(f"{time.time()} {len(pop)}")
    print(f"pics export: {hit} new pictures in total", flush=True)


UNITS = set("גרם גר מל ליטר לי ק קג קילו יח יחי יחידות יחידה מארז מארזים בקבוק שקית אריזה חבילה קופסה קופסא פחית פח זוג "
            "רביעיה רביעייה רביעיית רביעיות שישיה שישייה שישיית שישיות פיקדון חדש ענק גדול קטן כשר כשל בדצ בדץ מהדרין פסח מבצע gr ml kg".split())


def whole(name):
    """גודל שנחתך בסוף השם ("2 ליט", "שישיי", "150 מ") הוא עדיין רק גודל: מורידים אותו"""
    m = re.search(r"\s(\d[\d.*xX]*\s*)?([א-ת]{1,6})$", name.strip())
    if m and any(u != m[2] and u.startswith(m[2]) for u in (UNITS if m[1] else ("שישייה", "שישיית", "רביעייה", "רביעיית", "ליטר"))
                 ) and (m[1] or len(m[2]) >= 3):
        return name.strip()[:m.start()] + " 1"
    return name


def core(name):
    """השם בלי הגודל והאריזה. אחוזים (שומן, אלכוהול) נשארים, כי הם מוצר אחר."""
    name = whole(name)
    n = re.sub(r"(?<=[א-ת])[\"'`״׳](?=[א-ת])", "", name.lower())
    n = re.sub(r"(\d+(?:\.\d+)?)\s*%", lambda m: " pct" + m[1].replace(".", "_") + " ", n)
    n = re.sub(r"(?<![\d_a-z])\d+(?:[.,/*x]\d+)*", " ", n)
    return tuple(sorted({w for w in re.findall(r"[a-z]+[\d_]*|[א-ת]+", n) if len(w) > 1 and w not in UNITS}))


def cut(name):
    """שם שנחתך באמצע (הרשתות חותכות ב-20 תווים): אי אפשר לדעת איזה טעם זה"""
    n = name.strip()
    if whole(name) != name:
        return False
    return 18 <= len(n) <= 21 and not re.search(r"""(\d|גרם|גר'?|מ"?ל|ליטר|יח'?|ק"ג|%)$""", n)


def siblings(cache, names, depts):
    """מוצר בלי תמונה מקבל את התמונה של אותו מוצר בגודל אחר: אותו יצרן (תחילת הברקוד), אותה מחלקה ואותו שם בלי הגודל.
    מסומן ב-~ כדי שהאפליקציה תכתוב שזה גודל אחר."""
    def key(c):
        k = core(names[c])
        return (depts[c], c[:7], k) if len(c) == 13 and len(k) >= 2 and depts[c] != 18 and not cut(names[c]) else None
    ix = {}
    for c in sorted(names):
        if cache.get(c) and key(c):
            ix.setdefault(key(c), cache[c])
    return {c: "~" + ix[key(c)] for c in names if not cache.get(c) and key(c) in ix}


def main():
    pop, names, depts = {}, {}, {}
    for f in glob.glob(os.path.join(ROOT, "docs", "data-*.json")):
        for p in json.load(open(f, encoding="utf-8"))["p"]:
            code = str(p[0])
            if code.startswith("g:") or not code.isdigit() or len(code) < 8:
                continue
            pop[code] = max(pop.get(code, 0), sum(1 for x in p[4] if x))
            names[code] = p[1]
            depts[code] = p[2]
    cache = json.load(open(CACHE_P, encoding="utf-8")) if os.path.exists(CACHE_P) else {}
    if cache.get("_v") != VERSION:  # כללים חדשים: מה שנשאר בלי תמונה נבדק שוב
        cache = {k: v.replace(".200.jpg", ".400.jpg") for k, v in cache.items() if v and not k.startswith("_")}
        cache["_v"] = VERSION
    export(cache, pop, names)
    bulk(cache, pop, names)
    todo = sorted((c for c in pop if c not in cache), key=lambda c: -pop[c])
    print(f"pics: {len(cache)} checked, {len(todo)} to check", flush=True)
    # המאגר עונה לאט (כמה שניות לבקשה), ולכן 3 בקשות במקביל, ועדיין מתחת ל-100 בקשות לדקה שהוא מבקש
    from concurrent.futures import ThreadPoolExecutor
    t0, n, errs = time.time(), 0, 0

    def job(code):
        time.sleep(0.2)
        return code, find(code, names[code], depts[code])
    with ThreadPoolExecutor(3) as ex:
        for i in range(0, len(todo), 30):
            if time.time() - t0 > LIMIT or errs > 3:  # המאגר מבקש להאט: עוצרים, והעדכון היומי מסתיים מהר יותר
               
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
            time.sleep(max(0, 65 - (time.time() - t1)))  # כל מוצר יכול לעלות עד 3 בקשות (3 מאגרים), ולכן 30 מוצרים בדקה = עד 90 בקשות
    json.dump(cache, open(CACHE_P, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    out = {c: u for c, u in cache.items() if u and c in pop and not c.startswith("_")}
    sib = siblings(cache, names, depts)
    out.update(sib)
    print(f"pics: {len(sib)} from the same product in another size", flush=True)
    json.dump(out, open(OUT_P, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"pics: asked {n}, with picture {len(out)} of {len(cache)} checked", flush=True)


if __name__ == "__main__":
    main()
