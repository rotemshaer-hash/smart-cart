"""מוריד מכל רשת: קובץ סניפים, קובץ מחירים מלא וקובץ מבצעים מלא של סניף אחד.
הסניף נבחר לפי העיר שב-config.json (או לפי stores ידני), אחרת הסניף הראשון שנמצא."""
import asyncio, json, os, sys, shutil, traceback, time
sys.path.insert(0, os.path.dirname(__file__))
from il_supermarket_scarper.scrapper_runner import _scrape_one
from il_supermarket_scarper.utils import FileTypesFilters
from il_supermarket_scarper.utils.databases import (
    create_file_output_for_scraper, create_status_database_for_scraper)
from parse import parse_stores, pick_store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMPS = os.path.join(ROOT, "dumps")
CFG = json.load(open(os.path.join(ROOT, "pipeline", "config.json"), encoding="utf-8"))
ONLY = sys.argv[1:]


def files_in(key):
    out = create_file_output_for_scraper(key, {"output_mode": "disk", "base_storage_path": DUMPS})
    return out, out.get_storage_path()


async def grab(key, ftype, store_id=None, limit=1, timeout=900):
    out, path = files_in(key)
    db = create_status_database_for_scraper(key, {"database_type": "json", "base_path": os.path.join(DUMPS, "status")})
    await asyncio.wait_for(_scrape_one(key, limit=limit, single_pass=True, files_types=[ftype.name],
                      store_id=store_id, file_output=out, status_database=db), timeout)
    return path


def newest(path, word):
    if not os.path.isdir(path):
        return None
    fs = [f for f in os.listdir(path) if word in f.lower() and f.lower().endswith(".xml")]
    fs.sort(key=lambda f: os.path.getmtime(os.path.join(path, f)))
    return os.path.join(path, fs[-1]) if fs else None


async def one(chain, report):
    key = chain["key"]
    r = report[key] = {"name": chain["name"], "ok": False, "steps": []}
    t = time.time()
    store = CFG.get("stores", {}).get(key)
    try:
        if not store and CFG.get("city"):
            path = await grab(key, FileTypesFilters.STORE_FILE, limit=1, timeout=300)
            sf = newest(path, "store")
            r["steps"].append(f"stores file: {bool(sf)}")
            if sf:
                stores = parse_stores(sf)
                r["stores_found"] = len(stores)
                s = pick_store(stores, CFG["city"])
                if s:
                    store = s["id"]
                    r["store_pick"] = s
        path = await grab(key, FileTypesFilters.PRICE_FULL_FILE, store_id=store)
        pf = newest(path, "pricefull")
        r["steps"].append(f"pricefull: {os.path.basename(pf) if pf else None}")
        if not pf and store:  # הסניף שנבחר לא נמצא? ננסה כל סניף
            path = await grab(key, FileTypesFilters.PRICE_FULL_FILE)
            pf = newest(path, "pricefull")
            r["steps"].append(f"pricefull any store: {os.path.basename(pf) if pf else None}")
        if pf:
            from parse import store_of
            sid = store_of(pf)
            await grab(key, FileTypesFilters.PROMO_FULL_FILE, store_id=sid or store)
            mf = newest(path, "promofull")
            r["steps"].append(f"promofull: {os.path.basename(mf) if mf else None}")
            r["ok"] = True
    except Exception as e:
        r["error"] = f"{type(e).__name__}: {e}"
        r["trace"] = traceback.format_exc()[-1500:]
    r["seconds"] = round(time.time() - t)
    print(json.dumps({key: r}, ensure_ascii=False)[:600], flush=True)


async def main():
    if os.path.isdir(DUMPS):
        shutil.rmtree(DUMPS)
    report = {}
    chains = [c for c in CFG["chains"] if not ONLY or c["key"] in ONLY]
    await asyncio.gather(*(one(c, report) for c in chains))
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    json.dump(report, open(os.path.join(ROOT, "docs", "fetch-report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    asyncio.run(main())
