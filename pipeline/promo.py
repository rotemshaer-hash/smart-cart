"""מחיר ליחידה במבצע, מתוך השדות של הרשת והתיאור.
העיקרון: מספר בתיאור נחשב הנחה רק כשברור שהוא הנחה. "קמח כוסמין 70%", "גבינה 5%" ו"300 גרם" הם שם המוצר, לא מבצע."""
import math, re

_N = r"(\d+(?:\.\d+)?)"
# נפסלים תנאים שאינם חברות במועדון: קופון, כרטיס אשראי, חברי ביטוח/ארגון, תו זהב
_COND = re.compile(r"קופון|אשראי|דיל שלי|SBOX|הטבת|ביטוח|לא לשילוט|תו זהב|יוניברס|לחברי\s+(?!ה?מועדון)|ארנק|אפליקציה|בקנייה ב|בקניה ב")
_MULTI = re.compile(r"(?<![\d.])" + _N + r"\s*(יח'?|יחידות|קג|ק\"ג|ק''ג|קילו|גרם|גר'?|ג'?)?\s*ב\s*-?\s*" + _N + r"(?![\d.]*\s*(?:%|גרם|גר\b|מ\"ל|מל\b|ליטר|יח))")
_PCT = re.compile(_N + r"\s*%")
_PCT_OFF = re.compile(_N + r"\s*%\s*הנחה|הנחה\s*(?:של\s*)?ב?\s*-?\s*" + _N + r"\s*%")
_AMT = re.compile(r"הנחה\s*(?:של\s*)?" + _N + r"\s*(?:ש|₪)")
_GIFT = re.compile(r"מתנה|(?<!חצי )חינם|(?:^|[\s\-,+])ו?קבלו?(?:\s|$)")
_PLUS = re.compile(r"(?<![\d.])([1-9])\s*\+\s*([1-9])(?![\d.])")
_SECOND = re.compile(r"ה?שני[יה]?\s*ב\s*-?\s*(?:(\d+)\s*%|(חצי))")
_PAY = re.compile(r"קנה\s*ב?\s*-?\s*(\d+)\D.*?שלם\s*(?:רק\s*)?ב?\s*-?\s*(\d+)")
_MIN = re.compile(r"(?:בקני+ה מעל|מעל|מות)\s*-?\s*(\d{2,4})(?!\d|\s*(?:גרם|גר|מ\"ל|%|יח|ק\"ג))")
LOW, HIGH = 0.25, 0.99


def min_spend(desc, field=0):
    """מכמה שקלים בקנייה המבצע תקף ("מעל 75", "-מות150"). 0 = בלי תנאי"""
    m = _MIN.search(desc or "")
    return int(m.group(1)) if m else int(field or 0)


def _find(reg, pm, weighted):
    """(מחיר ליחידה, כמות שצריך לקנות) או None"""
    q, desc, rate = pm["minqty"], pm.get("desc", ""), pm.get("rate", 0) or 0
    ok = lambda u: LOW * reg <= u < reg * HIGH
    m = _PAY.search(desc)   # "קנה 400 גרם שלם 300", "קנה 3 שלם 2"
    if m and 0 < int(m.group(2)) < int(m.group(1)):
        a, b = int(m.group(1)), int(m.group(2))
        return reg * b / a, (1 if a >= 50 else a)
    if _GIFT.search(desc):   # "1+3 חינם", "2+1 מתנה": משלמים על המספר הגדול ומקבלים את הקטן. מתנה אחרת (כוס, משלוח) היא לא הנחה על המוצר
        m = _PLUS.search(desc)
        if not m:
            return None
        pay, free = max(int(m.group(1)), int(m.group(2))), min(int(m.group(1)), int(m.group(2)))
        return reg * pay / (pay + free), pay + free
    m = _SECOND.search(desc)
    if m:
        off = 50 if m.group(2) else int(m.group(1))
        return reg * (1 - off / 200), 2
    m = _MULTI.search(desc)
    if m:
        n, unit, tot = float(m.group(1)), m.group(2) or "", float(m.group(3))
        grams = unit.startswith("ג") or (not unit and n >= 50)
        kilo = unit.startswith("ק")
        if grams and weighted and n >= 50:    # "300 גרם ב15" במוצר במשקל: 50 ש"ח לק"ג
            return tot * 1000 / n, 1
        if kilo and weighted:
            return tot / n, max(1, math.ceil(n))
        if not grams and not kilo and n == int(n) and 2 <= n <= 40 and ok(tot / n):
            return tot / n, int(n)
    m = _PCT_OFF.search(desc)
    if m:
        v = float(m.group(1) or m.group(2))
        if 0 < v < 90:
            return reg * (1 - v / 100), q
    price = pm["price"]
    for m in _PCT.finditer(desc):   # אחוז בלי המילה "הנחה": רק אם השדות של הרשת מאשרים שזאת ההנחה
        v = float(m.group(1))
        if 0 < v < 90 and abs(rate - v) < 0.3:
            return reg * (1 - v / 100), q
    if pm["per"] > 0 and ok(pm["per"]):
        return pm["per"], q
    if price > 0:
        if q == 1:
            return price, 1
        # המחיר בשדה הוא לכל הכמות או ליחידה? אחוז ההנחה של הרשת מכריע; בלי אישור, ומחיר נמוך ממחיר יחידה: מניחים מחיר ליחידה (הזהיר)
        near = lambda u: abs((1 - u / reg) * 100 - rate) < 3
        if near(price / q) or price >= reg * HIGH:
            return price / q, q
        return price, q
    m = _AMT.search(desc)
    if m:
        return reg - float(m.group(1)), q
    return None


def unit_price(reg, pm, weighted=False):
    """(מחיר ליחידה, כמות) או None כשאין הנחה שאפשר לסמוך עליה"""
    if not reg or reg <= 0 or _COND.search(pm.get("desc", "")):
        return None
    r = _find(reg, pm, weighted)
    if not r or not (LOW * reg <= r[0] < reg * HIGH):
        return None
    return round(r[0], 2), max(1, r[1])
