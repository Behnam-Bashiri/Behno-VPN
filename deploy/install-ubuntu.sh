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
    cd /opt/tapikvpn
    python3 -c 'from tapik_bridge.binaries import ensure_singbox; assert ensure_singbox(".")'
    exit
fi
app=/opt/tapik-server
state=/var/lib/tapik-bridge
if [ -e /opt/TapikVPN/bridge_server.json ] && [ ! -e "$state/bridge_server.json" ]; then
    echo "Legacy installation found. Migrate config and bridge_data first."
    exit 1
fi
id tapik-bridge >/dev/null 2>&1 || useradd --system --user-group --home-dir "$state" --shell /usr/sbin/nologin tapik-bridge
install -d -m 700 -o tapik-bridge -g tapik-bridge "$state"
install -d "$app"
install -d "$app/tapik_bridge/diagnose"
install -m 644 tapik_bridge/*.py tapik_bridge/*.json "$app/tapik_bridge/"
install -m 644 tapik_bridge/diagnose/*.py tapik_bridge/diagnose/*.json "$app/tapik_bridge/diagnose/"
install -m 644 deploy/tapik-server.service /etc/systemd/system/
install -m 755 deploy/tapik-admin.sh /usr/local/bin/tapik-admin
cd "$app"
python3 -c 'from tapik_bridge.binaries import ensure_singbox; import sys; sys.exit(not ensure_singbox("."))'
if [ ! -f "$state/bridge_server.json" ]; then
    tapik-admin init --port 443
    tapik-admin auto-update off
fi
systemctl daemon-reload
systemctl enable tapik-server
systemctl restart tapik-server
sleep 3
systemctl is-active --quiet tapik-server || { journalctl -u tapik-server -n 25 --no-pager; exit 1; }
echo "Use sudo tapik-admin add NAME to create a user."
