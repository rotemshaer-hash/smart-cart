"""חישוב מבצעים: כל שורה היא מבצע אמיתי או דומה לאמיתי, עם המחיר ליחידה שצריך לצאת."""
import pytest
from promo import unit_price, min_spend


def pm(desc, price=0, q=1, per=0, rate=0):
    return {"desc": desc, "price": price, "minqty": q, "per": per, "rate": rate}


@pytest.mark.parametrize("reg,p,weighted,want", [
    (25, pm("2 ב-40", 40, 2), False, (20, 2)),
    (10, pm("1+1 מתנה"), False, (5, 2)),
    (12, pm("2+1 מתנה"), False, (8, 3)),
    (10, pm("השני ב-50%"), False, (7.5, 2)),
    (10, pm("השני בחצי מחיר"), False, (7.5, 2)),
    (20, pm("10% הנחה"), False, (18, 1)),
    (90, pm("300 גרם ב15"), True, (50, 1)),
    (9, pm("קנה 3 שלם 2"), False, (6, 3)),
    (18.9, pm("מסקרפונה 40%", 18.9, 1), False, None),      # 40% שומן, לא הנחה
    (10, pm("קמח כוסמין 70%"), False, None),
    (10, pm("קופון 5 שח", 5), False, None),
    (10, pm("כוס מתנה"), False, None),
    (22.9, pm("קנה 4יח קפסולות-קבל ספל", 22.9, 4), False, None),   # הספל הוא המתנה, הקפסולות במחיר מלא
    (31.2, pm("25.90 גבינת קשקבל / גלעד", 25.9), False, (25.9, 1)),
    (10, pm("מחיר מיוחד", 7), False, (7, 1)),
    (0, pm("1+1 מתנה"), False, None),
])
def test_unit_price(reg, p, weighted, want):
    assert unit_price(reg, p, weighted) == want


@pytest.mark.parametrize("desc,field,want", [
    ("בקנייה מעל 75", 0, 75), ("מבצע רגיל", 0, 0), ("מבצע", 150, 150), ("מעל 300 גרם", 0, 0)])
def test_min_spend(desc, field, want):
    assert min_spend(desc, field) == want
