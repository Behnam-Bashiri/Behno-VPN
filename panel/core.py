import os, json, sqlite3, secrets, time, datetime as dt, pathlib, hashlib, ssl, re, contextlib, fcntl, tempfile, uuid
from behno_vpn_bridge.inbounds import user_links
from behno_vpn_bridge import qr
P=pathlib.Path
base=P(os.getenv("PANEL_DATA","/var/lib/behno-vpn-panel"))
root=P(os.getenv("BRIDGE_DATA","/var/lib/behno-vpn-bridge"))
conf=root/'bridge_server.json'
data=root/'bridge_data'
host=os.environ["BRIDGE_HOST"]
@contextlib.contextmanager
def db():
    con=sqlite3.connect(base/'shop.db',timeout=12,isolation_level=None)
    con.row_factory=sqlite3.Row
    try:
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    finally: con.close()
with db() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY,v TEXT);
    CREATE TABLE IF NOT EXISTS plans(id INTEGER PRIMARY KEY,title TEXT,gb INTEGER,days INTEGER,price TEXT,active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,chat TEXT,title TEXT,gb INTEGER,days INTEGER,price TEXT,state TEXT DEFAULT 'pending',account TEXT,coupon TEXT DEFAULT '',receipt TEXT DEFAULT '',tracking TEXT DEFAULT '',created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE UNIQUE INDEX IF NOT EXISTS once_pending ON orders(chat) WHERE state='pending';
    CREATE TABLE IF NOT EXISTS owners(account TEXT PRIMARY KEY,chat TEXT);
    CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY,account TEXT UNIQUE,expires INTEGER);
    CREATE TABLE IF NOT EXISTS discounts(code TEXT PRIMARY KEY,pct INTEGER,cap INTEGER,ends TEXT,active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,chat TEXT,body TEXT);
    """)
def get(k):
    with db() as c:
        r=c.execute('SELECT v FROM kv WHERE k=?',(k,)).fetchone()
        return r[0] if r else ''
def put(k,v):
    with db() as c: c.execute("REPLACE INTO kv VALUES(?,?)",(k,str(v)))
def rows(q,*args):
    with db() as c: return [dict(x) for x in c.execute(q,args)]
def cfg(): return json.loads(conf.read_text())
def users(): return {u['name']:u for u in cfg()['users']}
def live():
    try: return json.loads((data/'live.json').read_text())
    except (ValueError,OSError): return {}
def usage():
    d=live()
    if time.time()-d.get('time',0)<30: return d['users']
    try: return json.loads((data/'usage.json').read_text())
    except (OSError, ValueError): return {}
def report(name):
    u=users()[name]
    used=usage().get(name,{}).get('bytes',0)/2**30
    q=float(u.get('quota_gb') or 0)
    end=u.get('expires')
    days=(dt.date.fromisoformat(end)-dt.date.today()).days if end else None
    status='فعال' if u.get('enabled',True) else 'غیرفعال'
    if days is not None and days<0: status='منقضی'
    elif q and used>=q: status='اتمام حجم'
    limit=f'{q:g} GB' if q else 'نامحدود'
    remain=f'{max(0,q-used):.3f} GB' if q else 'نامحدود'
    expiry=f'{end} ({max(days,0)} روز)' if end else 'نامحدود'
    return f'👤 {name}  ·  {status}\n📦 حجم کل: {limit}\n📊 مصرف: {used:.4f} GB\n💧 باقی‌مانده: {remain}\n📆 پایان: {expiry}'
def link(n):
    raw=user_links(cfg(),users()[n],host)['vless']
    if 'allowInsecure=1' not in raw: return raw
    pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert((data/'bridge_cert.pem').read_text())).hexdigest()
    return raw.replace('allowInsecure=1','pcs='+pin)
def png(n): return qr.to_png(qr.encode(link(n)))
def numbers(g,d,zero=0):
    g,d=int(g),int(d)
    if not zero<=g<=100000 or not zero<=d<=3650: raise ValueError()
    return g,d
def expiry(days): return (dt.date.today()+dt.timedelta(days=days)).isoformat() if days else ''
def save(obj):
    with tempfile.NamedTemporaryFile('w',dir=root,delete=False) as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.flush();os.fsync(f.fileno())
    os.replace(f.name,conf)
def event(c,chat,text):
    if chat: c.execute('INSERT INTO events(chat,body) VALUES(?,?)',(chat,text))
def owner(c,n):
    r=c.execute('SELECT chat FROM owners WHERE account=?',(n,)).fetchone()
    return r[0] if r else ''
def adjust(n,g,d,action='edit'):
    with db() as c:
        obj=cfg()
        u=next((x for x in obj['users'] if x['name']==n),None)
        if not u: raise ValueError()
        if action=='toggle': u['enabled']=not u.get('enabled',True)
        elif action=='reset': u['reset_usage']=secrets.token_hex(10)
        else:
            if not (str(g).strip() or str(d).strip()): raise AccountError('حجم یا مدت جدید را وارد کنید.')
            if str(g).strip(): u['quota_gb']=numbers(g,0)[0]
            if str(d).strip(): u['expires']=expiry(numbers(0,d)[1])
        save(obj)
        event(c,owner(c,n),f'تنظیمات حساب {n} تغییر کرد. گزارش را از «حساب‌های من» ببینید.')
def plan(title,g,d,price,pid=0):
    g,d=numbers(g,d,1)
    if not 1<=len(title.strip())<=36 or not 1<=int(price)<=1000000000: raise ValueError()
    with db() as c:
        if int(pid): c.execute("UPDATE plans SET title=?,gb=?,days=?,price=? WHERE id=?",(title,g,d,price,pid))
        else: c.execute("INSERT INTO plans(title,gb,days,price) VALUES(?,?,?,?)",(title,g,d,price))
def toggle(pid):
    with db() as c: c.execute("UPDATE plans SET active=1-active WHERE id=?",(pid,))
def discount(code,pct,cap,days):
    code=code.strip().upper()
    if not re.fullmatch('[A-Z0-9_-]{3,24}',code) or not 1<=int(pct)<=100: raise ValueError()
    cap,days=numbers(cap,days,1)
    with db() as c: c.execute("REPLACE INTO discounts VALUES(?,?,?,?,1)",(code,int(pct),cap,expiry(days)))
def coupon_toggle(code):
    with db() as c: c.execute("UPDATE discounts SET active=1-active WHERE code=?",(code,))
def quote(c,p,code,chat):
    cost=int(p['price'])
    if code:
        item=c.execute("SELECT * FROM discounts WHERE code=? AND active AND ends>=?",(code,dt.date.today().isoformat())).fetchone()
        counts=c.execute("SELECT COUNT(*),SUM(chat=?) FROM orders WHERE coupon=? AND state IN ('pending','approved')",(chat,code)).fetchone()
        if not item or counts[0]>=item['cap'] or counts[1]: raise ValueError()
        cost=cost*(100-item['pct'])//100
    return cost
class AccountError(ValueError): pass

def delete_user(n,verify):
    if not n or verify!=n: raise AccountError("نام حساب برای تأیید حذف درست نیست.")
    with db() as c:
        obj=cfg()
        u=next((x for x in obj['users'] if x['name']==n),None)
        if not u: raise AccountError("حساب پیدا نشد.")
        if c.execute("SELECT 1 FROM orders WHERE account=? AND state='pending'",(n,)).fetchone():
            raise AccountError("اول سفارش در انتظار این حساب را تعیین تکلیف کنید.")
        c.execute("DELETE FROM codes WHERE account=?",(n,))
        c.execute("DELETE FROM owners WHERE account=?",(n,))
        c.execute("DELETE FROM mobile_accounts WHERE account=?",(n,))
        obj['users'].remove(u)
        save(obj)

def create_user(n,gb,days,phone='',password=''):
    gb,days=numbers(gb,days)
    if not re.fullmatch('[a-zA-Z0-9_][a-zA-Z0-9_-]{1,30}',n): raise AccountError('نام باید ۲ تا ۳۱ نویسه انگلیسی، عدد، خط تیره یا زیرخط باشد و با خط تیره شروع نشود.')
    with db() as c:
        obj=cfg()
        if any(u['name'].lower()==n.lower() for u in obj['users']): raise AccountError('این نام کاربری قبلاً ثبت شده است.')
        obj['users'].append(dict(name=n,password=secrets.token_urlsafe(22),uuid=str(uuid.uuid4()),enabled=True,quota_gb=gb,expires=expiry(days)))
        if phone or password:
            from mobile import enroll
            enroll(c,obj['users'][-1],phone,password)
        save(obj)
def renew_limit(u,gb,days):
    if not u.get('enabled',True) or u.get('quota_period')=='month': raise ValueError()
    used=usage().get(u['name'],{}).get('bytes',0)/2**30
    u['quota_gb']=max(used,float(u.get('quota_gb') or 0))+int(gb)
    old=dt.date.fromisoformat(u['expires']) if u.get('expires') else dt.date.today()
    u['expires']=(max(old,dt.date.today())+dt.timedelta(days=int(days))).isoformat()
def order(chat,pid,code='',expected=None,target=''):
    code=code.strip().upper()
    admin=get('admin')
    with db() as c:
        p=c.execute('SELECT * FROM plans WHERE active AND id=?',(pid,)).fetchone()
        if not p: raise ValueError()
        cost=quote(c,p,code,chat)
        if expected and expected!=[p['title'],p['gb'],p['days'],cost]: raise ValueError()
        if target and (owner(c,target)!=chat or target not in users() or not users()[target].get('enabled',True)): raise ValueError()
        i=c.execute("INSERT INTO orders(chat,title,gb,days,price,coupon,account) VALUES(?,?,?,?,?,?,?)",(chat,p['title'],p['gb'],p['days'],cost,code,target or None)).lastrowid
        event(c,admin,f"🛎 درخواست جدید #{i} • {target or 'حساب جدید'} • {p['title']} • {chat}\nدر بخش سفارش‌ها بررسی کنید.")
        return i
def decide(i,approve,customer=None):
    with db() as c:
        r=c.execute("SELECT * FROM orders WHERE id=? AND state='pending'",(i,)).fetchone()
        if not r or (customer and (approve or r['tracking'] or r['chat']!=customer)): raise ValueError()
        n=r['account']
        if approve:
            if int(r['price']) and not r['tracking']: raise ValueError()
            obj=cfg()
            if n:
                if owner(c,n)!=r['chat']: raise ValueError()
                u=next((x for x in obj['users'] if x['name']==n),None)
                if not u: raise ValueError()
                if u.get('last_renewal')!=i:
                    renew_limit(u,r['gb'],r['days'])
                    u['last_renewal']=i
            else:
                n='tg'+str(r['id'])+'_'+secrets.token_hex(3)
                if any(u['name']==n for u in obj['users']): raise ValueError()
                obj['users'].append(dict(name=n,password=secrets.token_urlsafe(22),uuid=str(uuid.uuid4()),enabled=True,quota_gb=r['gb'],expires=expiry(r['days'])))
                c.execute('INSERT INTO owners VALUES(?,?)',(n,r['chat']))
            save(obj)
        state='approved' if approve else 'cancelled' if customer else 'rejected'
        c.execute('UPDATE orders SET state=?,account=? WHERE id=?',(state,n,i))
        event(c,r['chat'],f'✅ سفارش #{i} برای {n} فعال شد. برای لینک و QR روی «حساب‌های من» بزنید.' if approve else f'سفارش #{i} لغو شد.')
def issue(n):
    if n!='@admin' and n not in users(): raise ValueError()
    token=secrets.token_urlsafe(16)
    with db() as c:
        c.execute('REPLACE INTO codes VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),n,time.time()+900))
    return token
def claim(chat,token):
    with db() as c:
        h=hashlib.sha256(token.encode()).hexdigest()
        r=c.execute("SELECT account FROM codes WHERE code=? AND expires>?",(h,time.time())).fetchone()
        if not r: raise ValueError()
        if r[0]=='@admin': c.execute("REPLACE INTO kv VALUES('admin',?)",(chat,))
        else: c.execute("REPLACE INTO owners VALUES(?,?)",(r[0],chat))
        c.execute("DELETE FROM codes WHERE code=?",(h,))
def unlink(n):
    with db() as c:
        c.execute("DELETE FROM codes WHERE account=?",(n,))
        if n=='@admin': c.execute("DELETE FROM kv WHERE k='admin'")
        else: c.execute("DELETE FROM owners WHERE account=?",(n,))

def receipt(i,tracking,photo):
    from PIL import Image
    if tracking is not None and not re.fullmatch('[0-9]{5,32}',tracking): raise ValueError()
    key=secrets.token_hex(16)+'.jpg'
    im=Image.open(photo,formats=['JPEG','PNG','WEBP'])
    if im.width*im.height>14000000: raise ValueError()
    im.thumbnail((1800,1800))
    fingerprint='img:'+hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
    tracking=tracking or fingerprint
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS proofs(fingerprint TEXT PRIMARY KEY,oid INTEGER)')
        if c.execute("SELECT 1 FROM proofs JOIN orders ON oid=orders.id WHERE fingerprint=? AND state IN ('approved','pending')",(fingerprint,)).fetchone(): raise ValueError()
        c.execute('REPLACE INTO proofs VALUES(?,?)',(fingerprint,i))
        if c.execute("SELECT 1 FROM orders WHERE tracking=? AND state IN ('approved','pending')",(tracking,)).fetchone(): raise ValueError()
        if not c.execute("UPDATE orders SET tracking=?,receipt=? WHERE id=? AND state='pending' AND tracking=''",(tracking,key,i)).rowcount: raise ValueError()
        clean=im.convert('RGB')
        clean.info.clear()
        clean.save(base/key,'JPEG',quality=88)
        admin=c.execute("SELECT v FROM kv WHERE k='admin'").fetchone()
        if admin: event(c,admin[0],f'receipt:{i}')
def state(v): return {'pending':'در انتظار','approved':'فعال شده','cancelled':'لغو شده','rejected':'رد شده'}[v]
