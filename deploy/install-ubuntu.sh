#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || { echo "Run with sudo"; exit 1; }
cd "$(dirname "$0")/.."
case "${1:-}" in
  client) extra="nftables iproute2" ;;
  server) extra="" ;;
  *) echo "Usage: sudo sh deploy/install-ubuntu.sh server|client"; exit 2 ;;
esac
apt-get update
apt-get install -y python3 python3-cryptography python3-psutil ca-certificates openssl $extra
python3 -c 'import sys; sys.exit(sys.version_info < (3,10))'
if [ "$1" = client ]; then
    sh install_linux.sh
    cd /opt/behno-vpn
    python3 -c 'from behno_vpn_bridge.binaries import ensure_singbox; assert ensure_singbox(".")'
    exit
fi
app=/opt/behno-vpn-server
state=/var/lib/behno-vpn-bridge
if { [ -e /opt/Behno-VPN/bridge_server.json ] || [ -e /opt/TapikVPN/bridge_server.json ] || [ -e /var/lib/tapik-bridge/bridge_server.json ]; } && [ ! -e "$state/bridge_server.json" ]; then
    echo "Legacy installation found. Migrate config and bridge_data first."
    exit 1
fi
id behno-vpn-bridge >/dev/null 2>&1 || useradd --system --user-group --home-dir "$state" --shell /usr/sbin/nologin behno-vpn-bridge
install -d -m 700 -o behno-vpn-bridge -g behno-vpn-bridge "$state"
install -d "$app"
install -d "$app/behno_vpn_bridge/diagnose"
install -m 644 behno_vpn_bridge/*.py behno_vpn_bridge/*.json "$app/behno_vpn_bridge/"
install -m 644 behno_vpn_bridge/diagnose/*.py behno_vpn_bridge/diagnose/*.json "$app/behno_vpn_bridge/diagnose/"
install -m 644 deploy/behno-vpn-server.service /etc/systemd/system/
install -m 755 deploy/behno-vpn-admin.sh /usr/local/bin/behno-vpn-admin
cd "$app"
python3 -c 'from behno_vpn_bridge.binaries import ensure_singbox; import sys; sys.exit(not ensure_singbox("."))'
if [ ! -f "$state/bridge_server.json" ]; then
    behno-vpn-admin init --port 443
    behno-vpn-admin auto-update off
fi
systemctl daemon-reload
systemctl enable behno-vpn-server
systemctl restart behno-vpn-server
sleep 3
systemctl is-active --quiet behno-vpn-server || { journalctl -u behno-vpn-server -n 25 --no-pager; exit 1; }
echo "Use sudo behno-vpn-admin add NAME to create a user."
