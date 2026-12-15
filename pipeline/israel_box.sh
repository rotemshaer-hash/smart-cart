#!/bin/bash
# רץ כל לילה בשרת בישראל: מוריד את הרשתות שחוסמות גישה מחו"ל
# ושולח את הקבצים לענף il-dumps במאגר. ה-GitHub Action משלב אותם באתר.
set -u
source /etc/smart-cart.env          # GH_TOKEN, REPO
cd /opt/smart-cart
git fetch -q origin main && git reset -q --hard origin/main
./venv/bin/pip install -q -U il-supermarket-scraper >/dev/null 2>&1
rm -rf docs/debug
MAX_PAR=1 CHAIN_LIMIT_SEC=1500 ./venv/bin/python pipeline/fetch.py --israel
OUT=$(mktemp -d)
tar czf "$OUT/il.tgz" --exclude=dumps/status dumps docs/debug
date -u +%FT%TZ > "$OUT/stamp.txt"
cp dumps/israel-report.json "$OUT/" 2>/dev/null
cd "$OUT" && git init -q -b il-dumps && git add -A \
 && git -c user.name=israel-box -c user.email=israel-box@users.noreply.github.com commit -qm "il $(date -u +%F)" \
 && git push -qf "https://x-access-token:${GH_TOKEN}@github.com/${REPO}.git" il-dumps
rm -rf "$OUT"
