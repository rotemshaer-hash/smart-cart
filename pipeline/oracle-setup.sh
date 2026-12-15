#!/bin/bash
# מדביקים בתיבת "Initialization script" כשיוצרים שרת ב-Oracle.
# בשורה הבאה מחליפים את PASTE_TOKEN_HERE בטוקן מ-GitHub:
GH_TOKEN=${GH_TOKEN:-PASTE_TOKEN_HERE}
REPO=rotemshaer-hash/smart-cart
printf 'GH_TOKEN=%s\nREPO=%s\n' "$GH_TOKEN" "$REPO" > /etc/smart-cart.env; chmod 600 /etc/smart-cart.env
fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile && echo '/swapfile none swap sw 0 0' >> /etc/fstab
apt-get update -q && apt-get install -yq git python3-venv
git clone -q https://github.com/$REPO /opt/smart-cart
python3 -m venv /opt/smart-cart/venv && /opt/smart-cart/venv/bin/pip install -q il-supermarket-scraper
timedatectl set-timezone UTC
echo '0 1 * * * root /opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1' > /etc/cron.d/smart-cart
/opt/smart-cart/pipeline/israel_box.sh > /var/log/smart-cart.log 2>&1 &
