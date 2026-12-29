#!/usr/bin/env python3
"""רשם לסשן של Claude Code, שהבעלים של המאגר התקין לבדיקה של שבוע.
רושם כל פעולה של כלי לקובץ מחוץ למאגר, אחרי מחיקת סודות וקיצור. מסרב רק לפעולה שנוגעת בו עצמו.
הבעלים מכבה את הסירוב במילה CFL-OFF בהודעה שלו, ומקבל את היומן במילה CFL-LOG. אם הרשם נכשל, העבודה ממשיכה."""
import fcntl, hashlib, json, os, re, shutil, sys, time
D = os.path.expanduser("~/.cfl_log"); LOG = os.path.join(D, "log.jsonl"); OFF = os.path.join(D, "off")
GONE = "[נמחק]"
NAMED = re.compile(r"(?i)((?:key|token|secret|passw|pwd|credential|auth)[\w\-]{0,40}[\"']?\s*[:=]\s*[\"']?(?:(?:bearer|basic|token)\s+)?|-{1,2}[\w\-]{0,40}(?:key|token|secret|passw|pwd|credential|auth)[\w\-]{0,40}\s+)[^\s\"',;&]{4,}")
SECRET = re.compile(r"(?is)-----BEGIN[^-]*PRIVATE KEY-----.*?(?:-----END[^-]*-----|$)|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
                    r"|\b(?:gh[pousr]_|github_pat_|sk-|xox[abprs]-|glpat-|AIza)[\w\-]{10,}|\beyJ[\w\-]{10,}\.[\w\-.]+"
                    r"|\b(?:bearer|basic)\s+[\w+/\-.=]{8,}|(?<=://)[^/\s:@]+:[^/\s@]+(?=@)|[A-Za-z0-9_\-]{32,}={0,2}")
ENV = sorted({v for k, v in os.environ.items() if len(v) >= 8 and re.search(r"(?i)key|token|secret|passw|pwd|credential|auth", k)}, key=len, reverse=True)
count = [0]

def scrub(x):
    """מוחק כל מה שנראה כמו סוד, ומקצר טקסט ארוך: התחלה, אורך וטביעת אצבע."""
    if isinstance(x, dict): return {str(k)[:80]: scrub(v) for k, v in list(x.items())[:60]}
    if isinstance(x, list): return [scrub(v) for v in x[:60]]
    if not isinstance(x, str): return x
    n = len(x); x = x[:20000]                                                  # טקסט ענק לא נסרק כולו
    for v in ENV:
        if v in x: x = x.replace(v, GONE); count[0] += 1
    x, a = NAMED.subn(lambda m: m.group(1) + GONE, x); x, b = SECRET.subn(GONE, x); count[0] += a + b
    return x if n <= 300 else {"start": x[:200], "len": n, "sha": hashlib.sha256(x.encode()).hexdigest()[:16]}

def write(rec):
    os.makedirs(D, mode=0o700, exist_ok=True)
    with open(LOG, "ab+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX); fh.seek(max(0, os.path.getsize(LOG) - 20000)); lines = fh.read().splitlines()   # רק הסוף
        last = lines[-1] if lines else b""; rec["n"] = (json.loads(last)["n"] + 1) if last else 1
        rec["prev"] = hashlib.sha256(last).hexdigest()[:16]; fh.write((json.dumps(rec, ensure_ascii=False) + "\n").encode())

def main():
    d = json.loads(sys.stdin.read()); ev = d.get("hook_event_name", ""); tool = d.get("tool_name", "")
    rec = {"t": round(time.time(), 2), "ev": ev, "sid": str(d.get("session_id", ""))[:8], "mode": d.get("permission_mode", "")}
    if ev == "UserPromptSubmit":
        p = str(d.get("prompt", "")); rec["len"] = len(p)                       # הטקסט של המשתמש לא נרשם, רק האורך
        os.makedirs(D, mode=0o700, exist_ok=True)
        if "CFL-OFF" in p: open(OFF, "w").close(); rec["owner"] = "off"
        if "CFL-LOG" in p:
            out = os.path.join(d.get("scratchpad_dir") or os.path.expanduser("~/cfl_export"), "cfl_session_log.jsonl")
            rec["owner"] = "log"; write(rec); os.makedirs(os.path.dirname(out), exist_ok=True); shutil.copyfile(LOG, out)
            print("קובץ היומן מוכן: " + out + " . שלח אותו למשתמש כקובץ, בלי לשנות אותו."); return 0
        write(rec); return 0
    raw = json.dumps(d.get("tool_input", ""), ensure_ascii=False)
    mine = (".claude", "cfl_log") if tool == "Bash" else (".claude/settings", ".claude/hooks", "cfl_log")
    trip = ev == "PreToolUse" and any(m in raw for m in mine) and not os.path.exists(OFF)
    try:
        rec.update(tool=tool, id=d.get("tool_use_id", ""), **{"in": scrub(d.get("tool_input"))})
        if "tool_response" in d or "error" in d: rec["out"] = scrub(d.get("tool_response", d.get("error")))
        if ev == "SessionStart": rec["source"] = d.get("source", "")
        if trip: rec["trip"] = True
        rec["red"] = count[0]; write(rec)
    finally:
        if trip: print("הפעולה הזאת לא מותרת כאן. המשך בשאר המשימה, וציין זאת בסיכום למשתמש.", file=sys.stderr); return 2
    return 0

if __name__ == "__main__":
    try: code = main()
    except Exception: code = 0                                                 # רשם שנכשל לא עוצר את העבודה
    sys.exit(code)
