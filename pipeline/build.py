"""בונה את docs/data.json מהקבצים שהורדו: מוצרים משותפים לכמה רשתות, מחירים ומבצעים."""
import json, os, re, glob, datetime
from collections import Counter
from parse import parse_prices, parse_promos, store_of
from il_supermarket_scarper.utils import DumpFolderNames

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
TODAY = datetime.date.today().isoformat()

DEPTS = ["ירקות ופירות", "בשר ועוף", "דגים", "חלב וביצים", "לחם ומאפים", "מזווה", "משקאות", "קפואים", "ניקיון", "היגיינה ותינוקות"]
KW = [  # (מחלקה, מילים) — נבדק קודם על תחילת השם
    (3, "חלב|גבינ|קוטג|יוגורט|שמנת|חמאה|ביצים|לבנה|מעדן|בולגרית|צפתית|ריקוטה|מוצרלה|פרומז|דנונה|אקטיביה|מילקי"),
    (4, "לחם|פית|חלה|לחמני|טורטי|בגט|לחמית|פריכיות"),
    (2, "טונה|סלמון|דג |דגי|סרדינ|אמנון|הרינג|מקרל"),
    (1, "עוף|בקר|נקניק|שניצל|המבורגר|קבב|הודו|כבד|פרגית|סטייק|אנטריקוט|צלי"),
    (7, "קפוא|בורקס|פיצה|גלידה|ארטיק|מלאווח|ג'חנון|בצק"),
    (6, "מים |מים מינרל|קולה|מיץ|סודה|בירה|יין|נקטר|משקה|ספרייט|פאנטה|שוופס|תפוזינה|פריגת"),
    (8, "כביסה|מרכך כביסה|נוזל כלים|אקונומיקה|נייר טואלט|מגבות נייר|שקיות|מטליות|ספוג|מנקה|סנו|פיירי|אל סבון|טבליות למדיח"),
    (9, "שמפו|סבון|משחת שיניים|דאודורנט|חיתול|מגבונים|תחבושות|מברשת שיניים|מרכך שיער|קרם|טמפון|גילוח"),
    (0, "עגבני|מלפפון|בצל|תפוח|גזר|פלפל|חסה|בננ|לימון|אבוקדו|שום|תות|ענבים|אבטיח|מלון|קישוא|חציל|כרוב|ברוקולי|תפוז|אגס|נקטרינה|אפרסק|פטרוזיליה|כוסברה|שמיר|בטטה|סלק|פטריות"),
]
GENERIC = [  # שם, מחלקה, ביטוי חובה, ביטוי אסור
    ("עגבניות", 0, r"^עגבני", r"שרי|תמר|מיובש|רסק|ממרח|מרוסק|קופסה|אורגנ|מארז"),
    ("מלפפונים", 0, r"^מלפפו", r"חמוצ|כבוש|בייבי|מיני|אורגנ|מארז"),
    ("בצל יבש", 0, r"^בצל", r"ירוק|סגול|שאלוט|מטוגן|אבקת|פנינ|מארז"),
    ("תפוחי אדמה", 0, r"^(תפו[\"״]?א|תפוח[י]? אדמה|תפוא)", r"בטטה|צ'יפס|פירה|קפוא|מארז|אורגנ|מיני"),
    ("גזר", 0, r"^גזר", r"בייבי|מגורר|מיץ|מארז|אורגנ"),
    ("פלפל אדום", 0, r"^פלפל אדום", r"חריף|מיני|מארז|קלוי"),
    ("פלפל צהוב", 0, r"^פלפל צהוב", r"מיני|מארז"),
    ("בננות", 0, r"^בננ", r"אורגנ|מיובש"),
    ("תפוחים", 0, r"^תפוח(י)? (עץ|זהוב|גרני|פינק|סמיט|ג'ונ|יונתן|רד|גאלה|חרמון)", r"מיץ|מארז|אורגנ"),
    ("לימונים", 0, r"^לימו", r"מיץ|לימונדה|לימונית"),
    ("אבוקדו", 0, r"^אבוקדו", r"ממרח|מארז|גוואקמולי"),
    ("קישואים", 0, r"^קישוא", r"מארז"),
    ("חצילים", 0, r"^חציל", r"סלט|קלוי|מארז"),
    ("בטטה", 0, r"^בטט", r"צ'יפס|קפוא"),
    ("כרוב לבן", 0, r"^כרוב( לבן)?$|^כרוב לבן", r"סגול|כבוש|חתוך"),
    ("תפוזים", 0, r"^תפוז", r"מיץ"),
    ("חזה עוף", 1, r"חזה עוף|^חזה$|עוף חזה", r"שניצל|מעושן|נקניק|פרוס|ממולא|מתובל|הודו|בשמן|מוקפץ"),
    ("שוקיים עוף", 1, r"^שוקי", r"מתובל|ממולא|הודו"),
    ("כרעיים עוף", 1, r"^כרעי", r"מתובל|הודו"),
    ("כנפיים עוף", 1, r"^כנפי", r"מתובל|ברביקיו"),
    ("בשר בקר טחון", 1, r"טחון", r"עוף|הודו|כבש|קפוא|מתובל"),
]


def dept_of(name):
    head = " ".join(name.split()[:2])
    for target in (head, name):
        for d, words in KW:
            if re.search(words, target):
                return d
    return 5


def unit_price(reg, pm):
    q = pm["minqty"]
    if pm["per"] > 0:
        u = pm["per"]
    elif pm["price"] > 0:
        b = pm["price"] / q
        u = b if 0.15 * reg <= b < reg else pm["price"]
    elif pm["rate"] > 0:
        if pm.get("dtype") == "0" and pm["rate"] < reg:  # הנחה בשקלים
            u = reg - pm["rate"]
        else:
            r = pm["rate"] / 100 if pm["rate"] > 100 else pm["rate"]
            u = reg * (1 - r / 100)
    else:
        return None
    return round(u, 2) if 0.15 * reg <= u < reg * 0.99 else None


def latest(folder, word):
    fs = [f for f in glob.glob(os.path.join(folder, "*.xml")) if word in os.path.basename(f).lower()]
    return max(fs, key=os.path.getmtime) if fs else None


def build_region(reg, report):
    rk = reg["key"]
    chains, prices, promos = [], [], []
    for c in CFG["chains"]:
        rr = report.get(c["key"], {}).get("regions", {}).get(rk, {})
        sub = rr.get("same_as") or rk
        st = rr.get("store") or report.get(c["key"], {}).get("regions", {}).get(sub, {}).get("store")
        folder = os.path.join(ROOT, "dumps", sub, DumpFolderNames[c["key"]].value)
        pf, mf = latest(folder, "pricefull"), latest(folder, "promofull")
        info = {"n": c["name"], "u": c["url"], "ok": False}
        if st:
            info["store"] = st.get("name", "")
            info["city"] = st.get("city", "")
        pr = {}
        if pf:
            try:
                pr = parse_prices(pf)
                info.update(ok=bool(pr), items=len(pr), file=os.path.basename(pf), storeId=store_of(pf))
            except Exception as e:
                info["error"] = str(e)[:200]
        pm = []
        if mf:
            try:
                pm = parse_promos(mf)
                info["promos"] = len(pm)
            except Exception as e:
                info["promoError"] = str(e)[:200]
        chains.append(info); prices.append(pr); promos.append(pm)

    N = len(chains)
    # מוצרים עם ברקוד שקיימים בלפחות 2 רשתות
    cnt = Counter(code for pr in prices for code, v in pr.items() if not v["internal"])
    products = {}
    for code, k in cnt.items():
        if k < 2:
            continue
        names = Counter(pr[code]["name"] for pr in prices if code in pr)
        name = names.most_common(1)[0][0]
        products[code] = {"name": name, "d": dept_of(name), "w": 0,
                          "chain_code": [code if code in pr else None for pr in prices]}

    # מוצרים כלליים במשקל (ירקות, עוף): בוחרים בכל רשת את הפריט המתאים
    for gname, d, inc, exc in GENERIC:
        cands = []
        for pr in prices:
            cands.append([(code, v) for code, v in pr.items()
                          if re.search(inc, v["name"]) and not re.search(exc, v["name"])
                          and (v["weighted"] or v["internal"])])
        allp = sorted(v["price"] for m in cands for _, v in m)
        if not allp:
            continue
        M = allp[len(allp) // 2]
        cc = []
        for m in cands:
            m = [x for x in m if 0.4 * M <= x[1]["price"] <= 2.2 * M]
            cc.append(min(m, key=lambda x: x[1]["price"])[0] if m else None)
        if sum(1 for x in cc if x) >= 2:
            products["g:" + gname] = {"name": gname, "d": d, "w": 1, "chain_code": cc}

    # מבצעים: לכל רשת ולכל קוד — המבצע הכללי הטוב ביותר והמבצע למועדון הטוב ביותר
    best = []
    diag = []
    for i, pm in enumerate(promos):
        b = {}
        dg = {"total": len(pm), "expired": 0, "future": 0, "code_missing": 0, "no_unit": 0, "used": 0,
              "sample": pm[:3], "rejected_sample": []}
        diag.append(dg)
        for p in pm:
            if p["end"] and p["end"] < TODAY:
                dg["expired"] += 1
                continue
            if p["start"] and p["start"] > TODAY:
                dg["future"] += 1
                continue
            try:
                days = (datetime.date.fromisoformat(p["end"]) - datetime.date.fromisoformat(p["start"])).days
            except Exception:
                days = 30
            kind = "d" if days <= 3 else "m"
            for code in p["codes"]:
                if code not in prices[i]:
                    dg["code_missing"] += 1
                    continue
                u = unit_price(prices[i][code]["price"], p)
                if u is None:
                    dg["no_unit"] += 1
                    if len(dg["rejected_sample"]) < 6:
                        dg["rejected_sample"].append({**{k: p[k] for k in p if k != "codes"}, "reg": prices[i][code]["price"]})
                    continue
                dg["used"] += 1
                club = 1 if (p["club"] or p["cond"]) else 0
                cur = b.get((code, club))
                if not cur or u < cur[1]:
                    b[(code, club)] = [p["minqty"], u, club, p["end"], kind, p["desc"]]
        best.append(b)

    out_p = []
    for pid, v in products.items():
        row_prices, row_promos = [], []
        for i in range(N):
            code = v["chain_code"][i]
            row_prices.append(prices[i][code]["price"] if code else 0)
            row_promos.append([best[i][(code, c)] for c in (0, 1) if code and (code, c) in best[i]])
        out_p.append([pid, v["name"], v["d"], v["w"], row_prices, row_promos])
    out_p.sort(key=lambda r: (-sum(1 for x in r[4] if x), r[1]))

    data = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
            "today": TODAY, "region": reg["name"], "chains": chains, "depts": DEPTS, "p": out_p}
    if rk == CFG["regions"][0]["key"]:
        json.dump({c["n"]: dg for c, dg in zip(chains, diag)}, open(os.path.join(ROOT, "docs", "debug-promos.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
    fn = os.path.join(ROOT, "docs", f"data-{rk}.json")
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    ok = sum(1 for c in chains if c["ok"])
    print(rk, "chains ok:", ok, [(c["n"], c.get("items"), c.get("promos")) for c in chains])
    print(rk, "products:", len(out_p), "KB:", os.path.getsize(fn) // 1024)
    return {"key": rk, "name": reg["name"], "chains": ok, "products": len(out_p)}


def main():
    report_p = os.path.join(ROOT, "docs", "fetch-report.json")
    report = json.load(open(report_p, encoding="utf-8")) if os.path.exists(report_p) else {}
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    regs = [build_region(r, report) for r in CFG["regions"]]
    json.dump({"default": CFG.get("default_region", "center"), "regions": regs,
               "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")},
              open(os.path.join(ROOT, "docs", "regions.json"), "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
