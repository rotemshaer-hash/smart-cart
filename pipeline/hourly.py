"""עדכון מחירים כל שעה.
לפי החוק, כל רשת מפרסמת במהלך היום קבצי עדכון (Price) עם המחירים שהשתנו, עד שעה אחרי השינוי.
כאן מורידים רק את קבצי העדכון של הסניפים שבאתר, ומעדכנים רק את המחירים שהשתנו בקבצי data-*.json.
המחירון המלא של הבוקר (PriceFull) נשאר הבסיס; עדכון ישן מהמחירון לא נכנס.

python pipeline/hourly.py            ב-GitHub: מוריד את הרשתות שעובדות מכאן, מוסיף את מה שהשרת בישראל הכין, ומעדכן
python pipeline/hourly.py --box      בשרת בישראל: מוריד את קבצי העדכון של הרשתות שלו ומגיש אותם ב-upd.tgz
python pipeline/hourly.py --grab KEY SID...   תהליך פנימי: רשת אחת (כדי שאפשר יהיה להרוג אותו אם הוא נתקע)
"""
import asyncio, glob, json, os, re, subprocess, sys, tarfile, time, datetime
sys.path.insert(0, os.path.dirname(__file__))
from parse import parse_prices, store_of

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = os.path.join(ROOT, "dumps")
UPD = os.path.join(DUMPS, "upd")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
WWW = "/opt/smart-cart-www"
GRAB_SEC = int(os.environ.get("GRAB_SEC", 240))


def ftime(name):
    """'...-20261220-1400.xml' / '...-202612201400.xml' -> '202612201400' (שעון ישראל, כמו בשם הקובץ)"""
    m = re.search(r"(20\d{6})-?(\d{4})", os.path.basename(name or ""))
    return m.group(1) + m.group(2) if m else ""


def cfg(key):
    return next((c for c in CFG["chains"] if c["key"] == key), None)


def grab(key, sids):
    """מוריד את קבצי העדכון של היום לסניפים של רשת אחת אל dumps/upd/KEY/"""
    from il_supermarket_scarper.scrapper_runner import _scrape_one
    from il_supermarket_scarper.utils import FileTypesFilters as FT
    from il_supermarket_scarper.utils.databases import create_file_output_for_scraper, create_status_database_for_scraper
    skey = (cfg(key) or {}).get("scraper", key)
    # רק קבצים של היום (לפי שעון ישראל). בלי תקרה על מספר הקבצים: בספרייה התקרה נחתכת לפני סינון התאריך,
    # ואז באתרים שמציגים קודם קבצים ישנים היינו מקבלים קבצים של אתמול במקום של היום.
    from zoneinfo import ZoneInfo
    il_now = datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))
    today = datetime.datetime(il_now.year, il_now.month, il_now.day)
    for sid in sids:
        sub = os.path.join("upd", key, str(sid))
        out = create_file_output_for_scraper(skey, {"output_mode": "disk", "base_storage_path": os.path.join(DUMPS, sub)})
        db = create_status_database_for_scraper(skey, {"database_type": "json", "base_path": os.path.join(DUMPS, "status", sub)})
        try:
            asyncio.run(asyncio.wait_for(_scrape_one(skey, limit=None, single_pass=True, files_types=[FT.PRICE_FILE.name], store_id=int(sid),
                                                     when_date=today, file_output=out, status_database=db), GRAB_SEC - 20))
            print(key, sid, "ok", flush=True)
        except Exception as e:
            print(key, sid, "error", type(e).__name__, str(e)[:150], flush=True)


def run_grabs(todo):
    """todo: {KEY: {sid,...}} — כל רשת בתהליך נפרד עם תקרת זמן"""
    procs = []
    for key, sids in todo.items():
        if not sids:
            continue
        cmd = [sys.executable, os.path.abspath(__file__), "--grab", key, *map(str, sorted(sids))]
        procs.append((key, subprocess.Popen(cmd), time.time() + GRAB_SEC * len(sids) + 30))
        while len([p for _, p, _ in procs if p.poll() is None]) >= 3:
            time.sleep(2)
            kill_late(procs)
    while any(p.poll() is None for _, p, _ in procs):
        time.sleep(2)
        kill_late(procs)


def kill_late(procs):
    for key, p, dl in procs:
        if p.poll() is None and time.time() > dl:
            print(key, "timeout, killed", flush=True)
            p.kill()


def files_for(key, sid):
    """כל קבצי העדכון (לא המלאים) של הסניף, מהישן לחדש"""
    fs = [f for f in glob.glob(os.path.join(DUMPS, "upd*", "**", "*.xml"), recursive=True)
          if f"{os.sep}{key}{os.sep}" in f and "pricefull" not in os.path.basename(f).lower()
          and "price" in os.path.basename(f).lower() and store_of(f) == sid and ftime(f)]
    return sorted(set(fs), key=lambda f: (ftime(f), f))


def data_files():
    return sorted(glob.glob(os.path.join(ROOT, "docs", "data-*.json")))


def stores_needed(skip_box):
    """{KEY: {sid}} מתוך האתר: הסניף הראשי של כל רשת שעובדת, בכל אזור"""
    rep = json.load(open(os.path.join(ROOT, "docs", "fetch-report.json"), encoding="utf-8"))
    todo = {}
    for fn in data_files():
        for c in json.load(open(fn, encoding="utf-8"))["chains"]:
            if not c.get("ok"):
                continue
            box = rep.get(c["k"], {}).get("from") == "israel-box"
            if box == skip_box:
                sid = c.get("storeId") or store_of(c.get("file") or "")
                if sid is not None:
                    todo.setdefault(c["k"], set()).add(int(sid))
    return todo


def apply():
    """לא נוגעים בקבצי data-*.json הגדולים. השינויים נכתבים לקובץ קטן docs/upd-<אזור>.json:
    {"t": זמן, "c": {KEY: {"base": המחירון המלא, "upd": קובץ העדכון האחרון, "chg": כמה השתנו, "p": {ברקוד: מחיר}}}}
    האפליקציה מחילה אותו רק אם "base" הוא בדיוק המחירון שבאתר (אחרי מחירון חדש בבוקר, העדכונים הישנים נזרקים)."""
    total = 0
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    for fn in data_files():
        d = json.load(open(fn, encoding="utf-8"))
        uf = fn.replace("data-", "upd-")
        u = json.load(open(uf, encoding="utf-8")) if os.path.exists(uf) else {}
        old = u.get("c", {})
        cs = {}
        ix = {p[0]: p for p in d["p"] if not p[0].startswith("g:")}
        for i, c in enumerate(d["chains"]):
            if not c.get("ok") or not c.get("file"):
                continue
            e = old.get(c["k"]) if old.get(c["k"], {}).get("base") == c["file"] else None
            e = e or {"base": c["file"], "upd": "", "chg": 0, "p": {}}
            sid = c.get("storeId") or store_of(c["file"])
            if sid is not None:
                base = max(ftime(c["file"]), ftime(e["upd"]))
                for f in files_for(c["k"], int(sid)):
                    t = ftime(f)
                    if t <= base or t[:8] != ftime(c["file"])[:8]:
                        continue  # רק עדכונים של היום, אחרי המחירון המלא ואחרי מה שכבר נקלט
                    try:
                        pr = parse_prices(f)
                    except Exception as ex:
                        print("parse error", f, ex)
                        continue
                    n = 0
                    for code, v in pr.items():
                        p = ix.get(code)
                        if p is None or not v["price"]:
                            continue
                        cur = e["p"].get(code, p[4][i])
                        if abs((cur or 0) - v["price"]) > 0.001:
                            n += 1
                        if abs((p[4][i] or 0) - v["price"]) > 0.001:
                            e["p"][code] = v["price"]
                        else:
                            e["p"].pop(code, None)  # חזר למחיר של הבוקר
                    e["upd"] = os.path.basename(f)
                    e["chg"] += n
                    base = t
                    total += n
                    print(os.path.basename(fn), c["n"], os.path.basename(f), "changes:", n, flush=True)
            if e["upd"]:
                cs[c["k"]] = e
        if cs or os.path.exists(uf):
            new = {"t": now if cs != old else u.get("t", now), "c": cs}
            if new != u:
                json.dump(new, open(uf, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("total price changes:", total)


def box():
    """בשרת בישראל: קבצי העדכון של הרשתות שהשרת מוריד, לפי הסניפים של הבוקר"""
    rp = os.path.join(DUMPS, "israel-report.json")
    if not os.path.exists(rp):
        sys.exit("no israel-report.json yet")
    rep = json.load(open(rp, encoding="utf-8"))
    todo = {}
    for key, r in rep.items():
        for rr in r.get("regions", {}).values():
            if not rr.get("ok"):
                continue
            st = rr.get("store") or {}
            sid = st.get("id") if isinstance(st, dict) else None
            if sid is None:
                sid = store_of(rr.get("price_file") or "")
            if sid is not None:
                todo.setdefault(key, set()).add(int(sid))
    import shutil
    shutil.rmtree(UPD, ignore_errors=True)
    shutil.rmtree(os.path.join(DUMPS, "status", "upd"), ignore_errors=True)
    run_grabs(todo)
    os.makedirs(WWW, exist_ok=True)
    tmp = os.path.join(WWW, "upd.tgz.part")
    with tarfile.open(tmp, "w:gz") as t:
        for f in glob.glob(os.path.join(UPD, "**", "*.xml"), recursive=True):
            t.add(f, arcname=os.path.relpath(f, DUMPS).replace("upd", "upd_box", 1))
    os.replace(tmp, os.path.join(WWW, "upd.tgz"))
    open(os.path.join(WWW, "upd-stamp.txt"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
    print("box: published upd.tgz", {k: sorted(v) for k, v in todo.items()})


def from_box(url):
    """מוסיף את קבצי העדכון שהשרת בישראל הכין (אם הם מהשעתיים האחרונות)"""
    import urllib.request
    try:
        st = urllib.request.urlopen(url + "/upd-stamp.txt", timeout=30).read().decode().strip()
        age = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(st.replace("Z", "+00:00"))
        if age.total_seconds() > 2.5 * 3600:
            print("box updates are old:", st)
            return
        raw = urllib.request.urlopen(url + "/upd.tgz", timeout=120).read()
        tmp = os.path.join(DUMPS, "upd_box.tgz")
        os.makedirs(DUMPS, exist_ok=True)
        open(tmp, "wb").write(raw)
        with tarfile.open(tmp) as t:
            t.extractall(DUMPS, members=[m for m in t.getmembers() if m.name.startswith("upd_box/") and ".." not in m.name and m.isfile()], filter="data")
        print("box updates from", st)
    except Exception as e:
        print("no box updates:", type(e).__name__, e)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--grab"]:
        grab(a[1], a[2:])
    elif a[:1] == ["--box"]:
        box()
    else:
        import shutil
        shutil.rmtree(UPD, ignore_errors=True)
        shutil.rmtree(os.path.join(DUMPS, "upd_box"), ignore_errors=True)
        run_grabs(stores_needed(skip_box=False))
        if os.environ.get("IL_URL"):
            from_box(os.environ["IL_URL"])
        apply()
