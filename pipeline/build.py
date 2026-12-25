"""בונה את docs/data.json מהקבצים שהורדו: מוצרים משותפים לכמה רשתות, מחירים ומבצעים."""
import base64, json, os, re, glob, datetime, shutil
from collections import Counter
from parse import parse_prices, parse_promos, store_of, ftime
import geo
from il_supermarket_scarper.utils import DumpFolderNames

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
TODAY = datetime.date.today().isoformat()

from categories import DEPTS, classify, classify_fresh

GENERIC = [  # שם, מחלקה, תת, ביטוי חובה, ביטוי אסור
    # פיצוחים במשקל
    ('גרעינים שחורים במשקל', 17, 0, r"גרעינים? שחור", r"מארז|חטיף"),
    ('גרעינים לבנים במשקל', 17, 0, r"גרעינים? לבנ|גרעיני דלעת", r"מארז|חטיף"),
    ('גרעיני חמנייה במשקל', 17, 0, r"חמני", r"שמן|מארז|קלוף"),
    ('בוטנים במשקל', 17, 2, r"בוטנ", r"חמאת|במבה|ממרח|מארז|שוקולד"),
    ('שקדים במשקל', 17, 1, r"^שקד", r"חלב|משקה|קמח|פרוס|מארז|שוקולד"),
    ('קשיו במשקל', 17, 1, r"קשיו", r"ממרח|מארז|שוקולד"),
    ('פיסטוקים במשקל', 17, 1, r"פיסטוק", r"ממרח|גלידה|מארז|שוקולד"),
    ('אגוזי מלך במשקל', 17, 1, r"אגוזי? מלך", r"מארז|שוקולד"),
    ('מיקס פיצוחים במשקל', 17, 1, r"מיקס|תערובת", r"ירקות|קפוא|תבלין|מארז|עוגה|בצק"),
    ('גרעיני דלעת במשקל', 17, 0, r"גרעיני דלעת", r"מארז|שמן"),
    ('פקאן במשקל', 17, 1, r"פקאן", r"עוגה|פאי|מארז|שוקולד"),
    ('אגוזי לוז במשקל', 17, 1, r"לוז", r"ממרח|נוטלה|שוקולד|מארז|וופל"),
    ('אגוזי ברזיל במשקל', 17, 1, r"ברזיל", r"מארז|שוקולד"),
    ('מקדמיה במשקל', 17, 1, r"מקדמיה", r"מארז|שוקולד|עוגיות"),
    ('משמש מיובש במשקל', 17, 3, r"משמש", r"ריבה|מיץ|מארז|טרי"),
    ('חמוציות במשקל', 17, 3, r"חמוציות", r"מיץ|מארז"),
    ('שזיפים מיובשים במשקל', 17, 3, r"שזיפים? מיובש", r"מארז"),
    ('צ\'יפס בננה במשקל', 17, 3, r"צ'יפס בננה|בננה מיובשת", r"מארז"),
    ('פירות יבשים מעורבים במשקל', 17, 3, r"פירות (יבשים|מיובשים)", r"מארז"),
    # מאפייה במשקל
    ('בורקס במשקל', 4, 4, r"בורקס|בורקסים", r"קפוא|מארז"),
    ('רוגלך במשקל', 4, 5, r"רוגלך", r"קפוא|מארז"),
    ('עוגיות במשקל', 4, 5, r"^עוגיות", r"מארז|אוראו|לוטוס"),
    ('לחמניות במשקל', 4, 1, r"^לחמני", r"מארז|קפוא|המבורגר|נקניקי"),
    ('צימוקים במשקל', 17, 3, r"צימוק", r"מארז|שוקולד"),
    ('תמרים במשקל', 17, 3, r"^תמר", r"סילאן|ממרח|מארז|חטיף"),
    # מעדנייה: במשקל (מחיר לק"ג)
    ('פסטרמה במשקל', 16, 0, r"פסטרמה", r"נקניקי|מארז|קפוא"),
    ('סלמי במשקל', 16, 0, r"סלמי", r"נקניקי|מארז|פיצה"),
    ('חזה הודו מעושן במשקל', 16, 0, r"חזה הודו|הודו מעושן", r"נקניקי|טרי|מארז|שניצל|קפוא"),
    ('נקניק במשקל', 16, 0, r"^נקניק(?!י)", r"מארז"),
    ('גבינה צהובה במשקל', 16, 1, r"גבינה צהובה|גב\.? ?צהוב|עמק|גאודה|אמנטל|חצי קשה", r"מגורר|פרוס.*אריזה|מותכת|טוסט"),
    ('גבינה בולגרית במשקל', 16, 1, r"בולגרית", r"מארז|מגורר"),
    ('גבינה צפתית במשקל', 16, 1, r"צפתית", r"מארז"),
    ('גבינת פטה במשקל', 16, 1, r"פטה", r"מארז|מגורר"),
    ('זיתים במשקל', 16, 2, r"^זית", r"שמן|ממרח|מארז|פיצה"),
    ('סלטים במשקל', 16, 2, r"^סלט|חומוס|מטבוחה|חציל", r"ירק|חסה|קפוא|מארז|גרגרי|יבש|שקית"),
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
    ('בשר בקר טחון', 1, 2, r"טחון", r"עוף|הודו|כבש|טלה|עגל|קפוא|מתובל|צמחי|על בסיס|חילבה|זנג|ג'?ינג|כמון|אגוז|לוז|שקד|קוקוס|פלפל|פרג|מוסקט|קפה|ציפור|דג|סלמון|נילוס|בקלה|מרלוז|הל |קינמון|כוסברה|שום|סומק|פיסטוק|קצח|שומשום"),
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
_SZ = re.compile(r"(?:" + _NUM + r"\s*(?:יח['׳]?|יחידות)?\s*[*xX×]\s*)?" + _NUM + r"\s*(מ\"ל|מ''ל|מל|ליטר|ל'|ל׳|ל(?=[\s\d)]|$)|ק\"ג|קג|קילו|גרם|גר'?|גר׳|ג'|ג׳|ג(?=[\s\d)*]|$))")


def _conv(unit):
    unit = unit.strip()
    for rx, kind, mul in _UNIT:
        if re.search(rx, unit):
            return kind, mul
    return None, None


# מוצרים שמשווים לפי מספר יחידות ולא לפי משקל: (סוג המוצר, לא כולל, שם היחידה, איך כתוב המספר)
_CNT = [
    (r"נייר טואלט|מגבות? נייר|מגבת מטבח|נייר מגבת", r"\bלח\b|לחים|מגבונ", "גליל",
     r"(\d+)\s*(?:גלילים|גליל|גל['׳]?|ג['׳]?|יח['׳]?|יחידות)(?![א-ת])"),
    (r"חיתול|טיטול|האגיס|פמפרס|בייבי סיטר", r"משטח|מגבונ|מגב\.|מגבו|קרם|משחה|שמפו|סבון|תחליב|שקיות", "חיתול", r"(\d+)\s*(?:יח['׳]?|יחידות|חיתולים)(?![א-ת])|\((\d+)\)"),
    (r"^ביצים|^ביצי |^\d+\s*ביצים", r"שוקולד|קינדר|הפתעה|איטריות|פסטה|דג|גר|קוויאר|סלט", "ביצה",
     r"(\d+)\s*(?:יח['׳]?|יחידות|ביצים)?(?![א-ת\d%])"),
    (r"טבליות|קפסולות", r"ויטמין|תוסף|מסטיק|סוכרזית|ממתיק", "יחידה",
     r"(\d+)\s*(?:טבליות|קפסולות|יח['׳]?|יחידות)(?![א-ת])"),
    (r"^תה |^ויסוצקי|הגן הקסום|חליטת|חליטה", r"קר|בקבוק|משקה|ליטר|מל\b", "שקית",
     r"(\d+)\s*(?:שקיות|שקיקים|יח['׳]*|יחידות)(?![א-ת])"),
    (r"מגבונים", r"נייר טואלט", "מגבון", r"(\d+)\s*(?:מגבונים|יח['׳]?|יחידות)?(?![א-ת\d%])"),
]
_MUL = re.compile(r"(\d+)\s*[*xX×]\s*(\d+)")


def count_of(name, v=None):
    """[מספר, "u:<יחידה>"] למוצרים כמו נייר טואלט (לגליל), חיתולים, ביצים, טבליות, מגבונים. אחרת None."""
    for kind, bad, unit, rx in _CNT:
        if not re.search(kind, name) or re.search(bad, name):
            continue
        m = _MUL.search(name)  # מארז: 3*72 מגבונים
        if m:
            n = int(m.group(1)) * int(m.group(2))
        else:
            n = next((int(g) for x in re.finditer(rx, name) for g in x.groups() if g), 0)
        lo = {"ביצה": 6, "מגבון": 10}.get(unit, 2)
        if not n and v and re.search(r"יח", str(v.get("unit") or "")):
            n = int(_num_(v.get("qty")))  # הרשת כתבה בשדה הכמות כמה יחידות יש באריזה
        if lo <= n <= 400:
            return [float(n), "u:" + unit]
        return None
    return None


def size_of(v):
    """גודל המוצר ביחידות בסיס: [כמות, "l" או "kg" או "u:<יחידה>"], או None."""
    if v["weighted"]:
        return [1.0, "kg"]
    c = count_of(v["name"], v)
    if c:
        return c
    if any(re.search(k, v["name"]) and not re.search(b, v["name"]) for k, b, _, _ in _CNT):
        return None  # מוצר שנמדד ביחידות אבל לא כתוב כמה: עדיף בלי מחיר ליחידה מאשר מחיר לק"ג שגוי
    # 1. מהשם (כולל מארזים כמו 6*1.5 ליטר)
    # "יוגורט חלבון 25 גרם": זו כמות החלבון, לא גודל האריזה
    nm = v["name"]
    m = next((x for x in _SZ.finditer(nm)
              if not re.search(r"חלבון\s*$", nm[:x.start()]) and not re.match(r"\s*חלבון", nm[x.end():])), None)
    if m:
        cnt = float(m.group(1)) if m.group(1) else 1.0
        kind, mul = _conv(m.group(3))
        if kind:
            amt = cnt * float(m.group(2)) * mul
            if 0.005 <= amt <= 60:
                return [round(amt, 4), kind]
    # 2. משדות הכמות של הרשת (פחות מ-20 גרם / 20 מ"ל כמעט תמיד שגיאה בשדה)
    q = _num_(v.get("qty"))
    kind, mul = _conv(v.get("unit") or "")
    if kind and q > 0:
        amt = q * mul
        if 0.02 <= amt <= 60:
            return [round(amt, 4), kind]
    return None


def _num_(x):
    try:
        return float(str(x).replace(",", "").strip())
    except Exception:
        return 0.0


_MULTI = re.compile(r"(\d+(?:\.\d+)?)\s*(?:יח'?|יחידות|קג|ק\"ג|קילו)?\s*ב\s*-?\s*(\d+(?:\.\d+)?)")
_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
# מבצע "לחברי מועדון" הוא מבצע מועדון רגיל (מוצג למי שסימן שהוא חבר), ולכן לא נפסל כאן.
# נפסלים רק תנאים שאינם חברות במועדון: קופון, כרטיס אשראי, חברי ביטוח/ארגון, תו זהב, קנייה מעל סכום.
_COND = re.compile(r"קופון|אשראי|דיל שלי|SBOX|הטבת|ביטוח|לא לשילוט|תו זהב|יוניברס|לחברי\s+(?!ה?מועדון)|ארנק|אפליקציה|בקנייה מעל|בקניה מעל|בקנייה ב|בקניה ב")
_AMT = re.compile(r"הנחה\s*(?:של\s*)?(\d+(?:\.\d+)?)\s*(?:ש|₪)")


def unit_price(reg, pm):
    """מחיר ליחידה במבצע, או None. מנסים כמה פירושים ולוקחים את הראשון שהגיוני.
    כל רשת משתמשת בשדות קצת אחרת, ולכן גם התיאור (״2 ב-40״, ״10%״) נבדק."""
    q = pm["minqty"]
    desc = pm.get("desc", "")
    # מבצעים בתנאי (קופון, כרטיס אשראי, הטבה לחברי ביטוח, תו זהב): לא מחיר שכל אחד משלם בקופה
    if _COND.search(desc):
        return None
    cands = []
    m = _MULTI.search(desc)
    if m and float(m.group(1)) >= 50:  # "200ב25" במוצר במשקל: 200 גרם ב-25 ש"ח, כלומר 125 לק"ג
        cands.append((float(m.group(2)) * 1000 / float(m.group(1)), 1))
    elif m and float(m.group(1)) >= 2:  # "2 ב-40": כמות ומחיר כולל
        n, tot = float(m.group(1)), float(m.group(2))
        cands.append((tot / n, int(n) if n == int(n) else 1))
    p = _PCT.search(desc)
    if p and not m and 0 < float(p.group(1)) < 90:  # "10% הנחה": קודם האחוז, לפני שדות המחיר של הרשת
        cands.append((reg * (1 - float(p.group(1)) / 100), q))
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
        if 0.25 * reg <= u < reg * 0.99:
            pm["minqty"] = max(1, qq)
            return round(u, 2)
    return None


_LIM = re.compile(r"(?:מוגבל\s*ל?\s*-?\s*|מוג'?\s*-?|\sמו'?|\sעד\s*(?=\d+\s*יח))\s*(\d+)(?![\d.])")


def limit_of(p):
    """[כמה יחידות מותר לקנות במחיר המבצע], או [] אם אין הגבלה: מימושים כפול הכמות בכל מימוש ("4 ב-10", 2 מימושים = 8).
    באושר עד מוצר במשקל "מוגבל 3 ק"ג" כתוב בשדה כ-30, ולכן במבצע על יחידה אחת המספר שבתיאור קובע אם הוא קטן יותר."""
    q = p["minqty"]
    m = _LIM.search(p.get("desc", ""))
    said = int(m.group(1)) if m and 0 < int(m.group(1)) < 100 else 0
    if p.get("redeem"):
        return [min(p["redeem"], said) if said and q == 1 else p["redeem"] * q]
    return [said] if said >= q else []


FROZEN = r"קפוא|קפו?$|קפו? "
# מילים שלא משנות את המוצר עצמו (אריזה, שיווק, רשת, ארץ), לצורך זיהוי אותו מוצר במשקל ברשתות שונות
_NOISE = set("""ארוז ארוזה ארוזים ארוזות תפזורת בתפזורת במשקל משקל שקיל לפי מחיר ברשת רשת עצמי בשירות טרי טריה טריים טריות מבצע דיל א מס מספר
קג ק״ג קילו לקג ל של מובחר מובחרת איכותי ישראלי ישראל שופרסל יוחננוף נטו חיסכון ספיר ברקת כשר חלק מהדרין בדצ בד״צ בדץ מחפוד מוכשר
עטרה וואקום בוואקום reg ארהב איטליה יוון ספרד סין הולנד דרא רגיל רגילה יבוא מגש במגש במגשית""".split())


def canon(name):
    """מפתח אחיד לשם של מוצר במשקל: 'אגס אדום ארה"ב*' ו'אגסים אדומים ארוז' -> אותו מפתח"""
    n = re.sub(r"\*?מבצע\*?|[\"'׳״`*]", "", str(name).lower())
    ws = [w for w in re.split(r"[^\wא-ת%]+", n) if w and w not in _NOISE and not re.fullmatch(r"\d+", w)]
    m = re.search(r"(?:בשר|מס|צלי|כתף|שריר|הזרוע)\s*(\d{1,2})(?!\d)", n)   # מספר הנתח: בשר 6 ובשר 8 הם נתחים שונים
    if m:
        ws.append(m.group(1))
    st = {re.sub(r"(יות|ות|ים|ית|יה|ה|י)$", "", w) if len(w) > 3 else w for w in ws}
    return " ".join(sorted(x for x in st if x))


def tidy(name):
    n = re.sub(r"\*?מבצע\*?", "", name)
    return " ".join(re.sub(r"[*]", " ", n).split()).strip(" .,-")


_PARSED, NAMES = {}, {}


def read_prices(f):
    """קריאת מחירון, פעם אחת לכל קובץ"""
    if f not in _PARSED:
        _PARSED[f] = parse_prices(f)
    return _PARSED[f]


def learn_names():
    """שם, יצרן וגודל לכל ברקוד, מכל המחירונים שירדו (בקבצים של כל הסניפים יש רק קוד ומחיר)"""
    # sorted: אותו סדר בכל ריצה. בלי זה השם של מוצר במשקל (ולכן המזהה שלו בסל השמור) התחלף באקראי מיום ליום
    for f in sorted(glob.glob(os.path.join(ROOT, "dumps", "**", "*.xml"), recursive=True)):
        if "pricefull" not in os.path.basename(f).lower() or os.sep + "_all" + os.sep in f:
            continue
        try:
            for code, v in read_prices(f).items():
                if not v["internal"]:
                    NAMES.setdefault(code, v)
        except Exception:
            continue


def fill_chain(key, rk, pr, brs):
    """מוצר שאין בסניף הראשי אבל נמכר בסניפים אחרים של הרשת באזור: נכנס עם המחיר החציוני שם.
    האפליקציה יודעת לכל סניף מה חסר בו, כך שמי שהגדיר בית רואה רק את מה שיש בסניף שלו."""
    got, folder = {}, os.path.join(ROOT, "dumps", "_br", key)
    here = any(k == key for k, _ in REG_OF)   # לרמי לוי ולאושר עד אין רשימת סניפים: משתמשים בכל הסניפים שלהן
    seen, nb = set(), 0
    for f in glob.glob(os.path.join(folder, "*.json")):
        try:
            sid = int(os.path.basename(f)[:-5])
            if here and REG_OF.get((key, sid)) != rk:
                continue
            cp = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        seen.add(sid); nb += 1
        for code, v in cp.items():
            if code not in pr and v[0] > 0:
                got.setdefault(code, []).append(v[0])
    for b in brs:
        if b["id"] not in seen:
            nb += 1
            for code, v in b["_p"].items():
                if code not in pr:
                    got.setdefault(code, []).append(v["price"])
    need = max(1, nb // 15) if here else max(2, nb // 5)   # לא מוצר שיש רק בסניף בודד מתוך עשרות
    out = {}
    for code, ps in got.items():
        v = NAMES.get(code)
        if v and len(ps) >= need:
            out[code] = {**v, "price": sorted(ps)[len(ps) // 2], "fill": len(ps)}
    return out


ELSE = {}


def elsewhere(key):
    """המחירון של הרשת מכל הסניפים שירדו בכל הארץ: קוד -> פריט במחיר החציוני. לאזור שבו המחירון של הרשת דל."""
    if key not in ELSE:
        got = {}
        c = next(x for x in CFG["chains"] if x["key"] == key)
        sk = c.get("scraper", key)
        for r in CFG["regions"]:
            d = os.path.join(ROOT, "dumps", r["key"] if sk == key else f"{r['key']}/{key}", DumpFolderNames[sk].value)
            newest = {}
            for f in sorted(glob.glob(os.path.join(d, "*.xml")), key=lambda f: (ftime(f), f)):
                if "pricefull" in os.path.basename(f).lower():
                    newest[store_of(f)] = f
            for f in newest.values():
                try:
                    for code, v in read_prices(f).items():
                        if v["price"] > 0:
                            got.setdefault(code, []).append(v)
                except Exception:
                    continue
        out = {}
        for code, vs in got.items():
            vs.sort(key=lambda v: v["price"])
            out[code] = {**vs[len(vs) // 2], "fill": 1, "far": 1}
        ELSE[key] = out
    return ELSE[key]


def closest(xs):
    """קודם מה שיש בסניף הראשי, אם אין: בסניפים אחרים באזור, ורק אם אין: בסניפים בשאר הארץ"""
    return [x for x in xs if "fill" not in x[1]] or [x for x in xs if "far" not in x[1]] or xs


THIN = 0.4   # פחות מ-40% ממה שהרשת מוכרת בארץ: המחירון באזור דל (סופר ספיר רחובות: 800 מוצרים, בלי חלב וביצים)
PLAIN = re.compile(r"^(עגבני(ה|ות|יות)|מלפפו(ן|נים)|בצל|גזר|לימו(ן|נים)|בטט(ה|ות)|בננ(ה|ות)|קישוא(ים)?|חציל(ים)?|תפו(ז|זים))$")   # "מלפפון", "לימון": אותו ירק, רק שהרשת רשמה אותו עם ברקוד


def latest(folder, word):
    fs = [f for f in glob.glob(os.path.join(folder, "*.xml")) if word in os.path.basename(f).lower()]
    return max(fs, key=lambda f: (ftime(f), os.path.getmtime(f))) if fs else None


def build_region(reg, report):
    rk = reg["key"]
    chains, prices, promos, branches = [], [], [], []
    for c in CFG["chains"]:
        rr = report.get(c["key"], {}).get("regions", {}).get(rk, {})
        sub = rr.get("same_as") or rk
        st = rr.get("store") or report.get(c["key"], {}).get("regions", {}).get(sub, {}).get("store")
        sk = c.get("scraper", c["key"])
        folder = os.path.join(ROOT, "dumps", sub if sk == c["key"] else f"{sub}/{c['key']}", DumpFolderNames[sk].value)
        mf = latest(folder, "promofull")
        # הסניף הראשי = זה שבחרנו (קובץ המבצעים שלו), השאר = סניפים נוספים באזור
        main_id = (st or {}).get("id") or (store_of(mf) if mf else None)
        try:
            main_id = int(main_id)
        except Exception:
            main_id = None
        pfs = sorted(glob.glob(os.path.join(folder, "*")), key=lambda f: (ftime(f), os.path.getmtime(f)), reverse=True)  # החדש ראשון
        pfs = [f for f in pfs if "pricefull" in os.path.basename(f).lower() and f.lower().endswith(".xml")]
        pf = next((f for f in pfs if main_id is not None and str(store_of(f)).lstrip("0") == str(main_id)), None) or latest(folder, "pricefull")
        others = list({store_of(f): f for f in reversed(pfs) if store_of(f) != store_of(pf)}.values())  # קובץ אחד לסניף, החדש ביותר
        info = {"n": c["name"], "u": c["url"], "ok": False, "k": c["key"]}
        if st:
            info["store"] = st.get("name", "")
            info["city"] = st.get("city", "")
        pr = {}
        if pf:
            try:
                pr = dict(read_prices(pf))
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
        # סניפים: הראשי ועוד סניפים באזור, עם מיקום
        sts = {int(x["id"]): x for x in STORES.get(c["key"], [])}
        brs = []
        for f in ([pf] if pf else []) + others:
            sid = store_of(f)
            try:
                sid = int(sid)
            except Exception:
                continue
            x = sts.get(sid) or (st if st and int(st.get("id", -1)) == sid else None) or {"id": sid, "name": "", "city": ""}
            loc = geo.locate(x, CODES)
            if not loc:
                continue
            bp = pr if f == pf else None
            if bp is None:
                try:
                    bp = read_prices(f)
                except Exception:
                    continue
            brs.append({"id": sid, "n": x.get("name", ""), "c": loc[0], "a": x.get("address", ""),
                        "lat": loc[1], "lon": loc[2], "_p": bp})
        if pr:
            main_n = len(pr)
            pr.update(fill_chain(c["key"], rk, pr, brs))
            n_reg = len(pr)
            if n_reg < THIN * len(elsewhere(c["key"])):
                for code, v in elsewhere(c["key"]).items():
                    pr.setdefault(code, v)
            print(rk, c["key"], "main branch:", main_n, "+ other branches:", n_reg - main_n, "+ other regions:", len(pr) - n_reg, flush=True)
        branches.append(brs)
        chains.append(info); prices.append(pr); promos.append(pm)

    N = len(chains)
    # מוצרים עם ברקוד שקיימים בלפחות 2 רשתות
    cnt = Counter(code for pr in prices for code, v in pr.items() if not v["internal"])
    products = {}
    for code, k in cnt.items():
        if k == 1:  # נמכר ברשת אחת ורק בסניף או שניים אחרים: רעש, לא אפשרות אמיתית
            v = next(pr[code] for pr in prices if code in pr)
            if v.get("fill", 9) < 3:
                continue
        names = Counter(pr[code]["name"] for pr in prices if code in pr)
        name = names.most_common(1)[0][0]
        d, sub = (classify_fresh if any(pr[code]["weighted"] for pr in prices if code in pr) else classify)(name)
        products[code] = {"name": name, "d": d, "s": sub, "w": 0,
                          "chain_code": [code if code in pr else None for pr in prices]}

    # מוצרים כלליים במשקל (ירקות, עוף): בוחרים בכל רשת את הפריט המתאים
    for gname, d, sub, inc, exc in GENERIC:
        cands = []

        def fits(code, v):
            return (re.search(inc, v["name"]) and not re.search(exc, v["name"])
                    and not (d in (1, 2) and re.search(FROZEN, v["name"])) and "אורגנ" not in v["name"]
                    and (v["weighted"] or v["internal"] or (d == 0 and PLAIN.match(v["name"].strip()))))
        for pr in prices:
            m = [(code, v) for code, v in pr.items() if fits(code, v)]
            cands.append([x for x in m if x[1]["weighted"] or x[1]["internal"]] or m)
            cands[-1] = closest(cands[-1])
        allp = sorted(v["price"] for m in cands for _, v in m if "far" not in v) or sorted(v["price"] for m in cands for _, v in m)
        if not allp:
            continue
        M = allp[len(allp) // 2]
        cc = []
        for m in cands:
            m = [x for x in m if 0.4 * M <= x[1]["price"] <= 2.2 * M]
            i = len(cc)
            if not m and prices[i] and d in (0, 1):   # אין בטטה במחירון של האזור, אבל הרשת מוכרת אותה בסניפים אחרים בארץ
                m = [(code, v) for code, v in elsewhere(CFG["chains"][i]["key"]).items()
                     if fits(code, v) and (v["weighted"] or v["internal"]) and code not in prices[i] and 0.4 * M <= v["price"] <= 2.2 * M]
                prices[i].update(m)
            cc.append(min(m, key=lambda x: x[1]["price"])[0] if m else None)
        if sum(1 for x in cc if x) >= 1:
            products["g:" + gname] = {"name": gname, "d": d, "s": sub, "w": 1, "chain_code": cc, "re": (inc, exc, M)}
            if d == 0:   # "מלפפון" עם ברקוד הוא אותם מלפפונים: לא להציג פעמיים, אם לכל רשת שמוכרת אותו כבר יש מחיר בשורה הכללית
                for code in {code for m in cands for code, v in m if not v["internal"] and PLAIN.match(v["name"].strip())}:
                    if code in products and all(cc[i] for i, pr in enumerate(prices) if code in pr):
                        del products[code]

    # כל שאר הפריטים במשקל ובקוד פנימי (נתחי בשר, דגים, זני פירות, גבינות, לחם מהמאפייה): אותו שם ברשתות שונות = מוצר אחד
    taken = {canon(g[0]) for g in GENERIC}
    same = {}
    for i, pr in enumerate(prices):
        for code, v in pr.items():
            if not (v["weighted"] or v["internal"]) or v["price"] < 1 or "פקדון" in v["name"] or "פיקדון" in v["name"]:
                continue
            key = canon(v["name"])
            if len(key) > 2 and key not in taken and (" " in key or not any(re.search(g[3], v["name"]) and not re.search(g[4], v["name"]) for g in GENERIC)):
                same.setdefault((key, 1 if v["weighted"] else 0), {}).setdefault(i, []).append((code, v))
    n_new = 0
    for (key, w), by in same.items():
        for i in by:
            by[i] = closest(by[i])
        ps_ = sorted(v["price"] for x in by.values() for _, v in x if "far" not in v) or sorted(v["price"] for x in by.values() for _, v in x)
        M = ps_[len(ps_) // 2]
        cc = [None] * N
        for i, x in by.items():
            x = [y for y in x if 0.4 * M <= y[1]["price"] <= 2.2 * M]
            if x:
                cc[i] = min(x, key=lambda y: y[1]["price"])[0]
        codes = [c for c in cc if c]
        if len(codes) < 2 and not any(prices[i][c]["internal"] for i, c in enumerate(cc) if c):
            continue   # ברקוד רגיל ברשת אחת: כבר נמצא ברשימה
        name = tidy(Counter(v["name"] for x in by.values() for _, v in x).most_common(1)[0][0])
        d, sub = classify_fresh(name)
        if d == 15 or not codes:
            continue
        if len(codes) > 1:
            for i, c in enumerate(cc):   # לא להציג את אותו פריט פעמיים
                if c and prices[i][c]["weighted"] and c in products and cnt[c] == 1:
                    del products[c]
        products["w:" + key + ("" if w else ":u")] = {"name": name, "d": d, "s": sub, "w": w, "chain_code": cc}
        n_new += 1
    print(rk, "by-weight products added:", n_new, flush=True)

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
                    b[(code, club)] = [p["minqty"], u, club, p["end"], kind, p["desc"]] + limit_of(p)
        best.append(b)

    for pid, v in products.items():
        v["sz"] = 0
        # קודם לפי השם שמוצג באפליקציה, כדי שהיחידה (ליטר / ק"ג) תתאים למה שכתוב
        z = size_of({"name": v["name"], "weighted": v["w"] != 0})
        if z:
            v["sz"] = z
            continue
        for i, code in enumerate(v["chain_code"]):
            if code and code in prices[i]:
                z = size_of(prices[i][code] if v["w"] == 0 else {**prices[i][code], "weighted": True})
                if z:
                    v["sz"] = z
                    break
    # גודל שנותן מחיר לא הגיוני (יותר מ-450 ש"ח לק"ג או לליטר) הוא כמעט תמיד גודל של יחידה אחת במארז: בלי מחיר ליחידה
    for pid, v in products.items():
        z = v["sz"]
        if z and z[1] in ("kg", "l") and v["w"] == 0:
            ps_ = [prices[i][c]["price"] for i, c in enumerate(v["chain_code"]) if c and c in prices[i] and prices[i][c]["price"]]
            if ps_ and min(ps_) / z[0] > 450:
                v["sz"] = 0
    # ההפך: "במבה 40*60 גרם" במחיר של שקית אחת (4.50) נראה כאילו זה ₪1.88 לק"ג. כשהמחיר ליחידה של מארז גדול (8 ומעלה)
    # זול פי 5 ויותר מהחציון של אותה תת-מחלקה, המחיר הוא כנראה של יחידה אחת: משתמשים בגודל של יחידה אחת.
    groups = {}
    for pid, v in products.items():
        z = v["sz"]
        if z and z[1] in ("kg", "l") and v["w"] == 0:
            ps_ = [prices[i][c]["price"] for i, c in enumerate(v["chain_code"]) if c and c in prices[i] and prices[i][c]["price"]]
            if ps_:
                v["_u"] = max(ps_) / z[0]
                groups.setdefault((v["d"], v["s"], z[1]), []).append(v["_u"])
    meds = {k: sorted(x)[len(x) // 2] for k, x in groups.items() if len(x) >= 5}
    fixed = 0
    for pid, v in products.items():
        u = v.pop("_u", None)
        z = v["sz"]
        if u is None:
            continue
        med = meds.get((v["d"], v["s"], z[1]))
        m = _SZ.search(v["name"])
        cnt = float(m.group(1)) if m and m.group(1) else 0
        if med and cnt >= 8 and u < med / 5:
            v["sz"] = [round(z[0] / cnt, 4), z[1]]
            fixed += 1
    print("multipack sizes fixed (price was for one unit):", fixed)
    out_p = []
    brands, brand_ix = [], {}
    for pid, v in products.items():
        row_prices, row_promos = [], []
        for i in range(N):
            code = v["chain_code"][i]
            row_prices.append(prices[i][code]["price"] if code else 0)
            row_promos.append([best[i][(code, c)] for c in (0, 1) if code and (code, c) in best[i]])
        mk = Counter(maker_of(prices[i][c].get("maker")) for i, c in enumerate(v["chain_code"]) if c and c in prices[i])
        mk.pop("", None)
        bi = -1
        if mk and not pid.startswith(("g:", "w:")):
            nm = mk.most_common(1)[0][0]
            if nm not in brand_ix:
                brand_ix[nm] = len(brands); brands.append(nm)
            bi = brand_ix[nm]
        out_p.append([pid, v["name"], v["d"], v["w"], row_prices, row_promos, v["s"], v["sz"], bi])
    out_p.sort(key=lambda r: (not r[0].startswith("g:"), -sum(1 for x in r[4] if x), r[1]))
    # לכל סניף: רק המחירים ששונים מהסניף הראשי (0 = אין בסניף הזה)
    for i in range(N):
        out_b = []
        for bi, b in enumerate(branches[i]):
            d, z = {}, []
            if True:
                for ri, row in enumerate(out_p):
                    pv = products[row[0]]
                    code = pv["chain_code"][i]
                    if not code or not row[4][i]:
                        continue
                    v = b["_p"].get(code)
                    if not v and "re" in pv:  # מוצר כללי (ירקות וכו'): הפריט המתאים בסניף הזה
                        inc, exc, M = pv["re"]
                        m = [x for x in b["_p"].values() if re.search(inc, x["name"]) and not re.search(exc, x["name"])
                             and (x["weighted"] or x["internal"]) and 0.4 * M <= x["price"] <= 2.2 * M]
                        v = min(m, key=lambda x: x["price"]) if m else None
                    bpv = v["price"] if v else 0
                    if not bpv:
                        z.append(ri)
                    elif abs(bpv - row[4][i]) > 0.001:
                        d[ri] = bpv
            d, z, few = partial(sum(1 for row in out_p if row[4][i]), d, z)
            out_b.append({k: v for k, v in b.items() if k != "_p"} | {"d": d, "z": bits(z, len(out_p))} | few)
        chains[i]["br"] = out_b
        chains[i]["all"] = write_branch_files(rk, i, CFG["chains"][i]["key"], out_p, products)

    data = {"updated": STAMP,
            "today": TODAY, "region": reg["name"], "chains": chains, "depts": [d[0] for d in DEPTS], "subs": [d[1] for d in DEPTS], "b": brands, "p": out_p}
    if rk == CFG["regions"][0]["key"]:
        json.dump({c["n"]: dg for c, dg in zip(chains, diag)}, open(os.path.join(ROOT, "docs", "debug-promos.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1, default=str)
    save_history(rk, out_p, N)
    fn = os.path.join(ROOT, "docs", f"data-{rk}.json")
    with open(fn, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    ok = sum(1 for c in chains if c["ok"])
    print(rk, "chains ok:", ok, [(c["n"], c.get("items"), c.get("promos")) for c in chains])
    print(rk, "products:", len(out_p), "KB:", os.path.getsize(fn) // 1024)
    pts = [(b["lat"], b["lon"]) for c in chains for b in c.get("br", [])[:1]]
    ctr = [round(sum(x[0] for x in pts) / len(pts), 4), round(sum(x[1] for x in pts) / len(pts), 4)] if pts else None
    return {"key": rk, "name": reg["name"], "chains": ok, "products": len(out_p), "ctr": ctr}



# שם החברה (יצרן/יבואן) מתוך קבצי המחירים: מנקים "בע\"מ", מרכאות ומילים כלליות
_MK_JUNK = re.compile(r'^(לא ידוע|ללא|כללי|אחר|שונים|unknown|none|null|n/?a|-|0|יצרן|ספק)$', re.I)
def maker_of(raw):
    m = str(raw or "").replace('"', "").replace("'", "").replace("״", "").replace("׳", "")
    m = re.sub(r"\(.*?\)", " ", m)
    m = re.sub(r"\b(בעמ|בע מ|ltd|inc|בעמ\.|שיווק|שווק|יבוא|ויבוא|והפצה|הפצה|תעשיות|בעם)\b", " ", m, flags=re.I)
    m = re.sub(r"[^\w\s&-]", " ", m)
    m = " ".join(m.split()).strip(" -&")
    if len(m) < 2 or m.isdigit() or _MK_JUNK.match(m):
        return ""
    return m[:22]

def save_history(rk, out_p, N, keep=63):
    """docs/hist-<אזור>.json, ל-9 שבועות אחרונים:
    v: לכל מוצר, המחיר הכי זול היום בין הרשתות (כולל מבצע שאינו מועדון). להמלצה "באיזה יום בשבוע הסל הכי זול".
    r: לכל מוצר, המחיר הרגיל הכי זול (בלי מבצע). לזיהוי "מבצע" שהוא בעצם המחיר הרגיל של לפני כמה ימים."""
    fn = os.path.join(ROOT, "docs", f"hist-{rk}.json")
    try:
        h = json.load(open(fn, encoding="utf-8"))
    except Exception:
        h = {"d": [], "v": {}}
    h.setdefault("r", {})
    if h["d"] and h["d"][-1] == TODAY:  # ריצה חוזרת באותו יום: מחליפים את היום
        h["d"].pop()
        for key in ("v", "r"):
            for v in h[key].values():
                if len(v) > len(h["d"]):
                    v.pop()
    today, reg_today = {}, {}
    for row in out_p:
        regs = [x for x in row[4] if x]
        if regs:
            reg_today[row[0]] = round(min(regs), 2)
        best = None
        for i in range(N):
            reg = row[4][i]
            if not reg:
                continue
            c = min([reg] + [x[1] for x in row[5][i] if not x[2] and x[0] == 1 and 0 < x[1] < reg])
            best = c if best is None else min(best, c)
        if best:
            today[row[0]] = round(best, 2)
    n = len(h["d"])
    for key, vals in (("v", today), ("r", reg_today)):
        for pid in vals:
            h[key].setdefault(pid, [None] * n)
        for pid, v in h[key].items():
            v[:] = ([None] * (n - len(v)) + v)[-n:] if n else []
            v.append(vals.get(pid))
    h["d"].append(TODAY)
    if len(h["d"]) > keep:
        cut = len(h["d"]) - keep
        h["d"] = h["d"][cut:]
        for key in ("v", "r"):
            h[key] = {k: v[cut:] for k, v in h[key].items()}
    for key in ("v", "r"):
        h[key] = {k: v for k, v in h[key].items() if any(x is not None for x in v)}
    json.dump(h, open(fn, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


STORES, CODES = {}, {}
REG_OF = {}   # (KEY, מספר סניף) -> אזור, לפי מרכז האזור הקרוב
HAS_BR = {}   # (KEY, מספר סניף) -> אזור, לסניפים שיש להם קובץ מחירים


def region_centers():
    out = {}
    for reg in CFG["regions"]:
        pts = [geo.CITIES[c][:2] for c in (geo.find_city(x) for x in reg.get("cities", [])) if c]
        if pts:
            out[reg["key"]] = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return out


STAMP = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")   # אותו חותם בנתונים ובקבצי הסניפים


def bits(rows, n):
    """שורות שאין בסניף, כמפת סיביות (כמה KB במקום מאות)"""
    b = bytearray(n // 8 + 1)
    for r in rows:
        b[r >> 3] |= 1 << (r & 7)
    return base64.b64encode(bytes(b)).decode()


PART = 1000   # סופר שלם מוכר אלפי מוצרים. פחות מזה: הרשת פרסמה לסניף קובץ חלקי או ריק


def partial(rows_n, d, z):
    """קובץ חלקי של סניף (קרה בסופר ספיר רחובות: מוצר אחד בקובץ): מה שלא כתוב בו לא "חסר בסניף", אלא לא ידוע.
    משאירים רק את המחירים שכן כתובים, ומסמנים p כדי שהאפליקציה תכתוב שהשאר לפי סניפים אחרים של הרשת."""
    return (d, [], {"p": 1}) if rows_n - len(z) < PART else (d, z, {})


def write_branch_files(rk, i, key, out_p, products):
    """docs/br/KEY/<סניף>.json לכל סניף באזור: {"d": {שורה: מחיר}} רק כשהמחיר שונה מהסניף הראשי (0 = אין בסניף)."""
    folder = os.path.join(ROOT, "dumps", "_br", key)
    if not os.path.isdir(folder):
        return 0
    rows = []
    for ri, row in enumerate(out_p):
        pv = products[row[0]]
        code = pv["chain_code"][i]
        if code and row[4][i]:
            g = None
            if "re" in pv:
                inc, exc, M = pv["re"]
                g = (re.compile(inc), re.compile(exc), M)
            rows.append((ri, code, row[4][i], g))
    dst = os.path.join(ROOT, "docs", "br", key)
    n = 0
    for f in glob.glob(os.path.join(folder, "*.json")):
        try:
            sid = int(os.path.basename(f)[:-5])
        except ValueError:
            continue
        if REG_OF.get((key, sid)) != rk:
            continue
        try:
            cp = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        named = [(v[3], v[0]) for v in cp.values() if v[3]]
        d, z = {}, []
        for ri, code, mp, g in rows:
            v = cp.get(code)
            bpv = v[0] if v else 0
            if not v and g:
                m = [pr for nm, pr in named if g[0].search(nm) and not g[1].search(nm) and 0.4 * g[2] <= pr <= 2.2 * g[2]]
                bpv = min(m) if m else 0
            if not bpv:
                z.append(ri)
            elif abs(bpv - mp) > 0.001:
                d[ri] = bpv
        os.makedirs(dst, exist_ok=True)
        d, z, few = partial(len(rows), d, z)
        json.dump({"r": rk, "t": STAMP, "d": d, "z": bits(z, len(out_p)), **few}, open(os.path.join(dst, f"{sid}.json"), "w", encoding="utf-8"), separators=(",", ":"))
        HAS_BR[(key, sid)] = rk
        n += 1
    return n


def load_stores():
    """כל הסניפים של כל הרשתות, עם מיקום לפי עיר -> docs/stores.json"""
    for f in glob.glob(os.path.join(ROOT, "dumps", "_stores", "*.json")):
        STORES[os.path.basename(f)[:-5]] = json.load(open(f, encoding="utf-8"))
    CODES.update(geo.learn_codes([s for v in STORES.values() for s in v]))
    out, miss = [], Counter()
    cen = region_centers()
    avoid = CFG.get("avoid_stores", "")
    for c in CFG["chains"]:
        rows = []
        for s in STORES.get(c["key"], []):
            if avoid and re.search(avoid, s.get("name", ""), re.I):
                continue
            loc = geo.locate(s, CODES)
            if loc:
                rows.append([s["id"], s.get("name", ""), loc[0], s.get("address", ""), loc[1], loc[2]])
                if cen:
                    REG_OF[(c["key"], int(s["id"]))] = min(cen, key=lambda k: (cen[k][0] - loc[1]) ** 2 + (cen[k][1] - loc[2]) ** 2)
            else:
                miss[c["key"]] += 1
        out.append({"k": c["key"], "n": c["name"], "s": rows})
    STORES_OUT[:] = out
    if any(o["s"] for o in out):
        json.dump({"chains": out, "updated": TODAY}, open(os.path.join(ROOT, "docs", "stores.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))
    print("stores located:", {o["k"]: len(o["s"]) for o in out}, "missing:", dict(miss))


STORES_OUT = []


def main():
    shutil.rmtree(os.path.join(ROOT, "docs", "br"), ignore_errors=True)
    load_stores()
    learn_names()
    report_p = os.path.join(ROOT, "docs", "fetch-report.json")
    report = json.load(open(report_p, encoding="utf-8")) if os.path.exists(report_p) else {}
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    regs = [build_region(r, report) for r in CFG["regions"]]
    json.dump({"default": CFG.get("default_region", "center"), "regions": regs,
               "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")},
              open(os.path.join(ROOT, "docs", "regions.json"), "w", encoding="utf-8"), ensure_ascii=False)
    # בקובץ הסניפים: עמודה 7 = האזור שיש בו קובץ מחירים לסניף (האפליקציה טוענת רק את הקרוב לבית)
    if HAS_BR and any(o["s"] for o in STORES_OUT):
        for o in STORES_OUT:
            for row in o["s"]:
                r = HAS_BR.get((o["k"], int(row[0])))
                if r:
                    row.append(r)
        json.dump({"chains": STORES_OUT, "updated": TODAY}, open(os.path.join(ROOT, "docs", "stores.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))
    print("branch files:", Counter(k for k, _ in HAS_BR))


if __name__ == "__main__":
    main()
