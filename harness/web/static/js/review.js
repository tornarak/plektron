// The one-ref page's half: the line collect, the save, Done, and the tier-1 walk.
// `review-kbd.js` loads first and owns what the issue list shares: the palette, the kbd
// mode, `insert`, `grow` and the type controls.
const dn=document.getElementById('dn');
// `[data-line]` throughout, never a bare `textarea`: the note boxes are textareas
// too, and an unscoped selector would post them as if they were line readings.
function collect(){const o={};
  for(const t of document.querySelectorAll('textarea[data-line]')){
    const n=document.querySelector(`textarea[data-note='${t.dataset.line}']`);
    o[t.dataset.line]={text:t.value,note:n?n.value:''};}
  return o}
// The edited-flag, kept in sync with typing. `ef{idx}` is the span the server rendered.
function refreshEditFlag(t){
  const ef=document.getElementById('ef'+t.dataset.line);
  if(ef) ef.style.display=(t.value!==t.dataset.proposed)?'inline':'none';
}
function rebuildEditJump(){
  const idxs=[...document.querySelectorAll('textarea[data-line]')]
    .filter(t=>t.value!==t.dataset.proposed)
    .map(t=>parseInt(t.dataset.line,10)).sort((a,b)=>a-b);
  document.getElementById('editjump').innerHTML=idxs.length
    ? '<b>Edited lines:</b> '+idxs.map(i=>`<a href='#l${i}'>${i}</a>`).join(' ')
    : '<b>Edited lines:</b> none yet';
}
async function save(){
  // A page whose every line stands as prose has nothing to post, which is not a failure:
  // restore takes it on its reading alone. An empty payload would be refused, since it
  // would wipe the page's adjudication.
  if(!document.querySelector('textarea[data-line]')){
    dirty=false; st.textContent='nothing to rule: every line stands'; return;}
  st.textContent='saving…';
  try{
    const r=await fetch(B+'/save',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ref:REF,lines:collect()})});
    if(!r.ok) throw new Error(await r.text());
    const j=await r.json();
    dirty=false;
    const editedTxt=j.edited_lines.length?` (lines ${j.edited_lines.join(',')})`:'';
    const changedTxt=j.changed_lines.length?` (lines ${j.changed_lines.join(',')})`:'';
    st.textContent=`saved · ${j.edited}/${j.lines} edited${editedTxt} · `+
                   `${j.changed} changed${changedTxt}`;
    // A save that moved many lines at once is the only visible sign of a bulk
    // overwrite — a browser session-restore looks like ordinary work otherwise.
    if(j.changed>3) st.className='bad';
    rebuildEditJump();
    // Flash the textboxes this save touched.
    for(const i of j.changed_lines){
      const box=document.querySelector(`textarea[data-line='${i}']`);
      if(!box) continue;
      box.classList.add('justsaved');
      setTimeout(()=>box.classList.remove('justsaved'),2500);
    }
  }catch(e){ st.textContent='SAVE FAILED: '+e.message; st.className='bad'; }
}
// Finish the page. **Always saves, never gated on `dirty`**: "I changed nothing" is an
// adjudication, that every proposed line was read and accepted, and `save_decisions`
// stores every line's full text for that reason. Refuses to stop if the save fails, which
// would discard the decisions silently.
async function done(){
  await save();
  if(st.className==='bad'){
    st.textContent='NOT stopping — save failed, your work is still here';
    return;
  }
  // The server decides what comes next: it knows which refs are still unadjudicated *on
  // disk*.
  let next=null;
  try{
    const r=await fetch(B+'/done',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ref:REF})});
    if(r.ok) next=(await r.json()).next;
  }catch(e){}
  dirty=false;
  if(next){ location.href=B+'/p/'+next; return; }
  document.body.innerHTML='<div style="font:15px var(--f);padding:2rem">'+
    '<b>Review server stopped.</b><br>Decisions are saved. '+
    'You can close this tab.</div>';
}
// SESSION-RESTORE GUARD. After a crash Firefox restores textarea values BY POSITION, so one
// page's fields can be refilled with another page's text, and the next autosave would
// write it as real work. So the server-rendered text is assigned here, after any restore;
// `autocomplete=off` alone is advisory. Deliberately unscoped, for the note boxes too: a
// note is read as a human's ruling, and nothing checks it against the scan.
for(const t of document.querySelectorAll('textarea')){
  const want=t.dataset.text;
  if(t.value!==want) t.value=want;
  grow(t);
  // An empty note is stored as nothing, so a note emptied and left folds back to its
  // button, as it would after a reload.
  if(t.dataset.note!==undefined) t.addEventListener('blur',()=>{
    if(t.value.trim()) return;
    t.hidden=true;
    const b=document.querySelector(`button.hnb[data-line='${t.dataset.note}']`);
    if(b) b.hidden=false;});
  t.addEventListener('input',()=>{grow(t);dirty=true;st.className='';
    st.textContent='unsaved…';
    // Only a reading has an edited-flag; a note has no proposed text to differ from.
    if(t.dataset.line){refreshEditFlag(t);rebuildEditJump();}
    clearTimeout(timer);timer=setTimeout(save,1200)});
}
// Opt-in notes: the button hands over to the field, and the blur handler above hands back
// when the field is left empty. `:not(.qn)`: the quick verdicts share `.hnb` for its look
// and have their own handler in `review-kbd.js`.
for(const b of document.querySelectorAll('button.hnb:not(.qn)')){
  b.addEventListener('click',()=>{
    const t=document.querySelector(`textarea[data-note='${b.dataset.line}']`);
    if(!t) return;
    t.hidden=false; b.hidden=true; grow(t); t.focus();});
}
// OVERRULE. A line that stands as prose (`prose_stands`) is not posted; renaming its
// attribute to the `[data-line]` that `collect()` posts makes it the editor's ruling.
// Marked dirty, since taking the line is itself a ruling even if its text is left.
for(const b of document.querySelectorAll('button.ovr')){
  b.addEventListener('click',()=>{
    const ln=document.getElementById('l'+b.dataset.line);
    const t=ln&&ln.querySelector('textarea[data-sline]');
    if(!t) return;
    t.dataset.line=t.dataset.sline; delete t.dataset.sline;
    t.readOnly=false; ln.classList.remove('stands');
    b.remove(); dirty=true; st.className=''; st.textContent='unsaved…';
    clearTimeout(timer); timer=setTimeout(save,1200); t.focus();
  });
}
sv.addEventListener('click',save);
dn.addEventListener('click',done);
// Tier-1 traversal.
const T1=[...document.querySelectorAll('.ln[data-t1]')];
let t1i=-1;
function goT1(d){
  if(!T1.length) return;
  t1i=(t1i+d+T1.length*2)%T1.length;
  const el=T1[t1i];
  // To the top, not the centre: the keyboard panel covers the lower part of the window.
  // Focus first: the keyboard's focus handler scrolls to 'nearest', and a scroll issued
  // after it wins.
  const t=el.querySelector('textarea[data-line]'); if(t) t.focus({preventScroll:true});
  el.scrollIntoView({block:'start',behavior:'smooth'});
}
document.getElementById('t1n').addEventListener('click',()=>goT1(1));
document.getElementById('t1p').addEventListener('click',()=>goT1(-1));
addEventListener('keydown',e=>{
  if(!e.altKey||e.ctrlKey||e.metaKey) return;
  if(e.key==='j'){e.preventDefault();goT1(1)}
  else if(e.key==='k'){e.preventDefault();goT1(-1)}
});
addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
