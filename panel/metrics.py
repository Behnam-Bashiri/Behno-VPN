import psutil as ps, sqlite3,time,os,json,datetime,subprocess
from pathlib import Path
from contextlib import closing
dbpath=Path(os.environ.get("PANEL_DATA","/var/lib/behno-vpn-panel"))/"metrics.db"
def net():
    interfaces=ps.net_io_counters(pernic=True,nowrap=False)
    return interfaces.get(os.getenv("PANEL_INTERFACE","eth0")) or ps.net_io_counters(nowrap=False)
def alert(cpu,ram,disk,when):
    # Queue transitions transactionally in the bot's existing outbox.
    with closing(sqlite3.connect(dbpath.parent/'shop.db',timeout=2)) as c, c:
        c.execute('BEGIN IMMEDIATE')
        admin=c.execute("SELECT v FROM kv WHERE k='admin'").fetchone()
        if not admin or not admin[0]: return
        key='infra:alerts:'+admin[0]
        old=c.execute('SELECT v FROM kv WHERE k=?',(key,)).fetchone()
        active=set(json.loads(old[0])) if old else set()
        raised=[]
        recovered=[]
        for name,val in [('CPU',cpu),('RAM',ram),('Disk',disk)]:
            if val>=90 and name not in active:
                active.add(name)
                raised.append(f'{name}   {val:.1f}%')
            elif val<85 and name in active:
                active.remove(name)
                recovered.append(f'{name}   {val:.1f}%')
        if not raised and not recovered: return
        c.execute('REPLACE INTO kv VALUES(?,?)',(key,json.dumps(sorted(active))))
        stamp=datetime.datetime.fromtimestamp(when,datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        lines=['Behno-VPN - '+os.environ['BRIDGE_HOST']]
        if raised: lines+=['⚠️ مصرف به ۹۰٪ یا بیشتر رسید',*raised]
        if recovered: lines+=['✅ مصرف به زیر ۸۵٪ برگشت',*recovered]
        lines+=[stamp,'وضعیت لحظه‌ای: /monitor']
        c.execute("INSERT INTO events(chat,body) VALUES(?,?)",(admin[0],'\n'.join(lines)))
def collect():
    c=sqlite3.connect(dbpath)
    c.execute('PRAGMA journal_mode=WAL')
    c.execute('CREATE TABLE IF NOT EXISTS samples(t INTEGER PRIMARY KEY,cpu REAL,ram REAL,rx REAL,tx REAL,disk REAL)')
    if not c.execute('SELECT 1 FROM samples LIMIT 1').fetchone():
        try:
            stats=json.loads(subprocess.check_output(['sadf','-j','--','-u','-r','-n','DEV'],timeout=5))['sysstat']['hosts'][0]['statistics']
            for row in stats:
                stamp=row['timestamp']
                t=datetime.datetime.fromisoformat(stamp['date']+'T'+stamp['time']+'+00:00').timestamp()
                iface=next(i for i in row['network']['net-dev'] if i['iface']=='eth0')
                if time.time()-604800<t<time.time():
                    c.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,NULL)',(int(t),100-row['cpu-load'][0]['idle'],100*(1-row['memory']['avail']*1024/ps.virtual_memory().total),iface['rxkB']*1024,iface['txkB']*1024))
            c.commit()
        except (OSError,ValueError,KeyError,StopIteration,IndexError,subprocess.SubprocessError): pass
    prev=net()
    then=time.monotonic()
    while True:
        cpu=ps.cpu_percent(interval=5)
        curr=net()
        now=time.monotonic()
        dt=max(.1,now-then)
        t=int(time.time())
        ram,disk=ps.virtual_memory().percent,ps.disk_usage('/').percent
        c.execute('INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?)',(t,cpu,ram,max(0,curr.bytes_recv-prev.bytes_recv)/dt,max(0,curr.bytes_sent-prev.bytes_sent)/dt,disk))
        c.execute('DELETE FROM samples WHERE t<?',(t-604800,))
        c.commit()
        prev,then=curr,now
        try: alert(cpu,ram,disk,t)
        except (sqlite3.Error,ValueError) as err: print("Resource alert queue:",type(err).__name__,flush=True)
def stats(span=3600):
    with closing(sqlite3.connect(dbpath)) as c:
        c.execute('CREATE TABLE IF NOT EXISTS samples(t INTEGER PRIMARY KEY,cpu REAL,ram REAL,rx REAL,tx REAL,disk REAL)')
        period=max(5,span//300)
        points=c.execute('SELECT max(t),avg(cpu),avg(ram),avg(rx),avg(tx) FROM samples WHERE t>=? GROUP BY CAST(t/? AS INTEGER) ORDER BY 1',(time.time()-span,period)).fetchall()
        last=c.execute('SELECT * FROM samples ORDER BY t DESC LIMIT 1').fetchone()
    n=net()
    mem=ps.virtual_memory()
    disk=ps.disk_usage('/')
    return dict(points=points,last=last,now=int(time.time()),cores=ps.cpu_count(),load=os.getloadavg(),uptime=int(time.time()-ps.boot_time()),ram=[mem.total-mem.available,mem.total],disk=[disk.used,disk.total],rx=n.bytes_recv,tx=n.bytes_sent,drop=n.dropin+n.dropout,errors=n.errin+n.errout,swap=ps.swap_memory().used)
if __name__=='__main__': collect()
