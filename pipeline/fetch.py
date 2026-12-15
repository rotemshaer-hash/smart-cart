"""מוריד מכל רשת: קובץ סניפים, ולכל אזור — מחירים מלאים ומבצעים מלאים של סניף אחד באזור."""
import asyncio, json, os, sys, shutil, traceback, time
sys.path.insert(0, os.path.dirname(__file__))
from il_supermarket_scarper.scrapper_runner import _scrape_one
from il_supermarket_scarper.utils import FileTypesFilters as FT
from il_supermarket_scarper.utils.databases import (
    create_file_output_for_scraper, create_status_database_for_scraper)
from parse import parse_stores, pick_store, store_of

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = os.path.join(ROOT, "dumps")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
ONLY = sys.argv[1:]


async def grab(key, ftype, sub, store_id=None, limit=1, timeout=420):
    out = create_file_output_for_scraper(key, {"output_mode": "disk", "base_storage_path": os.path.join(DUMPS, sub)})
    db = create_status_database_for_scraper(key, {"database_type": "json", "base_path": os.path.join(DUMPS, "status", sub)})
    await asyncio.wait_for(_scrape_one(key, limit=limit, single_pass=True, files_types=[ftype.name],
                                       store_id=store_id, file_output=out, status_database=db), timeout)
    return out.get_storage_path()


def newest(path, word):
    if not os.path.isdir(path):
        return None
    fs = [f for f in os.listdir(path) if word in f.lower() and f.lower().endswith(".xml")]
    fs.sort(key=lambda f: os.path.getmtime(os.path.join(path, f)))
    return os.path.join(path, fs[-1]) if fs else None


async def one(chain, report):
    key = chain["key"]
    r = report[key] = {"name": chain["name"], "regions": {}}
    t = time.time()
    stores = []
    try:
        sf = newest(await grab(key, FT.STORE_FILE, "_stores", timeout=300), "store")
        if sf:
            stores = parse_stores(sf)
        r["stores_found"] = len(stores)
    except Exception as e:
        r["stores_error"] = f"{type(e).__name__}: {e}"[:300]
    picks = {reg["key"]: pick_store(stores, reg, CFG.get("avoid_stores", ""), chain.get("prefer", "")) for reg in CFG["regions"]}
    # אם לא זיהינו אף סניף לפי עיר (למשל העיר כתובה כקוד) — סניף כלשהו לכל האזורים
    fallback = not any(picks.values())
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
            path = await grab(key, FT.PRICE_FULL_FILE, rk, store_id=sid)
            pf = newest(path, "pricefull")
            if not pf:
                rr["note"] = "לא נמצא קובץ מחירים לסניף"; continue
            real = store_of(pf)
            await grab(key, FT.PROMO_FULL_FILE, rk, store_id=real or sid)
            if rk == CFG["regions"][0]["key"]:
                dbg = os.path.join(ROOT, "docs", "debug"); os.makedirs(dbg, exist_ok=True)
                for f, n in ((pf, 15000), (newest(path, "promofull"), 30000)):
                    if f:
                        open(os.path.join(dbg, key + "-" + os.path.basename(f)[:9] + ".xml"), "wb").write(open(f, "rb").read()[:n])
            rr.update(ok=True, price_file=os.path.basename(pf),
                      promo_file=os.path.basename(newest(path, "promofull") or ""))
            done[sid if sid is not None else real] = rk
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


async def main():
    if os.path.isdir(DUMPS):
        shutil.rmtree(DUMPS)
    report = {}
    chains = [c for c in CFG["chains"] if not ONLY or c["key"] in ONLY]
    try:  # תקרה כוללת, כדי שתמיד יישאר זמן לבנות ולשמור את מה שכן הורד
        await asyncio.wait_for(asyncio.gather(*(one(c, report) for c in chains)), 38 * 60)
    except asyncio.TimeoutError:
        report["_note"] = "הגענו לתקרת הזמן הכוללת; נשמר מה שהורד"
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    json.dump(report, open(os.path.join(ROOT, "docs", "fetch-report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    asyncio.run(main())
