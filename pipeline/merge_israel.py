"""משלב את מה שהשרת בישראל הוריד (ענף il-dumps) לתוך dumps/ ולדוח."""
import json, os, sys, tarfile, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tgz, stamp = sys.argv[1], sys.argv[2]
age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(open(stamp).read().strip().replace("Z", "+00:00"))
if age.total_seconds() > 40 * 3600:
    sys.exit(f"הנתונים מהשרת בישראל ישנים ({age}), מדלגים")
with tarfile.open(tgz) as t:
    t.extractall(ROOT, filter="data")
rp = os.path.join(ROOT, "docs", "fetch-report.json")
rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
il = json.load(open(os.path.join(ROOT, "dumps", "israel-report.json"), encoding="utf-8"))
for k, v in il.items():
    v["from"] = "israel-box"
    rep[k] = v
json.dump(rep, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("שולבו:", {k: v.get("seconds") for k, v in il.items()})
