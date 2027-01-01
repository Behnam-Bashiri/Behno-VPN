# Behno-VPN administration

This Linux web application uses the existing bridge JSON and a separate SQLite database. Keep both outside the source tree. Run as the bridge service user behind HTTPS, with the repository root in PYTHONPATH and panel as the working directory.

Set BRIDGE_HOST to the public server hostname or IP, BRIDGE_DATA to the directory containing bridge_server.json, and PANEL_DATA to a private directory containing the existing shop.db and signing key file named key. The existing administrator name, password hash and session version are required. Install panel/requirements.txt in a virtual environment and start gunicorn --bind 127.0.0.1:8790 web:app. Run metrics.py separately for history. Telegram polling and certificate renewal remain separate services.

Account removal requires the exact name and refuses pending renewals. It unlinks Telegram ownership and claim codes while retaining order history. Back up both databases before deployment. Use python smoke.py to test against temporary data.
