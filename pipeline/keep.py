"""רשת שלא ירדה היום לא נעלמת מהאתר: משתמשים בקבצים האחרונים שלה שכן ירדו (עד 4 ימים אחורה).
התאריך האמיתי של הקובץ נשאר בשם שלו, ולכן האתר מציג ביושר ממתי המחירים.
רץ אחרי ההורדה והשילוב מהשרת בישראל, לפני בניית הנתונים. התיקייה keep/ נשמרת בין ריצות (actions/cache)."""
import datetime, json, os, re, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS, KEEP = os.path.join(ROOT, "dumps"), os.path.join(ROOT, "keep")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
MAX_DAYS = 4
TODAY = datetime.date.today()
rp = os.path.join(ROOT, "docs", "fetch-report.json")
rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
try:
    from il_supermarket_scarper.utils import DumpFolderNames
except Exception:
    DumpFolderNames = None


def paths(c):
    """כל התיקיות והקבצים של רשת אחת בתוך dumps, כנתיבים יחסיים"""
    key, sk = c["key"], c.get("scraper", c["key"])
    name = DumpFolderNames[sk].value if DumpFolderNames else sk
    out = [os.path.join(r["key"], name) if sk == key else os.path.join(r["key"], key, name) for r in CFG["regions"]]
    return out + [os.path.join("_stores", key + ".json"), os.path.join("_br", key)]


def copy(src_root, dst_root, rel):
    s, d = os.path.join(src_root, rel), os.path.join(dst_root, rel)
    if os.path.isdir(s):
        shutil.rmtree(d, ignore_errors=True)
        shutil.copytree(s, d)
    elif os.path.isfile(s):
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(s, d)


def file_day(r):
    """התאריך האמיתי של קובץ המחירים (לא היום שבו שמרנו אותו), כדי שחבילה ישנה מהשרת לא תיחשב חדשה"""
    ds = [m.group(1) for x in r["regions"].values() for m in [re.search(r"-(20\d{6})-?\d{4}", x.get("price_file") or "")] if m]
    return datetime.datetime.strptime(max(ds), "%Y%m%d").date().isoformat() if ds else TODAY.isoformat()


saved, restored, lost = [], [], []
for c in CFG["chains"]:
    key = c["key"]
    k = os.path.join(KEEP, key)
    ok = any(r.get("ok") for r in rep.get(key, {}).get("regions", {}).values())
    if ok:
        shutil.rmtree(k, ignore_errors=True)
        for rel in paths(c):
            copy(DUMPS, os.path.join(k, "dumps"), rel)
        json.dump({"date": file_day(rep[key]), "report": rep[key]}, open(os.path.join(k, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
        saved.append(key)
        continue
    try:
        meta = json.load(open(os.path.join(k, "meta.json"), encoding="utf-8"))
        age = (TODAY - datetime.date.fromisoformat(meta["date"])).days
    except Exception:
        lost.append(key)
        continue
    if age > MAX_DAYS:
        lost.append(f"{key} (ישן מדי: {age} ימים)")
        continue
    for rel in paths(c):
        copy(os.path.join(k, "dumps"), DUMPS, rel)
    rep[key] = dict(meta["report"], stale=meta["date"], failed_today=rep.get(key))
    restored.append(f"{key} ({meta['date']})")
json.dump(rep, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ירדו היום:", saved, "| מהפעם האחרונה שהצליחה:", restored, "| בלי נתונים:", lost, flush=True)
