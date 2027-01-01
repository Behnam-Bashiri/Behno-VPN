const el=id=>document.getElementById(id),cards=[...document.querySelectorAll('.ac')],index=new Map(cards.map(c=>[c.dataset.n,c]))
let filter='all',running=false,rows=[]
function size(n){let i=0;while(n>=1024&&i<4){i++;n/=1024}return n.toFixed(i?2:0)+' '+['B','KiB','MiB','GiB','TiB'][i]}
function paint(){
 const term=el('search').value.trim().toLowerCase(),sort=el('sort').value
 let count=0
 const order=[...rows].sort((a,b)=>sort==='used'?b.used-a.used:sort==='until'?(a.days??Infinity)-(b.days??Infinity):a.name.localeCompare(b.name))
 for(const [i,u] of order.entries()){
  const c=index.get(u.name)
  if(!c)continue
  c.style.order=i
  c.hidden=!(u.name+' '+(c.dataset.phone||'')).toLowerCase().includes(term)||(filter!=='all'&&!u[filter])
  if(!c.hidden)count++
 }
 el('none').hidden=!!count
 document.querySelectorAll('[data-filter]').forEach(b=>{const k=b.dataset.filter;b.setAttribute('aria-pressed',String(k===filter));el('num'+k).textContent=rows.filter(u=>k==='all'||u[k]).length})
}
function update(d){
 rows=d.accounts
 if(rows.length!==cards.length||rows.some(u=>!index.has(u.name))){
  if(!document.querySelector('dialog[open]'))location.reload()
  return
 }
 for(const u of rows){
  const c=index.get(u.name),set=(k,v)=>c.querySelector('[data-key='+k+']').textContent=v
  const p=u.quota?100*u.used/u.quota:0
  const expired=u.days!=null&&u.days<0
  u.blocked=!u.enabled||expired||p>=100
  u.near=!u.blocked&&(p>=90||(u.days!=null&&u.days<=3))
  u.online=d.online&&u.sessions>0
  c.dataset.state=u.blocked?'bad':u.near?'near':u.online?'online':'ready'
  set('status',!u.enabled?'غیرفعال':expired?'منقضی':p>=100?'اتمام حجم':u.near?'رو به پایان':'فعال')
  set('seen',!d.online?'آمار قدیمی':u.online?'● آنلاین • '+u.sessions+' نشست':'آفلاین')
  set('quota',size(u.used)+(u.quota?' / '+size(u.quota):''))
  c.querySelector('.meter').hidden=!u.quota
  c.querySelector('.meter div').style.width=Math.min(100,p)+'%'
  set('left',u.quota?'باقی‌مانده '+size(Math.max(0,u.quota-u.used)):'حجم نامحدود')
  set('pct',u.quota?p.toFixed(1)+'٪':'∞')
  set('today',size(u.today))
  set('end',u.days==null?'نامحدود':expired?'منقضی':u.days===0?'تا پایان امروز':u.days+' روز')
  set('speed',d.online?size(u.down)+'/s · '+size(u.up)+'/s':'—')
  set('devices',d.online?u.devices:'—')
 }
 el('fresh').textContent=(d.online?'به‌روزرسانی زنده':'آخرین مصرف ذخیره‌شده')+' • '+new Date(d.now*1000).toLocaleTimeString('fa-IR',{timeZone:'Asia/Tehran',hour12:false})
 paint()
}
async function refresh(){
 if(document.hidden||running)return
 running=true
 try{
  const r=await fetch('/api/stats?view=users',{signal:window.AbortSignal?.timeout?.(9000)})
  if(r.redirected){location.replace('/login');return}
  update(await r.json())
 }catch{el('fresh').textContent='دریافت آمار ناموفق بود. تلاش مجدد…'}
 finally{running=false}
}
el('search').oninput=paint;el('sort').onchange=paint
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;paint()})
function openBox(box,trigger){
 if(!box||box.open)return
 const img=box.querySelector('img[data-src]')
 if(img)img.src=img.dataset.src
 box.returnFocus=trigger
 if(typeof box.showModal==='function')box.showModal()
 else box.setAttribute('open','')
 document.documentElement.classList.add('modal-open')
 box.scrollTop=0
}
document.querySelectorAll('[data-open]').forEach(b=>b.onclick=e=>{
 e.preventDefault()
 openBox(el(b.dataset.open),b)
})
document.querySelectorAll('dialog').forEach(box=>{
 function cleanup(){
  document.documentElement.classList.remove('modal-open')
  el('rawlink').value=''
  box.querySelector('img')?.removeAttribute('src')
  box.querySelectorAll('details').forEach(d=>d.open=false)
  box.returnFocus?.focus({preventScroll:true})
 }
 function close(){
  if(typeof box.close==='function')box.close()
  else {box.removeAttribute('open');cleanup()}
 }
 const button=box.querySelector('.close')
 if(button){button.type='button';button.onclick=close}
 box.addEventListener('close',cleanup)
 box.addEventListener('click',e=>{
  if(e.target!==box)return
  const r=box.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close()
 })
})
document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=async()=>{
 b.disabled=true
 try{
  const r=await fetch('/api/link/'+encodeURIComponent(b.closest('.ac').dataset.n))
  if(r.redirected){location.replace('/login');return}
  const {uri}=await r.json()
  try{await navigator.clipboard.writeText(uri);b.textContent='کپی شد ✓'}
  catch{el('rawlink').value=uri;openBox(el('copybox'),b);el('rawlink').select()}
 }catch{b.textContent='خطای دریافت'}
 finally{setTimeout(()=>{b.disabled=false;b.textContent='کپی لینک'},1800)}
})
document.addEventListener('visibilitychange',refresh);refresh();setInterval(refresh,5000)
