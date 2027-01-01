const by=id=>document.getElementById(id)
const openForm=by('openInvoice')
if(openForm){
 const field=openForm.elements.key
 const extract=v=>v.trim().split('#').pop().trim()
 openForm.onsubmit=()=>{field.value=extract(field.value)}
 if(location.hash.length>1){
  field.value=extract(location.hash)
  history.replaceState(null,'',location.pathname)
  openForm.requestSubmit()
 }
}
const digits=v=>v.replace(/[۰-۹٠-٩]/g,d=>String(d.charCodeAt(0)%16))
const card=document.querySelector('#bank input[name=card]'),iban=document.querySelector('#bank input[name=iban]')
if(card){
 const format=()=>{card.value=digits(card.value).replace(/[\s-]/g,'').replace(/(.{4})(?=.)/g,'$1 ')}
 card.onblur=format;format()
 iban.onblur=()=>{let raw=digits(iban.value).toUpperCase().replace(/[\s-]/g,'');iban.value=/^[0-9]{24}$/.test(raw)?'IR'+raw:raw}
}
const modal=document.createElement('dialog')
modal.innerHTML='<p>برای کپی، متن زیر را انتخاب کنید.</p><textarea readonly dir="auto"></textarea><button type="button">بستن</button>'
document.body.append(modal)
modal.querySelector('button').onclick=()=>modal.close()
modal.onclose=()=>modal.querySelector('textarea').value=''
for(const b of document.querySelectorAll('[data-clip],[data-source]')){
 const label=b.textContent
 b.onclick=async()=>{
  const text=b.dataset.clip||by(b.dataset.source).textContent
  try{
   await navigator.clipboard.writeText(text)
   b.textContent='✓ کپی شد';b.disabled=true
   setTimeout(()=>{b.textContent=label;b.disabled=false},1600)
  }catch{
   const a=modal.querySelector('textarea')
   a.value=text;modal.showModal();a.select()
  }
 }
}
const form=by('receipt')
if(form){
 let url=''
 const photo=form.elements.image,preview=by('preview')
 photo.onchange=()=>{
  if(url)URL.revokeObjectURL(url)
  preview.hidden=true
  photo.setCustomValidity('')
  const file=photo.files[0]
  if(!file)return
  if(file.size>4194304){photo.setCustomValidity('حداکثر حجم تصویر ۴ مگابایت است.');photo.reportValidity();return}
  url=URL.createObjectURL(file)
  preview.onload=()=>preview.hidden=false
  preview.onerror=()=>{photo.setCustomValidity('تصویر معتبر انتخاب کنید.');photo.reportValidity()}
  preview.src=url
 }
 form.onsubmit=e=>{
  const field=form.elements.tracking
  field.value=digits(field.value.trim())
  if(!/^[0-9]{5,32}$/.test(field.value)){
   e.preventDefault();field.setCustomValidity('شماره پیگیری ۵ تا ۳۲ رقمی وارد کنید.');field.reportValidity();return
  }
  form.querySelector('button').disabled=true
  form.querySelector('button').textContent='در حال ارسال…'
 }
 form.elements.tracking.oninput=e=>e.target.setCustomValidity('')
 window.addEventListener('pageshow',()=>{form.querySelector('button').disabled=false;form.querySelector('button').textContent='ارسال رسید برای بررسی'})
}
const statusForm=by('statusForm')
if(statusForm){
 const timer=setInterval(async()=>{
  if(document.hidden)return
  try{
   const body=new FormData(statusForm);body.append('poll','1')
   const response=await fetch('/payment',{method:'POST',body})
   if(!response.ok){clearInterval(timer);return}
   if((await response.json()).state!=='pending'){clearInterval(timer);statusForm.requestSubmit()}
  }catch{}
 },15000)
}