const el=id=>document.getElementById(id),set=(id,v)=>el(id).textContent=v
let span=3600,data,serial=0
const fmt=(n,d=1)=>Number(n).toFixed(d), rate=n=>fmt(n*8/1e6,3)
function size(n){let i=0;while(n>=1024&&i<4){i++;n/=1024}return fmt(n,i?2:0)+' '+['B','KiB','MiB','GiB','TiB'][i]}
const clock=(t,detail=false)=>new Date(t*1000).toLocaleString('fa-IR',{timeZone:'Asia/Tehran',hour:'2-digit',minute:'2-digit',hour12:false,...(span>86400?{month:'numeric',day:'numeric'}:{}),...(detail?{second:'2-digit'}:{})})
function draw(id,at){
 if(!data||!data.points.length)return
 const c=el(id),tip=c.nextElementSibling,ctx=c.getContext('2d'),w=c.clientWidth,h=c.clientHeight,ratio=devicePixelRatio||1
 if(!w)return
 c.width=w*ratio;c.height=h*ratio;ctx.scale(ratio,ratio)
 const network=id==='network',a=network?3:1,scale=network?8/1e6:1,points=data.points,last=data.now,first=last-span
 const max=network?Math.max(.004,Math.max(...points.flatMap(p=>p.slice(3,5)))*scale*1.18):100
 const left=48,right=w-17,bottom=h-33,top=12,X=t=>left+(right-left)*(t-first)/span,Y=n=>bottom-(bottom-top)*n*scale/max
 ctx.font='11px Vazirmatn';ctx.lineWidth=1;ctx.fillStyle='#637994';ctx.textAlign='right';ctx.textBaseline='middle'
 for(let i=0;i<5;i++){
  const y=bottom-(bottom-top)*i/4
  ctx.strokeStyle='#e7edf5';ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(right,y);ctx.stroke()
  ctx.fillText(fmt(i*max/4,network?(max<0.1?4:max<10?2:1):0)+(network?'':'%'),left-6,y)
 }
 const ticks=w<400||span>86400?3:5
 for(let i=0;i<ticks;i++){
  const t=first+span*i/(ticks-1)
  ctx.textAlign=i===0?'left':i===ticks-1?'right':'center';ctx.fillText(clock(t),X(t),h-12)
 }
 const nearest=at==null?null:points.reduce((p,b)=>Math.abs(X(p[0])-at)<Math.abs(X(b[0])-at)?p:b)
 if(nearest){ctx.beginPath();ctx.strokeStyle='#8598b0';ctx.moveTo(X(nearest[0]),top);ctx.lineTo(X(nearest[0]),bottom);ctx.stroke()}
 ;['#256fe4','#0baa91'].forEach((color,k)=>{
  const grad=ctx.createLinearGradient(0,top,0,bottom);grad.addColorStop(0,color+'32');grad.addColorStop(1,color+'04')
  ctx.beginPath();points.forEach((p,i)=>{const x=X(p[0]),y=Y(p[a+k]);i?ctx.lineTo(x,y):ctx.moveTo(x,y)})
  ctx.lineWidth=2;ctx.strokeStyle=color;ctx.lineJoin='round';ctx.stroke()
  ctx.lineTo(X(points.at(-1)[0]),bottom);ctx.lineTo(X(points[0][0]),bottom);ctx.closePath();ctx.fillStyle=grad;ctx.fill()
  const p=nearest||points.at(-1)
  ctx.fillStyle=color;ctx.beginPath();ctx.arc(X(p[0]),Y(p[a+k]),3.4,0,Math.PI*2);ctx.fill()
 })
 tip.textContent=''
 if(nearest){const p=nearest;tip.textContent=clock(p[0],true)+'\n'+(network?'دریافت '+rate(p[3])+' Mbps\nارسال '+rate(p[4])+' Mbps':'پردازنده '+fmt(p[1])+'%\nرم '+fmt(p[2])+'%');tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,at+10))+'px'}
}
function plots(){draw('network');draw('resources')}
function badge(id,label,ok){set(id,label);el(id).classList.toggle('off',!ok)}
function tile(id,value,sub,pct){set(id,value);set(id+'sub',sub);el(id+'bar').style.width=Math.min(100,pct)+'%'}
function update(d){
 const l=d.last,fresh=l&&d.now-l[0]<35
 if(!fresh){set('stream','آمار قدیمی');set('fresh','داده‌های سرور به‌روز نیستند');return}
 set('fresh','آخرین نمونه • '+clock(l[0],true))
 set('stream','زنده • هر ۵ ثانیه')
 set('alarm',d.alerts?'هشدار تلگرام • آستانه ۹۰٪':'هشدار تلگرام • اتصال مدیر را بررسی کنید')
 for(const [k,i] of [['cpu',1],['ram',2],['disk',5]])el(k).closest('article').classList.toggle('hot',l[i]>=90)
 tile('cpu',fmt(l[1])+'%',d.cores+' هستهٔ مجازی',l[1])
 for(const id of ['ram','disk']){
  const [used,total]=d[id],percent=used/total*100
  tile(id,fmt(percent)+'%','\u2066'+size(used)+'\u2069 از \u2066'+size(total)+'\u2069',percent)
 }
 const active=d.accounts.filter(u=>u.sessions>0).length
 tile('sessions',d.sessions,active+' حساب آنلاین از '+d.accounts.length,100*active/Math.max(1,d.accounts.length))
 set('rx',rate(l[3]));set('tx',rate(l[4]));set('sum','↓ '+size(d.rx)+'   ↑ '+size(d.tx));set('load',d.load.map(n=>fmt(n,2)).join(' / '))
 set('uptime',Math.floor(d.uptime/86400)+' روز و '+Math.floor(d.uptime/3600)%24+' ساعت و '+Math.floor(d.uptime/60)%60+' دقیقه')
 set('pending',d.orders);set('loss','\u2067'+d.errors+' خطا • '+d.drop+' حذف\u2069');set('swap',size(d.swap))
 badge('health',d.online?'سرور فعال':'آمار پل قدیمی است',d.online)
 badge('bridge',d.online?'تپیک فعال':'تپیک نامشخص',d.online);badge('wg',d.wg?'وایرگارد فعال':'وایرگارد غیرفعال',d.wg);badge('tg',d.telegram?'ربات متصل':'ربات متصل نیست',d.telegram)
 el('body').replaceChildren()
 for(const u of d.accounts.sort((a,b)=>b.today-a.today)){
  const row=el('body').insertRow()
  for(const v of [u.name+(u.enabled?'':' (غیرفعال)'),u.sessions,size(u.today),size(u.used),u.quota?size(Math.max(0,u.quota-u.used)):'نامحدود',size(u.up)+'/s  /  '+size(u.down)+'/s'])row.insertCell().textContent=v
 }
 week(d)
 plots()
}
function week(d){
 const node=(p,t,v)=>{const a=document.createElement(t);if(v!=null)a.textContent=v;p.append(a);return a}
 const root=el('week'),rank=el('rank');root.replaceChildren();rank.replaceChildren()
 const peak=Math.max(1,...d.week.map(p=>p[1]+p[2]))
 for(const [date,up,down] of d.week){
  const col=node(root,'div')
  col.title=date+' ↓ '+size(down)+' ↑ '+size(up)
  node(col,'b',up+down?size(up+down):'۰')
  const box=node(col,'i')
  for(const n of [down,up])node(box,'span').style.height=n/peak*100+'%'
  node(col,'div',new Date(date+'T12:00Z').toLocaleDateString('fa-IR',{day:'numeric',month:'numeric',timeZone:'UTC'}))
 }
 const sum=d.accounts.reduce((a,b)=>a+b.today,0)
 if(!sum)node(rank,'p','امروز هنوز ترافیکی ثبت نشده است.')
 for(const u of d.accounts.filter(u=>u.today>0).slice(0,5)){
  const a=node(rank,'div');a.className='row spread'
  node(a,'b',u.name);node(a,'small',size(u.today)+'  ·  '+fmt(100*u.today/sum)+'%').dir='ltr'
  const m=node(rank,'div');m.className='meter';node(m,'div').style.width=(u.today/sum*100)+'%'
 }
}
async function refresh(){
 if(document.hidden)return
 const id=++serial
 try{
  const res=await fetch('/api/stats?span='+span,{signal:AbortSignal.timeout(8500)})
  if(res.redirected){location.replace('/login');return}
  if(!res.ok)throw Error()
  const v=await res.json()
  if(id===serial){data=v;update(v)}
 }catch{if(id===serial)set('stream','ارتباط قطع شد');if(id===serial)set('fresh','ارتباط با سرور برقرار نشد؛ تلاش مجدد تا ۵ ثانیه دیگر')}
}
document.querySelectorAll('[data-span]').forEach(btn=>btn.onclick=()=>{span=+btn.dataset.span;document.querySelectorAll('[data-span]').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));refresh()})
document.querySelectorAll('canvas').forEach(c=>{c.onpointermove=e=>draw(c.id,e.offsetX);c.onpointerleave=()=>draw(c.id)})
window.addEventListener('resize',plots);document.addEventListener('visibilitychange',refresh);document.fonts.ready.then(plots)
el('now').onclick=refresh
refresh();setInterval(refresh,5000)