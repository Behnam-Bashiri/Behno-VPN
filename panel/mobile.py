"""Mobile account enrollment and profile delivery. No administrator sessions."""
import datetime
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
import unicodedata

from flask import request, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
from behno_vpn_bridge.wireguard import settings, load_state, client_conf
import core


with core.db() as conn:
    conn.execute("""CREATE TABLE IF NOT EXISTS mobile_accounts(
        account TEXT PRIMARY KEY, phone TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL, identity TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS mobile_limits(
        id TEXT PRIMARY KEY, expires INTEGER, attempts INTEGER)""")

dummy = generate_password_hash(secrets.token_urlsafe())


def normalize(raw):
    number = ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in raw)
    number = re.sub(r'[ ()-]', '', number)
    if number.startswith('00'):
        number = '+' + number[2:]
    if re.fullmatch('09[0-9]{9}', number):
        number = '+98' + number[1:]
    elif re.fullmatch('989[0-9]{9}', number):
        number = '+' + number
    if not re.fullmatch(r'\+[1-9][0-9]{7,14}', number):
        raise core.AccountError('شماره را با ۰۹ یا کد کشور وارد کنید.')
    return number


def identity(user):
    return hashlib.sha256(user['password'].encode()).hexdigest()


def enroll(c, user, phone, password):
    number = normalize(phone)
    if not 10 <= len(password) <= 128:
        raise core.AccountError('رمز ورود باید بین ۱۰ و ۱۲۸ نویسه باشد.')
    try:
        c.execute("""INSERT INTO mobile_accounts VALUES(?,?,?,?)
            ON CONFLICT(account) DO UPDATE SET phone=excluded.phone,
            password_hash=excluded.password_hash, identity=excluded.identity""",
            (user['name'], number, generate_password_hash(password), identity(user)))
    except sqlite3.IntegrityError:
        raise core.AccountError('این شماره قبلاً به حساب دیگری متصل شده است.')


def phones():
    return {r['account']: r['phone'] for r in core.rows('SELECT account,phone FROM mobile_accounts')}


def register(phone, gb, days):
    number = normalize(phone)
    password = secrets.token_urlsafe(15)
    name = number[1:]
    core.create_user(name, gb, days, number, password)
    return name, number, password


def rotate(name, phone, chat=None):
    number = normalize(phone)
    password = secrets.token_urlsafe(15)
    with core.db() as c:
        user = core.users()[name]
        if chat is not None:
            if core.owner(c, name) != chat or not active(user):
                raise core.AccountError('حساب در دسترس نیست.')
            current = c.execute('SELECT phone FROM mobile_accounts WHERE account=?', (name,)).fetchone()
            if current and current[0] != number:
                raise core.AccountError('شماره حساب با شماره تلگرام یکسان نیست. با مدیر تماس بگیرید.')
        enroll(c, user, number, password)
    return number, password


def active(user):
    if not user or not user.get('enabled', True):
        return False
    end = user.get('expires')
    if end and datetime.date.fromisoformat(end[:10]) < datetime.date.today():
        return False
    quota = float(user.get('quota_gb') or 0)
    return not quota or core.usage().get(user['name'], {}).get('bytes', 0) < quota * 2**30


def profiles(user, only=None, wait=False):
    cfg = core.cfg()
    name = user['name']
    result = {}
    if not only:
        links = core.user_links(cfg, user, core.host)
        for kind in ('vless', 'trojan'):
            if kind in links and 'allowInsecure=1' not in links[kind] and cfg.get('tls', True):
                result[kind] = links[kind]
    wg = settings(cfg)
    if wg['enabled']:
        # Config reload and WireGuard peer generation run in the bridge process.
        deadline = time.monotonic() + (6 if wait else 0)
        while True:
            state = load_state(str(core.data))
            peer = state.get('peers', {}).get(name)
            if peer and peer.get('address') and state.get('server', {}).get('public_key'):
                info = dict(wg, private_key=peer['private_key'], address=peer['address'],
                            public_key=state['server']['public_key'])
                result['wireguard'] = client_conf(info, wg['endpoint'] or core.host, name)
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(.25)
    ovpn = core.base / 'client.ovpn'
    if not only and ovpn.exists() and not any(user.get(k) for k in
            ('quota_gb','speed_mbps','upload_mbps','download_mbps','max_devices','max_ips','upstream')):
        result['openvpn'] = ovpn.read_text()
    return result


def login():
    if not request.is_json or not request.content_length or request.content_length > 2048:
        abort(400)
    body = request.get_json()
    if not isinstance(body, dict) or not all(isinstance(body.get(k), str) for k in ('phone','password')):
        abort(400)
    try:
        phone = normalize(body['phone'])
    except core.AccountError:
        abort(401)
    now = int(time.time())
    key = hashlib.sha256(phone.encode()).hexdigest()
    with core.db() as c:
        c.execute('DELETE FROM mobile_limits WHERE expires<=?', (now,))
        c.execute("""INSERT INTO mobile_limits VALUES(?,?,1)
              ON CONFLICT(id) DO UPDATE SET attempts=attempts+1""", (key, now+300))
        attempts = c.execute('SELECT attempts FROM mobile_limits WHERE id=?', (key,)).fetchone()[0]
        row = c.execute('SELECT * FROM mobile_accounts WHERE phone=?', (phone,)).fetchone()
    if attempts > 8:
        abort(429)
    if not check_password_hash(row['password_hash'] if row else dummy, body['password']) or not row:
        abort(401)
    user = core.users().get(row['account'])
    if not active(user) or not hmac.compare_digest(row['identity'], identity(user)):
        abort(401)
    with core.db() as c:
        c.execute('DELETE FROM mobile_limits WHERE id=?', (key,))
    configs = profiles(user, body.get('protocol') == 'wireguard', wait=True)
    current = core.users().get(user['name'])
    if not active(current) or current != user or not core.rows(
            'SELECT 1 FROM mobile_accounts WHERE account=? AND password_hash=?',
            user['name'], row['password_hash']):
        abort(401)
    payload = dict(username=user['name'], profiles=configs)
    if 'openvpn' in configs:
        payload['vpn_password'] = user['password']
    return payload


def export(name, kind):
    user = core.users().get(name)
    if not active(user):
        abort(404)
    content = profiles(user, wait=kind == 'wireguard').get(kind)
    if not content:
        abort(404)
    ext = {'wireguard':'conf', 'openvpn':'ovpn'}.get(kind, 'txt')
    return Response(content, mimetype='application/octet-stream',
                    headers={'Content-Disposition': f'attachment; filename="Behno-VPN-{kind}.{ext}"'})
