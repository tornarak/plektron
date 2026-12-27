// One page read by hand. `review-kbd.js` loads first and owns the palette, the kbd mode,
// `B`, `grow`, `dirty` and the type controls.
//
// Only the lines changed or ticked are sent, since a line sent is the editor's. Nothing is
// saved by itself: a half-typed word would be.
const fin=document.getElementById('fin');
const boxes=()=>[...document.querySelectorAll('textarea[data-line]')];
const field=(k,i)=>document.querySelector(`[data-${k}='${i}']`);
const touched=t=>{
  const i=t.dataset.line, ok=field('ok',i);
  return t.value!==t.dataset.prior || (ok&&ok.checked)
    || ['misprint','note'].some(k=>field(k,i).value!==field(k,i).dataset.text);
};
const collect=()=>boxes().filter(touched).map(t=>{
  const i=t.dataset.line, m=field('misprint',i);
  return {index:+i, text:t.value, prior:t.dataset.prior, note:field('note',i).value,
          misprint:m.value};
});
function status(){
  const n=collect().length;
  dirty=n>0;
  for(const t of boxes()) t.classList.toggle('edited',t.value!==t.dataset.prior);
  st.className=''; st.textContent=n?n+' line'+(n===1?'':'s')+' to save':'nothing to save';
}
let busy=false;
async function save(finish){
  const edits=collect();
  if(busy||(!finish&&!edits.length)) return;
  busy=true; sv.disabled=true; if(fin) fin.disabled=true; st.className=''; st.textContent='saving…';
  try{
    const r=await fetch(B+'/page/save',{method:'POST',
      headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},
      body:JSON.stringify({ref:REF,edits,finish:!!finish})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){st.className='bad'; st.textContent=j.detail||('save refused ('+r.status+')'); return;}
    for(const e of edits){
      const t=document.querySelector(`textarea[data-line='${e.index}']`), ln=t.closest('.ln');
      t.dataset.prior=e.text; ln.classList.add('yours');
      ln.querySelector('.whose').textContent=' · yours';
      const ok=field('ok',e.index); if(ok) ok.closest('label').remove();
      for(const k of ['misprint','note']) field(k,e.index).dataset.text=field(k,e.index).value;
    }
    status();
    st.className='ok';
    st.textContent='saved '+edits.length+' line'+(edits.length===1?'':'s');
    const no=j.refused||[], next=QUEUE[QUEUE.indexOf(REF)+1];
    const bad='saved, but not the misprint on line '
        +no.map(x=>x.line+': '+x.why).join('; line ');
    // A finished page, or one whose lines were renumbered, is opened afresh: this tab's
    // numbers may name other lines now.
    if(j.finished||j.moved){
      if(no.length) alert(bad);
      dirty=false;
      location.href=B+'/page/'+(j.finished&&!no.length&&next||REF);
    }else if(no.length){ st.className='bad'; st.textContent=bad; }
  }catch(e){ st.className='bad'; st.textContent='save failed: '+e; }
  finally{ busy=false; sv.disabled=false; if(fin) fin.disabled=false; }
}
// Assigned by script, over anything the browser restored: `autocomplete=off` is only a
// request, and a browser refills boxes by position after a crash.
for(const t of document.querySelectorAll('textarea[data-line],input[data-text]')){
  t.value=t.dataset.text||'';
  if(t.tagName==='TEXTAREA') grow(t);
  t.addEventListener('input',()=>{if(t.tagName==='TEXTAREA') grow(t); status();});
}
for(const c of document.querySelectorAll('input[data-ok]')){
  c.checked=false; c.addEventListener('change',status);
}
for(const b of document.querySelectorAll('button[data-open]')) b.addEventListener('click',()=>{
  const m=b.closest('.ln').querySelector(`.more[data-kind=${b.dataset.open}]`);
  m.hidden=false; m.querySelector('input').focus();
});
sv.addEventListener('click',()=>save(false));
if(fin) fin.addEventListener('click',()=>save(true));
addEventListener('keydown',e=>{
  if((e.ctrlKey||e.metaKey)&&e.key==='s'){e.preventDefault(); save(false);}
});
addEventListener('beforeunload',e=>{if(dirty){e.preventDefault(); e.returnValue='';}});
status();
