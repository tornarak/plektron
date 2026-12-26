// The distributed page's half. `review-kbd.js` loads first and owns the palette,
// the kbd mode, `insert`, `grow` and the type controls.
//
// The fields on this page belong to different files, so there is one button, it posts
// every field at once, and the server refuses anything short of the whole list.
//
// **The required field is the ruling, not the reading**: a flag is a question, and
// "looked, it is fine" answers it with the text unchanged.
//
// **`B` is `review-kbd.js`'s and must not be re-declared here.** Classic scripts share one
// global scope, and a second `const B` is a SyntaxError that kills this whole file: the
// page renders and not one box is filled.

const boxes = () => [...document.querySelectorAll('textarea[data-line]')];
const ruleFor = f => document.querySelector(`textarea[data-ruling='${CSS.escape(f)}']`);

// `data-prior` is the text the server sent for this field, NOT the field's value (that is
// `data-text`, assigned below). It is the guard against a browser that restores textareas
// by position after a crash, which moves values and not attributes. Sent verbatim; the
// server compares it with the store and refuses on a mismatch.
function collect(){
  return boxes().map(t=>{
    const r=ruleFor(t.dataset.ref+':'+t.dataset.line);
    return {ref:t.dataset.ref, index:parseInt(t.dataset.line,10),
            text:t.value, prior:t.dataset.prior, note:r?r.value:''};
  });
}

function status(){
  const all=collect();
  const unruled=all.filter(e=>!e.note.trim()).length;
  const changed=all.filter(e=>e.text!==e.prior).length;
  for(const t of boxes()){
    const r=ruleFor(t.dataset.ref+':'+t.dataset.line);
    t.closest('.iss').classList.toggle('unruled', !(r && r.value.trim()));
    t.classList.toggle('edited', t.value!==t.dataset.prior);
  }
  st.className = unruled ? '' : 'ok';
  st.textContent = unruled
    ? unruled+' of '+all.length+' still unruled'
    : all.length+' ruled · '+changed+' text change'+(changed===1?'':'s');
  return unruled;
}

let saving=false;
async function save(){
  if(saving) return;
  // A convenience, to scroll the reviewer to an unruled line. The guard is the server's.
  if(status()>0){
    const first=document.querySelector('.iss.unruled');
    if(first){first.scrollIntoView({block:'center'});
      const r=first.querySelector('textarea[data-ruling]'); if(r) r.focus();}
    st.className='err';
    st.textContent='every flagged line needs a ruling — nothing sent';
    return;
  }
  saving=true; sv.disabled=true; st.className=''; st.textContent='saving…';
  try{
    const r=await fetch(B+'/issues/save',{method:'POST',
      headers:{'Content-Type':'application/json','X-Requested-With':'fetch'},
      body:JSON.stringify({edits:collect()})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      // A refusal is shown in full and left on screen. Nothing was written.
      st.className='err';
      st.textContent=(j.detail||('save refused ('+r.status+')'));
      return;
    }
    // Adopt the new priors, so a second save is checked against what this one wrote.
    for(const t of boxes()){t.dataset.prior=t.value; t.classList.remove('edited');}
    const n=(j.saved||[]).reduce((a,s)=>a+s.changed,0);
    st.className='ok';
    st.textContent='saved '+(j.saved||[]).length+' page'
      +((j.saved||[]).length===1?'':'s')+' · '+n+' line'+(n===1?'':'s')+' changed';
  }catch(e){
    st.className='err'; st.textContent='save failed: '+e;
  }finally{
    saving=false; sv.disabled=false;
  }
}

for(const t of document.querySelectorAll('textarea[data-line],textarea[data-ruling]')){
  // Assigned by script, over anything the browser restored: `autocomplete=off` is only a
  // request.
  t.value=t.dataset.text||'';
  grow(t);
  t.addEventListener('input',()=>{grow(t); status();});
}
// A quick verdict fills the box, and can be edited like a typed note.
for(const b of document.querySelectorAll('button.qn')){
  b.addEventListener('click',()=>{
    const r=b.closest('.rule').querySelector('textarea[data-ruling]');
    r.value=b.dataset.note; grow(r); status();
  });
}
sv.addEventListener('click',save);
status();

// No ctrl-s, deliberately: a save here writes several files at once.
