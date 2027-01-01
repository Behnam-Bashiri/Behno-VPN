from core import *
import mobile
from flask import Flask,render_template,request,session,abort,redirect,flash,send_file,Response
from werkzeug.security import check_password_hash,generate_password_hash
import requests,hmac
app=Flask(__name__,template_folder='.')
app.config.update(SECRET_KEY=(base/'key').read_bytes(),SESSION_COOKIE_NAME='__Host-behno-vpn',SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',PERMANENT_SESSION_LIFETIME=1800,MAX_CONTENT_LENGTH=5*1024**2)
@app.after_request
def no_cache(r):
    if request.endpoint=="static":
        r.headers["Cache-Control"]="public, max-age=3600"
        return r
    r.headers['Cache-Control']='no-store'
    return r
@app.before_request
def guard():
    if request.endpoint=="mobile_login": return
    if request.endpoint=="static": return
    if session.get("user") and time.time()-session.get("signed_at",0)>8*3600: session.clear()
    if 'csrf' not in session: session['csrf']=secrets.token_urlsafe(24)
    if request.method=='POST' and not hmac.compare_digest(session['csrf'].encode(),request.form.get('csrf','').encode()): abort(403)
    if request.path not in ('/login','/payment') and (not session.get('user') or session.get('user')!=get('version')): return redirect('/login')
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        if check_password_hash(get('hash'),request.form.get('password','')) and request.form.get('name')==get('name'):
            session.clear()
            session.permanent=True
            session['user']=get('version')
            session['signed_at']=time.time()
            return redirect('/')
        flash('نام کاربری یا رمز اشتباه است.')
        return render_template('index.html',page='login'),401
    return render_template('index.html',page='login')
@app.get('/')
def home(credentials=None):
    page='users' if credentials else request.args.get('p','home')
    if credentials:
        return render_template('credentials.html',phone=credentials[0],password=credentials[1],host=host)
    d=live()
    return render_template('index.html',page=page,bridge_host=host,bank=bank_details(),invoice=invoice,users=users(),report=report,live=d,online=time.time()-d.get('time',0)<30,plans=rows('SELECT * FROM plans ORDER BY id DESC'),orders=rows('SELECT * FROM orders ORDER BY id DESC LIMIT 200'),discounts=rows('SELECT * FROM discounts'),owners={r['account']:r['chat'] for r in rows('SELECT * FROM owners')},get=get,state=state,secret=session.pop('show',''))
@app.get('/receipt/<int:i>')
def see(i):
    r=rows("SELECT receipt FROM orders WHERE id=?",i)
    if not r or not r[0]['receipt']: abort(404)
    return send_file(base/r[0]['receipt'],mimetype='image/jpeg')
@app.get('/qr/<name>')
def showqr(name):
    if name not in users(): abort(404)
    return Response(png(name),mimetype='image/png')
from itsdangerous import URLSafeTimedSerializer, BadData
import unicodedata
pay_signer=URLSafeTimedSerializer(app.secret_key,salt='private-web-transfer-v1')
def digits(text):
    return ''.join(str(unicodedata.decimal(x)) if x.isdecimal() else x for x in text)
def bank_details():
    return json.loads(get('bank_v1') or '{}')
def save_bank(f):
    clean=lambda v: re.sub(r'[\s\-\u200e\u200f]','',digits(v)).upper()
    card=clean(f['card'])
    iban=clean(f['iban']).removeprefix('IR')
    holder=' '.join(f['holder'].split())
    if not re.fullmatch('[0-9]{16}',card) or len(set(card))==1:
        raise ValueError('شماره کارت باید ۱۶ رقم باشد.')
    total=sum(x-9 if x>9 else x for x in (int(d)*(2-i%2) for i,d in enumerate(card)))
    if total%10: raise ValueError('شماره کارت معتبر نیست. ارقام را دوباره بررسی کنید.')
    if not re.fullmatch('[0-9]{24}',iban) or int(iban[2:]+'1827'+iban[:2])%97!=1:
        raise ValueError('شماره شبا معتبر نیست. ۲۴ رقم پس از IR را بررسی کنید.')
    if not 2<=len(holder)<=80 or not any(ch.isalpha() for ch in holder) or any(unicodedata.category(ch)=='Cf' and ch!='\u200c' for ch in holder):
        raise ValueError('نام صاحب کارت را کامل وارد کنید.')
    bank={'card':card,'iban':'IR'+iban,'holder':holder}
    if bank!=bank_details(): put('bank_v1',json.dumps(bank))
def invoice(o,b):
    if not b or int(o['price'])<=0 or o['state']!='pending' or o['tracking']: return None
    key=pay_signer.dumps([o['id'],hashlib.sha256(json.dumps(b).encode()).hexdigest(),str(o['price'])])
    url=f'https://{host}:8443/payment#{key}'
    service='تمدید اشتراک '+o['account'] if o['account'] else 'اشتراک جدید'
    message=(f"Behno-VPN🚀 | سفارش #{o['id']}\nسلام! مشخصات سرویس شما\n"
             f"{service} • {o['title']}\n{o['gb']} گیگابایت • {o['days']} روز\n"
             f"مبلغ نهایی: {int(o['price'])*10:,} ریال ({int(o['price']):,} تومان)\n"
             "برای مشاهده مشخصات بانکی و ثبت رسید، این لینک خصوصی را در مرورگر باز کنید. اعتبار لینک ۴۸ ساعت است.\n"+url)
    return dict(message=message,url=url,key=key)
def resolve_pay(key):
    b=bank_details()
    order_id,revision,cost=pay_signer.loads(key,max_age=48*3600)
    if not b or revision!=hashlib.sha256(json.dumps(b).encode()).hexdigest(): raise ValueError()
    o=rows('SELECT * FROM orders WHERE id=? AND price=?',int(order_id),str(cost))[0]
    if int(o['price'])<=0: raise ValueError()
    return o,b
@app.route('/payment',methods=['GET','POST'])
def payment():
    if request.method=='GET': return render_template('index.html',page='payment')
    key=request.form.get('key','').strip()
    try: o,b=resolve_pay(key)
    except (BadData,ValueError,TypeError,IndexError):
        flash('لینک پرداخت معتبر نیست یا اعتبار آن تمام شده است. از مدیر لینک تازه بگیرید.')
        return render_template('index.html',page='payment'),400
    if request.form.get('poll')=='1': return dict(state=o['state'],sent=bool(o['tracking']))
    error=None
    if 'submit_receipt' in request.form and o['state']=='pending' and not o['tracking']:
        try:
            receipt(o['id'],digits(request.form['tracking'].strip()),request.files['image'])
            o,b=resolve_pay(key)
        except (ValueError,OSError,KeyError,ImageBomb):
            error='کد پیگیری ۵ تا ۳۲ رقمی و تصویر معتبر لازم است. رسید تکراری پذیرفته نمی‌شود.'
    return render_template('index.html',page='payment',o=o,bank=b,key=key,error=error,rial=int(o['price'])*10)
from PIL.Image import DecompressionBombError as ImageBomb
@app.errorhandler(413)
def too_large(e):
    return 'حجم فایل زیاد است. به صفحه پرداخت برگردید و تصویر کوچک‌تری انتخاب کنید.',413
@app.post('/do')
def action():
    f=request.form
    a=f['action']
    i=f.get('id','')
    n=f.get('name','')
    dest='/?p='+f.get('page','home')
    try:
        if a=='logout':
            session.clear()
            return redirect('/login')
        if a=='create':
            _,phone,password=mobile.register(f.get('phone',''),f['gb'],f['days'])
            return home((phone,password))
        elif a=='mobile':
            return home(mobile.rotate(n,f['phone']))
        elif a=='revoke_mobile':
            if f.get('confirm')!='yes': raise ValueError()
            with db() as c: c.execute('DELETE FROM mobile_accounts WHERE account=?',(n,))
        elif a=='delete': delete_user(n,f.get('verify',''))
        elif a=='plan': plan(f['title'],f['gb'],f['days'],f['price'],i or 0)
        elif a=='toggleplan': toggle(i)
        elif a=='discount': discount(f['code'],f['pct'],f['cap'],f['days'])
        elif a=='togglecode': coupon_toggle(i)
        elif a in ('edit','toggle','reset'):
            if a=='reset' and f.get('confirm')!='yes': raise ValueError()
            adjust(n,f.get('gb',''),f.get('days',''),a)
        elif a=='issue': session['show']='/start '+issue(n)
        elif a=='unlink': unlink(n)
        elif a=='upload': receipt(i,digits(f['tracking'].strip()),request.files['image'])
        elif a in ('approve','reject'):
            if f.get('confirm')!='yes': raise ValueError()
            decide(int(i),a=='approve')
        elif a=='card':
            try: save_bank(f)
            except ValueError as err:
                flash(str(err))
                return redirect(dest+'#bank')
            flash('اطلاعات بانکی ذخیره شد.')
            return redirect(dest+'#bank')
        elif a=='password':
            if not check_password_hash(get('hash'),f['old']) or len(f['new'])<12: raise ValueError()
            put('hash',generate_password_hash(f['new']))
            put('version',secrets.token_hex())
            session.clear()
            return redirect('/login')
        elif a=='token':
            t=f['token'].strip()
            if not re.fullmatch(r'[0-9]{5,15}:[A-Za-z0-9_-]{30,80}',t): raise ValueError()
            url='https://api.telegram.org/bot'+t+'/'
            result=requests.get(url+'getMe',timeout=6).json()['result']
            if requests.get(url+'getWebhookInfo',timeout=6).json()['result']['url']: raise ValueError()
            if get('botid')!=str(result['id']):
                put('offset',0)
                unlink('@admin')
            put('botid',result['id'])
            put('bot',result['username'])
            put('token',t)
        else: raise ValueError()
        flash('انجام شد.')
    except AccountError as err: flash(str(err))
    except Exception: flash('عملیات انجام نشد. ورودی‌ها، وضعیت سفارش و تنظیمات را بررسی کنید.')
    return redirect(dest)

@app.get('/api/stats')
def stats_api():
    from metrics import stats
    span=request.args.get("span",3600,type=int)
    if span not in (900,3600,21600,86400,604800): abort(400)
    d=live()
    online=time.time()-d.get("time",0)<30
    traffic=d.get("users",{}) if online else usage()
    accounts=[]
    for name,u in users().items():
        v=traffic.get(name,{})
        end=u.get('expires')
        days=(dt.date.fromisoformat(end[:10])-dt.date.today()).days if end else None
        accounts.append(dict(days=days,expires=end,devices=v.get('devices',0),name=name,enabled=u.get("enabled",True),used=v.get("bytes",0),quota=float(u.get("quota_gb") or 0)*2**30,today=sum(v.get("today_bytes",[])),sessions=v.get("sessions",0),up=v.get("up_bps",0),down=v.get("down_bps",0)))
    if request.args.get('view')=='users': return dict(accounts=accounts,online=online,now=int(time.time()))
    try: history=json.loads((data/'usage.json').read_text())
    except (OSError,ValueError): history={}
    week=[]
    for offset in range(6,-1,-1):
        day=(dt.date.today()-dt.timedelta(days=offset)).isoformat()
        values=[history.get(u['name'],{}).get('days',{}).get(day) for u in accounts]
        week.append([day,sum(x[0] for x in values if x),sum(x[1] for x in values if x)])
    return dict(alerts=bool(get('admin') and get('token') and get('health')=='متصل'),week=week,**stats(span),online=online,wg=online and d.get("wireguard",{}).get("running",False),accounts=accounts,orders=rows("SELECT count(*) AS n FROM orders WHERE state='pending'")[0]["n"],sessions=len(d.get("sessions",[])) if online else 0,telegram=bool(get("token")) and get("health")=="متصل")

@app.get('/api/link/<name>')
def account_link(name):
    if name not in users(): abort(404)
    return dict(uri=link(name))

app.add_url_rule('/api/mobile/login', 'mobile_login', mobile.login, methods=['POST'])
app.add_url_rule('/profile/<name>/<kind>', 'export_profile', mobile.export, methods=['GET'])

@app.context_processor
def account_details():
    if request.endpoint=='home' and request.args.get('p')=='users':
        return dict(phones=mobile.phones(), has_ovpn=(base/'client.ovpn').exists(),
                    bridge_host=host)
    return {}
