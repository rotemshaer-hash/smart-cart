#!/bin/bash
# רץ כל לילה בשרת בישראל: מוריד את הרשתות שחוסמות גישה מחו"ל
# ושולח את הקבצים לענף il-dumps במאגר. ה-GitHub Action משלב אותם באתר.
set -u
source /etc/smart-cart.env          # GH_TOKEN, REPO
cd /opt/smart-cart
git fetch -q origin main && git reset -q --hard origin/main
# דוח מצב קטן לענף il-status, כדי שנראה מבחוץ שהשרת חי ושהמפתח עובד.
# המפתח נשלח בכותרת, כך שהוא לא מופיע בכתובת ולא ביומן.
AUTH="Authorization: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)"
status() {
  local D; D=$(mktemp -d)
  { echo "$1 $(date -u +%FT%TZ)"; echo; tail -n 60 /var/log/smart-cart.log 2>/dev/null; } > "$D/status.txt"
  ( cd "$D" && git init -q -b il-status && git add -A \
    && git -c user.name=israel-box -c user.email=israel-box@users.noreply.github.com commit -qm "$1" \
    && git -c http.extraHeader="$AUTH" push -qf "https://github.com/${REPO}.git" il-status ) || echo "status push failed"
  rm -rf "$D"
}
status started
./venv/bin/pip install -q -U il-supermarket-scraper >/dev/null 2>&1
# שתי ריצות ביום: 03:00 UTC (05:00 בישראל) לרוב הרשתות, ו-07:15 UTC (09:15 בישראל) שוב,
# כי ויקטורי מציגה את הקבצים של היום רק אחרי 09:00, ורשתות שנפלו בבוקר מקבלות עוד ניסיון.
# flock: ריצה לא מתחילה אם הקודמת עוד רצה.
# ובנוסף כל שעה (בדקה 20, 07:20 עד 22:20 בישראל): רק קבצי העדכון של היום, ל-upd.tgz. ה-Action השעתי לוקח אותם בדקה 43.
echo '0 3 * * * root flock -w 3600 /run/smart-cart.lock /opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1
15 7 * * * root flock -w 3600 /run/smart-cart.lock /opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1
20 5-20 * * * root flock -n /run/smart-cart.lock bash -c "cd /opt/smart-cart && git fetch -q origin main && git reset -q --hard origin/main && ./venv/bin/python pipeline/hourly.py --box" > /var/log/smart-cart-hourly.log 2>&1
*/10 * * * * root (date -u; uptime; free -m; echo; tail -n 40 /var/log/smart-cart.log; echo; tail -n 15 /var/log/smart-cart-hourly.log; echo; ls -la /opt/smart-cart-www) > /opt/smart-cart-www/status.txt 2>&1
' > /etc/cron.d/smart-cart
rm -rf docs/debug
MAX_PAR=1 CHAIN_LIMIT_SEC=2700 ./venv/bin/python pipeline/fetch.py --israel
OUT=$(mktemp -d)
tar czf "$OUT/il.tgz" --exclude=dumps/status --exclude=dumps/_all dumps docs/debug
date -u +%FT%TZ > "$OUT/stamp.txt"
cp dumps/israel-report.json "$OUT/" 2>/dev/null
cd "$OUT" && git init -q -b il-dumps && git add -A \
 && git -c user.name=israel-box -c user.email=israel-box@users.noreply.github.com commit -qm "il $(date -u +%F)" \
 && git -c http.extraHeader="$AUTH" push -qf "https://github.com/${REPO}.git" il-dumps \
 && R=done || R=push-failed
rm -rf "$OUT"
status "${R:-push-failed}"
