"""מוריד מכל רשת: קובץ סניפים, ולכל אזור — מחירים מלאים ומבצעים מלאים של סניף אחד באזור."""
import asyncio, datetime, glob, re, json, os, sys, shutil, traceback, time
sys.path.insert(0, os.path.dirname(__file__))
from il_supermarket_scarper.scrapper_runner import _scrape_one
from il_supermarket_scarper.utils import FileTypesFilters as FT
from il_supermarket_scarper.utils.databases import (
    create_file_output_for_scraper, create_status_database_for_scraper)
from parse import parse_stores, pick_store, pick_stores, store_of, parse_prices, ftime
from il_supermarket_scarper.utils import DumpFolderNames

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = os.path.join(ROOT, "dumps")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
try:
    from zoneinfo import ZoneInfo
    IL_TODAY = datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date()
except Exception:
    IL_TODAY = datetime.date.today()
EXTRA = int(os.environ.get("BRANCHES", 4))  # כמה סניפים לכל רשת בכל אזור
ONLY = [a for a in sys.argv[1:] if not a.startswith("--")] if "--one" not in sys.argv else []


def keeps_old_files(key):
    """רמי לוי, יוחננוף ואושר עד יושבות בשרת (Cerberus) ששומר קבצים של כמה ימים, והראשון ברשימה הוא לרוב הישן"""
    from il_supermarket_scarper.engines.cerberus import Cerberus
    from il_supermarket_scarper.scrappers_factory import ScraperFactory
    return issubclass(ScraperFactory.get(key), Cerberus)


def lists_by_date(key):
    """ספיר, נטו וברקת (Bina): בלי תאריך השרת מחזיר גם קבצים מלפני חודשים, וההורדה שלהם נתקעת עד סוף הזמן"""
    from il_supermarket_scarper.engines.bina import Bina
    from il_supermarket_scarper.scrappers_factory import ScraperFactory
    return issubclass(ScraperFactory.get(key), Bina)


def full_files(path, ftype):
    word = "pricefull" if ftype == FT.PRICE_FULL_FILE else "promofull"
    return {f for f in (os.listdir(path) if os.path.isdir(path) else []) if word in f.lower() and f.lower().endswith(".xml")}


async def grab(key, ftype, sub, store_id=None, limit=1, timeout=420, when_date=None):
    """קובץ מלא מהשרת ששומר כמה ימים: קודם מבקשים את של היום, ואם אין הולכים יום אחורה בכל פעם."""
    if when_date is None and ftype in (FT.PRICE_FULL_FILE, FT.PROMO_FULL_FILE) and keeps_old_files(key):
        t = time.time()
        for back in range(4):
            day = IL_TODAY - datetime.timedelta(days=back)
            want, left = day.strftime("%Y%m%d"), timeout - (time.time() - t)
            if left < 20:
                break
            path = await grab_once(key, ftype, sub, store_id, limit, left, datetime.datetime(day.year, day.month, day.day))
            if any(fdate(f) == want and (not store_id or store_of(f) == int(store_id)) for f in full_files(path, ftype)):
                return path
        timeout = max(60, timeout - (time.time() - t))
    return await grab_once(key, ftype, sub, store_id, limit, timeout, when_date)


async def grab_once(key, ftype, sub, store_id, limit, timeout, when_date):
    out = create_file_output_for_scraper(key, {"output_mode": "disk", "base_storage_path": os.path.join(DUMPS, sub)})
    db = create_status_database_for_scraper(key, {"database_type": "json", "base_path": os.path.join(DUMPS, "status", sub)})
    await asyncio.wait_for(_scrape_one(key, limit=limit, single_pass=True, files_types=[ftype.name],
                                       store_id=store_id, when_date=when_date, file_output=out, status_database=db), timeout)
    return out.get_storage_path()


def fdate(f):
    """התאריך (YYYYMMDD) מתוך שם קובץ מחירים, או "" אם אין"""
    m = re.search(r"-(20\d{6})-?\d{4}", os.path.basename(f))
    return m.group(1) if m else ""


def newest(path, word):
    if not os.path.isdir(path):
        return None
    fs = [f for f in os.listdir(path) if word in f.lower() and f.lower().endswith(".xml")]
    fs.sort(key=lambda f: (ftime(f), os.path.getmtime(os.path.join(path, f))))  # לפי הזמן שבשם הקובץ, לא לפי סדר ההורדה
    return os.path.join(path, fs[-1]) if fs else None


async def one(chain, report):
    key = chain["key"]
    skey = chain.get("scraper", key)  # כמה "רשתות" יכולות לשבת באותו קובץ (למשל נטו חיסכון בתוך סופר ספיר)

    def grab_(ftype, sub, **kw):
        return grab(skey, ftype, sub if skey == key else f"{sub}/{key}", **kw)
    r = report[key] = {"name": chain["name"], "regions": {}}
    t = time.time()
    stores = []
    try:
        sf = newest(await grab_(FT.STORE_FILE, "_stores", timeout=300), "store")
        if sf:
            stores = parse_stores(sf)
            if chain.get("only"):  # רק הסניפים של המותג הזה
                stores = [x for x in stores if re.search(chain["only"], x["name"])]
        r["stores_found"] = len(stores)
        os.makedirs(os.path.join(DUMPS, "_stores"), exist_ok=True)
        json.dump(stores, open(os.path.join(DUMPS, "_stores", key + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        r["stores_error"] = f"{type(e).__name__}: {e}"[:300]
    picks = {reg["key"]: pick_store(stores, reg, CFG.get("avoid_stores", ""), chain.get("prefer", "")) for reg in CFG["regions"]}
    # אם לא זיהינו אף סניף לפי עיר (למשל העיר כתובה כקוד) — סניף כלשהו לכל האזורים
    # regional: רשת שקיימת רק בחלק מהארץ. בלי רשימת סניפים לא מנחשים, אחרת היא תופיע גם בערים שאין לה בהן סניף
    fallback = not any(picks.values()) and not chain.get("regional")
    r["fallback_any_store"] = fallback
    done = {}  # store_id -> region folder שכבר הורד
    for reg in CFG["regions"]:
        rk = reg["key"]
        rr = r["regions"][rk] = {"ok": False}
        s = picks[rk]
        if not s and not fallback:
            rr["note"] = "אין סניף באזור"
            continue
        sid = s["id"] if s else None
        rr["store"] = s
        try:
            if sid in done and sid is not None:
                rr.update(ok=True, same_as=done[sid]); continue
            path = await grab_(FT.PRICE_FULL_FILE, rk, store_id=sid)
            pf = newest(path, "pricefull")
            if not pf:
                rr["note"] = "לא נמצא קובץ מחירים לסניף"; continue
            # בלי סניף מוגדר האתר מחזיר "קובץ כלשהו", ולפעמים זה קובץ ישן של סניף לא פעיל (קרה: קובץ בן חודש).
            # אז מורידים עוד כמה ולוקחים את החדש ביותר לפי התאריך שבשם הקובץ.
            if sid is None and fdate(pf) < time.strftime("%Y%m%d", time.gmtime(time.time() - 2 * 86400)):
                try:
                    await grab_(FT.PRICE_FULL_FILE, rk, limit=40, timeout=600)
                except Exception as e:
                    rr["newer_error"] = f"{type(e).__name__}"[:80]
                allf = [os.path.join(path, f) for f in os.listdir(path) if "pricefull" in f.lower() and f.lower().endswith(".xml")]
                best_f = max(allf, key=fdate)
                for f in allf:
                    if f != best_f:
                        os.remove(f)
                rr["replaced_old_file"] = os.path.basename(pf)
                pf = best_f
            # הקובץ שהתקבל אינו של היום (קרה ברמי לוי ובאושר עד): מבקשים במפורש קובץ של היום, ואם אין, של אתמול.
            # אם גם זה לא קיים, נשארים עם מה שיש. התאריך מוצג באתר.
            for day in (IL_TODAY, IL_TODAY - datetime.timedelta(days=1)):
                want = day.strftime("%Y%m%d")
                if fdate(pf) >= want:
                    break
                try:
                    await grab_(FT.PRICE_FULL_FILE, rk, store_id=sid, limit=None, timeout=400, when_date=datetime.datetime(day.year, day.month, day.day))
                except Exception as e:
                    rr["today_error"] = f"{type(e).__name__}"[:80]  # מה שהספיק לרדת עדיין שמיש
                rr.setdefault("asked", {})[want] = sorted(f for f in os.listdir(path) if "pricefull" in f.lower())[:12]
                got = [os.path.join(path, f) for f in os.listdir(path) if "pricefull" in f.lower() and f.lower().endswith(".xml") and fdate(f) == want]
                if got:
                    got.sort(key=lambda f: (store_of(f) != store_of(pf), os.path.basename(f)))  # קודם אותו סניף
                    rr["replaced_old_file"] = os.path.basename(pf)
                    for f in os.listdir(path):
                        if "pricefull" in f.lower() and os.path.join(path, f) != got[0]:
                            os.remove(os.path.join(path, f))
                    pf = got[0]
                    break
            real = store_of(pf)
            await grab_(FT.PROMO_FULL_FILE, rk, store_id=real or sid)
            if rk == CFG["regions"][0]["key"]:
                dbg = os.path.join(ROOT, "docs", "debug"); os.makedirs(dbg, exist_ok=True)
                for f, n in ((pf, 15000), (newest(path, "promofull"), 250000)):
                    if f:
                        open(os.path.join(dbg, key + "-" + os.path.basename(f)[:9] + ".xml"), "wb").write(open(f, "rb").read()[:n])
            rr.update(ok=True, price_file=os.path.basename(pf),
                      promo_file=os.path.basename(newest(path, "promofull") or ""))
            done[sid if sid is not None else real] = rk
            # סניפים נוספים באזור (ערים אחרות), רק מחירים, כדי להשוות לפי הסניף הקרוב לבית
            if s and not fallback and EXTRA > 1:
                rr["extra"] = []
                for x in pick_stores([y for y in stores if y["id"] != sid], reg, CFG.get("avoid_stores", ""),
                                     chain.get("prefer", ""), EXTRA - 1):
                    try:
                        await grab_(FT.PRICE_FULL_FILE, rk, store_id=x["id"], timeout=240)
                        rr["extra"].append(x)
                    except Exception as e:
                        rr.setdefault("extra_errors", []).append(f"{x['id']}: {type(e).__name__}"[:120])
                        if isinstance(e, asyncio.TimeoutError):
                            break
            if fallback:  # סניף כלשהו: אותו קובץ לכל האזורים
                for other in CFG["regions"][1:]:
                    r["regions"][other["key"]] = {"ok": True, "same_as": rk, "store": None}
                break
        except Exception as e:
            rr["error"] = f"{type(e).__name__}: {e}"[:300]
            rr["trace"] = traceback.format_exc()[-1200:]
            if isinstance(e, asyncio.TimeoutError):  # שרת תקוע — לא מבזבזים זמן על שאר האזורים
                r["gave_up"] = f"timeout in {rk}"
                break
    r["seconds"] = round(time.time() - t)
    print(json.dumps({key: {k: v for k, v in r.items() if k != "regions"}}, ensure_ascii=False), flush=True)


def chain_cfg(key):
    return next(c for c in CFG["chains"] if c["key"] == key)


def all_dir(key):
    sk = chain_cfg(key).get("scraper", key)
    return os.path.join(DUMPS, "_all" if sk == key else f"_all/{key}", DumpFolderNames[sk].value)


def compact_all(key):
    """dumps/_all/<רשת>/*.xml -> dumps/_br/KEY/<סניף>.json: {קוד: [מחיר, שקיל, פנימי, שם (רק לשקיל/פנימי)]}"""
    src = all_dir(key)
    dst = os.path.join(DUMPS, "_br", key)
    os.makedirs(dst, exist_ok=True)
    fs = sorted(glob.glob(os.path.join(src, "*.xml")), key=lambda f: (ftime(f), os.path.getmtime(f)))  # החדש אחרון וגובר
    n = 0
    for f in fs:
        sid = store_of(f)
        if sid is None or "pricefull" not in os.path.basename(f).lower():
            continue
        try:
            pr = parse_prices(f)
        except Exception:
            continue
        if not pr:
            continue
        out = {c: [v["price"], int(v["weighted"]), int(v["internal"]), v["name"] if (v["weighted"] or v["internal"]) else ""]
               for c, v in pr.items()}
        json.dump(out, open(os.path.join(dst, f"{sid}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        n += 1
    shutil.rmtree(src, ignore_errors=True)
    return len(os.listdir(dst))


def run_one(key):
    """רץ בתהליך נפרד: רשת אחת, כותב דוח לקובץ."""
    chain = next(c for c in CFG["chains"] if c["key"] == key)
    report = {}
    t = time.time()
    asyncio.run(one(chain, report))
    os.makedirs(os.path.join(DUMPS, "_reports"), exist_ok=True)
    rp = os.path.join(DUMPS, "_reports", key + ".json")
    json.dump(report[key], open(rp, "w", encoding="utf-8"), ensure_ascii=False)
    # שלב 2: כל הסניפים, בזמן שנשאר (אם התהליך נהרג באמצע, main() דוחס את מה שירד)
    r = report[key]
    if os.environ.get("ALL_BRANCHES", "1") != "0":
        left = t + int(os.environ.get("CHAIN_LIMIT_SEC", 15 * 60)) - 150 - time.time()
        if left > 60:
            try:
                sk = chain.get("scraper", key)
                # התאריך של הקובץ הראשי: אם הרשת כבר פרסמה היום לוקחים את של היום, אחרת את של אתמול
                day = None
                if lists_by_date(sk):
                    ds = [fdate(x.get("price_file") or "") for x in r["regions"].values()]
                    d = max(max(ds, default=""), (IL_TODAY - datetime.timedelta(days=1)).strftime("%Y%m%d"))
                    day = datetime.datetime.strptime(d, "%Y%m%d")
                asyncio.run(grab(sk, FT.PRICE_FULL_FILE, "_all" if sk == key else f"_all/{key}", limit=None, timeout=left, when_date=day))
            except Exception as e:
                r["all_error"] = f"{type(e).__name__}: {e}"[:200]
            r["all_branches"] = compact_all(key)
            json.dump(r, open(rp, "w", encoding="utf-8"), ensure_ascii=False)


def main():
    """כל רשת בתהליך נפרד עם תקרת זמן. הספרייה עושה לפעמים קריאות רשת חוסמות,
    ולכן רק הריגת תהליך מבטיחה ששרת תקוע לא יתקע את הכל."""
    import subprocess, signal
    if "--israel" in sys.argv:
        # ויקטורי, קרפור ומחסני השוק עוד לא מפרסמים את קובץ המחירים המלא אחרי חצות,
        # ולכן בשרת בישראל מחכים עד 03:00 UTC (05:00 שעון ישראל) לפני ההורדה.
        g = time.gmtime()
        wait = (3 * 3600) - (g.tm_hour * 3600 + g.tm_min * 60 + g.tm_sec)
        if 0 < wait < 4 * 3600:
            print(f"waiting {wait}s until 03:00 UTC", flush=True)
            time.sleep(wait)
    if os.path.isdir(DUMPS):
        shutil.rmtree(DUMPS)
    t0 = time.time()
    limit = int(os.environ.get("CHAIN_LIMIT_SEC", 15 * 60))
    # רשתות שחוסמות גישה מחוץ לישראל רצות בשרת בישראל (--israel), והשאר ב-GitHub
    il = "--israel" in sys.argv
    # backup: רשתות שרצות ב-GitHub, אבל השרת בישראל מוריד גם אותן, למקרה שהאתר שלהן חוסם או נופל מחו"ל
    chains = [c for c in CFG["chains"] if (not ONLY or c["key"] in ONLY)
              and (bool(c.get("israel")) == il or (il and c.get("backup")))]
    par = int(os.environ.get("MAX_PAR", 99))  # בשרת קטן: אחת-אחת
    logs = os.path.join(ROOT, "docs", "debug", "logs")
    os.makedirs(logs, exist_ok=True)
    def spawn(c):
        return (subprocess.Popen([sys.executable, os.path.abspath(__file__), "--one", c["key"]],
                                 start_new_session=True,
                                 stdout=open(os.path.join(logs, c["key"] + ".full.log"), "w"),
                                 stderr=subprocess.STDOUT), time.time())
    waiting = list(chains)
    procs = {}
    report = {}
    while procs or waiting:
        while waiting and len(procs) < par:
            c = waiting.pop(0)
            procs[c["key"]] = spawn(c)
        for key, (pr, start) in list(procs.items()):
            if pr.poll() is not None:
                del procs[key]
            elif time.time() - start > limit:
                os.killpg(pr.pid, signal.SIGKILL)
                pr.wait()
                del procs[key]
                report[key] = {"gave_up": f"עבר הזמן המוקצב ({limit} שניות), דילגנו"}
                print(key, "killed after timeout", flush=True)
        time.sleep(2)
    def write_report():
        for c in chains:
            f = os.path.join(DUMPS, "_reports", c["key"] + ".json")
            if os.path.exists(f):
                report[c["key"]] = json.load(open(f, encoding="utf-8"))
            report.setdefault(c["key"], {"error": "התהליך נכשל"})
            report[c["key"]]["name"] = c["name"]
        os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
        out = os.path.join(DUMPS, "israel-report.json") if il else os.path.join(ROOT, "docs", "fetch-report.json")
        json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_report()  # קודם הדוח, כדי שגם אם הדחיסה תיעצר באמצע יהיה דוח עדכני
    stop = t0 + int(os.environ.get("TOTAL_LIMIT_SEC", 10 ** 9))
    for c in chains:  # רשת שנהרגה באמצע הורדת כל הסניפים: דוחסים את מה שהספיק לרדת
        if os.path.isdir(all_dir(c["key"])):
            if time.time() > stop:
                print(c["key"], "skip compaction, out of time", flush=True)
                continue
            compact_all(c["key"])
    write_report()
    # שומרים רק שורות אזהרה/שגיאה מכל יומן, כדי שיהיה אפשר לאבחן תקלות
    for c in chains:
        full = os.path.join(logs, c["key"] + ".full.log")
        if os.path.exists(full):
            lines = [l for l in open(full, errors="ignore") if any(w in l for w in ("WARNING", "ERROR", "Error", "Traceback", "Exception"))]
            open(os.path.join(logs, c["key"] + ".txt"), "w").write("".join(lines[-80:]))
            os.remove(full)
    if il:
        probe()
        publish_israel()


WWW = "/opt/smart-cart-www"
PORT = 8080


def probe():
    """בדיקה קטנה מהשרת בישראל, למה ויקטורי וקרפור ריקות: מה האתרים שלהן מחזירים בפועל.
    נשמר ב-docs/debug/probe.txt (נכנס לחבילה שה-Action מוריד)."""
    import urllib.request
    out = []
    for url in ["https://laibcatalog.co.il/webapi/api/getbranches?edi=7290696200003",
                "https://laibcatalog.co.il/webapi/api/getbranches?edi=7290058103393",
                "https://laibcatalog.co.il/webapi/api/getbranches?edi=7290661400001",
                "https://laibcatalog.co.il/webapi/api/getfiles?edi=7290696200003",
                "https://prices.carrefour.co.il/"]:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40) as r:
                body = r.read(6000).decode("utf-8", "replace")
                out.append(f"== {url}\n{r.status}\n{body}")
        except Exception as e:
            out.append(f"== {url}\nERROR {e}")
    os.makedirs(os.path.join(ROOT, "docs", "debug"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "debug", "probe.txt"), "w", encoding="utf-8").write("\n\n".join(out))


def publish_israel():
    """בשרת בישראל: מגיש את התוצאות בכתובת http://<השרת>:8080/il.tgz, וה-GitHub Action מוריד משם.
    כך לא צריך שום מפתח בשרת. אלה מחירים ציבוריים, אין כאן שום סוד."""
    import tarfile, subprocess, shutil as sh
    os.makedirs(WWW, exist_ok=True)
    tmp = os.path.join(WWW, "il.tgz.part")
    with tarfile.open(tmp, "w:gz") as t:
        def skip(ti):
            parts = ti.name.split("/")
            return None if len(parts) > 1 and parts[0] == "dumps" and parts[1] in ("status", "_all") else ti
        for d in ("dumps", os.path.join("docs", "debug")):
            if os.path.exists(os.path.join(ROOT, d)):
                t.add(os.path.join(ROOT, d), arcname=d, filter=skip)
    os.replace(tmp, os.path.join(WWW, "il.tgz"))
    rp = os.path.join(DUMPS, "israel-report.json")
    if os.path.exists(rp):
        sh.copy(rp, os.path.join(WWW, "israel-report.json"))
    open(os.path.join(WWW, "stamp.txt"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "\n")
    # פותחים את הפורט בחומת האש של השרת, ומפעילים שרת קבצים קטן (פעם אחת, נשאר עד הפעלה מחדש)
    subprocess.run("command -v firewall-cmd >/dev/null && firewall-cmd -q --add-port=%d/tcp && firewall-cmd -q --permanent --add-port=%d/tcp" % (PORT, PORT), shell=True)
    if subprocess.run(["systemctl", "is-active", "--quiet", "il-www"]).returncode != 0:
        r = subprocess.run(["systemd-run", "--unit=il-www", sys.executable, "-m", "http.server", str(PORT), "--directory", WWW])
        if r.returncode != 0:
            subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--directory", WWW], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("published to", WWW, flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--one":
        run_one(sys.argv[2])
    else:
        main()
