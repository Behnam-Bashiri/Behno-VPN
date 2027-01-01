#!/usr/bin/env python3
"""Entry point of the Behno-VPN Linux client (see docs/linux-client.md)."""
import sys

from behno_vpn_bridge.linux_client import main

if __name__ == "__main__":
    sys.exit(main())
