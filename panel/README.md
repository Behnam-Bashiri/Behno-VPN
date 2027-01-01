# Behno-VPN administration

This Linux web application uses the existing bridge JSON and a separate SQLite database. Keep both outside the source tree. Run as the bridge service user behind HTTPS, with the repository root in PYTHONPATH and panel as the working directory.

Set BRIDGE_HOST to the public server hostname or IP, BRIDGE_DATA to the directory containing bridge_server.json, and PANEL_DATA to a private directory containing the existing shop.db and signing key file named key. The existing administrator name, password hash and session version are required. Install panel/requirements.txt in a virtual environment and start gunicorn --bind 127.0.0.1:8790 web:app. Run metrics.py separately for history. Telegram polling and certificate renewal remain separate services.

Account removal requires the exact name and refuses pending renewals. It unlinks Telegram ownership and claim codes while retaining order history. Back up both databases before deployment. Use python smoke.py to test against temporary data.

## Mobile access

Serve the panel over trusted HTTPS on port 8443 and rate-limit POST /api/mobile/login at the reverse proxy. Keep request bodies out of logs. New accounts use the normalized contact number. Existing accounts can be linked in the edit dialog without changing their tunnel identity. The password is generated on the server and shown once. Revoking mobile sign-in stops future logins. Disable the bridge account to revoke existing profiles.

## Telegram

Run bot.py as a single polling worker alongside the panel. Configure the bot token in the admin UI. Serve the signed Android build at /apps/Behno-VPN.apk. The /apps command also offers a GitHub mirror and iPhone instructions. Use the account pairing code for existing customers. Only an owner or the configured administrator can fetch the connection files. Phone enrollment in Telegram requires sharing the sender's own contact in a private conversation.

## OpenVPN

The separate OpenVPN service uses the example files in deploy/openvpn. Review the bridge service account, state path, egress interface, firewall and subnet before deploying. The authentication and network scripts must be root-owned executables in /etc/openvpn/server. The network.conf drop-in belongs to openvpn-server@behno.service. Generate each server's credentials locally with vpnserver.ensure_pki and export client.ovpn into PANEL_DATA with vpnserver.openvpn_client_conf. Never commit certificates, private keys, generated profiles, databases or signing credentials.

OpenVPN routes traffic outside the bridge accounting engine. The service excludes accounts with volume, speed, device, IP or upstream restrictions. Mobile login and tunnel credentials are separate. Revocation of an existing OpenVPN connection takes effect on reauthentication.
