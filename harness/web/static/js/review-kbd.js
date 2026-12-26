// The mount prefix, which every URL here starts with: the editors share one server, so a
// bare '/save' would post to whichever tool owns the root.
const B = REF_BASE;
const st=document.getElementById('st'), sv=document.getElementById('sv');
const kb=document.getElementById('kb');
let kbdOn=false, last=null;
function setKbd(v){kbdOn=v;kb.textContent='kbd '+(v?'ON':'off');
  kb.className=v?'on':'';document.body.classList.toggle('kbdon',v);syncPal()}
function insert(el,s){
  const a=el.selectionStart,b=el.selectionEnd;
  el.setRangeText(s,a,b,'end');
  el.dispatchEvent(new Event('input',{bubbles:true}));
}
// Click-to-insert targets whichever field was last focused, so the palette works
// without stealing the caret.
document.addEventListener('mousedown',e=>{
  if(e.target.closest('#pal')) e.preventDefault();
});
for(const b of document.querySelectorAll('.pk')){
  b.addEventListener('click',()=>{ if(last) insert(last,b.dataset.ins) });
}
kb.addEventListener('click',()=>setKbd(!kbdOn));
// The glyph grid shows while kbd mode (ctrl-space) is on, unless alt-p has said otherwise.
// Never a function of focus, which would make the panel jump open as a field is entered.
// #pctl (status/save/hint) is unaffected: see the CSS.
//
// palOverride is a tri-state: null means "follow kbdOn", true/false is alt-p's word and
// wins either way, so "kbd mode on, panel hidden" is possible. alt-p flips whatever is
// showing; toggling kbd mode does not clear it. Remembered per browser, since Done loads
// the next page as a fresh document; an absent key means null, not false.
let palOverride=null;
try{const s=localStorage.getItem('review.pal');
    if(s==='1') palOverride=true; else if(s==='0') palOverride=false;}catch(e){}
const syncPal=()=>document.body.classList.toggle(
  'palopen', palOverride===null?kbdOn:palOverride);
// The server renders no `palopen`, so a restored override is applied here.
syncPal();
// The page's bottom padding follows the panel's real height (review.css --palh),
// since a text's keyboard decides how tall the panel is.
{const pal=document.getElementById('pal');
 if(pal&&window.ResizeObserver) new ResizeObserver(()=>document.documentElement
   .style.setProperty('--palh',pal.offsetHeight+'px')).observe(pal);}
document.addEventListener('focusin',e=>{
  if(e.target.tagName!=='TEXTAREA') return;
  // **`last` must be set in this file**, never in a companion script: a page that loads
  // another companion would leave it null, and the whole virtual keyboard would do
  // nothing while still saying `kbd ON`.
  last=e.target;
  // The open panel can cover a field near the bottom of the page. `nearest` scrolls just
  // enough to clear it.
  if(kbdOn) e.target.scrollIntoView({block:'nearest',behavior:'smooth'});
});
addEventListener('keydown',e=>{
  if(e.altKey&&!e.ctrlKey&&!e.metaKey&&e.key==='p'){
    e.preventDefault();
    const shown=palOverride===null?kbdOn:palOverride;
    palOverride=!shown;
    try{localStorage.setItem('review.pal',palOverride?'1':'0')}catch(e){}
    syncPal();
  }
});
addEventListener('keydown',e=>{
  if(e.ctrlKey&&e.code==='Space'){e.preventDefault();setKbd(!kbdOn);return}
  if(!kbdOn||!last||document.activeElement!==last) return;
  if(e.ctrlKey||e.altKey||e.metaKey) return;
  // KEYS is the text's config/keyboard.json: a letter and a postfix mark are both
  // just what the key inserts, so one table serves both.
  if(!Object.prototype.hasOwnProperty.call(KEYS,e.key)) return;
  const g=KEYS[e.key];
  e.preventDefault(); insert(last,g);
});
let dirty=false, timer=null;
const grow=t=>{t.style.height='auto';t.style.height=t.scrollHeight+'px'};

// TYPE CONTROLS. The two CSS variables the entry boxes are sized from, moved live and
// remembered per browser. `reset` goes back to what the server's flags (--font-size) set,
// never to a constant written here.
const TYPE={fs:{min:11,max:34,unit:'px'},bl:{min:1,max:8,unit:''}};
const typeStart={};
for(const k in TYPE) typeStart[k]=parseFloat(
  getComputedStyle(document.documentElement).getPropertyValue('--'+k));
function typeSet(k,v){
  v=Math.min(TYPE[k].max,Math.max(TYPE[k].min,v));
  document.documentElement.style.setProperty('--'+k,v+TYPE[k].unit);
  const lab=document.getElementById('tv'+k);
  if(lab) lab.textContent=(k==='fs'?v+'px':v+(v===1?' line':' lines'));
  try{localStorage.setItem('review.'+k,v)}catch(e){}
  // Every box was sized against the old metrics.
  for(const t of document.querySelectorAll('textarea')) grow(t);
}
for(const k in TYPE){
  let v=typeStart[k];
  try{const s=localStorage.getItem('review.'+k); if(s!==null) v=parseFloat(s)}catch(e){}
  typeSet(k,v);
}
for(const b of document.querySelectorAll('button.tb[data-var]')){
  b.addEventListener('click',()=>{
    const k=b.dataset.var;
    typeSet(k,parseFloat(getComputedStyle(document.documentElement)
      .getPropertyValue('--'+k))+parseFloat(b.dataset.by));
  });
}
{const r=document.getElementById('treset');
 if(r) r.addEventListener('click',()=>{for(const k in TYPE) typeSet(k,typeStart[k])});}

// QUICK VERDICTS: the rulings that recur (`speck`, `fine`), as buttons. The textarea is
// found by **proximity**, since the two review pages key their notes differently, by line
// and by ref and line. `input` is fired so that a quick verdict is counted and autosaved
// as a typed one is.
for(const b of document.querySelectorAll('button.qn')){
  b.addEventListener('click',()=>{
    const box=b.closest('.hn,.rule');
    const t=box&&box.querySelector('textarea');
    if(!t) return;
    t.value=b.dataset.note;
    t.hidden=false;
    // Hide the plain `+ note` button, as clicking it does.
    const plus=box.querySelector('button.hnb:not(.qn)');
    if(plus) plus.hidden=true;
    grow(t); last=t;
    t.dispatchEvent(new Event('input',{bubbles:true}));
  });
}
