"""בונה את docs/data.json מהקבצים שהורדו: מוצרים משותפים לכמה רשתות, מחירים ומבצעים."""
import json, os, re, glob, datetime
from collections import Counter
from parse import parse_prices, parse_promos, store_of
from il_supermarket_scarper.utils import DumpFolderNames

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
TODAY = datetime.date.today().isoformat()

from categories import DEPTS, classify

GENERIC = [  # שם, מחלקה, תת, ביטוי חובה, ביטוי אסור
    ('עגבניות', 0, 0, r"^עגבני", r"שרי|תמר|מיובש|רסק|ממרח|מרוסק|קופסה|אורגנ|מארז|חממה|אשכול"),
    ('עגבניות שרי', 0, 0, r"^עגבני(ה|ות|יות)? שרי", r"מיובש|מארז ענק"),
    ('מלפפונים', 0, 0, r"^מלפפו", r"חמוצ|כבוש|בייבי|מיני|אורגנ|מארז|בחומץ"),
    ('בצל יבש', 0, 0, r"^בצל", r"ירוק|סגול|שאלוט|מטוגן|אבקת|פנינ|מארז|מטוגן|מוקפץ"),
    ('בצל סגול', 0, 0, r"^בצל סגול", r"מארז"),
    ('תפוחי אדמה', 0, 0, r"^(תפו[\"״]?א|תפוח[י]? אדמה|תפוא)", r"בטטה|צ'יפס|פירה|קפוא|מארז|אורגנ|מיני|אדום"),
    ('גזר', 0, 0, r"^גזר", r"בייבי|מגורר|מיץ|מארז|אורגנ"),
    ('פלפל אדום', 0, 0, r"^פלפל אדום", r"חריף|מיני|מארז|קלוי|ממולא"),
    ('פלפל צהוב', 0, 0, r"^פלפל צהוב", r"מיני|מארז"),
    ('פלפל ירוק', 0, 0, r"^פלפל ירוק", r"חריף|מיני|מארז"),
    ('קישואים', 0, 0, r"^קישוא", r"מארז|ממולא"),
    ('חצילים', 0, 0, r"^חציל", r"סלט|קלוי|מארז|ממולא"),
    ('בטטה', 0, 0, r"^בטט", r"צ'יפס|קפוא"),
    ('כרוב לבן', 0, 0, r"^כרוב( לבן)?$|^כרוב לבן", r"סגול|כבוש|חתוך"),
    ('כרוב סגול', 0, 0, r"^כרוב (סגול|אדום)", r"כבוש|חתוך"),
    ('ברוקולי', 0, 0, r"^ברוקולי", r"קפוא|חטיף"),
    ('כרובית', 0, 0, r"^כרובית", r"קפוא|מיני"),
    ('שום', 0, 0, r"^שום", r"כתוש|אבקת|קלוף|מיובש|ממרח"),
    ('סלק', 0, 0, r"^סלק", r"מבושל|ואקום|סלט"),
    ('פטריות', 0, 0, r"^פטרי", r"שימור|קופסה|מיובש|פורטבלו"),
    ('תירס', 0, 0, r"^תירס", r"שימור|קופסה|גרעיני|קפוא|פופקורן"),
    ('לימונים', 0, 1, r"^לימו", r"מיץ|לימונדה|לימונית"),
    ('בננות', 0, 1, r"^בננ", r"אורגנ|מיובש"),
    ('תפוחים', 0, 1, r"^תפוח(י)? (עץ|זהוב|גרני|פינק|סמיט|ג'ונ|יונתן|רד|גאלה|חרמון|אדום|ירוק)", r"מיץ|מארז|אורגנ"),
    ('אגסים', 0, 1, r"^אגס", r"מיץ|מארז"),
    ('תפוזים', 0, 1, r"^תפוז", r"מיץ"),
    ('קלמנטינות', 0, 1, r"^(קלמנטינ|מנדרינ|אור )", r"מיץ"),
    ('אשכוליות', 0, 1, r"^אשכולי", r"מיץ"),
    ('אבוקדו', 0, 1, r"^אבוקדו", r"ממרח|מארז|גוואקמולי"),
    ('ענבים', 0, 1, r"^ענב", r"מיץ|יין|צימוק"),
    ('אבטיח', 0, 1, r"^אבטיח", r"חתוך|מארז"),
    ('מלון', 0, 1, r"^מלון", r"חתוך|מארז"),
    ('מנגו', 0, 1, r"^מנגו", r"מיובש|מיץ|קפוא"),
    ('קיווי', 0, 1, r"^קיווי", r"מיובש"),
    ('רימונים', 0, 1, r"^רימונ", r"מיץ|גרגרי"),
    ('אפרסקים', 0, 1, r"^אפרסק", r"סירופ|שימור"),
    ('שזיפים', 0, 1, r"^שזיפ", r"מיובש|סירופ"),
    ('חזה עוף', 1, 0, r"חזה עוף|^חזה$|עוף חזה", r"שניצל|מעושן|נקניק|פרוס|ממולא|מתובל|הודו|בשמן|מוקפץ"),
    ('שוקיים עוף', 1, 0, r"^שוקי", r"מתובל|ממולא|הודו"),
    ('כרעיים עוף', 1, 0, r"^כרעי", r"מתובל|הודו"),
    ('כנפיים עוף', 1, 0, r"^כנפי", r"מתובל|ברביקיו"),
    ('פרגיות', 1, 0, r"^פרגי", r"מתובל|ממולא|שיפוד"),
    ('עוף שלם', 1, 0, r"^עוף שלם|^עוף טרי שלם", r"מתובל|ממולא"),
    ('כבד עוף', 1, 0, r"^כבד עוף", r"קצוץ|ממרח"),
    ('בשר בקר טחון', 1, 2, r"טחון", r"עוף|הודו|כבש|קפוא|מתובל"),
    ('אנטריקוט', 1, 2, r"^אנטריקוט", r"מתובל|פרוס"),
    ('אסאדו', 1, 2, r"^אסאדו|^צלעות", r"מתובל"),
    ('סלמון טרי', 2, 0, r"^(פילה )?סלמון", r"מעושן|לקס|שימור|קפוא"),
    ('אמנון', 2, 0, r"^(פילה )?אמנון", r"קפוא"),
    ('דניס', 2, 0, r"^דניס", r"קפוא"),
]


_UNIT = [  # (ביטוי, סוג, מכפיל לליטר/ק"ג)
    (r"מיליליטר|מ\"ל|מ''ל|מל$|מ\'ל|^מל", "l", 0.001), (r"ליטר|^ל$|^ל'$|^ל׳$", "l", 1.0),
    (r"קילו|ק\"ג|קג|ק''ג|ק\'ג", "kg", 1.0), (r"גרם|גר'?$|^ג'?$|^ג׳$|^גר׳$", "kg", 0.001),
]
_NUM = r"(\d+(?:\.\d+)?)"
_SZ = re.compile(r"(?:" + _NUM + r"\s*[*xX×]\s*)?" + _NUM + r"\s*(מ\"ל|מ''ל|מל|ליטר|ל'|ל׳|ל(?=[\s\d)]|$)|ק\"ג|קג|קילו|גרם|גר'?|גר׳|ג'|ג׳|ג(?=[\s\d)*]|$))")


def _conv(unit):
    unit = unit.strip()
    for rx, kind, mul in _UNIT:
        if re.search(rx, unit):
            return kind, mul
    return None, None


def size_of(v):
    """גודל המוצר ביחידות בסיס: [כמות, "l" או "kg"], או None."""
    if v["weighted"]:
        return [1.0, "kg"]
    # 1. מהשם (כולל מארזים כמו 6*1.5 ליטר)
    m = _SZ.search(v["name"])
    if m:
        cnt = float(m.group(1)) if m.group(1) else 1.0
        kind, mul = _conv(m.group(3))
        if kind:
            amt = cnt * float(m.group(2)) * mul
            if 0.005 <= amt <= 60:
                return [round(amt, 4), kind]
    # 2. משדות הכמות של הרשת
    q = _num_(v.get("qty"))
    kind, mul = _conv(v.get("unit") or "")
    if kind and q > 0:
        amt = q * mul
        if 0.005 <= amt <= 60:
            return [round(amt, 4), kind]
    return None


def _num_(x):
    try:
        return float(str(x).replace(",", "").strip())
    except Exception:
        return 0.0


_MULTI = re.compile(r"(\d+(?:\.\d+)?)\s*(?:יח'?|יחידות|קג|ק\"ג|קילו)?\s*ב\s*-?\s*(\d+(?:\.\d+)?)")
_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_AMT = re.compile(r"הנחה\s*(?:של\s*)?(\d+(?:\.\d+)?)\s*(?:ש|₪)")


def unit_price(reg, pm):
    """מחיר ליחידה במבצע, או None. מנסים כמה פירושים ולוקחים את הראשון שהגיוני.
    כל רשת משתמשת בשדות קצת אחרת, ולכן גם התיאור (״2 ב-40״, ״10%״) נבדק."""
    q = pm["minqty"]
    desc = pm.get("desc", "")
    cands = []
    m = _MULTI.search(desc)
    if m and float(m.group(1)) >= 2:  # "2 ב-40": כמות ומחיר כולל
        n, tot = float(m.group(1)), float(m.group(2))
        cands.append((tot / n, int(n) if n == int(n) else 1))
    if pm["per"] > 0:
        cands.append((pm["per"], q))
    if pm["price"] > 0:
        b = pm["price"] / q
        cands.append((b if 0.15 * reg <= b < reg else pm["price"], q))
    m = _PCT.search(desc)
    if m and 0 < float(m.group(1)) < 90:
        cands.append((reg * (1 - float(m.group(1)) / 100), q))
    m = _AMT.search(desc)
    if m:
        cands.append((reg - float(m.group(1)), q))
    for u, qq in cands:
        if 0.15 * reg <= u < reg * 0.99:
            pm["minqty"] = max(1, qq)
            return round(u, 2)
    return None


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
        names = Counter(pr[code]["name"] for pr in prices if code in pr)
        name = names.most_common(1)[0][0]
        d, sub = classify(name)
        products[code] = {"name": name, "d": d, "s": sub, "w": 0,
                          "chain_code": [code if code in pr else None for pr in prices]}

    # מוצרים כלליים במשקל (ירקות, עוף): בוחרים בכל רשת את הפריט המתאים
    for gname, d, sub, inc, exc in GENERIC:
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
        if sum(1 for x in cc if x) >= 1:
            products["g:" + gname] = {"name": gname, "d": d, "s": sub, "w": 1, "chain_code": cc}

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

    for pid, v in products.items():
        v["sz"] = 0
        for i, code in enumerate(v["chain_code"]):
            if code and code in prices[i]:
                z = size_of(prices[i][code] if v["w"] == 0 else {**prices[i][code], "weighted": True})
                if z:
                    v["sz"] = z
                    break
    out_p = []
    for pid, v in products.items():
        row_prices, row_promos = [], []
        for i in range(N):
            code = v["chain_code"][i]
            row_prices.append(prices[i][code]["price"] if code else 0)
            row_promos.append([best[i][(code, c)] for c in (0, 1) if code and (code, c) in best[i]])
        out_p.append([pid, v["name"], v["d"], v["w"], row_prices, row_promos, v["s"], v["sz"]])
    out_p.sort(key=lambda r: (not r[0].startswith("g:"), -sum(1 for x in r[4] if x), r[1]))

    data = {"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
            "today": TODAY, "region": reg["name"], "chains": chains, "depts": [d[0] for d in DEPTS], "subs": [d[1] for d in DEPTS], "p": out_p}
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
