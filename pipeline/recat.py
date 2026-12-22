"""מסדר מחדש את המחלקות בקבצי docs/data-*.json לפי categories.py, בלי להוריד מחירים מחדש."""
import glob, json, os
from categories import DEPTS, _NOT_FOOD, classify, classify_fresh
for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data-*.json")):
    raw = open(f, encoding="utf-8").read()
    d = json.loads(raw)
    n = 0
    for p in d["p"]:
        if p[0].startswith("g:"):
            continue
        if p[2] not in (1, 2) or "לבבות" in p[1] or any(rx.search(p[1]) for _, _, rx in _NOT_FOOD):  # בשר ודגים נקבעים בבנייה, לפי מה שנמכר במשקל
            c = list((classify_fresh if p[3] or p[0].startswith("w:") else classify)(p[1]))
            if [p[2], p[6]] != c:
                p[2], p[6] = c
                n += 1
    d["depts"], d["subs"] = [x[0] for x in DEPTS], [x[1] for x in DEPTS]
    json.dump(d, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(os.path.basename(f), "moved", n, "alcohol", sum(p[2] == 19 for p in d["p"]), "bytes", len(raw), os.path.getsize(f))
