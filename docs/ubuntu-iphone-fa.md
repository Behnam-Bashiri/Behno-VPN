# راه‌اندازی Behno-VPN روی Ubuntu 24.04 و آیفون

## سرور

این نصب برای VPS تازه با systemd و دسترسی sudo است. پوشهٔ همین نسخه را به سرور منتقل کنید. از داخل پوشه اجرا کنید.

```sh
sudo sh deploy/install-ubuntu.sh server
sudo behno-vpn-admin add laptop
sudo behno-vpn-admin add iphone
sudo behno-vpn-admin wireguard on --port 51820 --endpoint YOUR_PUBLIC_IPV4
sudo systemctl restart behno-vpn-server
sudo systemctl status behno-vpn-server --no-pager
sudo journalctl -u behno-vpn-server -n 40 --no-pager
sudo ss -lntup | grep -E ':(443|51820) '
```

جای YOUR_PUBLIC_IPV4 آدرس عمومی سرور را وارد کنید. رمزهای تولیدشده را خصوصی نگه دارید. برای هر دستگاه WireGuard حساب جدا بسازید. دسترسی SSH را حفظ کنید و در فایروال میزبان و پنل سرویس‌دهنده TCP 443 و UDP 51820 را باز کنید. نصب‌کننده فایروال را تغییر نمی‌دهد. اگر UFW فعال است، این دو دستور کافی است تا UFW این پورت‌ها را مجاز کند.

```sh
sudo ufw allow 443/tcp
sudo ufw allow 51820/udp
```

بعد از ساخته شدن کلیدها، روی رایانهٔ شخصی از طریق SSH پروفایل بگیرید. اگر sudo رمز می‌خواهد، فایل را ابتدا در نشست SSH با دستورات زیر ایجاد و سپس با SFTP منتقل کنید.

```sh
umask 077
sudo behno-vpn-admin wg-conf iphone > iphone.conf
```

فایل حاوی کلید خصوصی است. آن را در مخزن یا پیام عمومی قرار ندهید. اگر پروفایل خالی بود لاگ و وضعیت WireGuard را بررسی کنید. از مسیر /var/lib/behno-vpn-bridge شامل تنظیمات، گواهی و کلیدها به صورت خصوصی پشتیبان بگیرید. به‌روزرسانی خودکار در نصب جدید خاموش است. برای ارتقا از نسخهٔ بازبینی‌شدهٔ جدید، پس از پشتیبان‌گیری نصب‌کننده را مجدد اجرا کنید. نصب قدیمی به انتقال دستی تنظیمات و bridge_data نیاز دارد. این سرویس برای Behno-VPN و WireGuard تنظیم شده و قابلیت GRE ندارد.

## کلاینت Ubuntu

روی لپ‌تاپ لینوکسی دارای TUN و systemd اجرا کنید. اجرای تونل روی خود VPS یا از داخل نشست SSH می‌تواند ارتباط مدیریتی را قطع کند.

```sh
sudo sh deploy/install-ubuntu.sh client
sudoedit /etc/behno-vpn/profile.json
sudo behno-vpn-linux dry-run
sudo systemctl start behno-vpn-linux
sudo behno-vpn-linux status
sudo behno-vpn-linux leaktest
```

مقادیر server و username و password را از حساب laptop وارد کنید. پورت 443 و tls روشن باشد. برای تمام ترافیک mode را full بگذارید. پیش‌فرض services فقط سرویس‌های انتخابی را تونل می‌کند. در اولین اتصال اثر انگشت گواهی را با لاگ سرور تطبیق دهید. در صورت شکست اتصال ممکن است قفل شبکه فعال بماند. برای توقف و بازیابی DNS و شبکه از کنسول محلی اجرا کنید.

```sh
sudo systemctl stop behno-vpn-linux
sudo behno-vpn-linux disconnect
```

## آیفون

فایل iphone.conf با برنامهٔ رسمی WireGuard نیز قابل وارد کردن است. نسخهٔ اختصاصی Behno-VPN در پوشهٔ ios از WireGuardKit استفاده می‌کند. فقط پروفایل تک‌کاربرهٔ خروجی wg-conf با یک DNS و MTU حداقل ۱۲۸۰ پشتیبانی می‌شود. در صورت بسته بودن UDP این نسخه به TCP تغییر مسیر نمی‌دهد.

برای ساخت روی مک با Xcode، Go و XcodeGen، مقدار TAP_SERVICE در ios/project.yml را با شناسهٔ یکتای خود جایگزین کنید.

```sh
sh ios/prepare.sh
open ios/BehnoVPN.xcodeproj
```

برای هر دو تارگت در Signing & Capabilities تیم توسعهٔ اپل و مجوز Network Extensions با Packet Tunnel را تنظیم کنید. روی آیفون واقعی با iOS 16 یا بالاتر اجرا کنید. فایل را با Import انتخاب کنید، Connect را بزنید و اجازهٔ افزودن VPN را بدهید. پروفایل فقط در حافظهٔ برنامه می‌ماند. پس از بسته شدن کامل برنامه برای اتصال مجدد آن را دوباره وارد کنید. وضعیت فعال بودن تونل به تنهایی عبور ترافیک را تأیید نمی‌کند. IP خروجی و DNS را روی وای‌فای و اینترنت موبایل، سپس قطع و اتصال مجدد را آزمایش کنید.

گردش‌کار Behno-VPN platform checks برای تست نصب روی Ubuntu و بیلد بدون امضای iOS در GitHub Actions اضافه شده است. این گردش‌کار IPA امضاشده تولید نمی‌کند.
