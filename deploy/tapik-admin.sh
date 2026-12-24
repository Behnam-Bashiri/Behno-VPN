#!/bin/sh
set -eu
umask 077
cd /opt/tapik-server
exec runuser -u tapik-bridge -- /usr/bin/python3 -m tapik_bridge.admin --config /var/lib/tapik-bridge/bridge_server.json "$@"
