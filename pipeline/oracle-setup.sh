#!/bin/bash
# מופעל מתוך סקריפט קצר בתיבת "Initialization script" של Oracle:
#   export GH_TOKEN=המפתח
#   curl -fsSL https://raw.githubusercontent.com/rotemshaer-hash/smart-cart/main/pipeline/oracle-setup.sh | bash
# עובד גם על Ubuntu וגם על Oracle Linux.
GH_TOKEN=${GH_TOKEN:-PASTE_TOKEN_HERE}
REPO=rotemshaer-hash/smart-cart
printf 'GH_TOKEN=%s\nREPO=%s\n' "$GH_TOKEN" "$REPO" > /etc/smart-cart.env; chmod 600 /etc/smart-cart.env
# דופק מוקדם בלי git: קובץ קטן בענף il-status לכל שלב, כדי שנדע מבחוץ עד איפה ההתקנה הגיעה
hb() { curl -s -o /dev/null -w "hb $1 %{http_code}\n" -X PUT -H "Authorization: Bearer $GH_TOKEN" \
  "https://api.github.com/repos/$REPO/contents/setup/$1-$(date -u +%H%M%S).txt" \
  -d "{\"message\":\"setup $1\",\"branch\":\"il-status\",\"content\":\"$(date -u +%FT%TZ | base64 -w0)\"}"; }
hb 1-started
if [ ! -f /swapfile ]; then
  dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile \
   && echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
if command -v apt-get >/dev/null; then
  apt-get update -q && apt-get install -yq git python3-venv cron
  PY=python3
else
  dnf install -y -q git cronie tar python3.11 || dnf install -y -q git cronie tar python3
  systemctl enable --now crond
  PY=$(command -v python3.11 || command -v python3)
fi
hb 2-packages-$(command -v git >/dev/null && echo ok || echo FAILED)
rm -rf /opt/smart-cart
git clone -q https://github.com/$REPO /opt/smart-cart
$PY -m venv /opt/smart-cart/venv && /opt/smart-cart/venv/bin/pip install -q -U pip && /opt/smart-cart/venv/bin/pip install -q il-supermarket-scraper \
 && hb 3-pip-ok || hb 3-pip-FAILED
timedatectl set-timezone UTC
echo '0 1 * * * root /opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1' > /etc/cron.d/smart-cart
# הרצה ראשונה מיד, כשירות נפרד, כדי שלא תיסגר כשסקריפט ההתקנה מסתיים
systemd-run --unit=smart-cart-first /bin/bash -c '/opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1' \
 || (setsid nohup /opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1 &)
