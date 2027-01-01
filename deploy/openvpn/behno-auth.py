#!/usr/bin/python3 -I
import datetime,hmac,json,sys,os,pwd
with open(sys.argv[1]) as f:
    name,password=f.read().splitlines()
u=pwd.getpwnam('behno-vpn-bridge')
os.setgroups([])
os.setgid(u.pw_gid)
os.setuid(u.pw_uid)
with open('/var/lib/behno-vpn-bridge/bridge_server.json') as f:
    entry=next((x for x in json.load(f)['users'] if x['name']==name),None)
if not entry or not entry.get('enabled',True) or not password:sys.exit(1)
if any(entry.get(k) for k in ('quota_gb','speed_mbps','upload_mbps','download_mbps','max_devices','max_ips','upstream')):sys.exit(1)
if entry.get('expires') and datetime.date.fromisoformat(entry['expires'][:10])<datetime.date.today():sys.exit(1)
sys.exit(0 if hmac.compare_digest(password.encode(),entry['password'].encode()) else 1)
