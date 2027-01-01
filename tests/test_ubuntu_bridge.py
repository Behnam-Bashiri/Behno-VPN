"""Local deployment smoke test using only disposable credentials."""
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest


def free_port(kind):
    with socket.socket(type=kind) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@unittest.skipUnless(sys.platform == "linux" and os.environ.get("SINGBOX_TEST_BINARY"),
                     "requires Linux and sing-box")
class BridgeSetup(unittest.TestCase):
    def test_admin_tls_and_iphone_export(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "bridge_server.json"
            def admin(*args):
                return subprocess.check_output([sys.executable, "-m", "behno_vpn_bridge.admin",
                                                "--config", str(config), *args], text=True, timeout=15)

            port = free_port(socket.SOCK_STREAM)
            udp = free_port(socket.SOCK_DGRAM)
            admin("init", "--port", str(port))
            admin("auto-update", "off")
            admin("add", "iphone")
            admin("wireguard", "on", "--port", str(udp), "--endpoint", "127.0.0.1")
            data = json.loads(config.read_text())
            data.update(listen="127.0.0.1", singbox_path=os.environ["SINGBOX_TEST_BINARY"])
            config.write_text(json.dumps(data))
            proc = subprocess.Popen([sys.executable, "-m", "behno_vpn_bridge.server", "--config", str(config)])
            try:
                for _ in range(100):
                    self.assertIsNone(proc.poll())
                    try:
                        sock = socket.create_connection(("127.0.0.1", port), timeout=3)
                        break
                    except ConnectionRefusedError:
                        time.sleep(0.1)
                else:
                    self.fail("Bridge did not listen")
                cert = Path(folder) / "bridge_data" / "bridge_cert.pem"
                ctx = ssl.create_default_context(cafile=str(cert))
                with sock, ctx.wrap_socket(sock, server_hostname="localhost") as tls:
                    self.assertTrue(tls.version())
                exported = admin("wg-conf", "iphone")
                self.assertTrue("Endpoint = 127.0.0.1:" + str(udp) in exported)
                self.assertTrue("AllowedIPs = 0.0.0.0/0, ::/0" in exported)
                time.sleep(0.5)
                tables = [Path("/proc/net/udp"), Path("/proc/net/udp6")]
                self.assertIn(f":{udp:04X} ", "".join(p.read_text() for p in tables if p.exists()))
            finally:
                proc.terminate()
                proc.wait(timeout=10)
