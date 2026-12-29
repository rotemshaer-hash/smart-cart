"""השומר האחרון לפני פרסום: כל רשת שנמצאת עכשיו באתר חייבת להיות גם בנתונים החדשים, בכל אזור.
אם רשת נעלמה (וגם הגיבוי של keep.py לא הציל אותה), היא מקבלת חזרה את המחירים האחרונים שלה מהאתר עצמו,
עם התאריך האמיתי שלהם, ושאר הרשתות מתעדכנות כרגיל. אם גם זה לא הצליח: לא מפרסמים, והאתר נשאר כמו שהוא."""
import datetime, json, os, subprocess, sys
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_DAYS = 30


def ftime(name):
    import re
    m = re.search(r"-(20\d{6})-?(\d{4})", name or "")
    return m.group(1) + m.group(2) if m else ""


def graft(new, old, key, today):
    """מחזיר לנתונים החדשים את הרשת key מתוך הנתונים שבאתר. כמה מוצרים קיבלו מחיר"""
    i = next((n for n, c in enumerate(new["chains"]) if c["k"] == key), None)
    j = next((n for n, c in enumerate(old["chains"]) if c["k"] == key), None)
    if i is None or j is None:
        return 0
    N, n = len(new["chains"]), 0
    rows = {r[0]: r for r in new["p"]}
    brand = {b: x for x, b in enumerate(new["b"])}
    for o in old["p"]:
        price = o[4][j]
        if not price:
            continue
        r = rows.get(o[0])
        if r is None:
            r = [o[0], o[1], o[2], o[3], [0] * N, [[] for _ in range(N)], o[6], o[7], -1]
            if len(o) > 8 and o[8] >= 0:
                b = old["b"][o[8]]
                if b not in brand:
                    brand[b] = len(new["b"])
                    new["b"].append(b)
                r[8] = brand[b]
            new["p"].append(r)   # בסוף, כדי לא להזיז את מספרי השורות של הסניפים האחרים
            rows[o[0]] = r
        r[4][i] = price
        r[5][i] = [x for x in o[5][j] if not x[3] or x[3] >= today]   # בלי מבצעים שכבר נגמרו
        n += 1
    # ההבדלים בין הסניפים רשומים לפי מספר שורה, והשורות השתנו: נשאר המחיר של הסניף הראשי
    br = [{**b, "d": {}, "z": ""} for b in old["chains"][j].get("br", [])[:1]]
    new["chains"][i] = {**old["chains"][j], "br": br, "all": 0, "old": 1}
    return n


def main():
    cfg = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
    known = {c["key"]: c["name"] for c in cfg["chains"]}
    today = datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    limit = (today - datetime.timedelta(days=MAX_DAYS)).strftime("%Y%m%d")
    bad = []
    for r in cfg["regions"]:
        fn = f"docs/data-{r['key']}.json"
        try:
            old = json.loads(subprocess.run(["git", "show", "HEAD:" + fn], cwd=ROOT, capture_output=True, check=True).stdout)
        except Exception:
            continue
        path = os.path.join(ROOT, fn)
        new = json.load(open(path, encoding="utf-8"))
        have = {c["k"] for c in new["chains"] if c.get("ok")}
        gone = [c["k"] for c in old["chains"] if c["k"] in known and c.get("ok") and ftime(c.get("file"))[:8] >= limit and c["k"] not in have]
        for k in gone:
            n = graft(new, old, k, today.isoformat())
            print(f"{known[k]} / {r['name']}: הוחזרו {n} מחירים מהאתר")
            if not n:
                bad.append(f"{known[k]} / {r['name']}")
        if gone:
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(new, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(path + ".tmp", path)
    if bad:
        sys.exit("לא מפרסמים, האתר נשאר עם הנתונים הקודמים. חסר: " + ", ".join(bad))
    print("כל הרשתות שהיו באתר נמצאות גם בנתונים החדשים")


if __name__ == "__main__":
    main()
