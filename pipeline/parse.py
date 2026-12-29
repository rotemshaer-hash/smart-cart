"""קריאת קבצי XML של חוק שקיפות המחירים. כל רשת כותבת קצת אחרת (אותיות גדולות/קטנות,
Item/Product), לכן כל שמות התגיות מנורמלים לאותיות קטנות."""
import os
import re
import xml.etree.ElementTree as ET


def _open(path):
    raw = open(path, "rb").read()
    for enc in (None, "utf-16", "cp1255"):
        try:
            if enc is None:
                return ET.fromstring(raw)
            return ET.fromstring(raw.decode(enc).encode("utf-8").replace(b'encoding="utf-16"', b'encoding="utf-8"'))
        except Exception:
            continue
    txt = raw.decode("utf-8", "ignore")
    txt = re.sub(r"^.*?<\?xml[^>]*\?>", "", txt, flags=re.S)
    return ET.fromstring(txt.encode("utf-8"))


def _rows(root, child_key):
    """כל האלמנטים שיש להם ילד בשם child_key (בלי תלות באותיות)."""
    for el in root.iter():
        kids = {c.tag.lower(): (c.text or "").strip() for c in el}
        if child_key in kids:
            yield el, kids


def _num(s, d=0.0):
    try:
        return float(str(s).replace(",", "").strip())
    except Exception:
        return d


def ftime(path):
    """הזמן שבשם הקובץ: '...-20261222-080016.xml' / '...-202612220800.xml' -> '202612220800'. אם אין: ''"""
    m = re.search(r"-(20\d{6})-?(\d{4})", os.path.basename(path or ""))
    return m.group(1) + m.group(2) if m else ""


def store_of(path):
    m = re.search(r"-0*(\d+)-\d{8,}", path.split("/")[-1])
    return int(m.group(1)) if m else None


def parse_stores(path):
    root = _open(path)
    out = []
    for el, k in _rows(root, "storeid"):
        try:
            sid = int(k.get("storeid"))
        except Exception:
            continue
        out.append({"id": sid, "name": k.get("storename", ""), "city": k.get("city", ""),
                    "address": k.get("address", "")})
    return out


def pick_store(stores, region, avoid="", prefer=""):
    """בוחר סניף באזור: קודם לפי קוד עיר של הלמ"ס, אחר כך לפי שם עיר בשדה העיר או בשם הסניף.
    כתובת לא נבדקת, כי רחוב בשם "ירושלים" נמצא בכל עיר."""
    if isinstance(region, (list, str)):
        region = {"cities": [region] if isinstance(region, str) else region, "codes": []}
    ok = [s for s in stores if not (avoid and re.search(avoid, s["name"], re.I))] or stores
    if prefer:
        ok = sorted(ok, key=lambda s: prefer not in s["name"])  # המועדפים קודם (מיון יציב)
    codes = [str(c) for c in region.get("codes", [])]
    for code in codes:
        hit = [s for s in ok if s["city"].strip().lstrip("0") == code]
        if hit:
            return hit[0]
    for city in region.get("cities", []):
        hit = [s for s in ok if city and (city in s["city"] or city in s["name"])]
        if hit:
            return hit[0]
    return None


def pick_stores(stores, region, avoid="", prefer="", n=4):
    """עד n סניפים באזור, כל אחד בעיר אחרת, לפי סדר הערים בהגדרות (הגדולות קודם)."""
    out, seen = [], set()
    codes = [str(c) for c in region.get("codes", [])]
    cities = region.get("cities", [])
    for i in range(max(len(codes), len(cities))):
        sub = {"codes": [codes[i]] if i < len(codes) else [], "cities": [cities[i]] if i < len(cities) else []}
        s = pick_store([x for x in stores if x["id"] not in seen], sub, avoid, prefer)
        if s and s["id"] not in seen:
            out.append(s); seen.add(s["id"])
        if len(out) >= n:
            break
    return out


# דמי משלוח ופיקדון הם לא מוצר שקונים
NOT_GOODS = re.compile(r"^(?:דמי )?(?:משלוח|פי?קדון)(?:\s|$)|^דמי (?:משלוח|טיפול|ליקוט)|החזר פי?קדון|^ליקוט ומשלוח")


def shared_code(code):
    """729000000xxxx: ברקוד שכל רשת ממציאה לעצמה (חלה ברשת אחת, משלוח באחרת). אותו מספר לא אומר אותו מוצר"""
    return len(code) == 13 and code.startswith("729000000")


def parse_prices(path):
    """מחזיר {קוד: {...}}"""
    root = _open(path)
    out = {}
    for el, k in _rows(root, "itemcode"):
        code = k["itemcode"].lstrip("0")
        price = _num(k.get("itemprice"))
        name = k.get("itemname") or k.get("manufactureritemdescription") or ""
        if not code or price <= 0 or not name or NOT_GOODS.search(name):
            continue
        shared = shared_code(code)
        out[code] = {
            "name": " ".join(name.split()),
            "price": round(price, 2),
            "weighted": k.get("bisweighted", "0").strip() in ("1", "true"),
            "qty": k.get("quantity", ""),
            "unit": k.get("unitqty", "") or k.get("unitofmeasure", ""),
            "maker": k.get("manufacturename", "") or k.get("manufacturername", ""),
            "internal": k.get("itemtype", "1").strip() == "0" or len(code) < 8 or shared,
            "shared": shared,
        }
    return out


def parse_promos(path):
    """מחזיר רשימת מבצעים. יש שני פורמטים עיקריים: שדות המחיר ברמת המבצע (רוב הרשתות),
    או בתוך Groups/PromotionItem (שופרסל). לכן אוספים את כל התגיות בכל עומק, הראשונה מנצחת."""
    root = _open(path)
    out = []
    for el, _ in _rows(root, "promotionid"):
        f, codes, gift = {}, [], False
        for it in el.iter():
            tag = it.tag.lower()
            txt = (it.text or "").strip()
            if txt and tag not in f:
                f[tag] = txt
            if tag == "itemcode" and txt.lstrip("0"):
                codes.append(txt.lstrip("0"))
            if tag == "isgiftitem" and txt == "1":
                gift = True
        if not codes or gift:
            continue
        clubs = [(c.text or "").strip() for c in el.iter() if c.tag.lower() == "clubid"]
        desc = " ".join((f.get("promotiondescription") or "").split())
        cond = (f.get("additionaliscoupon") == "1"
                or any(w in desc for w in ("קופון", "אשראי", "תו זהב", "מועדון", "מועדו", "חברי", "DM", "יוחננוף פלוס", "כרטיס")))
        start = f.get("promotionstartdate") or f.get("promotionstartdatetime") or ""
        end = f.get("promotionenddate") or f.get("promotionenddatetime") or ""
        base = {
            "codes": codes,
            "minqty": max(1, int(_num(f.get("minqty"), 1) or 1)),
            "price": _num(f.get("discountedprice")),
            "per": _num(f.get("discountedpricepermipuy")),
            "rate": _num(f.get("discountrate")),
            "redeem": 0,
            "dtype": f.get("discounttype", ""),
            "club": any(c and c.split()[0] not in ("0",) for c in clubs),
            "cond": cond,
            "minbuy": _num(f.get("minpurchaseamnt") or f.get("minpurchaseamount")),   # תקף רק בקנייה מעל הסכום הזה
            "start": start[:10],
            "end": end[:10],
            "desc": desc[:60],
        }
        redeem = _num(f.get("redemptionlimit"))
        for v in _by_item(el) or [{}]:
            # כמה פעמים מותר לממש את המבצע בקנייה אחת. 0 = בלי הגבלה
            out.append({**base, "redeem": int(redeem) if 0 < redeem < 100 else 0, **v})
    return out


def _by_item(el):
    """כשלמוצרים באותו מבצע יש מחיר או כמות שונים, או שיש קבוצת "קנה" וקבוצת "קבל":
    מפרקים למבצע נפרד לכל מחיר. אם הכל אחיד מחזיר None, והמבצע נקרא כרגיל."""
    rows = []
    for it, k in _rows(el, "itemcode"):
        code = k["itemcode"].lstrip("0")
        if code and ("minqty" in k or "discountedprice" in k):
            rows.append((code, max(1, int(_num(k.get("minqty"), 1) or 1)), _num(k.get("discountedprice")),
                         _num(k.get("discountrate")), k.get("rewardtype", "")))
    if any(x[2] > 0 for x in rows):  # מוצר בלי שום הנחה, ליד מוצרים עם הנחה: רק תנאי למבצע
        rows = [x for x in rows if x[2] > 0 or x[3] > 0 or x[4] not in ("0", "")]
    kinds = {}
    for code, q, price, rate, _ in rows:
        kinds.setdefault((q, price), []).append((code, rate))
    if not rows or (len(kinds) == 1 and len({x[0] for x in rows}) == len(set(_codes(el)))
                    and next(iter(kinds)) == _first(el)):
        return None
    return [{"codes": [c for c, _ in v], "minqty": q, "price": price, "rate": v[0][1]} for (q, price), v in kinds.items()]


def _codes(el):
    return [c for c in ((x.text or "").strip().lstrip("0") for x in el.iter() if x.tag.lower() == "itemcode") if c]


def _first(el):
    f = {}
    for x in el.iter():
        t = (x.text or "").strip()
        if t:
            f.setdefault(x.tag.lower(), t)
    return max(1, int(_num(f.get("minqty"), 1) or 1)), _num(f.get("discountedprice"))
