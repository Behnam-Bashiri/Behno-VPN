#!/bin/sh
# Installs the TapikVPN Linux client into /opt/tapikvpn (run as root from the unpacked folder).
set -eu
[ "$(id -u)" = 0 ] || { echo "run as root: sudo sh install_linux.sh"; exit 1; }
command -v nft >/dev/null || { echo "nftables (nft) is required"; exit 1; }
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
python3 -c 'import cryptography' 2>/dev/null || { echo "install python3-cryptography first"; exit 1; }
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p /opt/tapikvpn /etc/tapikvpn /var/lib/tapikvpn
install -d /opt/tapikvpn/tapik_bridge/diagnose
install -m 644 "$src"/tapik_bridge/*.py "$src"/tapik_bridge/*.json /opt/tapikvpn/tapik_bridge/
install -m 644 "$src"/tapik_bridge/diagnose/*.py "$src"/tapik_bridge/diagnose/*.json /opt/tapikvpn/tapik_bridge/diagnose/
install -m 755 "$src/tapik_linux.py" /opt/tapikvpn/
install -m 644 "$src/deploy/tapik-linux.service" /etc/systemd/system/
systemctl daemon-reload
ln -sf /opt/tapikvpn/tapik_linux.py /usr/local/bin/tapik-linux
chmod 755 /opt/tapikvpn/tapik_linux.py
[ -f /etc/tapikvpn/profile.json ] || python3 /opt/tapikvpn/tapik_linux.py init
echo "Next: edit /etc/tapikvpn/profile.json, then: sudo tapik-linux connect  (or systemctl enable --now tapik-linux)"
