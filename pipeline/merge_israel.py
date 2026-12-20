"""משלב את מה שהשרת בישראל הוריד לתוך dumps/ ולדוח.
רשתות "גיבוי" (backup) נלקחות מהשרת בישראל רק אם ב-GitHub הן לא הצליחו היום."""
import json, os, sys, tarfile, datetime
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
keep = {c["key"] for c in CFG["chains"] if c.get("backup") and ok_here(c["key"])}
try:
    from il_supermarket_scarper.utils import DumpFolderNames
    folders = {DumpFolderNames[c.get("scraper", c["key"])].value: c["key"] for c in CFG["chains"]}
except Exception:
    folders = {}


def mine(name):
    """שייך לרשת שכבר הצליחה כאן? (תיקיית הרשת בתוך dumps, או קובץ הסניפים שלה)"""
    parts = name.split("/")
    for k in keep:
        if any(folders.get(p) == k or p == k for p in parts) or name.endswith(f"_stores/{k}.json"):
            return True
    return False


with tarfile.open(tgz) as t:
    members = [m for m in t.getmembers() if not mine(m.name)]
    t.extractall(ROOT, members=members, filter="data")
il = json.load(open(os.path.join(ROOT, "dumps", "israel-report.json"), encoding="utf-8"))
used = {}
for k, v in il.items():
    if k in keep:
        continue
    v["from"] = "israel-box"
    rep[k] = v
    used[k] = v.get("seconds")
json.dump(rep, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("שולבו מהשרת בישראל:", used, "| נשארו מ-GitHub:", sorted(keep))
