"""משלב את מה שהשרת בישראל הוריד לתוך dumps/ ולדוח.
לכל רשת לוקחים את המקור עם קובץ המחירים החדש יותר. חבילה ישנה מהשרת לא דורסת רשת שירדה כאן."""
import json, os, re, sys, tarfile, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
tgz, stamp = sys.argv[1], sys.argv[2]
age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(open(stamp).read().strip().replace("Z", "+00:00"))
if age.total_seconds() > 40 * 3600:
    sys.exit(f"הנתונים מהשרת בישראל ישנים ({age}), מדלגים")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
rp = os.path.join(ROOT, "docs", "fetch-report.json")
rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
ok_here = lambda k: any(r.get("ok") for r in rep.get(k, {}).get("regions", {}).values())


def ftime(r):
    """הזמן של קובץ המחירים החדש ביותר בדוח של רשת, לפי שם הקובץ"""
    ts = [m.group(1) + m.group(2) for x in (r or {}).get("regions", {}).values()
          for m in [re.search(r"-(20\d{6})-?(\d{4})", x.get("price_file") or "")] if m]
    return max(ts, default="")


with tarfile.open(tgz) as t:
    il = json.load(t.extractfile(next(m for m in t.getmembers() if m.name.endswith("dumps/israel-report.json"))))
known = {c["key"] for c in CFG["chains"]}
il = {k: v for k, v in il.items() if k in known}  # רשתות שהורדנו מהרשימה לא חוזרות מחבילה ישנה
keep = {k for k in known if ok_here(k) and ftime(rep.get(k)) >= ftime(il.get(k))}
try:
    from il_supermarket_scarper.utils import DumpFolderNames
    folders = {DumpFolderNames[c.get("scraper", c["key"])].value: c["key"] for c in CFG["chains"]}
except Exception:
    folders = {}


def safe(m):
    """החבילה מגיעה ב-http רגיל, ולכן לא סומכים עליה: רק קבצי מחירים רגילים בתוך dumps/, ושום דבר לא נכתב מעל הקוד"""
    n = m.name[2:] if m.name.startswith("./") else m.name
    return m.isfile() and n.startswith("dumps/") and ".." not in n.split("/") and n.lower().endswith((".xml", ".json")) and m.size < 600_000_000


def mine(name):
    """שייך לרשת שכבר הצליחה כאן? (תיקיית הרשת בתוך dumps, או קובץ הסניפים שלה)"""
    parts = name.split("/")
    for k in keep:
        if any(folders.get(p) == k or p == k for p in parts) or name.endswith(f"_stores/{k}.json"):
            return True
    return False


with tarfile.open(tgz) as t:
    members = [m for m in t.getmembers() if safe(m) and not mine(m.name)]
    t.extractall(ROOT, members=members, filter="data")
used = {}
for k, v in il.items():
    if k in keep:
        continue
    v["from"] = "israel-box"
    rep[k] = v
    used[k] = v.get("seconds")
json.dump(rep, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("שולבו מהשרת בישראל:", used, "| נשארו מ-GitHub:", sorted(keep))
