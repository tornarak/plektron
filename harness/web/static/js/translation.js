// The English by hand (`harness translation edit`): one block after another, its source and its
// English side by side. `review-kbd.js` loads first and owns `B`, `st`, the letters, `insert`,
// `grow` and the type controls; classic scripts share one scope.
//
// A block is saved by itself, and by nothing but the editor's saying so.

const all = (q, el) => [...(el || document).querySelectorAll(q)];
const list = document.getElementById('cards');
const cards = () => all('.card', list);
const box = c => c.querySelector('.box');
const unsaved = c => box(c).value !== box(c).dataset.text;
let at = null, show = SHOW, next = 0, total = null, counts = {}, stopped = false, waiting = 0;

function say(m, cls) { st.textContent = m || ''; st.className = cls || ''; }
function trouble(c, m) {
  const t = c.querySelector('.trouble');
  t.textContent = m || ''; t.hidden = !m;
  if (m) say(`${c.dataset.at} is not saved: see the block`, 'bad');
}

// The names of the source the English has no mark for: `{{printed|English}}`.
function unmarked(c) {
  const left = JSON.parse(c.dataset.names);
  for (const m of box(c).value.matchAll(/\{\{([^{}|]*)\|/g)) {
    const i = left.indexOf(m[1].normalize('NFD'));
    if (i >= 0) left.splice(i, 1);
  }
  return left;
}
const plain = t => t.replace(/\{\{[^{}|]*\|([^{}]*)\}\}/g, '$1');

function look(c) {
  c.classList.toggle('at', c === at);
  box(c).classList.toggle('edited', unsaved(c));
  for (const f of all('.forms button', c)) f.classList.toggle('lost', !!box(c).value && !box(c).value.includes(f.dataset.ins));
  const left = box(c).value ? unmarked(c) : [], w = c.querySelector('.names');
  w.replaceChildren();
  if (left.length) {
    const q = document.createElement('span');
    q.className = 'q'; q.textContent = 'select the English of:'; w.append(q);
    for (const n of left) { const b = document.createElement('b'); b.textContent = n; w.append(b); }
  }
  const s = c.querySelector('[data-act=save]');
  s.firstChild.textContent = unsaved(c) || 'none' in c.dataset ? 'save ' : 'right as it is ';
}
function draw() {
  for (const c of cards()) look(c);
  for (const b of all('#show button')) {
    const k = b.dataset.show;
    b.classList.toggle('on', show === k);
    b.querySelector('.n').textContent = total === null ? '…' : k ? counts[k] : total;
    b.hidden = !!k && total !== null && !counts[k];
  }
}
function goto(c, how) {
  if (!c) return;
  at = c; draw();
  if (!c.contains(document.activeElement)) box(c).focus({preventScroll: true});
  c.scrollIntoView({block: how || 'start', behavior: 'smooth'});
}
async function move(by) {
  let on = cards(), i = on.indexOf(at);
  if (by > 0 && i === on.length - 1 && await more()) on = cards();
  if (on[i + by]) goto(on[i + by]);
  else if (by > 0) say('that was the last block');
}

// --- saving

let queue = Promise.resolve();
async function post(where, body) {
  const r = await fetch(B + where, {method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch',
      'X-Book': document.documentElement.dataset.book || ''}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || j.error || `refused (${r.status})`);
  if (j.errors.length) throw new Error(j.errors.join('; '));
  return j;
}
function send(c, settled) {
  const typed = box(c).value, en = unsaved(c) || 'none' in c.dataset ? typed : null;
  if (en !== null && !en.trim()) { trouble(c, 'there is no English to save'); return queue; }
  waiting++; trouble(c, '');
  queue = queue.then(async () => {
    const j = await post('/save', {ref: c.dataset.ref, src: c.dataset.src, en, settled: !!settled});
    // What was typed meanwhile stands, and is still unsaved.
    if (box(c).value === typed) { box(c).value = j.en; grow(box(c)); }
    box(c).dataset.text = j.en; delete c.dataset.none; c.classList.add('done');
    if (settled) c.querySelector('[data-note]')?.remove();
    c.querySelector('.whose').textContent = en === null ? ' · read over by you' : ' · yours';
    say(`${c.dataset.at} saved`, 'ok');
  }).catch(e => trouble(c, e.message)).then(() => { waiting--; draw(); });
  return queue;
}
function saveAll() {
  const some = cards().filter(unsaved);
  if (!some.length) say('nothing typed is unsaved');
  for (const c of some) send(c);
  return queue;
}
async function done() {
  const b = document.getElementById('done');
  b.disabled = true;
  saveAll(); await queue;
  const left = cards().filter(unsaved);
  if (left.length) { goto(left[0]); say(`not done: ${left[0].dataset.at} is not saved`, 'bad'); b.disabled = false; return; }
  stopped = true;
  await fetch('/stop', {method: 'POST',
    headers: {'X-Book': document.documentElement.dataset.book || ''}}).catch(() => {});
  say('saved: you can close this tab', 'ok');
}

// --- drawing the blocks in

let coming = null, age = 0;
function more() {
  if (coming) return coming;
  if (total === null || next >= (show ? counts[show] : total)) return Promise.resolve(false);
  const mine = age;
  return coming = (async () => {
    try {
      const r = await fetch(`${B}/cards?${new URLSearchParams({refs: REFS, kind: show, start: next})}`);
      if (!r.ok) throw new Error(`the blocks could not be loaded (${r.status})`);
      const got = document.createElement('div');
      got.innerHTML = await r.text();
      if (mine !== age) return false;
      const in_ = all('.card', got);
      next += in_.length; list.append(...in_);
      for (const c of in_) {
        box(c).value = box(c).dataset.text; grow(box(c));
        c.querySelector('.scan img').addEventListener('error', e => e.target.classList.add('gone'));
      }
      draw();
      return in_.length > 0;
    } catch (e) { say(e.message, 'bad'); return false; }
    finally { if (mine === age) coming = null; }
  })();
}
async function reach() {
  while (document.getElementById('reach').getBoundingClientRect().top < 2 * innerHeight && await more());
}
async function start() {
  const w = document.getElementById('wait');
  try {
    const r = await fetch(`${B}/counts?refs=${encodeURIComponent(REFS)}`);
    if (!r.ok) throw new Error(`the pages could not be read (${r.status})`);
    ({all: total, kinds: counts} = await r.json());
    w.textContent = total ? '' : 'Nothing is open.';
    draw(); await reach();
    // Opened from the reading view on one block of a page.
    const src = location.hash.slice(1), find = () => cards().find(c => c.dataset.src === src);
    while (src && !find() && await more());
    const c = find() || cards()[0];
    if (c) goto(c, find() ? 'start' : 'nearest');
  } catch (e) { w.textContent = e.message; }
}
for (const b of all('#show button')) b.addEventListener('click', () => {
  if (cards().some(unsaved)) { goto(cards().find(unsaved)); say('save or undo this block first', 'bad'); return; }
  show = b.dataset.show; next = 0; age++; coming = null; at = null; list.replaceChildren(); draw();
  reach().then(() => goto(cards()[0], 'nearest'));
});

// --- what is selected in the English: the name it stands for, or a note on it

const offer = document.createElement('div');
offer.id = 'offer'; offer.hidden = true; offer.setAttribute('role', 'toolbar');
offer.setAttribute('aria-label', 'what the selected English is');
document.body.append(offer);
function withdraw() { offer.hidden = true; }
function propose(e) {
  const t = document.activeElement, c = t?.closest?.('.card');
  if (!c || !t.matches('.box') || t.selectionStart === t.selectionEnd) { withdraw(); return; }
  let [a, b] = [t.selectionStart, t.selectionEnd];
  while (a < b && /\s/.test(t.value[a])) a++;
  while (b > a && /\s/.test(t.value[b - 1])) b--;
  const said = t.value.slice(a, b);
  if (!said || said.includes('\n')) { withdraw(); return; }
  offer.replaceChildren();
  const button = (label, act) => {
    const x = document.createElement('button');
    x.type = 'button'; x.textContent = label; x.addEventListener('click', () => { act(); withdraw(); }); offer.append(x);
  };
  if (!/[{}|]/.test(said)) for (const n of new Set(unmarked(c))) button(`this is «${n}»`, () => {
    t.focus(); t.setSelectionRange(a, b); insert(t, `{{${n}|${said}}}`);
  });
  button('note on it…', () => {
    const w = c.querySelector('.noting');
    w.hidden = false; w.querySelector('.on').textContent = plain(said); w.querySelector('.hnote').focus();
  });
  offer.hidden = false;
  const r = t.getBoundingClientRect(), x = e?.clientX ?? r.left + 40, y = e?.clientY ?? r.top;
  offer.style.left = `${Math.max(6, Math.min(x - offer.offsetWidth / 2, document.documentElement.clientWidth - offer.offsetWidth - 6))}px`;
  offer.style.top = `${Math.max(6, y - offer.offsetHeight - 14)}px`;
}
offer.addEventListener('mousedown', e => e.preventDefault());
document.addEventListener('mousedown', e => { if (!offer.contains(e.target)) withdraw(); });
document.addEventListener('mouseup', e => { if (!offer.contains(e.target)) setTimeout(() => propose(e)); });
document.addEventListener('keyup', e => { if (e.shiftKey && /^(Arrow|Home|End)/.test(e.key)) propose(); });
addEventListener('scroll', withdraw, {passive: true});

async function noted(c) {
  const w = c.querySelector('.noting'), t = w.querySelector('.hnote'), text = t.value.trim();
  if (!text) return;
  // It hangs on the English as it is filed.
  if (unsaved(c)) { await send(c); if (unsaved(c)) return; }
  try {
    const after = w.querySelector('.on').textContent;
    await post('/note', {ref: c.dataset.ref, src: c.dataset.src, after, text});
    const f = document.createElement('div');
    f.className = 'fact'; f.textContent = `your note on “${after}”: ${text}`;
    w.before(f); w.hidden = true; t.value = ''; trouble(c, ''); say('note added', 'ok');
  } catch (e) { trouble(c, e.message); }
}

// --- mouse and keys

document.addEventListener('focusin', e => {
  const c = e.target.closest('.card');
  if (c && c !== at) { at = c; draw(); }
});
document.addEventListener('input', e => {
  if (e.target.matches('textarea')) grow(e.target);
  const c = e.target.closest('.card');
  if (c) { trouble(c, ''); look(c); }
});
function act(c, what) {
  if (what === 'save') { send(c); move(1); }
  if (what === 'settle' && c.querySelector('[data-note]')) send(c, true);
  if (what === 'was') { box(c).value = c.querySelector('.was').textContent; box(c).dispatchEvent(new Event('input', {bubbles: true})); box(c).focus(); }
  if (what === 'noted') noted(c);
  if (what === 'unnoted') { c.querySelector('.noting').hidden = true; box(c).focus(); }
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'), c = e.target.closest('.card');
  if (!c || !b) return;
  if ('ins' in b.dataset) { box(c).focus(); insert(box(c), b.dataset.ins); }
  else act(c, b.dataset.act);
});
all('.forms button').forEach(b => b.addEventListener('mousedown', e => e.preventDefault()));
document.getElementById('done').addEventListener('click', done);
addEventListener('keydown', e => {
  if (e.isComposing) return;
  const ctrl = e.ctrlKey || e.metaKey, stop = () => e.preventDefault();
  if (e.key === 'Escape') { withdraw(); return; }
  if (ctrl && e.key === 's') { stop(); saveAll(); return; }
  if (ctrl && e.key === 'Enter' && at) { stop(); if (e.target.matches?.('.hnote')) noted(at); else act(at, 'save'); return; }
  if (!e.altKey || ctrl) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { stop(); move(e.key === 'ArrowDown' ? 1 : -1); }
  if (e.code === 'KeyL' && at) { stop(); act(at, 'settle'); }
});
addEventListener('beforeunload', e => {
  if (!stopped && (waiting || cards().some(unsaved))) { e.preventDefault(); e.returnValue = ''; }
});
addEventListener('scroll', reach, {passive: true});
draw(); start();
