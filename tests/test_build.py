"""בונה את כל האתר מקבצי מחירים קטנים שהמצאנו: שתי רשתות, סניף נוסף, ומבצעים מכל סוג."""
import datetime, io, json, os, tarfile
import build
from categories import classify, DEPTS

T = build.TODAY
OLD = (datetime.date.fromisoformat(T) - datetime.timedelta(days=9)).isoformat()
NEXT = (datetime.date.fromisoformat(T) + datetime.timedelta(days=9)).isoformat()
STAMP = T.replace("-", "") + "-030000"


def item(code, name, price, weighted=0, typ=1, unit="יחידה"):
    return (f"<Item><ItemCode>{code}</ItemCode><ItemName>{name}</ItemName><ItemPrice>{price}</ItemPrice>"
            f"<bIsWeighted>{weighted}</bIsWeighted><ItemType>{typ}</ItemType><UnitQty>{unit}</UnitQty></Item>")


def promo(code, desc, price, qty=1, end=NEXT, least=0, club=0):
    return (f"<Promotion><PromotionId>1</PromotionId><PromotionDescription>{desc}</PromotionDescription><PromotionStartDate>{OLD}</PromotionStartDate>"
            f"<PromotionEndDate>{end}</PromotionEndDate><MinQty>{qty}</MinQty><DiscountedPrice>{price}</DiscountedPrice>"
            f"<MinPurchaseAmnt>{least}</MinPurchaseAmnt><Clubs><ClubId>{club}</ClubId></Clubs>"
            f"<PromotionItems><Item><ItemCode>{code}</ItemCode></Item></PromotionItems></Promotion>")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


MILK, RICE, PASTA = "7290004131074", "7290000000001", "7290111111111"


def site(tmp_path, monkeypatch):
    cfg = {**build.CFG, "regions": build.CFG["regions"][:1], "chains": [c for c in build.CFG["chains"] if c["key"] in ("SHUFERSAL", "RAMI_LEVY")]}
    monkeypatch.setattr(build, "ROOT", str(tmp_path)); monkeypatch.setattr(build, "CFG", cfg)
    os.makedirs(tmp_path / "docs")
    base = [item(MILK, "חלב תנובה 3% 1 ליטר", 7), item(PASTA, "פסטה פנה 500 גרם", 6), item("7290222222222", "דמי משלוח", 30),
            item("7290333333333", "אורז בסמטי 1 קג", 10), item("7290000000008", "חלה מתוקה", 9)]
    for i, k in enumerate(("SHUFERSAL", "RAMI_LEVY")):
        d = tmp_path / "dumps" / "center" / k
        veg = item(100 + i, "עגבניה", 5 + i, 1, 0, "קג") + item(200 + i, "מלפפון", 6 + i, 1, 0, "קג")
        write(str(d / f"PriceFull729000000000{i}-001-00{i + 1}-{STAMP}.xml"), f"<Root><Items>{''.join(base)}{veg}</Items></Root>")
        write(str(d / f"PromoFull729000000000{i}-001-00{i + 1}-{STAMP}.xml"), "<Root><Promotions>" + promo(MILK, "2 ב-12", 12, 2)
              + promo(PASTA, "מבצע בקנייה מעל 75", 3, least=75) + promo("7290333333333", "נגמר", 5, end=OLD) + "</Promotions></Root>")
        write(str(tmp_path / "dumps" / "_stores" / f"{k}.json"), json.dumps([{"id": i + 1, "name": "א", "city": "תל אביב", "address": ""}, {"id": 50, "name": "ב", "city": "תל אביב", "address": ""}]))
        # בסניף 50 העגבנייה נושאת קוד אחר: צריך למצוא אותה לפי השם
        write(str(tmp_path / "dumps" / "_br" / k / "50.json"), json.dumps({MILK: [7.5, 0, 0, ""], "999": [5.5, 1, 1, "עגבניה"], "998": [5.2, 1, 1, "עגבניה מיובשת"]}))
    build.main()
    return tmp_path / "docs"


def test_full_build(tmp_path, monkeypatch):
    docs = site(tmp_path, monkeypatch)
    d = json.load(open(docs / "data-center.json", encoding="utf-8"))
    by = {p[0]: p for p in d["p"]}
    assert d["today"] == T and all(c["ok"] for c in d["chains"])
    assert by[MILK][4] == [7, 7]
    assert by[MILK][5][0][0][:3] == [2, 6, 0]                       # "2 ב-12": 6 ליחידה, לכולם
    x = by[PASTA][5][0][0]
    assert x[2] == 2 and x[7] == 75 and x[1] == 3                    # תקף רק בקנייה מעל 75, ולא מסומן כמועדון
    assert not any(by["7290333333333"][5])                           # מבצע שנגמר לא נכנס
    assert not any("משלוח" in p[1] for p in d["p"])
    tomato = next(p for p in d["p"] if p[0].startswith("g:") and "עגבני" in p[1])
    assert tomato[4] == [5, 6]
    b = json.load(open(docs / "br" / "SHUFERSAL" / "50.json", encoding="utf-8"))
    row = str(d["p"].index(tomato))
    assert b["d"][row] == 5.5 and b["d"][str(d["p"].index(by[MILK]))] == 7.5


def test_shared_barcodes_are_not_one_product():
    from parse import shared_code
    assert shared_code("7290000000008") and not shared_code(MILK)


def test_categories():
    dep = lambda n: DEPTS[classify(n)[0]][0]
    assert dep("עגבניה") == dep("אפרסק") == dep("תות שדה 250 גרם") == "ירקות ופירות"
    for n in ("חמצוצים בטעם תות 100 גרם", "מונסטר מנגו 500 מ\"ל", "קרפלך תפו\"א ובצל", "צבע שיער קולסטון חציל"):
        assert dep(n) != "ירקות ופירות", n


def test_israel_package_cannot_overwrite_code():
    src = open(os.path.join(os.path.dirname(build.__file__), "merge_israel.py"), encoding="utf-8").read()
    ns = {}
    exec(src[src.index("def safe(m):"):src.index("def mine(name):")], ns)
    m = lambda n, t=tarfile.REGTYPE: (lambda x: (setattr(x, "type", t), x)[1])(tarfile.TarInfo(n))
    ok = ns["safe"]
    assert ok(m("dumps/center/X/PriceFull.xml")) and ok(m("./dumps/israel-report.json"))
    for bad in ("pipeline/build.py", "dumps/../pipeline/a.json", "/etc/a.xml", "dumps/a.sh", "docs/index.html"):
        assert not ok(m(bad)), bad
    assert not ok(m("dumps/a.xml", tarfile.SYMTYPE))


def test_failed_chain_gets_its_branch_list_back(tmp_path, monkeypatch):
    """רשת שלא ירדה משאירה רשימת סניפים ריקה: מחזירים את הרשימה והסניפים מהפעם האחרונה"""
    import keep
    monkeypatch.setattr(keep, "DUMPS", str(tmp_path / "dumps")); monkeypatch.setattr(keep, "KEEP", str(tmp_path / "keep"))
    monkeypatch.setattr(keep, "CFG", {**keep.CFG, "regions": keep.CFG["regions"][:1]}); monkeypatch.setattr(keep, "DumpFolderNames", None)
    c = {"key": "BAREKET"}; name = f"PriceFull7290000000009-001-001-{STAMP}.xml"
    price = tmp_path / "dumps" / "center" / "BAREKET" / name; st = tmp_path / "dumps" / "_stores" / "BAREKET.json"
    write(str(price), "<Root><Items>" + item(MILK, "חלב", 7) + "</Items></Root>")
    write(str(st), '[{"id": 1}, {"id": 2}]'); write(str(tmp_path / "dumps" / "_br" / "BAREKET" / "2.json"), "{}")
    keep.one(c, {"BAREKET": {"regions": {"center": {"ok": True}}}})
    import shutil
    for _ in range(2):   # גם אם נכשלה פעמיים ברצף
        shutil.rmtree(tmp_path / "dumps"); write(str(st), "[]")
        keep.one(c, {"BAREKET": {"regions": {}}})
        assert price.exists() and len(json.load(open(st))) == 2 and (tmp_path / "dumps" / "_br" / "BAREKET" / "2.json").exists()
