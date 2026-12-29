"""9 הרשתות תמיד באתר. רשת שלא ירדה היום באזור מסוים (או שירד לה קובץ ריק, קטוע או ישן יותר)
מקבלת שם את הקבצים התקינים האחרונים שלה, עד MAX_DAYS ימים אחורה. הבדיקה היא על הקבצים עצמם ולא על הדוח.
התאריך האמיתי של הקובץ נשאר בשם שלו, ולכן האתר מציג ביושר ממתי המחירים.
רץ אחרי ההורדה והשילוב מהשרת בישראל, לפני בניית הנתונים. התיקייה keep/ נשמרת בין ריצות (actions/cache)."""
import datetime, glob, json, os, shutil, sys
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from parse import parse_prices, ftime
DUMPS, KEEP = os.path.join(ROOT, "dumps"), os.path.join(ROOT, "keep")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
MAX_DAYS = 30   # עדיף מחיר מלפני כמה ימים (עם התאריך שלו) מרשת שנעלמת
MIN_PART = 0.4   # קובץ עם פחות מ-40% מהמוצרים של הפעם הקודמת נחשב קטוע
TODAY = datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date()
rp = os.path.join(ROOT, "docs", "fetch-report.json")
try:
    from il_supermarket_scarper.utils import DumpFolderNames
except Exception:
    DumpFolderNames = None


def folder(c, rk):
    key, sk = c["key"], c.get("scraper", c["key"])
    name = DumpFolderNames[sk].value if DumpFolderNames else sk
    return os.path.join(rk, name) if sk == key else os.path.join(rk, key, name)


def copy(src_root, dst_root, rel):
    s, d = os.path.join(src_root, rel), os.path.join(dst_root, rel)
    if os.path.isdir(s):
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(s, d)
    elif os.path.isfile(s):
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)


def full(root, rel, word):
    return [f for f in glob.glob(os.path.join(root, rel, "*.xml")) if word in os.path.basename(f).lower()]


def look(root, rel, clean=False):
    """(הזמן של המחירון התקין החדש ביותר, כמה מוצרים במחירון הגדול ביותר). אין קובץ תקין: ('', 0)
    clean: מוחק קבצים שלא נקראים, כדי שהבנייה לא תבחר בהם"""
    t, best = "", 0
    for f in full(root, rel, "pricefull"):
        try:
            n = len(parse_prices(f))
        except Exception:
            n = 0
        if n:
            t, best = max(t, ftime(f)), max(best, n)
        elif clean:
            os.remove(f)
    return t, best


def age(t):
    return (TODAY - datetime.datetime.strptime(t[:8], "%Y%m%d").date()).days if t else 999


def entries(root):
    return len(os.listdir(root)) if os.path.isdir(root) else 0


def stores(root, key):
    """כמה סניפים ברשימה. רשת שלא ירדה משאירה קובץ ריק, ולכן לא מספיק לבדוק שהקובץ קיים"""
    try:
        return len(json.load(open(os.path.join(root, "_stores", key + ".json"), encoding="utf-8")))
    except Exception:
        return 0


def one(c, rep):
    """מחזיר (הדוח המעודכן של הרשת, אזורים שהוחזרו, אזורים שאבדו)"""
    key = c["key"]
    k = os.path.join(KEEP, key)
    kd = os.path.join(k, "dumps")
    now = rep.get(key) or {}
    try:
        meta = json.load(open(os.path.join(k, "meta.json"), encoding="utf-8"))
    except Exception:
        meta = {}
    old, seen, seen_new = meta.get("report", {}), meta.get("seen", {}), {}
    nr, kr = now.get("regions", {}), old.get("regions", {})
    regions, back, lost = dict(nr), [], []
    sub = lambda rs, rk: (rs.get(rk) or {}).get("same_as") or rk
    good = {}
    for r in CFG["regions"]:   # קודם אזורים עם קובץ משלהם
        rk = r["key"]
        t, n = look(DUMPS, folder(c, rk), clean=True)
        kt, kn = seen[rk] if rk in seen else look(kd, folder(c, rk))
        if age(kt) > MAX_DAYS:
            kt, kn = "", 0
        if kn and (not n or n < kn * MIN_PART or t < kt):
            copy(kd, DUMPS, folder(c, rk))
            regions[rk] = dict(kr.get(rk) or {}, ok=True, stale=kt[:8])
            regions[rk].pop("same_as", None)
            back.append(f"{rk} ({kt[:8]})")
            good[rk], seen_new[rk] = True, [kt, kn]
        elif n:
            good[rk], seen_new[rk] = True, [t, n]
            if not full(DUMPS, folder(c, rk), "promofull"):   # המחירון ירד אבל המבצעים לא: משאירים את המבצעים האחרונים
                for f in full(kd, folder(c, rk), "promofull"):
                    if age(ftime(f)) <= MAX_DAYS:
                        copy(kd, DUMPS, os.path.relpath(f, kd))
    for r in CFG["regions"]:
        rk = r["key"]
        if good.get(rk) and sub(regions, rk) == rk:
            continue
        s = sub(regions, rk) if (regions.get(rk) or {}).get("ok") else None
        if s and good.get(s):
            continue
        s = sub(kr, rk) if (kr.get(rk) or {}).get("ok") else None
        if s and good.get(s):   # אזור שמשתמש בקובץ של אזור אחר
            regions[rk] = {"ok": True, "same_as": s, "store": None}
            continue
        if (regions.get(rk) or {}).get("ok") or s:
            lost.append(rk)
        regions[rk] = dict(regions.get(rk) or {}, ok=False)
    if not good:
        return dict(now, regions=regions), back, lost
    for rel, few in ((os.path.join("_stores", key + ".json"), stores(DUMPS, key) < stores(kd, key) * MIN_PART),
                     (os.path.join("_br", key), entries(os.path.join(DUMPS, "_br", key)) < entries(os.path.join(kd, "_br", key)) * MIN_PART)):
        if few:
            copy(kd, DUMPS, rel)
    out = dict(now or old, regions=regions)
    # שומרים לפעם הבאה, קודם בצד ורק אז מחליפים, כדי שתקלה באמצע לא תמחק את מה שיש
    tmp = k + ".new"
    shutil.rmtree(tmp, ignore_errors=True)
    for rel in [folder(c, r["key"]) for r in CFG["regions"]] + [os.path.join("_stores", key + ".json"), os.path.join("_br", key)]:
        copy(DUMPS, os.path.join(tmp, "dumps"), rel)
    json.dump({"date": TODAY.isoformat(), "report": out, "seen": seen_new}, open(os.path.join(tmp, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
    shutil.rmtree(k, ignore_errors=True)
    os.rename(tmp, k)
    return out, back, lost


def main():
    rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
    for c in CFG["chains"]:
        try:
            rep[c["key"]], back, lost = one(c, rep)
            print(c["key"], "| מהפעם האחרונה שהצליחה:", back or "אין צורך", "| בלי נתונים:", lost or "אין", flush=True)
        except Exception as e:
            print(c["key"], "keep failed:", repr(e), flush=True)
    json.dump(rep, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
