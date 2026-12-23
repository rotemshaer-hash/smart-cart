"""השומר האחרון לפני פרסום: אם רשת שנמצאת עכשיו באתר נעלמה מהנתונים החדשים באזור כלשהו, לא מפרסמים.
האתר נשאר עם הנתונים הקודמים (כל 8 הרשתות), והריצה הבאה מנסה שוב. רשת שהמחירון שלה באתר ישן מ-MAX_DAYS לא חוסמת."""
import datetime, json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from parse import ftime
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
MAX_DAYS = 10
known = {c["key"]: c["name"] for c in CFG["chains"] if not c.get("optional")}  # optional: לא עוצרת את 8 הקבועות
limit = (datetime.date.today() - datetime.timedelta(days=MAX_DAYS)).strftime("%Y%m%d")
bad = []
for r in CFG["regions"]:
    fn = f"docs/data-{r['key']}.json"
    try:
        old = json.loads(subprocess.run(["git", "show", "HEAD:" + fn], cwd=ROOT, capture_output=True, check=True).stdout)
    except Exception:
        continue
    new = {c["k"]: c for c in json.load(open(os.path.join(ROOT, fn), encoding="utf-8"))["chains"]}
    for c in old["chains"]:
        if c["k"] in known and c.get("ok") and ftime(c.get("file"))[:8] >= limit and not new.get(c["k"], {}).get("ok"):
            bad.append(f"{known[c['k']]} / {r['name'] if 'name' in r else r['key']}")
if bad:
    sys.exit("לא מפרסמים, האתר נשאר עם הנתונים הקודמים. חסר: " + ", ".join(bad))
print("כל הרשתות שהיו באתר נמצאות גם בנתונים החדשים")
