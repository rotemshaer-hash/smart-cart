"""מאתר כל סניף לפי הרחוב שלו (OpenStreetMap / Nominatim), כדי שהסניף הקרוב יחושב לפי שכונה ולא רק לפי עיר.
שומר ב-pipeline/geocache.json, ולכן כל כתובת נבדקת פעם אחת בלבד. מכבדים את מדיניות השירות: בקשה אחת בשנייה."""
import glob, json, os, re, sys, time, urllib.parse, urllib.request
import geo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIMIT = int(os.environ.get("GEO_LIMIT_SEC", 900))
UA = {"User-Agent": "smart-cart-pwa/1.0 (price comparison, branch locations)", "Accept-Language": "he"}


def ask(q):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "jsonv2", "countrycodes": "il", "limit": 1})
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        d = json.load(r)
    return [round(float(d[0]["lat"]), 5), round(float(d[0]["lon"]), 5)] if d else None


def main():
    stores = [s for f in glob.glob(os.path.join(ROOT, "dumps", "_stores", "*.json"))
              for s in json.load(open(f, encoding="utf-8"))]
    codes = geo.learn_codes(stores)
    cache = geo.STREET
    todo = []
    for s in stores:
        loc = geo.locate(s, codes)
        a = geo.clean_addr(s.get("address", ""))
        if not loc or len(a) < 3:
            continue
        k = geo.street_key(loc[0], a)
        if k not in cache and k not in todo:
            todo.append(k)
        elif cache.get(k) is None and "2|" + k not in cache and k not in todo:
            todo.append(k)  # לא נמצא בפעם הראשונה: ננסה שוב בלי מספר הבית
    print(f"geocode: {len(cache)} cached, {len(todo)} new", flush=True)
    t0, done, found = time.time(), 0, 0
    for k in todo:
        if time.time() - t0 > LIMIT:
            break
        city, a = k.split("|", 1)
        retry = k in cache
        if retry:
            a = re.sub(r"\d+[א-ת]?", " ", a).strip() or a
        try:
            hit = ask(f"{a}, {city}")
            if retry:
                cache["2|" + k] = 1
        except Exception as e:
            print("geocode error:", e, flush=True)
            time.sleep(5)
            continue
        cache[k] = hit  # גם None נשמר, כדי לא לשאול שוב על כתובת שלא נמצאה
        done += 1
        found += hit is not None
        time.sleep(1.1)
    json.dump(cache, open(geo.STREET_P, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    print(f"geocode: asked {done}, found {found}, total {len(cache)}", flush=True)


if __name__ == "__main__":
    main()
