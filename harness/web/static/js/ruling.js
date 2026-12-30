// The rulings screen (`harness ruling edit`): one question after another, each answered by a
// press or by what is typed in its boxes. `review-kbd.js` loads first and owns `B`, `st`, the
// letters, `insert`, `grow` and the type controls; classic scripts share one scope.
//
// A question is saved by itself, when it is answered, and only then.

const all = (q, el) => [...(el || document).querySelectorAll(q)];
const lists = all('.list');
const cards = () => all('.card').filter(c => c.offsetParent);
const boxes = c => all('.box', c);
const note = c => c.querySelector('.hnote');
const typed = c => boxes(c).filter(b => b.value !== b.dataset.text);
const unsaved = c => typed(c).length > 0;
const name = c => c.dataset.name;
let at = null, show = sessionStorage.getItem('rulingShow') || '';
// Of each list: its questions so far, how many of them are open, and how many were put aside.
let counts = {}, left = {}, aside = {};

function say(m, cls) { st.textContent = m || ''; st.className = cls || ''; }
function trouble(c, m) {
  const t = c.querySelector('.trouble');
  t.textContent = m || ''; t.hidden = !m;
  if (m) say('not saved: see the question', 'bad');
}

const codes = t => t.value.replaceAll('#', '').split(/\s+/).filter(Boolean);
const boxOf = (c, col) => boxes(c).find(b => b.dataset.col === col);
// Tick a language or a tag, or untick it: a word may have several. What stands alone clears
// the rest, and any other clears it. What is typed that has no button stays, after those that
// have.
function tick(c, f) {
  const col = f.dataset.col, t = boxOf(c, col), v = f.dataset.fill, fs = all(`[data-fill][data-col=${col}]`, c);
  const alone = fs.filter(x => 'alone' in x.dataset).map(x => x.dataset.fill), had = codes(t);
  const now = had.includes(v) ? had.filter(x => x !== v)
    : 'alone' in f.dataset ? [v] : [...had.filter(x => !alone.includes(x)), v];
  const order = fs.map(x => x.dataset.fill);
  t.value = [...order.filter(x => now.includes(x)), ...now.filter(x => !order.includes(x))].join(' ');
  draw(); t.focus();
}

function draw() {
  for (const c of all('.card')) {
    c.classList.toggle('at', c === at);
    for (const b of boxes(c)) b.classList.toggle('edited', b.value !== b.dataset.text);
    for (const f of all('[data-fill]', c)) f.setAttribute('aria-checked', codes(boxOf(c, f.dataset.col)).includes(f.dataset.fill));
  }
  let sum = 0;
  for (const s of lists) {
    const k = s.dataset.kind, n = Math.max(0, (left[k] || 0) - (aside[k] || 0));
    s.hidden = !counts[k] || (!!show && show !== k);
    sum += n;
    const b = document.querySelector(`#show [data-show="${k}"]`);
    b.querySelector('.n').textContent = k in counts ? n : '…';
    b.classList.toggle('on', show === k);
  }
  const b = document.querySelector('#show [data-show=""]');
  b.querySelector('.n').textContent = sum; b.classList.toggle('on', !show);
}

function goto(c, how) {
  if (!c) return;
  at = c; draw();
  if (!c.contains(document.activeElement)) {
    const t = boxes(c)[0] || c;
    t.focus({preventScroll: true});
    if (t.setSelectionRange) t.setSelectionRange(t.value.length, t.value.length);
  }
  c.scrollIntoView({block: how || 'nearest'});
}
async function move(by) {
  let on = cards(), i = on.indexOf(at);
  if (by > 0 && i === on.length - 1) {
    for (const s of lists.filter(s => !s.hidden)) if (await more(s)) break;
    on = cards(); i = on.indexOf(at);
  }
  if (i < 0) goto(on[0]);
  else if (on[i + by]) goto(on[i + by]);
  else if (by > 0) say(finished ? 'that was the last question' : 'that is the last so far: still looking');
}

// --- saving

// One at a time and in order.
let queue = Promise.resolve(), waiting = 0;
function send(c, body) {
  waiting++; c.classList.add('done'); trouble(c, ''); draw();
  queue = queue.then(async () => {
    const r = await fetch(B + '/save', {method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch',
        'X-Book': document.documentElement.dataset.book || ''},
      body: JSON.stringify({kind: c.dataset.kind, table: c.dataset.table, row: c.dataset.row, answers: [], dismiss: [], ...body})});
    const j = await r.json().catch(() => ({}));
    if ('open' in j) left[c.dataset.kind] = j.open;
    if (!r.ok) throw new Error(j.detail || j.error || `save refused (${r.status})`);
    for (const i of j.took) for (const b of boxes(c)) {
      const a = body.answers[i];
      if (a.table === b.dataset.table && a.row === b.dataset.row && b.dataset.col in a.set) b.dataset.text = a.set[b.dataset.col];
    }
    if (j.refused.length) throw new Error(j.refused.join('; '));
    say(`${name(c)} saved`, 'ok');
    c.querySelector('.whose').textContent = body.dismiss ? ' · dismissed' : ' · yours';
  }).catch(e => { c.classList.remove('done'); trouble(c, e.message); })
    .then(() => { waiting--; draw(); });
  return queue;
}
// What is typed in a question's boxes, a row for each table they belong to.
function said(c) {
  const rows = new Map();
  for (const b of typed(c)) {
    const k = `${b.dataset.table}\n${b.dataset.row}`;
    if (!rows.has(k)) rows.set(k, {table: b.dataset.table, row: b.dataset.row, set: {}});
    rows.get(k).set[b.dataset.col] = b.value.replace(/\s*\n\s*/g, ' ').trim();
  }
  // A word has a language before it has a meaning.
  return [...rows.values()].sort((a, b) => (b.table === 'language') - (a.table === 'language'));
}
function noted(c, answers) {
  const n = note(c).value.trim();
  if (n && n !== note(c).dataset.text) for (const a of answers) a.set.note ??= n;
  return answers;
}
function press(c, b) {
  const a = {table: b.dataset.table, row: b.dataset.row, set: JSON.parse(b.dataset.set)};
  const all_ = said(c), same = x => x.table === a.table && x.row === a.row;
  // An entry is pressed with how its lines link, which is typed beside it.
  if (a.table === 'entry') a.set = {...all_.find(same)?.set, ...a.set};
  const rest = all_.filter(x => !same(x) && (x.table !== 'entry' || a.set.entity !== 'none'));
  for (const x of all('[data-answer]', c)) x.classList.toggle('on', x === b);
  send(c, {answers: noted(c, [...rest, a])});
}
function dismiss(c) {
  if ('doubted' in c.dataset) { send(c, {dismiss: [{table: c.dataset.table, row: c.dataset.row}]}); return; }
  // Nothing was said of it, so there is nothing to take away: it stays open for another day.
  const next = cards()[cards().indexOf(c) + 1];
  c.remove(); aside[c.dataset.kind] = (aside[c.dataset.kind] || 0) + 1; at = null; draw(); goto(next || cards().pop());
  say(`${name(c)} left open`);
}
function choose(n) {
  if (!at) return;
  const b = all('[data-answer]', at)[n];
  if (!b) { say('this question has no such answer'); return; }
  press(at, b); move(1);
}
function enter() {
  if (!at) { move(1); return; }
  if (unsaved(at)) send(at, {answers: noted(at, said(at))});
  else if (!at.classList.contains('done')) {
    say(boxes(at).length ? 'nothing is typed: ↓ leaves the question open' : 'press one of its answers, or ↓ to leave it open');
    return;
  }
  move(1);
}
function saveAll() {
  const some = all('.card').filter(unsaved);
  if (!some.length) say('nothing typed is unsaved');
  for (const c of some) send(c, {answers: noted(c, said(c))});
  return queue;
}
async function done() {
  const b = document.getElementById('done');
  b.disabled = true;
  try {
    saveAll(); await queue;
    const left = all('.card').filter(unsaved);
    if (!left.length) {
      stopped = true;
      await fetch('/stop', {method: 'POST',
        headers: {'X-Book': document.documentElement.dataset.book || ''}});
      say('saved: you can close this tab', 'ok');
      return;
    }
    goto(left[0], 'center'); say(`not done: ${name(left[0])} is not saved`, 'bad');
  } catch (e) { say(e.message, 'bad'); }
  b.disabled = false;
}

// --- drawing the questions in

// What comes in above the question the editor is on does not move it.
function steady(put) {
  const was = at && at.getBoundingClientRect().top;
  put();
  if (at) scrollBy(0, at.getBoundingClientRect().top - was);
}
let looking = Promise.resolve();
// How the rest of the book uses the word, under its question, once the question is drawn.
function where(c) {
  const [form, other] = JSON.parse(c.dataset.forms), w = c.querySelector('.where');
  if (!form) return;
  looking = looking.then(async () => {
    const r = await fetch(`${B}/forms?${new URLSearchParams({form, other: other || '', ref: c.dataset.ref, line: c.dataset.at})}`);
    if (!r.ok) return;
    const got = await r.text();
    steady(() => { w.innerHTML = got; });
  }).catch(() => {});
}
// The next questions of a list, or false where it has no more yet.
const coming = new Map();
function more(s) {
  const k = s.dataset.kind;
  if (coming.has(s)) return coming.get(s);
  if (!((s.dataset.next | 0) < (counts[k] || 0))) return Promise.resolve(false);
  coming.set(s, (async () => {
    try {
      const r = await fetch(`${B}/cards/${k}?start=${s.dataset.next | 0}`);
      if (!r.ok) throw new Error(`${k} could not be loaded (${r.status})`);
      const got = document.createElement('div');
      got.innerHTML = await r.text();
      const in_ = all('.card', got);
      s.dataset.next = in_.length ? +in_.at(-1).dataset.n + 1 : counts[k];
      steady(() => s.querySelector('.lines').append(...in_));
      for (const c of in_) {
        for (const t of boxes(c)) { t.value = t.dataset.text; if (t.matches('textarea')) grow(t); }
        note(c).value = '';
        where(c);
      }
      draw();
      if (!at && in_.length) goto(in_[0], 'nearest');
      return in_.length > 0;
    } catch (e) { say(e.message, 'bad'); return false; }
    finally { coming.delete(s); }
  })());
  return coming.get(s);
}
function reach() {
  for (const s of lists) {
    if (s.hidden) continue;
    const r = s.querySelector('.more-to-come').getBoundingClientRect();
    if (r.top < 2.5 * innerHeight) more(s).then(got => { if (got) reach(); });
  }
}
let finished = false, stopped = false;
async function watch() {
  const w = document.getElementById('wait');
  for (let known = '-'; !finished && !stopped;) {
    const r = await fetch(`${B}/counts?known=${encodeURIComponent(known)}`);
    const j = await r.json();
    known = j.mark; finished = j.done;
    counts = j.counts; left = j.open;
    for (const k of j.whole) counts[k] ??= 0;
    steady(draw); reach();
    if (j.failed) { w.textContent = `The questions could not all be gathered: ${j.failed}`; w.classList.add('trouble'); return; }
  }
  w.textContent = Object.values(left).some(Boolean) ? '' : 'Nothing is open.';
}

// --- taking the book's words off an excerpt

// Over an excerpt: what is selected in it, or else the quoted words under the pointer, with
// the offer above them to put them in the box for the book's words.
const MARKS = [['“', '”'], ['„', '“'], ['«', '»'], ['"', '"']];
const offer = document.createElement('div');
offer.id = 'offer'; offer.hidden = true; offer.setAttribute('role', 'toolbar');
offer.setAttribute('aria-label', 'the book\'s words for it');
document.body.append(offer);
const lit = window.Highlight && CSS.highlights ? new Highlight() : null;
if (lit) CSS.highlights.set('offered', lit);
let offered = null, going = 0;

const glossOf = c => c && boxOf(c, 'gloss');
const excerptOf = n => {
  const x = (n instanceof Element ? n : n && n.parentElement)?.closest('.places li > span, .where li > span');
  return x && glossOf(x.closest('.card')) ? x : null;
};
// The words as the book has them: no mark of a line's end, a word broken there whole, the
// screen's own remarks (`<i>`) left out, and the quote marks round a single piece dropped.
function wordsOf(range, c) {
  const f = range.cloneContents();
  for (const i of f.querySelectorAll('i')) i.remove();
  let t = f.textContent;
  for (const [cut, whole] of Object.entries(JSON.parse(c.dataset.broken || '{}'))) t = t.replaceAll(cut, whole);
  t = t.replace(/(\S-) \/ (?=\S)/g, '$1').replace(/\s+\/\s+/g, ' ').replace(/^\s*\/\s|\s\/\s*$/g, '').replace(/\s+/g, ' ').trim();
  for (const [a, b] of MARKS) {
    const inner = t.slice(1, -1);
    if (t.length > 2 && t[0] === a && t.at(-1) === b && !inner.includes(a) && !inner.includes(b)) return inner.trim();
  }
  return t;
}
function selected() {
  const s = getSelection();
  if (!s.rangeCount || s.isCollapsed) return null;
  const range = s.getRangeAt(0), x = excerptOf(range.startContainer);
  return x && x === excerptOf(range.endContainer) ? {range, x} : null;
}
// The quoted words of excerpt `x` that the pointer is on.
function quotedAt(x, e) {
  let node, offset;
  if (document.caretPositionFromPoint) ({offsetNode: node, offset} = document.caretPositionFromPoint(e.clientX, e.clientY) || {});
  else { const r = document.caretRangeFromPoint(e.clientX, e.clientY); node = r?.startContainer; offset = r?.startOffset; }
  if (!node || node.nodeType !== Node.TEXT_NODE || !x.contains(node)) return null;
  const texts = [], walk = document.createTreeWalker(x, NodeFilter.SHOW_TEXT);
  let n = 0, on = -1;
  while (walk.nextNode()) {
    const t = walk.currentNode;
    if (t === node) on = n + offset;
    texts.push([t, n]); n += t.length;
  }
  const all = texts.map(([t]) => t.data).join('');
  const spot = k => { const [t, from] = texts.findLast(([, from]) => from <= k); return [t, k - from]; };
  for (const [a, b] of MARKS) {
    for (let i = all.indexOf(a); i >= 0 && i <= on;) {
      const j = all.indexOf(b, i + 1);
      if (j < 0) break;
      if (on <= j + 1 && j > i + 1) {
        const range = document.createRange();
        range.setStart(...spot(i + 1)); range.setEnd(...spot(j));
        // Beside the end of a line is not on it.
        return [...range.getClientRects()].some(r => under(r, e)) ? {range, x} : null;
      }
      i = all.indexOf(a, j + 1);
    }
  }
  return null;
}
const under = (r, e) => e.clientX >= r.left - 8 && e.clientX <= r.right + 8 && e.clientY >= r.top - 3 && e.clientY <= r.bottom + 3;

function withdraw() { clearTimeout(going); going = 0; offered = null; offer.hidden = true; lit?.clear(); }
// Time to get from the words to the offer.
function leave() { if (offered && !going) going = setTimeout(withdraw, 350); }
function propose(got, e, chosen) {
  clearTimeout(going); going = 0;
  const c = got.x.closest('.card'), text = got.text || wordsOf(got.range, c);
  if (!text) { withdraw(); return; }
  if (offered && offered.text === text && offered.c === c && offered.chosen === chosen) return;
  const has = glossOf(c).value.trim();
  offered = {c, text, chosen}; offer.replaceChildren();
  const button = (label, value) => {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = label; b.title = value; b.addEventListener('click', () => put(c, value)); offer.append(b);
  };
  if (has === text) button('these are the book\'s words for it', text);
  else if (!has) button('use as the book\'s words for it', text);
  else { button('replace the book\'s words for it', text); button('add to them', `${has} … ${text}`); }
  lit?.clear(); if (!chosen) lit?.add(got.range);
  const rects = [...got.range.getClientRects()].filter(r => r.width);
  const r = rects.find(r => e && under(r, e)) || rects[0];
  if (!r) { withdraw(); return; }
  offer.hidden = false;
  const h = offer.offsetHeight, w = offer.offsetWidth;
  offer.style.left = `${Math.max(6, Math.min(r.left + r.width / 2 - w / 2, document.documentElement.clientWidth - w - 6))}px`;
  offer.style.top = `${r.top - h - 2 > 0 ? r.top - h - 2 : r.bottom + 2}px`;
}
function put(c, value) {
  const t = glossOf(c);
  t.value = value; grow(t);
  getSelection().removeAllRanges(); withdraw();
  goto(c); t.focus(); t.setSelectionRange(value.length, value.length); draw();
}
// The press must not take the selection away before the click reads it.
offer.addEventListener('mousedown', e => e.preventDefault());
offer.addEventListener('mouseenter', () => { clearTimeout(going); going = 0; });
offer.addEventListener('mouseleave', () => { if (!selected()) leave(); });
let dragging = false;
document.addEventListener('mousedown', e => { if (!offer.contains(e.target)) { dragging = true; withdraw(); } });
document.addEventListener('mouseup', e => {
  dragging = false;
  if (!offer.contains(e.target)) setTimeout(() => { const s = selected(); if (s) propose(s, e, true); else if (offered?.chosen) withdraw(); });
});
document.addEventListener('mousemove', e => {
  if (dragging || offer.contains(e.target) || selected()) return;
  const x = excerptOf(e.target), got = x && quotedAt(x, e);
  if (got) propose(got, e, false); else leave();
});
addEventListener('scroll', withdraw, {passive: true});
addEventListener('resize', withdraw);

// --- mouse and keys

document.addEventListener('focusin', e => {
  const c = e.target.closest('.card');
  if (c && c !== at) { at = c; draw(); }
});
document.addEventListener('input', e => {
  if (e.target.matches('textarea')) grow(e.target);
  if (e.target.closest('.card')) draw();
});
document.addEventListener('click', e => {
  const b = e.target.closest('button'), c = e.target.closest('.card');
  if (!c) return;
  if (c !== at) { at = c; draw(); }
  if (!b) return;
  if ('answer' in b.dataset) press(c, b);
  if ('dismiss' in b.dataset) dismiss(c);
  if ('fill' in b.dataset) tick(c, b);
  if ('call' in b.dataset) {
    const has = glossOf(c).value.trim(), text = b.dataset.call;
    if (!has || has === text) put(c, text);
    else { const range = document.createRange(); range.selectNodeContents(b); propose({range, x: b, text}, null, false); }
  }
  if (b.dataset.act === 'note') { c.querySelector('.more').hidden = false; note(c).focus(); }
});
for (const b of all('#show button')) b.addEventListener('click', () => {
  show = b.dataset.show; sessionStorage.setItem('rulingShow', show); draw(); reach();
  const on = cards(); at = on.includes(at) ? at : null; goto(at || on[0]);
});
document.getElementById('done').addEventListener('click', done);
addEventListener('keydown', e => {
  if (e.isComposing) return;
  const stop = () => e.preventDefault(), el = e.target.closest ? e.target : document.body;
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { stop(); saveAll(); return; }
  if (e.ctrlKey || e.metaKey) return;
  if (e.altKey) {
    const n = ['KeyJ', 'KeyK', 'KeyU', 'KeyI', 'KeyM', 'KeyN', 'KeyB', 'KeyY', 'KeyH'].indexOf(e.code);
    if (n >= 0) { stop(); choose(n); }
    if (e.code === 'KeyL' && at) { stop(); const c = at, doubt = 'doubted' in c.dataset; dismiss(c); if (doubt) move(1); }
    if (e.code === 'KeyO' && at) { stop(); window.open(at.dataset.read, '_blank'); }
    return;
  }
  if (e.key === 'Escape' && offered) { stop(); getSelection().removeAllRanges(); withdraw(); return; }
  if (e.shiftKey) return;
  if (el.matches('input[list]') && /^Arrow/.test(e.key)) return;   // its own list of entries
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { stop(); move(e.key === 'ArrowDown' ? 1 : -1); return; }
  if (e.key !== 'Enter' || el.closest('button, a, summary')) return;
  stop(); enter();
});
addEventListener('beforeunload', e => {
  if (!stopped && (waiting || all('.card').some(unsaved))) { e.preventDefault(); e.returnValue = ''; }
});
addEventListener('scroll', reach, {passive: true});
draw(); watch();
