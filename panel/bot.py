from core import *
import mobile
import requests
token=''
def api(method,photo=None,**args):
    if not token or get('token')!=token: raise RuntimeError()
    r=requests.post('https://api.telegram.org/bot'+token+'/'+method,json=args if not photo else None,data=args if photo else None,files={'photo':('receipt.jpg',photo,'image/jpeg') if photo[:2]==bytes([255,216]) else ('profile.png',photo,'image/png')} if photo else None,timeout=22)
    if r.status_code==403 and method=='sendMessage': return
    result=r.json()
    if 'message is not modified' in result.get('description',''): raise RuntimeError('same')
    return result['result']
editing=None
def button(text,cmd):
    item=dict(text=text,callback_data=cmd)
    action=cmd.split(':')[0]
    if action in ('cancel','reject','switch'): item['style']='danger'
    elif action in ('paid','submit','verified','store','newcode','plan','quote'): item['style']='success'
    elif action in ('mine','panel','summary','qr','orders','edit','discount'): item['style']='primary'
    return item
def buttons(*lines):
    return {'inline_keyboard':[[button(text,cmd) for text,cmd in line] for line in lines]}
def say(chat,text,*lines):
    args=dict(chat_id=chat,text=text,reply_markup=buttons(*lines))
    if editing and editing[0]==chat:
        try: return api('editMessageText',message_id=editing[1],**args)
        except RuntimeError as err:
            if str(err)=='same': return
        except Exception: pass
    api('sendMessage',**args,protect_content=True)
home=[('⌂  خانه','home')]
back=[('⚙️  مدیریت','panel')]
def bar(value):
    p=max(0,min(100,value))
    n=round(p/10)
    return '▰'*n+'▱'*(10-n)+f'   {p:.1f}٪'
def account(n):
    v=usage().get(n,{})
    quota=float(users()[n].get('quota_gb') or 0)
    today=sum(v.get('today_bytes',[]))/2**20
    meter='\n'+bar(v.get('bytes',0)*100/(quota*2**30)) if quota else ''
    return report(n)+meter+f'\n\nامروز   {today:.2f} MiB   •   نشست فعال   {v.get("sessions",0)}'
def prompt(chat,cmd,text):
    put('flow:'+chat,json.dumps([cmd,time.time()+900]))
    say(chat,text,home)
def choose(chat,key,values):
    put('flow:'+chat,json.dumps(['wizard:'+json.dumps([key,values],ensure_ascii=False),time.time()+900]))
    kind,ident=key.split(':',1)
    steps={'account':['شماره تماس را با ۰۹ یا کد کشور وارد کنید. رمز را سیستم می‌سازد.','حجم کل را به گیگابایت بنویسید. صفر یعنی نامحدود.','تعداد روز اعتبار را وارد کنید. صفر یعنی بدون انقضا.'],
           'bundle':['نام بسته را بنویسید.','حجم بسته به گیگابایت؟','مدت اعتبار به روز؟','قیمت به تومان؟'],
           'limits':['سقف کل جدید به گیگابایت؟ صفر برای نامحدود و - برای حفظ مقدار فعلی.','چند روز از امروز؟ صفر برای نامحدود و - برای حفظ تاریخ فعلی.']}
    fields=steps[kind]
    title={'account':'ساخت حساب','bundle':'تعریف یا ویرایش طرح','limits':'ویرایش '+ident}[kind]
    example=''
    if ident and kind=='bundle' and ident!='0':
        p=rows("SELECT * FROM plans WHERE id=?",ident)[0]
        example=f"\nفعلی: {p['title']} • {p['gb']} GB • {p['days']} روز • {p['price']} تومان"
    if kind=='limits': example='\n'+account(ident)
    if len(values)<len(fields):
        return say(chat,f"✦ {title}  |  {len(values)+1} از {len(fields)}{example}\n\n"+fields[len(values)],[('انصراف','panel')])
    num=secrets.token_hex(6)
    put('review:'+chat,json.dumps([num,key,values,time.time()+900]))
    labels={'account':['نام حساب','حجم کل (GB)','مدت (روز)'],'bundle':['نام طرح','حجم (GB)','مدت (روز)','تومان'],'limits':['سقف (GB)','روز از امروز']}[kind]
    return say(chat,'ثبت نهایی • '+title+'\n\n'+'\n'.join(f'{label}  ·  {v}' for label,v in zip(labels,values)),[('✅ ذخیره','save:'+num),('انصراف','panel')])
def advance(chat,cmd,text):
    key,values=json.loads(cmd[7:])
    kind=key.split(':')[0]
    v=text.strip()
    try:
        if not values and kind=='account':
            v=mobile.normalize(v)
            if v in mobile.phones().values() or v[1:] in users(): raise ValueError()
        elif not values and kind=='bundle':
            if not 1<=len(v)<=36 or '\n' in v: raise ValueError()
        elif not (kind=='limits' and v=='-'):
            x=int(v.replace(',','').replace('٬',''))
            idx=len(values)+(1 if kind=='limits' else 0)
            if not (1 if kind=='bundle' else 0)<=x<=[0,100000,3650,1000000000][idx]: raise ValueError()
            v=str(x)
    except ValueError:
        return say(chat,'مقدار معتبر نیست یا نام حساب تکراری است. دوباره وارد کنید.',[('انصراف','panel')])
    return choose(chat,key,values+[v])
def confirm(chat,nonce):
    expected,key,v,until=json.loads(get('review:'+chat))
    if nonce!=expected or time.time()>until: raise ValueError()
    put('review:'+chat,'')
    kind,ident=key.split(':',1)
    if kind=='bundle':
        plan(*v,pid=int(ident))
        return dispatch(chat,cb='plans')
    if kind=='account':
        ident,number,password=mobile.register(*v)
        send_login(chat,number,password)
    else: adjust(ident,*['' if x=='-' else x for x in v])
    return dispatch(chat,cb='user:'+ident)
def owns(chat,n):
    return bool(rows("SELECT 1 FROM owners WHERE account=? AND chat=?",n,chat)) and n in users()
def pick(chat,target=''):
    if target and not owns(chat,target): raise ValueError()
    plans=rows("SELECT * FROM plans WHERE active ORDER BY id DESC LIMIT 50")
    title='🔄 تمدید '+target if target else '🛍 خرید حساب جدید'
    caption='\n\nبرای دیدن جزئیات یک طرح انتخاب کنید.' if plans else '\nفعلاً طرح فعالی وجود ندارد.'
    return say(chat,title+caption,*[[(f"{p['title']} • {p['gb']} GB • {p['days']} روز • {int(p['price']):,} تومان",f"p:{p['id']}:{target}")] for p in plans],home)
def plans_admin(chat):
    items=rows('SELECT * FROM plans ORDER BY id DESC LIMIT 40')
    return say(chat,'📦 مدیریت طرح‌ها\n\nبرای ویرایش روی نام طرح بزنید. دکمهٔ کناری فروش آن را تغییر می‌دهد.',[('＋ ایجاد طرح جدید','bundle:0')],*[[(f"{p['title']} • {p['gb']} GB • {p['days']} روز",'bundle:'+str(p['id'])),('توقف' if p['active'] else 'عرضه','pt:'+str(p['id']))] for p in items],back)
def shortcuts(chat,admin):
    general={'apps':'Behno-VPN Android / iOS','start':'شروع و راهنما','accounts':'حساب‌ها، لینک و QR','buy':'مشاهده طرح‌ها','renew':'تمدید اشتراک','orders':'سفارش‌های من','id':'شناسه من'}
    extra={'admin':'پنل مدیریت','newaccount':'ساخت حساب','users':'ویرایش حساب و کانفیگ','plans':'مدیریت طرح‌ها','newplan':'تعریف طرح','monitor':'مانیتورینگ سرور','sales':'درخواست‌های مشتریان'}
    commands=(extra|general) if admin else general
    api('setMyCommands',commands=[dict(command=k,description=v) for k,v in commands.items()],scope=dict(type='chat',chat_id=chat) if chat else dict(type='default'))
import io
def payment_order(chat,i):
    records=rows('SELECT * FROM orders WHERE id=? AND chat=?',int(i),str(chat))
    if not records: raise ValueError()
    return records[0]
def description(o):
    kind='تمدید '+o['account'] if o['account'] else 'اشتراک جدید'
    return (f"سفارش #{o['id']}  •  {kind}\n"
            f"💎 {o['title']}  |  {o['gb']} گیگابایت  •  {o['days']} روز\n"
            f"💰 مبلغ نهایی{' پس از تخفیف' if o['coupon'] else ''}: {int(o['price'])*10:,} ریال\n"
            f"معادل {int(o['price']):,} تومان")
def invoice_message(chat,i):
    o=payment_order(chat,i)
    if o['state']!='pending':
        return say(chat,'وضعیت سفارش: '+state(o['state']),home)
    if o['tracking'] or not int(o['price']):
        return say(chat,description(o)+'\n\n'+('✅ رسید ثبت شده است.' if o['tracking'] else 'نیازی به واریز نیست.')+' درخواست در انتظار تأیید است.',[('پیگیری','list')],home)
    bank=json.loads(get('bank_v1') or '{}')
    if not bank.get('card'):
        return say(chat,'اطلاعات واریز هنوز ثبت نشده است. لطفاً با پشتیبانی تماس بگیرید.',[('پشتیبانی','help')],home)
    card=bank['card']
    rial=str(int(o['price'])*10)
    body=('Behno-VPN  |  پرداخت سفارش\n\n'+description(o)+
          '\n\n💳 شماره کارت\n'+ ' '.join(card[k:k+4] for k in range(0,16,4))+
          '\n👤 به نام '+bank['holder']+'\nشماره شبا\n'+bank['iban']+
          '\n\nپیش از انتقال، نام صاحب کارت و مبلغ را بررسی کنید. بعد از واریز «پرداخت کردم» را بزنید و عکس رسید را همین‌جا بفرستید.')
    lines=[[{'text':'📋 کپی مبلغ به ریال','copy_text':{'text':rial}},
            {'text':'💳 کپی شماره کارت','copy_text':{'text':card}}],
           [button('✅ پرداخت کردم','paid:'+str(i))],
           [button('سفارش‌های من','list'),button('خانه','home')]]
    return api('sendMessage',chat_id=chat,text=body,reply_markup={'inline_keyboard':lines})
def ask_receipt(chat,i):
    o=payment_order(chat,i)
    if o['state']!='pending' or o['tracking'] or not int(o['price']): return invoice_message(chat,i)
    put('flow:'+chat,json.dumps(['proof:'+str(i),time.time()+1800]))
    return say(chat,f"📷 عکس رسید سفارش #{i} را همین‌جا به صورت عکس ارسال کنید.\nمبلغ: {int(o['price'])*10:,} ریال\n\nشماره کارت مبدأ و موجودی را بپوشانید. مبلغ، زمان و شماره پیگیری خوانا باشند. تصویر برای مدیر ارسال می‌شود. پس از بررسی، نتیجه را همین‌جا اعلام می‌کنیم.",[('بازگشت به فاکتور','bill:'+str(i))],home)
def receive_proof(chat,msg):
    pending=json.loads(get('flow:'+chat) or '["",0]')
    if not pending[0].startswith('proof:') or pending[1]<time.time():
        return say(chat,'برای ارسال رسید، از «سفارش‌های من» فاکتور را باز کنید و «پرداخت کردم» را بزنید.',[('سفارش‌های من','list')],home)
    i=int(pending[0].partition(':')[2])
    o=payment_order(chat,i)
    if o['state']!='pending' or o['tracking'] or not int(o['price']): return invoice_message(chat,i)
    picks=[x for x in msg.get('photo',[]) if x.get('file_size',0)<=4194304]
    doc=msg.get('document',{})
    if not picks and doc.get('mime_type') in ('image/jpeg','image/png','image/webp'): picks=[doc]
    if not picks: return say(chat,'لطفاً یک عکس رسید تا ۴ مگابایت بفرستید.',home)
    try:
        meta=api('getFile',file_id=picks[-1]['file_id'])
        if meta.get('file_size',0)>4194304: raise ValueError()
        path=meta['file_path']
        with requests.get('https://api.telegram.org/file/bot'+token+'/'+path,timeout=15,stream=True) as resp:
            resp.raise_for_status()
            raw=io.BytesIO()
            for chunk in resp.iter_content(65536):
                raw.write(chunk)
                if raw.tell()>4194304: raise ValueError()
        raw.seek(0)
        receipt(i,None,raw)
    except Exception as exc:
        print('Receipt rejected:',type(exc).__name__,flush=True)
        return say(chat,'تصویر ثبت نشد. یک عکس معتبر و غیرتکراری تا ۴ مگابایت ارسال کنید. اگر قبلاً رسید فرستاده‌اید، وضعیت سفارش را ببینید.',[('سفارش‌های من','list')],home)
    put('flow:'+chat,'')
    return say(chat,f'✅ رسید سفارش #{i} ثبت شد و در صف بررسی مدیر است. لطفاً دوباره واریز نکنید.',[('پیگیری سفارش','list')],home)
def admin_photo(chat,i):
    if not chat or chat!=get('admin'): raise ValueError()
    o=rows('SELECT * FROM orders WHERE id=?',int(i))[0]
    if not o['receipt'] or not re.fullmatch('[a-f0-9]{32}\\.jpg',o['receipt']): raise ValueError()
    caption='🧾 رسید مشتری\n'+description(o)+'\nشناسه تلگرام: '+o['chat']
    if not o['tracking'].startswith('img:'): caption+='\nشماره پیگیری: '+o['tracking']
    caption+='\n\nپیش از تأیید، واریز را با گردش حساب تطبیق دهید.'
    actions=[[button('بررسی و تأیید','review:'+str(i)),button('رد رسید','deny:'+str(i))]] if o['state']=='pending' else []
    return api('sendPhoto',photo=(base/o['receipt']).read_bytes(),chat_id=chat,caption=caption,protect_content=True,reply_markup=json.dumps({'inline_keyboard':actions+[back]}))

def downloads(chat):
    lines=[
        [dict(text='دانلود مستقیم اندروید',url=f'https://{host}:8443/apps/Behno-VPN.apk')],
        [dict(text='دانلود جایگزین از گیت‌هاب',url='https://github.com/Behnam-Bashiri/Behno-VPN/releases/download/mobile-1.0.0/Behno-VPN.apk')],
        [dict(text='نصب WireGuard برای آیفون',url='https://www.wireguard.com/install/')],
        [button('حساب‌ها و فایل‌های اتصال','mine')],[button('خانه','home')]]
    return api('sendMessage',chat_id=chat,text=(
        f'Behno-VPN\nآدرس سرور: {host}\n\n'
        'اندروید ۸ به بالا: اپ را نصب کنید. ورود با شماره را بزنید و آدرس سرور، شماره و رمز را وارد کنید. '
        'پروفایل را انتخاب کنید و مجوز VPN را بدهید.\n\n'
        'آیفون: نسخه اختصاصی هنوز امضای اپل ندارد. WireGuard را نصب کنید. از حساب خود فایل conf را بگیرید و با WireGuard باز کنید.'),
        reply_markup={'inline_keyboard':lines})


def send_login(chat,number,password):
    return api('sendMessage',chat_id=chat,protect_content=True,
               text=f'اطلاعات محرمانه ورود به اپ\nسرور: {host}\nشماره: {number}\nرمز جدید: {password}\nاین رمز را نگه دارید و پیام را حذف کنید.',
               reply_markup=buttons([('دانلود برنامه','apps')],home))


def handle_contact(chat,contact):
    state,until=json.loads(get('flow:'+chat) or '["",0]')
    if not state.startswith('phone:') or until<time.time() or str(contact.get('user_id'))!=chat:
        return say(chat,'از بخش حساب‌ها، شماره خودتان را با دکمه اشتراک شماره ارسال کنید.',home)
    put('flow:'+chat,'')
    api('sendMessage',chat_id=chat,text='شماره دریافت شد.',reply_markup={'remove_keyboard':True})
    try:
        number,password=mobile.rotate(state[6:],'+'+contact['phone_number'].lstrip('+'),chat)
    except AccountError as err:
        return say(chat,str(err),home)
    return send_login(chat,number,password)


def profile_action(chat,cb):
    parts=cb.split(':')
    action,n=parts[:2]
    owner_ok=owns(chat,n)
    if not owner_ok and not (chat==get('admin') and n in users()):
        return say(chat,'این حساب در دسترس نیست.',home)
    user=users()[n]
    if not mobile.active(user):
        return say(chat,account(n),home)
    if action=='contact' and owner_ok:
        put('flow:'+chat,json.dumps(['phone:'+n,time.time()+180]))
        return api('sendMessage',chat_id=chat,
                   text='با ارسال شماره خودتان، رمز قبلی ورود اپ باطل و رمز جدید ساخته می‌شود. تا سه دقیقه فرصت دارید.',
                   reply_markup={'keyboard':[[{'text':'ارسال شماره خودم و ساخت رمز','request_contact':True}]],
                                 'resize_keyboard':True,'one_time_keyboard':True})
    configs=mobile.profiles(user,wait=action=='profiles' or parts[-1]=='wireguard')
    if not mobile.active(users().get(n)) or (chat!=get('admin') and not owns(chat,n)):
        return say(chat,'دسترسی به حساب تغییر کرده است.',home)
    if action=='profiles':
        labels={'wireguard':'WireGuard • .conf','vless':'VLESS • لینک و فایل',
                'trojan':'Trojan • لینک و فایل','openvpn':'OpenVPN • .ovpn'}
        lines=[[(labels[k],f'file:{n}:{k}')] for k in labels if k in configs]
        if owner_ok: lines.append([('ساخت یا تغییر رمز با شماره تلگرام','contact:'+n)])
        note='' if 'openvpn' in configs else '\nOpenVPN فقط برای حساب‌های بدون محدودیت حجم، سرعت و دستگاه در دسترس است.'
        return say(chat,'پروفایل‌های خصوصی '+n+'\nفایل‌ها را برای دیگران نفرستید.'+note,
                   *lines,[('دانلود و راهنمای اپ','apps')],home)
    if action!='file' or len(parts)!=3 or parts[2] not in configs:
        return say(chat,'این پروفایل در حال حاضر در دسترس نیست.',home)
    kind=parts[2]
    content=configs[kind]
    ext={'wireguard':'conf','openvpn':'ovpn'}.get(kind,'txt')
    filename=f'Behno-VPN-{kind}.{ext}'
    if not token or get('token')!=token: raise RuntimeError()
    result=requests.post('https://api.telegram.org/bot'+token+'/sendDocument',
        data={'chat_id':chat,'caption':f'{n} • {kind} | این فایل خصوصی است.'},
        files={'document':(filename,content.encode(),'application/octet-stream')},timeout=25)
    if not result.json().get('ok'): raise RuntimeError()
    if kind in ('vless','trojan'):
        return api('sendMessage',chat_id=chat,text=content,protect_content=True,
                   link_preview_options={'is_disabled':True},reply_markup=buttons([('پروفایل‌های دیگر','profiles:'+n)],home))
    if kind=='openvpn':
        return api('sendMessage',chat_id=chat,protect_content=True,
                   text=f'فایل را در OpenVPN وارد کنید. این مشخصات فقط برای اتصال VPN است.\nنام کاربری: {n}\nرمز اتصال: {user["password"]}')
    return say(chat,'در WireGuard گزینه افزودن تونل از فایل را بزنید و فایل conf را انتخاب کنید.',
               [('پروفایل‌های دیگر','profiles:'+n)],home)


def dispatch(chat,text='',cb=''):
    admin=chat==get('admin')
    flow='flow:'+chat
    pending=json.loads(get(flow) or '["",0]')
    if pending[1]<time.time(): pending=['',0]
    if text in ('/apps','/download') or cb=='apps': return downloads(chat)
    if cb.startswith(('profiles:','file:','contact:')):
        return profile_action(chat,cb)
    if text.startswith('/'):
        key=text.split()[0].split('@')[0].lower()
        cmds={'/start':'home','/menu':'home','/accounts':'mine','/buy':'store','/renew':'renew','/orders':'list','/admin':'panel','/newaccount':'create','/users':'users','/plans':'plans','/newplan':'bundle:0','/monitor':'summary','/sales':'orders'}
        if key in cmds: cb=cmds[key]
    if admin and text and not cb and pending[0].startswith('wizard:') and '|' not in text: return advance(chat,pending[0],text)
    put(flow,'')
    if cb in ('panel','home'): put('review:'+chat,'')
    if text.startswith('/start '):
        claim(chat,text.split(maxsplit=1)[1])
        admin=chat==get('admin')
        return dispatch(chat,cb='panel' if admin else 'mine')
    if text=='/start' or text=='/menu': cb='home'
    if text=='/id': return say(chat,'شناسه شما: '+chat,home)
    if cb in ('home','bind','mine','renew') or (not cb and pending[0]=='bind'):
        names=rows('SELECT account FROM owners WHERE chat=? ORDER BY account',chat)
        opened=rows("SELECT id,tracking FROM orders WHERE chat=? AND state='pending'",chat)
        if cb in ('mine','renew') and names:
            renewal=cb=='renew'
            label='کدام اشتراک را تمدید می‌کنید؟' if renewal else 'برای دیدن مصرف، لینک و QR، حساب را انتخاب کنید.'
            prefix='renew:' if renewal else 'my:'
            return say(chat,label,*[[(n['account'],prefix+n['account'])] for n in names],home)
        title='به Behno-VPN خوش آمدید!\n\n'
        actions=[[('Behno-VPN | Android / iOS','apps')]]
        if names or admin:
            actions.append([('📊 حساب‌ها و کانفیگ','mine'),('🔄 تمدید','renew')])
        if opened:
            order_row=opened[0]
            text_state='رسید شما ثبت شده و در انتظار بررسی است.' if order_row['tracking'] else 'درخواست شما ثبت شده و در انتظار بررسی است.'
            title+=f"سفارش #{order_row['id']} • {text_state}\nوضعیت را در «سفارش‌های من» ببینید."
            if not order_row['tracking']: actions.append([('💳 مشاهده فاکتور','bill:'+str(order_row['id']))])
            actions.append([('🧾 سفارش‌های من','list')])
        else:
            if names:
                title+='برای دریافت لینک، QR و گزارش مصرف، «حساب‌ها و کانفیگ» را انتخاب کنید.'
            elif cb in ('mine','renew'):
                title+='هنوز اشتراکی در این حساب تلگرام ثبت نشده است. می‌توانید طرح‌ها را ببینید یا برای پیگیری خرید قبلی به پشتیبانی پیام بدهید.'
            else:
                title+='برای شروع، «مشاهده طرح‌ها و خرید» را بزنید. پس از تأیید سفارش، لینک و QR اشتراک همین‌جا در دسترس شماست.'
            actions.extend([[('🛍 مشاهده طرح‌ها و خرید','store')],[('🧾 سفارش‌های من','list')]])
        actions.append([('💬 پشتیبانی','help')])
        if admin:
            title='Behno-VPN | مدیریت\n\nبرای مدیریت سرویس‌ها یا بررسی سفارش‌ها، یکی از گزینه‌های زیر را انتخاب کنید.'
            actions=[back,[('➕ ساخت حساب','create'),('👥 ویرایش حساب‌ها','users')],[('📦 طرح‌ها','plans'),('📈 مانیتورینگ','summary')],[('🛎 سفارش مشتریان','orders'),('🎟 کد تخفیف','codes')]]+actions
        return say(chat,title,*actions)
    if cb=='help': return prompt(chat,'support','پیام خود را بنویسید. رمز یا کلید خصوصی نفرستید.')
    if cb=='store': return pick(chat)
    if cb.startswith('renew:'): return pick(chat,cb[6:])
    if cb.startswith('p:'):
        selection=cb[2:]
        pid=int(selection.split(':')[0])
        target=selection.partition(':')[2]
        if target and not owns(chat,target): raise ValueError()
        p=rows("SELECT * FROM plans WHERE active AND id=?",pid)[0]
        return say(chat,("🔄 تمدید "+target+"\n" if target else "حساب جدید\n")+f"💎 {p['title']}\n📦 {p['gb']} GB  •  📆 {p['days']} روز\n{int(p['price']):,} تومان",[('ادامه','quote:'+selection),('🎟 کد تخفیف','discount:'+selection)],home)
    if cb.startswith('discount:'): return prompt(chat,cb,'کد تخفیف را وارد کنید.')
    if cb.startswith('quote:') or (not cb and pending[0].startswith('discount:')):
        selection=(cb or pending[0]).partition(':')[2]
        pid=int(selection.partition(':')[0])
        target=selection.partition(':')[2]
        if target and not owns(chat,target): raise ValueError()
        code='' if cb else text.strip().upper()
        with db() as c:
            p=c.execute('SELECT * FROM plans WHERE id=? AND active',(pid,)).fetchone()
            if not p: raise ValueError()
            cost=quote(c,p,code,chat)
        nonce=secrets.token_hex(5)
        put('draft:'+chat,json.dumps([nonce,pid,code,[p['title'],p['gb'],p['days'],cost],time.time()+900,target]))
        notice=('🔄 تمدید '+target+' • لینک و QR قبلی حفظ می‌شوند.\nحجم و روزهای باقی‌مانده اضافه می‌شوند. اگر حساب نامحدود است پس از تأیید به طرح محدود تبدیل می‌شود.\n' if target else 'اشتراک جدید\n')
        return say(chat,notice+f"🧾 {p['title']} • {p['gb']} GB • {p['days']} روز\nمبلغ نهایی: {cost:,} تومان\nبا تأیید شما، درخواست برای بررسی ثبت می‌شود.",[('✅ ثبت درخواست','submit:'+nonce)],home)
    if cb.startswith('submit:'):
        nonce,pid,code,expected,until,target=json.loads(get('draft:'+chat))
        if nonce!=cb[7:] or time.time()>until: raise ValueError()
        if rows("SELECT id FROM orders WHERE chat=? AND state='pending'",chat):
            return say(chat,'یک سفارش باز دارید. ابتدا وضعیت آن را بررسی کنید.',[('پیگیری سفارش','list')],home)
        i=order(chat,pid,code,expected,target)
        put('draft:'+chat,'')
        return invoice_message(chat,i)
    if cb.startswith('bill:'): return invoice_message(chat,int(cb[5:]))
    if cb.startswith('paid:'): return ask_receipt(chat,int(cb[5:]))
    if pending[0].startswith('proof:') and not cb:
        return ask_receipt(chat,int(pending[0][6:]))
    if cb=='list':
        items=rows('SELECT * FROM orders WHERE chat=? ORDER BY id DESC LIMIT 10',chat)
        if not items: return say(chat,'هنوز سفارشی ثبت نکرده‌اید.',[('🛍 مشاهده طرح‌ها و خرید','store')],home)
        bills=[[('💳 فاکتور و ارسال رسید #'+str(o['id']),'bill:'+str(o['id']))] for o in items if o['state']=='pending' and not o['tracking'] and int(o['price'])]
        return say(chat,'🧾 آخرین درخواست‌ها\n'+'\n'.join(f"#{o['id']} • {o['title']} • {o['account'] or 'جدید'} • {state(o['state'])}" for o in items),*bills,*[[('لغو #'+str(o['id']),'cancel:'+str(o['id']))] for o in items if o['state']=='pending' and not o['tracking']],home)
    if cb.startswith('cancel:'):
        decide(int(cb[7:]),False,chat)
        return say(chat,'لغو شد.',home)
    if cb.startswith(('my:','qr:','uri:')):
        act,n=cb.split(':',1)
        if not owns(chat,n) and not (admin and act in ('qr','uri') and n in users()): raise ValueError()
        if not mobile.active(users()[n]): return say(chat,account(n),home)
        if act=='qr': return api('sendPhoto',photo=png(n),chat_id=chat,protect_content=True,caption='Behno-VPN • VLESS • '+n)
        if act=='uri': return api('sendMessage',chat_id=chat,text=link(n),reply_markup={'inline_keyboard':[[{'text':'📋 کپی لینک','copy_text':{'text':link(n)}}]]} if len(link(n))<=256 else None,link_preview_options={'is_disabled':True})
        return say(chat,account(n),[('WireGuard / VLESS / Trojan / OpenVPN','profiles:'+n)],[('📱 دریافت QR','qr:'+n),('🔗 لینک VPN','uri:'+n)],[('🔄 تمدید این حساب','renew:'+n)],[('↻  تازه‌سازی',cb),('بازگشت به حساب‌ها','mine')],home)
    if not cb and pending[0]=='support':
        manager=get('admin')
        if not manager: raise ValueError()
        say(manager,'💬 کاربر '+chat+'\n'+text[:1200],[('پاسخ','reply:'+chat)],back)
        return say(chat,'پیام ارسال شد.',home)
    if not admin: raise ValueError()
    if cb=='create': return choose(chat,'account:',[])
    if cb.startswith('bundle:'): return choose(chat,cb,[])
    if cb.startswith('limits:'): return choose(chat,cb,[])
    if cb.startswith('save:'): return confirm(chat,cb[5:])
    if cb.startswith('proof:'): return admin_photo(chat,int(cb[6:]))
    if cb.startswith('deny:'):
        return say(chat,'رد این رسید و بستن سفارش را تأیید می‌کنید؟',[('رد نهایی','reject:'+cb[5:])],back)
    if cb=='summary':
        from metrics import stats
        info=stats(900)
        t,cpu,ram,rx,tx,disk=info['last']
        if time.time()-t>40: return say(chat,'داده‌های سرور به‌روز نیستند.',back)
        return say(chat,f"🖥  وضعیت سرور   •   Behno-VPN\n\nپردازنده\n{bar(cpu)}\nرم\n{bar(ram)}\nدیسک\n{bar(disk)}\n\n↓ دریافت   {rx/1024:.1f} KiB/s\n↑ ارسال   {tx/1024:.1f} KiB/s\nنشست‌ها   {len(live().get('sessions',[]))}",[('↻  دریافت آمار جدید','summary')],back)
    if cb=='panel':
        return say(chat,'⚙️  مدیریت Behno-VPN\n\nتعداد حساب‌ها  '+str(len(users()))+'   •   سفارش باز  '+str(len(rows("SELECT id FROM orders WHERE state=\'pending\'"))),[('📈  وضعیت لحظه‌ای سرور','summary')],[('➕ ساخت حساب','create'),('➕ تعریف طرح','bundle:0')],[('📦 بسته‌ها','plans'),('🎟 تخفیف‌ها','codes')],[('👤 کاربران','users'),('🧾 سفارش‌ها','orders')],home)
    if cb=='plans': return plans_admin(chat)
    if cb.startswith('plan:'): return prompt(chat,cb,'نام | گیگابایت | روز | قیمت به تومان\nمثال: ماهانه | 30 | 30 | 120000')
    if cb.startswith('pt:'):
        toggle(int(cb[3:]))
        return dispatch(chat,cb='plans')
    if cb=='codes':
        items=rows('SELECT * FROM discounts ORDER BY rowid DESC LIMIT 35')
        return say(chat,'تخفیف‌ها • برای ویرایش، کد قبلی را دوباره ثبت کنید.',[('＋ ثبت کد','newcode')],*[[(f"{p['code']} • {p['pct']}% • "+('توقف' if p['active'] else 'فعال'),'ct:'+p['code'])] for p in items],back)
    if cb=='newcode': return prompt(chat,cb,'کد | درصد | تعداد استفاده | روز اعتبار\nمثال: VIP20 | 20 | 10 | 7')
    if cb.startswith('ct:'):
        coupon_toggle(cb[3:])
        return dispatch(chat,cb='codes')
    if cb=='users':
        return say(chat,'گزارش و مدیریت حساب‌ها',[('➕ ساخت حساب','create')],*[[(n,'user:'+n)] for n in list(users())[:80]],back)
    if cb.startswith('user:'):
        n=cb[5:]
        attached=bool(rows("SELECT 1 FROM owners WHERE account=?",n))
        return say(chat,account(n)+('\n🔗 متصل به تلگرام' if attached else '\nاتصال تلگرام ندارد'),[('WireGuard / VLESS / Trojan / OpenVPN','profiles:'+n)],[('✏️ حجم و مدت','limits:'+n),('تغییر وضعیت','switch:'+n)],[('📱 QR حساب','qr:'+n),('🔗 لینک VPN','uri:'+n)],[('اتصال به تلگرام کاربر','pair:'+n)],[('↻ گزارش مصرف',cb),('حساب‌ها','users')],back)
    if cb.startswith('edit:'): return prompt(chat,cb,'حجم کل به گیگابایت | روز از امروز\nصفر نامحدود و خط تیره بدون تغییر است. نمونه: 50 | 30')
    if cb.startswith('pair:'):
        n=cb[5:]
        if rows('SELECT 1 FROM owners WHERE account=?',n): return say(chat,'این حساب متصل است. برای واگذاری مجدد، ابتدا اتصال قبلی را در پنل وب لغو کنید.',back)
        code=issue(n)
        return api('sendMessage',chat_id=chat,text=f'اتصال خصوصی {n} • یک‌بارمصرف، اعتبار ۱۵ دقیقه\nاین لینک را فقط برای صاحب حساب بفرستید. پس از باز کردن لینک دکمه Start را بزند.\nhttps://t.me/{get("bot")}?start={code}',link_preview_options={'is_disabled':True})
    if cb.startswith('switch:'):
        adjust(cb[7:],'','','toggle')
        return dispatch(chat,cb='user:'+cb[7:])
    if cb=='orders':
        items=rows("SELECT * FROM orders WHERE state='pending' ORDER BY id LIMIT 40")
        return say(chat,'درخواست‌های باز' if items else 'درخواست بازی وجود ندارد.',*[[(f"#{o['id']} • {o['title']} • {o['chat']}",'ord:'+str(o['id']))] for o in items],back)
    if cb.startswith('ord:'):
        i=cb[4:]
        o=rows("SELECT * FROM orders WHERE state='pending' AND id=?",i)[0]
        lines=[]
        if o['receipt']: lines.append([('📷 نمایش رسید','proof:'+i)])
        if o['receipt'] or int(o['price'])==0:
            lines.append([('بررسی تأیید مدیر','review:'+i)])
        return say(chat,f"#{i} • {o['title']} • {o['gb']} GB • {o['days']} روز\nکاربر: {o['chat']} • {o['account'] or 'حساب جدید'}\nمبلغ: {o['price']} تومان\nوضعیت رسید: "+('ثبت شده' if o['receipt'] else 'بدون رسید'),*lines,[('رد درخواست','reject:'+i)],back)
    if cb.startswith('review:'):
        i=cb[7:]
        o=rows("SELECT * FROM orders WHERE state='pending' AND id=?",i)[0]
        if int(o['price']) and not o['receipt']: raise ValueError()
        return say(chat,f"سفارش #{i} • مبلغ {o['price']} تومان\nفقط پس از تطبیق مبلغ واریزی با گردش حساب تأیید کنید.",[('تأیید نهایی و ساخت حساب','verified:'+i)],back)
    if cb.startswith('verified:'):
        decide(int(cb[9:]),True)
        return say(chat,'سفارش فعال شد.',back)
    if cb.startswith('reject:'):
        decide(int(cb[7:]),False)
        return say(chat,'درخواست رد شد.',back)
    if cb.startswith('reply:'): return prompt(chat,cb,'متن پاسخ را وارد کنید.')
    cmd=pending[0]
    if cb or not text: raise ValueError()
    v=[x.strip() for x in text.split('|')]
    if cmd.startswith('plan:') and len(v)==4: plan(*v,pid=int(cmd[5:]))
    elif cmd=='newcode' and len(v)==4: discount(*v)
    elif cmd.startswith('edit:') and len(v)==2: adjust(cmd[5:],*['' if x=='-' else x for x in v])
    elif cmd.startswith('reply:'): say(cmd[6:],'پشتیبانی Behno-VPN\n'+text[:1500],home)
    else: raise ValueError()
    say(chat,'✅ انجام شد.',back)
def main():
    global token,editing
    scoped=None
    while True:
        try:
            t=get('token')
            if not t:
                time.sleep(3)
                continue
            if token!=t:
                token=t
                scoped=None
                try: shortcuts('',False)
                except Exception: pass
            current=get('admin')
            if current!=scoped:
                try:
                    if scoped: shortcuts(scoped,False)
                    if current: shortcuts(current,True)
                except Exception: pass
                scoped=current
            for item in rows("SELECT * FROM events ORDER BY id LIMIT 15"):
                if item['body'].startswith('receipt:'):
                    try:
                        if item['chat']==get('admin'):
                            admin_photo(item['chat'],int(item['body'][8:]))
                    except Exception as exc:
                        print('Receipt delivery:',type(exc).__name__,flush=True)
                        continue
                elif item['body'].startswith(('Behno-VPN - '+host, 'Behinovpn' + chr(0x1f680) + ' '+chr(8226)+' '+host)):
                    if item['chat']==get('admin'):
                        say(item['chat'],item['body'],[('📈 وضعیت لحظه‌ای','summary')],back)
                else:
                    say(item['chat'],item['body'],[('📊 حساب‌ها و کانفیگ','mine'),('🧾 سفارش‌ها','list')],home)
                with db() as c: c.execute("DELETE FROM events WHERE id=?",(item['id'],))
            updates=api('getUpdates',offset=int(get('offset') or 0),timeout=10,allowed_updates=['message','callback_query'])
            if token!=get('token'): continue
            if get('health')!='متصل': put('health','متصل')
            for update in updates:
                q=update.get('callback_query',{})
                msg=q.get('message') or update.get('message',{})
                who=q.get('from') or msg.get('from',{})
                chat=str(who.get('id',''))
                if msg.get('chat',{}).get('type')=='private' and str(msg['chat']['id'])==chat and chat.isdigit():
                    try:
                        if q:
                            try: api('answerCallbackQuery',callback_query_id=q['id'])
                            except Exception: pass
                        editing=(chat,msg['message_id']) if q and msg.get('text') else None
                        if not q and msg.get('contact'):
                            handle_contact(chat,msg['contact'])
                            put('offset',update['update_id']+1)
                            continue
                        if not q and (msg.get('photo') or msg.get('document')):
                            receive_proof(chat,msg)
                            put('offset',update['update_id']+1)
                            continue
                        dispatch(chat,msg.get('text','').strip() if not q else '',q.get('data',''))
                    except Exception as error:
                        print('Update failed:',type(error).__name__,flush=True)
                        try: say(chat,'این درخواست انجام نشد. دوباره از منوی اصلی تلاش کنید یا به پشتیبانی پیام بدهید.',home)
                        except Exception: pass
                    finally: editing=None
                put('offset',update['update_id']+1)
        except Exception:
            put('health','خطای اتصال؛ توکن و اجرای همزمان ربات را بررسی کنید')
            time.sleep(6)
if __name__=='__main__': main()
