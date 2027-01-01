#!/bin/sh
# Installs the Behno-VPN Linux client into /opt/behno-vpn (run as root from the unpacked folder).
set -eu
[ "$(id -u)" = 0 ] || { echo "run as root: sudo sh install_linux.sh"; exit 1; }
command -v nft >/dev/null || { echo "nftables (nft) is required"; exit 1; }
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
python3 -c 'import cryptography' 2>/dev/null || { echo "install python3-cryptography first"; exit 1; }
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p /opt/behno-vpn /etc/behno-vpn /var/lib/behno-vpn
install -d /opt/behno-vpn/behno_vpn_bridge/diagnose
install -m 644 "$src"/behno_vpn_bridge/*.py "$src"/behno_vpn_bridge/*.json /opt/behno-vpn/behno_vpn_bridge/
install -m 644 "$src"/behno_vpn_bridge/diagnose/*.py "$src"/behno_vpn_bridge/diagnose/*.json /opt/behno-vpn/behno_vpn_bridge/diagnose/
install -m 755 "$src/behno_vpn_linux.py" /opt/behno-vpn/
install -m 644 "$src/deploy/behno-vpn-linux.service" /etc/systemd/system/
systemctl daemon-reload
ln -sf /opt/behno-vpn/behno_vpn_linux.py /usr/local/bin/behno-vpn-linux
chmod 755 /opt/behno-vpn/behno_vpn_linux.py
[ -f /etc/behno-vpn/profile.json ] || python3 /opt/behno-vpn/behno_vpn_linux.py init
echo "Next: edit /etc/behno-vpn/profile.json, then: sudo behno-vpn-linux connect  (or systemctl enable --now behno-vpn-linux)"
