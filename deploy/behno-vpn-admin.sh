#!/bin/sh
set -eu
umask 077
cd /opt/behno-vpn-server
exec runuser -u behno-vpn-bridge -- /usr/bin/python3 -m behno_vpn_bridge.admin --config /var/lib/behno-vpn-bridge/bridge_server.json "$@"
