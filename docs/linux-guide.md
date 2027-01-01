<div dir="rtl">

# راهنمای کامل نصب و استفاده از Behno-VPN در لینوکس

[← بازگشت به صفحهٔ اصلی](../README.md) · [جزئیات فنی و محدودیت‌ها](linux-client.md)

این راهنما از صفر شروع می‌کند: دستورهای پایهٔ لینوکس، نصب، تنظیم پروفایل، اتصال، آزمایش نشتی، اجرای خودکار و رفع مشکل.

## ۱. دستورهای پایهٔ لینوکس که لازم دارید

- **ترمینال** را باز کنید (Ctrl+Alt+T در اغلب توزیع‌ها). هر خط داخل کادرهای زیر یک دستور است؛ آن را کپی و با Enter اجرا کنید.
- `sudo` یعنی «با دسترسی مدیر». کلاینت برای تغییر فایروال، DNS و ساخت تونل به آن نیاز دارد. رمز خود کاربر لینوکس را می‌پرسد (هنگام تایپ چیزی نمایش داده نمی‌شود).
- `cd پوشه` به پوشه می‌رود، `ls` محتوای پوشه را نشان می‌دهد، `nano فایل` فایل را ویرایش می‌کند (ذخیره: Ctrl+O و Enter، خروج: Ctrl+X).
- `Ctrl+C` برنامهٔ در حال اجرا در ترمینال را متوقف می‌کند.

## ۲. پیش‌نیازها

- توزیع با systemd و هستهٔ دارای TUN و nftables (Ubuntu 22.04+، Debian 12+، Fedora، Arch و مشابه). معماری amd64 یا arm64.
- دسترسی root (sudo).
- یک **Behno-VPN Bridge نسخهٔ 0.9.5 یا بالاتر** که روی آن یک کاربر ساخته‌اید: آدرس (IP یا دامنه)، پورت (پیش‌فرض نصب جدید 443)، نام کاربری و رمز.

بسته‌های لازم:

```sh
# Ubuntu / Debian
sudo apt update && sudo apt install -y python3 python3-cryptography nftables git

# Fedora
sudo dnf install -y python3 python3-cryptography nftables git

# Arch
sudo pacman -S --needed python python-cryptography nftables git
```

بررسی کنید `python3 --version` حداقل 3.10 باشد و `sudo nft --version` جواب بدهد.

## ۳. نصب

۱. کد را بگیرید (یا بستهٔ منتشرشده را از [downloads](../downloads) باز کنید):

```sh
git clone https://github.com/Behnam-Bashiri/Behno-VPN.git
cd Behno-VPN
```

۲. نصب‌کننده را اجرا کنید:

```sh
sudo sh install_linux.sh
```

این دستور فایل‌ها را در `/opt/behno-vpn` می‌گذارد، دستور `behno-vpn-linux` را می‌سازد، سرویس systemd را در `/etc/systemd/system/` قرار می‌دهد و فایل پروفایل خالی `/etc/behno-vpn/profile.json` را می‌سازد (دسترسی 0600، فقط root).

۳. هستهٔ sing-box (نسخهٔ 1.12.25 با SHA-256 ثابت) هنگام اولین اتصال خودکار در `/opt/behno-vpn/bin` دانلود می‌شود. اگر سرور شما اینترنت آزاد ندارد، خودتان `sing-box` را در همان پوشه یا مسیر `PATH` بگذارید، یا مسیرش را در پروفایل با کلید `singbox` بدهید.

## ۴. تنظیم پروفایل

فایل را ویرایش کنید:

```sh
sudo nano /etc/behno-vpn/profile.json
```

نمونهٔ کامل:

```json
{
  "server": "bridge.example.com",
  "port": 443,
  "username": "ali",
  "password": "رمز-شما",
  "tls": true,
  "domain": "",
  "sni": "",
  "path": "/",
  "mode": "services",
  "services": ["ai"],
  "custom": [],
  "allow_lan": false,
  "block_quic": true,
  "singbox": ""
}
```

| کلید | معنی |
|---|---|
| `server` | آدرس بریج: IP یا دامنه (الزامی). |
| `port` | پورت بریج، همان که در پنل بریج نشان داده می‌شود. |
| `username` / `password` | کاربر بریج (الزامی). به‌جای نوشتن رمز در فایل می‌توانید متغیر `BEHNO_VPN_BRIDGE_PASSWORD` را بدهید؛ مقدار آن بر فایل غلبه دارد. |
| `tls` | `true` پیش‌فرض. فقط اگر سرور با `"tls": false` تنظیم شده، `false` کنید. |
| `domain` | اگر بریج گواهی معتبر (CA) دارد، دامنهٔ گواهی را بنویسید؛ گواهی باید معتبر باشد. خالی = گواهی خودامضای بریج با **pin در اولین اتصال** (اثر انگشت در لاگ چاپ می‌شود؛ آن را با اثر انگشت چاپ‌شده هنگام شروع سرور مقایسه کنید. تغییر بعدی گواهی رد می‌شود). |
| `sni` | نامی که در handshake TLS فرستاده می‌شود (برای سرور خودامضا؛ همچنان pin بررسی می‌شود). معمولاً خالی. |
| `path` | مسیر WebSocket؛ پیش‌فرض `/`. |
| `mode` | `services` (پیش‌فرض): فقط سرویس‌های انتخاب‌شده از بریج می‌روند و بقیه مستقیم‌اند. `full`: همهٔ ترافیک دستگاه از بریج می‌رود. |
| `services` | گروه‌ها برای حالت `services`: `ai` (ChatGPT، Claude، Gemini، Copilot و ...)، `telegram`، `meta` (واتساپ، اینستاگرام، فیسبوک)، `youtube`، `x`. مثال: `["ai", "telegram"]`. |
| `custom` | دامنه یا IP/CIDR اضافه، مثلاً `["example.org", "203.0.113.0/24"]`. |
| `allow_lan` | فقط در `full`: `true` یعنی شبکهٔ محلی (چاپگر، NAS، روتر) در دسترس بماند. DNS محلی همچنان بسته است. |
| `iran_direct` | فقط در `full`، پیش‌فرض `false`: سایت‌های داخلی (پسوند `.ir`، سرویس‌های داخلی فهرست و بازه‌های IP ایران) مستقیم و بقیه از تونل. فقط نام‌های داخلی از DNS اپراتور پرسیده می‌شوند؛ هر نام دیگری FakeIP می‌گیرد و بیرون تونل نمی‌رود. قفل fail-closed هیچ استثنایی ندارد. فهرست از `downloads/ir-routing.json` (میرورهای آپدیت، کش ۲۴ ساعته در `/var/lib/behno-vpn/regions`) گرفته می‌شود؛ تا اولین دانلود فقط فهرست دامنه‌های همراه برنامه به کار می‌رود. اپراتور ترافیک داخلی را می‌بیند و ممکن است ثبت کند. |
| `block_quic` | `true` پیش‌فرض؛ QUIC رد می‌شود و مرورگر به TCP برمی‌گردد. |
| `singbox` | مسیر دستی `sing-box` (اختیاری). |

انتخاب حالت:

- فقط می‌خواهید **هوش مصنوعی** بدون نشتی از بریج برود: همان پیش‌فرض (`services` با `["ai"]`).
- می‌خواهید کل دستگاه پشت بریج باشد: `"mode": "full"`.

اگر رمز را در فایل نمی‌نویسید، با سرویس systemd از `systemctl edit behno-vpn-linux` یک `Environment=BEHNO_VPN_BRIDGE_PASSWORD=...` اضافه کنید.

## ۵. بررسی بدون تغییر در سیستم

```sh
sudo behno-vpn-linux dry-run --print
```

تنظیمات sing-box و قوانین فایروال تولیدشده را نشان می‌دهد و چیزی را تغییر نمی‌دهد. اگر پروفایل ناقص یا نام سرویس اشتباه باشد همین‌جا خطا می‌گیرید.

## ۶. اتصال

```sh
sudo behno-vpn-linux connect
```

به‌ترتیب این پیام‌ها را می‌بینید: ورود به بریج و نمایش حساب، `[Lock] Kill switch is up`، بالا آمدن تونل، `[DNS] System resolver now uses the tunnel` و `[Connected]`. برنامه در پیش‌زمینه می‌ماند؛ با Ctrl+C تمیز قطع می‌شود و همه‌چیز به حالت اول برمی‌گردد.

اگر نسخهٔ کلاینت برای بریج «اجباری به‌روزرسانی» باشد، اتصال رد می‌شود و پیام آن را می‌بینید.

دستورهای دیگر (در ترمینال دیگر):

```sh
sudo behno-vpn-linux status        # JSON: connected / locked / mode
sudo behno-vpn-linux leaktest      # آزمایش نشتی
sudo behno-vpn-linux disconnect    # قطع، برداشتن قفل، بازگرداندن DNS
```

## ۷. آزمایش نشتی

وقتی متصل هستید:

```sh
sudo behno-vpn-linux leaktest
```

هر خط PASS یا FAIL است و در پایان `RESULT` چاپ می‌شود (در صورت FAIL کد خروج 1). بررسی‌ها: اجرای کلاینت و sing-box، وجود اینترفیس `behno-vpn0`، جدول فایروال، اشاره‌ی resolver به تونل، FakeIP گرفتن `claude.ai`، پاسخ‌گرفتن از تونل وقتی برنامه مستقیم به `8.8.8.8` و `1.1.1.1` DNS می‌زند، بسته‌بودن IPv6 بیرون از بریج و تفاوت IP خروجی با IP مستقیم شما. برای دیدن رفتار قفل می‌توانید عمداً `sudo pkill sing-box` بزنید؛ انتظار می‌رود اینترنت عمداً بسته شود (بخش ۹) و با `sudo behno-vpn-linux disconnect` باز شود.

آزمایش دستی مکمل: در مرورگر یک سایت «IP من» را باز کنید، و در حالت `services` باید برای سایت‌های AI آی‌پی بریج و برای بقیه آی‌پی خودتان را ببینید. آزمایش WebRTC و DoH مرورگر را جدا انجام دهید (محدودیت‌ها در [linux-client.md](linux-client.md)).

## ۸. اجرای خودکار با systemd

```sh
sudo systemctl enable --now behno-vpn-linux     # اجرا همین حالا و در هر بوت
sudo systemctl status behno-vpn-linux
journalctl -u behno-vpn-linux -f                # لاگ زنده
sudo systemctl disable --now behno-vpn-linux    # توقف و غیرفعال‌سازی
```

سرویس با `Restart=on-failure` بعد از خطا دوباره وصل می‌شود و هنگام توقف `disconnect` را اجرا می‌کند. تا وقتی نخواسته‌اید، همزمان `connect` را دستی و سرویس را روشن نگه ندارید.

## ۹. قفل (Kill Switch) چطور کار می‌کند

- پیش از ساخت تونل، قفل بالا می‌آید: فقط خود بریج، DHCP و (اگر `allow_lan`) شبکهٔ محلی رد می‌شوند. در همین چند ثانیه اتصال‌های دیگر قطع می‌شود؛ طبیعی است.
- اگر sing-box بمیرد یا اتصال به بریج در راه‌اندازی شکست بخورد، **قفل برداشته نمی‌شود** تا چیزی مستقیم نرود. برای برگشتن به اینترنت عادی: `sudo behno-vpn-linux disconnect` (یا `sudo nft delete table inet behno_vpn_ks` و بازگرداندن DNS). با سرویس systemd تلاش مجدد خودکار است.
- بعد از قطع برق یا kill -9 هم همین `disconnect` همه‌چیز را بازیابی می‌کند.

## ۱۰. رفع مشکل

| علامت | کار |
|---|---|
| `behno-vpn-linux needs root` | با `sudo` اجرا کنید. |
| `cannot read profile ... Run behno-vpn-linux init` | `sudo behno-vpn-linux init` و ویرایش فایل. |
| `profile needs server, username and password` | هر سه را پر کنید یا `BEHNO_VPN_BRIDGE_PASSWORD` بدهید. |
| `cannot connect to bridge` / timeout | آدرس/پورت، فایروال سرور و اینکه TLS درست است را بررسی کنید؛ بریج حداقل 0.9.5. |
| `certificate is not valid for ...` | اگر `domain` پر است گواهی باید معتبر باشد؛ برای گواهی خودامضا `domain` را خالی بگذارید. |
| `sing-box not found` | اینترنت برای دانلود لازم است یا فایل را دستی در `/opt/behno-vpn/bin/sing-box` بگذارید و `chmod +x` کنید. |
| `sing-box did not create the tunnel; staying locked` | لاگ بالایش را ببینید (هسته بدون TUN، یا کانتینر/VPS بدون `/dev/net/tun`)، سپس `disconnect`. |
| اینترنت بعد از خطا بسته است | `sudo behno-vpn-linux disconnect`. |
| سایت‌های غیر AI کند یا باز نمی‌شوند (حالت services) | DNS مستقیم از resolver اتصال شما خوانده می‌شود؛ `resolvectl dns` را قبل از اتصال بررسی کنید. |
| در حالت `full` شبکهٔ محلی در دسترس نیست | `"allow_lan": true`. |

### DNS ضدمسمومیت

اگر DNS سیستم برای نام بریج آدرس sinkhole یا خصوصی بدهد، کلاینت خودکار نام را با DoH به IP خالی (1.1.1.1 و 8.8.8.8) resolve می‌کند. در حالت `services`، با `"direct_dns": "doh"` در پروفایل، نام سایت‌های مستقیم هم به‌جای DNS اپراتور از `https://1.1.1.1/dns-query` پرسیده می‌شود.

### پاک‌سازی باقی‌مانده‌ها (`clean`)

پیش از هر اتصال، باقی‌ماندهٔ جلسهٔ قبلی Behno-VPN (اینترفیس `behno-vpn0`، قانون‌ها و جدول 2022 sing-box) خودکار پاک و برای NetworkManager فایل `/etc/NetworkManager/conf.d/behno-vpn-unmanaged.conf` ساخته می‌شود. قفل fail-closed یک جلسهٔ شکست‌خورده تا وقتی اتصال جدید آن را جایگزین کند می‌ماند. باقی‌ماندهٔ برنامه‌های دیگر فقط گزارش می‌شود: قانون‌های `wg-quick` (جدول 51820) بدون اینترفیس WireGuard، مسیر blackhole پیش‌فرض، مسیر پیش‌فرض به اینترفیسی که نیست، و اینترفیسی (مثل `br-*` داکر) که زیرشبکه‌اش با `172.19.0.0/30` یا `198.18.0.0/15` تداخل دارد.

```bash
sudo behno-vpn-linux clean --dry-run   # فقط فهرست
sudo behno-vpn-linux clean             # فقط موارد Behno-VPN
sudo behno-vpn-linux clean --all       # موارد برنامه‌های دیگر هم
sudo behno-vpn-linux clean --undo      # برگرداندن آخرین پاک‌سازی
```

تداخل زیرشبکه خودکار رفع نمی‌شود؛ شبکهٔ داکر را با زیرشبکهٔ دیگر بسازید.

### عیب‌یاب (`doctor`)

وقتی علت قطعی معلوم نیست، عیب‌یاب را اجرا کنید (root لازم ندارد):

```bash
behno-vpn-linux doctor            # همه بررسی‌ها، آدرس بریج از پروفایل
behno-vpn-linux doctor --quick    # بدون تست سرعت و بررسی‌های کند
behno-vpn-linux doctor --groups speed --proxy socks5://127.0.0.1:10808   # سرعت خام در برابر سرعت از راه Behno-VPN
behno-vpn-linux doctor --json     # خروجی ماشینی
behno-vpn-linux doctor --bridge 203.0.113.5:443 --sni example.com
behno-vpn-linux doctor --html report.html      # گزارش HTML آفلاین دوزبانه (چاپ/PDF)
behno-vpn-linux doctor --bundle support.zip    # گزارش + وضعیت شبکهٔ سیستم برای پشتیبانی
```

در پایان، **نتیجه** می‌آید: امتیاز سلامت ۰ تا ۱۰۰، شدت اختلال، و علت اصلی از سنجش سه‌لایه (مودم/روتر، سرور داخلی، سرور خارجی): مشکل محلی، اختلال شبکهٔ داخلی اپراتور، فیلترینگ فعال، یا افت مسیر بین‌الملل؛ همراه با تنظیم پیشنهادی (DNS، پرهیز از UDP، پورت ۴۴۳، روش تقسیم ClientHello، MTU وایرگارد). فایل‌های `--json`، `--html` و `--bundle` به‌طور پیش‌فرض آدرس شما، نام و IP بریج، MAC و نام کامپیوتر را حذف می‌کنند؛ آدرس مقصدهای سنجش و IPهای جعلی (شواهد) می‌مانند. با `--no-redact` چیزی حذف نمی‌شود.

عیب‌یاب DNS مسموم (پورت ۵۳ و ۵۳۵۳)، حذف رکورد HTTPS، DoH با IP خالی و با دامنه، DoT، پورت‌های ۴۴۳/۸۵۳/۲۰۸۳/۸۴۴۳/۵۱۸۲۰، QUIC، ریست DPI روی SNI و روش‌های تقسیم ClientHello، صفحهٔ مسدودسازی HTTP، گیر کردن دانلود از CDN، MTU مسیر و دسترسی TLS به بریج را می‌سنجد و برای هر خطا راه‌حل می‌گوید. فقط به مقصدهای فهرست‌شده در `behno_vpn_bridge/diagnose/targets.json` و بریج وصل می‌شود. وقتی وصل هستید، قفل فقط تونل را باز می‌گذارد، پس نتیجه مسیر تونل را نشان می‌دهد؛ برای مسیر خام اپراتور اول `disconnect` کنید. کد خروج ۱ یعنی دست‌کم یک بررسی شکست خورده.

برای گزارش مشکل، خروجی `journalctl -u behno-vpn-linux` یا ترمینال، `behno-vpn-linux status`، نتیجهٔ `leaktest` و `behno-vpn-linux doctor` را همراه نسخهٔ توزیع (`cat /etc/os-release`) بفرستید؛ رمز را حذف کنید.

## ۱۱. حذف

```sh
sudo systemctl disable --now behno-vpn-linux 2>/dev/null
sudo behno-vpn-linux disconnect
sudo rm -rf /opt/behno-vpn /var/lib/behno-vpn /usr/local/bin/behno-vpn-linux /etc/systemd/system/behno-vpn-linux.service
sudo rm -rf /etc/behno-vpn      # پروفایل و رمز را هم پاک می‌کند
```

</div>
