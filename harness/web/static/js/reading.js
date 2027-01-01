// The reading screen (`harness reading edit`): a page whole, or the open questions of many.
// `review-kbd.js` loads first and owns `B`, `st`, the palette, the kbd mode, `insert`, `grow`
// and the type controls. Classic scripts share one scope: a second `const B` here would kill
// the whole file.
//
// A line is saved by itself, when it is answered or taken, and only then. What the line's box
// was filled from (`data-prior`) goes with it, and the server refuses it where the text says
// something else by now.

// Where a second reading of a line parts from the first: `[from, to, what stands there]`.
function part(base, to) {
  let a = 0, z = 0;
  while (a < base.length && a < to.length && base[a] === to[a]) a++;
  while (z < Math.min(base.length, to.length) - a
         && base[base.length - 1 - z] === to[to.length - 1 - z]) z++;
  return [a, base.length - z, to.slice(a, to.length - z)];
}
// The line with each reading chosen set in, in the order they were chosen. Of two that part
// from it at one place the later stands.
function compose(base, tos) {
  const parts = [];
  for (const to of tos) {
    const p = part(base, to);
    if (parts.some(q => p[0] === q[0] || (p[0] < q[1] && q[0] < p[1]))) return to;
    parts.push(p);
  }
  return parts.sort((x, y) => y[0] - x[0])
    .reduce((s, [a, z, said]) => s.slice(0, a) + said + s.slice(z), base);
}
// The line with a word a reader misread put right, or '' where that is the editor's to type:
// the word is not on it once, or what it should be is not said.
function reread(text, form, fix) {
  return form && fix && fix !== form && text.split(form).length === 2
    ? text.replace(form, () => fix) : '';
}
// --- end of what is tested alone

const all = (q, el) => [...(el || document).querySelectorAll(q)];
const box = l => l.querySelector('textarea');
const note = l => l.querySelector('.hnote');
const asksOf = l => all('.ask', l);
const isPrint = a => a.dataset.ask.endsWith('misprint');
const open = l => asksOf(l).filter(a => !a.dataset.said);
const shown = () => all('.ln').filter(l => l.offsetParent);
const name = l => `${l.dataset.ref} line ${l.dataset.line}`;
const fin = document.getElementById('fin');
// What is looked up in the whole book once the lines are drawn, one at a time.
let looking = Promise.resolve();
// `at` is the line the keys are on; `show` the one kind of question listed, or all.
let at = null, show = sessionStorage.getItem('readingShow') || '';

function say(m, cls) { st.textContent = m || ''; st.className = cls || ''; }
function trouble(l, m) {
  const t = l.querySelector('.trouble');
  m = (m || '').replace(/^\d+-\d+:\d+:? /, '');      // the server names the line, as this does
  t.textContent = m; t.hidden = !m;
  if (m) say(`${name(l)}: ${m}`, 'bad');
}
const typed = l => box(l).value !== box(l).dataset.prior || note(l).value !== note(l).dataset.text;
const now = l => box(l).value + '\n' + note(l).value;
// Sent as it reads, and not yet answered for.
const onItsWay = l => l.dataset.sent === now(l);
const unsaved = l => typed(l) || asksOf(l).some(a => !a.dataset.said && fixed(a));
const fixed = a => {
  const f = a.querySelector('.fix'), form = a.querySelector('.form');
  return !!f && (f.value !== f.dataset.text || !!(form && form.value));
};

function draw() {
  for (const l of all('.ln')) {
    l.classList.toggle('at', l === at);
    box(l).classList.toggle('edited', box(l).value !== box(l).dataset.prior);
    const next = l === at && open(l)[0];
    for (const a of asksOf(l)) {
      a.classList.toggle('done', !!a.dataset.said); a.classList.toggle('next', a === next);
      // What has been ruled on is changed by its answers, not renamed under them.
      const form = a.querySelector('.form');
      if (form) form.readOnly = !!a.dataset.said && a.dataset.said !== 'dismissed';
      for (const b of all('[data-say]', a)) b.classList.toggle('on', b.dataset.say === a.dataset.said);
    }
  }
  if (!sections.length) return;
  // What is open of each kind: read off the lines where they are in, off the count till then.
  const n = {'': 0};
  for (const s of sections) {
    const here = s.dataset.in ? all('.ask', s).filter(a => !a.dataset.said)
      .reduce((c, a) => ({...c, [a.dataset.ask]: (c[a.dataset.ask] || 0) + 1}), {})
      : JSON.parse(s.dataset.asks);
    for (const k in here) { n[k] = (n[k] || 0) + here[k]; n[''] += here[k]; }
    s.hidden = !!show && !(show in JSON.parse(s.dataset.asks));
    for (const l of all('.ln', s)) l.hidden = !!show && !asksOf(l).some(a => a.dataset.ask === show);
  }
  for (const b of all('#show button')) {
    b.classList.toggle('on', b.dataset.show === show);
    b.querySelector('.n').textContent = n[b.dataset.show] || 0;
  }
}

function goto(l, how) {
  if (!l) return;
  at = l; draw();
  const t = box(l);
  if (document.activeElement !== t) {
    t.focus({preventScroll: true}); t.setSelectionRange(t.value.length, t.value.length);
  }
  l.scrollIntoView({block: how || 'nearest'});
}
async function move(by) {
  let on = shown(), i = on.indexOf(at);
  // Past the last line drawn, the next page's are fetched and gone to.
  if (by > 0 && i === on.length - 1) {
    const next = sections.find(s => !s.hidden && !s.dataset.in);
    if (next) { await load(next); on = shown(); }
  }
  if (i < 0) goto(on[0]);
  else if (on[i + by]) goto(on[i + by]);
  else if (by > 0) say('that was the last line' + (fin ? ': Finish page takes the rest' : ''));
}

// --- saving

// One at a time and in order, so that Enter held down loses none.
let queue = Promise.resolve(), waiting = 0;
function send(l, edit, undo) {
  waiting++;
  const run = queue.then(() => post(l, edit)).catch(e => { if (undo) undo(); trouble(l, e.message); })
    .then(() => { waiting--; draw(); });
  queue = run;
  return run;
}
async function ask(body) {
  const r = await fetch(B + '/save', {method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch',
      'X-Book': document.documentElement.dataset.book || ''},
    body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || j.error || `save refused (${r.status})`);
  return j;
}
async function post(l, edit) {
  const t = box(l), i = l.dataset.line;
  // `also` goes in the same save as an edit of its own: both are kept, or neither is.
  const {also, ...own} = edit;
  const j = await ask({ref: l.dataset.ref, finish: false,
    edits: [also, own].filter(Boolean).map(e => ({index: +i, prior: t.dataset.prior, ...e}))});
  const no = (j.refused || []).map(x => `${x.said}: ${x.why}`);
  if (edit.note !== undefined) note(l).dataset.text = edit.note;
  if (i in (j.texts || {})) {
    if (t.value === (edit.text ?? t.dataset.prior)) { t.value = j.texts[i]; grow(t); }
    t.dataset.prior = j.texts[i];
    l.classList.add('yours'); l.querySelector('.whose').textContent = ' · yours';
  }
  if (no.length) throw new Error('not taken: ' + no.join('; '));
  // What looks a slip of the hand went in all the same: the scan is the editor's to read.
  const odd = [...new Set((j.strange || []).map(x => x.why))];
  trouble(l, odd.length ? 'saved, but look again: ' + odd.join('; ') : '');
  say(`${name(l)} saved`, 'ok');
  if (j.moved) { await queue; location.reload(); }
}

const pair = a => {
  const form = a.querySelector('.form'), fix = a.querySelector('.fix');
  return [form ? form.value.trim() : a.dataset.form, fix ? fix.value.trim() : ''];
};
// The answers about misprints that go with a save. A page not in the text yet keeps them with
// the line, all of them each time; on any other they are rulings, made one at a time.
function rulings(l, only) {
  const of = kind => asksOf(l).filter(a => isPrint(a) && a.dataset.said === kind
    && (a === only || 'waits' in l.dataset))
    .map(a => { const [p, c] = pair(a); return `${p} => ${kind === 'meant' ? note(l).value : c}`; })
    .join(' | ');
  return {misprint: of('misprint'), meant: of('meant')};
}

// The line as it reads now: the editor's from here on, and every question of its letters settled.
function take(l) {
  const t = box(l), was = [];
  t.value = t.value.replace(/\s*\n\s*/g, ' ');
  for (const a of asksOf(l)) if (!a.dataset.said && !isPrint(a)) { a.dataset.said = 'own'; was.push(a); }
  const sent = l.dataset.sent = now(l);
  draw();
  return send(l, {text: t.value, note: note(l).value, ...rulings(l)},
              () => was.forEach(a => { a.dataset.said = ''; }))
    .then(() => { if (l.dataset.sent === sent) delete l.dataset.sent; });
}

// The reader misread the print, a speck for a full stop: the line says what the print does, and
// there is no misprint. A line already put right by hand goes in as it was typed.
const SPECK = 'misreading (speck)';
function misread(a) {
  const l = a.closest('.ln'), t = box(l), n = note(l), was = [t.value, n.value, a.dataset.said];
  if (asksOf(l).some(x => !x.dataset.said && !isPrint(x))) {
    say(`${name(l)}: choose its reading first`, 'bad'); return;
  }
  const [form, fix] = pair(a);
  const now_ = t.value !== t.dataset.prior ? t.value : reread(t.value, form, fix);
  if (!now_) { say('put the line right in its box, then say it was a misreading', 'bad'); t.focus(); return; }
  t.value = now_; n.value = n.value || SPECK; grow(t);
  a.dataset.said = 'misread';
  const sent = l.dataset.sent = now(l);
  draw();
  send(l, {text: t.value, note: n.value, ...rulings(l), also: {dismiss: form}},
       () => { [t.value, n.value, a.dataset.said] = was; grow(t); })
    .then(() => { if (l.dataset.sent === sent) delete l.dataset.sent; });
}

let turn = 0;
function answer(a, what) {
  const l = a.closest('.ln'), was = a.dataset.said;
  if (what === 'unsure') {
    a.dataset.said = what; draw();
    send(l, {unsure: a.dataset.form}, () => { a.dataset.said = was; });
    return;
  }
  if (what === 'misread') { misread(a); return; }
  if (!isPrint(a)) {
    a.dataset.said = what; a.dataset.turn = ++turn;
    const letters = asksOf(l).filter(x => !isPrint(x));
    box(l).value = compose(box(l).dataset.text, letters.filter(x => x.dataset.said === 'second')
      .sort((x, y) => x.dataset.turn - y.dataset.turn).map(x => x.dataset.to));
    grow(box(l)); draw();
    if (letters.every(x => x.dataset.said)) take(l);
    else say(`${name(l)}: one more reading to choose, or Enter for the line as it reads`);
    return;
  }
  const [form, fix] = pair(a);
  if (what === 'dismissed') {
    // One of the editor's own that was never saved is only on the screen.
    if (a.querySelector('.form') && !was) { a.remove(); goto(l); return; }
    a.dataset.said = what; draw();
    send(l, {dismiss: form}, () => { a.dataset.said = was; });
    return;
  }
  if (!form || (what === 'misprint' && (!fix || fix === form))) {
    say('say what is printed and what it should be', 'bad'); return;
  }
  a.dataset.said = what; draw();
  const more = box(l).value !== box(l).dataset.prior && !onItsWay(l);
  // A note goes along only where it is not to be lost; by itself it would take the line.
  const keep = more || 'waits' in l.dataset ? {note: note(l).value} : {};
  send(l, {...(more ? {text: box(l).value} : {}), ...keep, ...rulings(l, a)},
       () => { a.dataset.said = was; });
}

// Enter. A misprint is never answered by it: the keys stay on the line until one is chosen.
function enter() {
  const l = at;
  if (!l) { move(1); return; }
  const whole = !!PAGE || asksOf(l).some(a => !isPrint(a));
  if (onItsWay(l)) { /* nothing twice */ }
  else if (typed(l) || (whole && !l.classList.contains('yours')) || open(l).some(a => !isPrint(a))) take(l);
  if (open(l).length) say(`${name(l)}: a misprint, or meant as printed? alt-j or alt-k; alt-l dismisses it`);
  else move(1);
}
// The answer `n` of the first row, or the one that says `what`.
function choose(n, what) {
  const a = at && open(at)[0], b = a && (what ? a.querySelector(`[data-say=${what}]`)
    : all('[data-say]', a).filter(x => !x.closest('.rest'))[n]);
  if (!b) { say(at && !a ? 'nothing more is asked about this line' : 'Enter takes this line as it reads'); return; }
  answer(a, b.dataset.say);
  if (a.dataset.said && !open(at).length) move(1);
}
function saveAll() {
  const ls = all('.ln').filter(l => typed(l) && !onItsWay(l));
  if (!ls.length) say('nothing typed is unsaved');
  ls.forEach(take);
  return queue;
}

async function finish() {
  fin.disabled = true;
  try {
    saveAll(); await queue;
    const left = all('.ln').filter(unsaved);
    if (left.length) { goto(left[0], 'center'); say(`not finished: ${name(left[0])} is not saved`, 'bad'); return; }
    say(`finishing ${PAGE}…`);
    let j = await ask({ref: PAGE, edits: [], finish: true, sure: false});
    if (j.ask) {
      if (!confirm(j.ask)) { say(`${PAGE} is not finished`); return; }
      j = await ask({ref: PAGE, edits: [], finish: true, sure: true});
    }
    const no = (j.refused || []).map(x => `line ${x.line}: ${x.said}: ${x.why}`);
    if (no.length) alert('The page is finished, but these were not taken:\n' + no.join('\n'));
    location.href = `${B}/page/${!no.length && j.next || PAGE}`;
    if (no.length || !j.next) location.reload();
  } catch (e) { say(e.message, 'bad'); }
  finally { fin.disabled = false; }
}

// Everything typed is saved, or it does not stop.
async function done() {
  const b = document.getElementById('done');
  b.disabled = true;
  try {
    saveAll(); await queue;
    const left = all('.ln').filter(unsaved);
    if (left.length) { goto(left[0], 'center'); say(`not done: ${name(left[0])} is not saved`, 'bad'); b.disabled = false; return; }
    await fetch('/stop', {method: 'POST',
      headers: {'X-Book': document.documentElement.dataset.book || ''}});
    if (fin) fin.disabled = true;
    say('saved: you can close this tab', 'ok');
    return;
  } catch (e) { say(e.message, 'bad'); }
  b.disabled = false;
}

// --- drawing the lines in

const sections = all('.pg');
function init(root) {
  // Assigned by script, over anything the browser restored: `autocomplete=off` is only a
  // request, and a browser refills boxes by position after a crash.
  for (const t of all('textarea[data-text],input[data-text]', root)) {
    t.value = t.dataset.text;
    if (t.tagName === 'TEXTAREA') grow(t);
  }
  for (const ref of new Set(all('.ln', root).map(l => l.dataset.ref))) natives(ref);
  for (const a of all('.ask', root)) if (!a.dataset.said) where(a);
}
// What comes in above the line the editor is on does not move it, and what comes in on it
// does not push its box out of sight.
function steady(put) {
  const was = at && at.getBoundingClientRect();
  put();
  if (!at) return;
  const up = at.getBoundingClientRect().top - was.top;
  if (up) scrollBy(0, up);
  else if (was.top >= 0 && was.top < innerHeight) at.scrollIntoView({block: 'nearest'});
}
// What the page's native words are against the corpus, set beside its lines.
function natives(ref) {
  looking = looking.then(async () => {
    const r = await fetch(`${B}/natives/${ref}`), got = document.createElement('div');
    if (!r.ok) return;
    got.innerHTML = await r.text();
    steady(() => {
      for (const d of got.children) {
        const l = document.getElementById(`l-${ref}-${d.dataset.line}`);
        if (l) for (const c of ['.natives', '.other']) l.querySelector(c).replaceWith(d.querySelector(c));
      }
    });
  }).catch(() => {});
}
// How the rest of the book spells the two forms a question is between, under it.
function where(a) {
  const w = a.querySelector('.where'), l = a.closest('.ln'), fix = a.querySelector('.fix');
  if (!w) return;
  const form = pair(a)[0], other = fix ? fix.value.trim() : w.dataset.other;
  const q = new URLSearchParams({form, other, show: /native|letters/.test(a.dataset.ask)});
  if (!form || w.dataset.for === `${q}`) return;
  w.dataset.for = `${q}`;
  if (!w.children.length) w.textContent = 'looking through the book…';
  looking = looking.then(async () => {
    if (w.dataset.for !== `${q}`) return;
    const r = await fetch(`${B}/forms/${l.dataset.ref}/${l.dataset.line}?${q}`);
    const said = r.ok ? await r.text() : '';
    steady(() => { w.innerHTML = said; });
  }).catch(() => { w.textContent = ''; });
}
const coming = new Map();
function load(s) {
  if (!coming.has(s)) coming.set(s, (async () => {
    const r = await fetch(`${B}/questions/${s.dataset.ref}`), into = s.querySelector('.lines');
    if (!r.ok) { into.textContent = `could not be loaded: ${await r.text()}`; coming.delete(s); return; }
    // The page the editor is on stays put when one above it comes in.
    const from = at && at.getBoundingClientRect().top;
    into.innerHTML = await r.text(); s.dataset.in = '1';
    init(into); draw();
    if (at) scrollBy(0, at.getBoundingClientRect().top - from);
  })());
  return coming.get(s);
}

// --- mouse and keys

document.addEventListener('focusin', e => {
  const l = e.target.closest('.ln');
  if (l && l !== at) { at = l; draw(); }
});
document.addEventListener('input', e => {
  if (e.target.tagName === 'TEXTAREA') grow(e.target);
  if (e.target.closest('.ln')) draw();
});
document.addEventListener('change', e => {
  if (e.target.matches('.fix, .form')) where(e.target.closest('.ask'));
});
document.addEventListener('click', e => {
  const b = e.target.closest('button'), l = e.target.closest('.ln');
  if (!b || !l) return;
  if (b.dataset.say) { at = l; answer(b.closest('.ask'), b.dataset.say); }
  if (b.dataset.act === 'note') { const m = l.querySelector('.more'); m.hidden = false; note(l).focus(); }
  if (b.dataset.act === 'misprint') {
    const t = box(l), said = t.value.slice(t.selectionStart, t.selectionEnd).trim();
    l.querySelector('.asks').append(document.getElementById('found').content.cloneNode(true));
    const a = asksOf(l).pop(), form = a.querySelector('.form');
    form.value = said; where(a); a.querySelector(said ? '.fix' : '.form').focus();
  }
});
for (const b of all('#show button')) b.addEventListener('click', () => {
  show = b.dataset.show; sessionStorage.setItem('readingShow', show); draw(); reach();
  const on = shown(); if (on.length) goto(on.includes(at) ? at : on[0]);
});
document.getElementById('go').addEventListener('submit', e => {
  e.preventDefault();
  const r = e.target.querySelector('input').value.trim();
  if (r) location.href = `${B}/page/${r}`;
});
if (fin) fin.addEventListener('click', finish);
document.getElementById('done').addEventListener('click', done);
addEventListener('keydown', e => {
  if (e.isComposing) return;
  const stop = () => e.preventDefault(), el = e.target.closest ? e.target : document.body;
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { stop(); saveAll(); return; }
  if (e.ctrlKey || e.metaKey) return;
  if (e.altKey) {
    const n = ['KeyJ', 'KeyK', 'KeyL'].indexOf(e.code);
    if (n >= 0) { stop(); choose(n); }
    const rest = {KeyM: 'misread', KeyU: 'unsure'}[e.code];
    if (rest) { stop(); choose(0, rest); }
    if (e.code === 'KeyO') {
      stop();
      if (PAGE) location.href = `${B}/questions${at ? '#' + at.id : ''}`;
      else if (at) location.href = `${B}/page/${at.dataset.ref}#${at.id}`;
    }
    return;
  }
  if (e.shiftKey || el.closest('#go')) return;
  if (e.key === 'Escape') {             // a misprint box opened by mistake
    const a = el.closest('.ask');
    if (a && a.querySelector('.form') && !a.dataset.said) { a.remove(); goto(at); }
    return;
  }
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { stop(); move(e.key === 'ArrowDown' ? 1 : -1); return; }
  if (e.key !== 'Enter' || el.closest('button, a, summary')) return;
  stop();
  // In a correction's own box Enter gives that answer: the editor has gone there to type it.
  const a = el.closest('.ask');
  if (a) { answer(a, 'misprint'); if (a.dataset.said && !open(a.closest('.ln')).length) move(1); return; }
  enter();
});
addEventListener('beforeunload', e => {
  if (waiting || all('.ln').some(unsaved)) { e.preventDefault(); e.returnValue = ''; }
});

// Every page still to come within a screen or two is fetched.
function reach() {
  for (const s of sections) {
    if (s.hidden || s.dataset.in) continue;
    const r = s.getBoundingClientRect();
    if (r.top < 2.5 * innerHeight && r.bottom > -innerHeight) load(s);
  }
}
addEventListener('scroll', reach, {passive: true});

(async () => {
  init(document);
  if (show && !all('#show button').some(b => b.dataset.show === show)) show = '';
  draw();
  const id = location.hash.slice(1), from = /^l-(\d+-\d+)-\d+$/.exec(id);
  if (sections.length) {
    const s = sections.find(x => from && x.dataset.ref === from[1]) || sections.find(x => !x.hidden);
    await load(s);
    goto(document.getElementById(id) || shown().find(l => s.contains(l)), from ? 'center' : 'nearest');
    reach();
  } else if (PAGE) {
    // Where the hand left off.
    const ls = shown();
    goto(document.getElementById(id) || (!CHECKED && ls.find(l => !l.classList.contains('yours')))
         || ls[0], id ? 'center' : 'nearest');
  }
})();
