// The book as a contact sheet (`harness leaf edit`). By key: the arrows move from leaf to leaf,
// a letter chooses a type, Enter marks the leaf as that type and moves to the next. By mouse:
// click leaves, then the type. Shift, with either, takes every leaf shown in between.
const rows = {}, picked = new Set();
ROWS.forEach(r => { rows[r.ref] = r; });
let asked = {}, show = sessionStorage.getItem('leafShow') || 'all';
// `at` is the leaf the keys are on, `last` where a run began, `type` what Enter says.
let at = null, last = null, type = sessionStorage.getItem('leafType') || 'text';
const tiles = Array.from(document.querySelectorAll('.leaf'));
const msg = document.getElementById('msg');

const IN = {
  all: () => true,
  open: r => !r.done,
  out: r => r.kind !== 'text' || !!r.called,
  agents: r => r.by === 'agents',
  asked: r => !!asked[r.ref],
};
function say(m, cls) { msg.textContent = m || ''; msg.className = cls || ''; }
msg.addEventListener('click', () => say(''));

function draw() {
  document.querySelectorAll('#show button').forEach(b => {
    b.classList.toggle('on', b.dataset.show === show);
    b.querySelector('.n').textContent = ROWS.filter(r => IN[b.dataset.show](rows[r.ref])).length;
  });
  tiles.forEach(t => {
    const r = rows[t.dataset.ref], n = asked[r.ref];
    t.hidden = !IN[show](r) && !picked.has(r.ref);
    t.classList.toggle('picked', picked.has(r.ref));
    t.classList.toggle('at', at === r.ref);
    t.classList.toggle('done', r.done);
    t.classList.toggle('out', r.kind !== 'text');
    t.querySelector('.what').textContent =
      (r.by === 'agents' ? r.kind + '?' : r.called ? `text; one reader says ${r.called}`
       : r.by ? r.kind : 'text?') + (r.done ? ' ✓' : '') +
      (n ? ` · ${n} question${n > 1 ? 's' : ''}` : '');
  });
  document.querySelectorAll('.kind').forEach(b => b.classList.toggle('on', b.dataset.kind === type));
  document.getElementById('picked').textContent =
    `Enter marks ${picked.has(at) ? `the ${picked.size} picked` : at || 'a leaf'} as`;
}

const shown = () => tiles.filter(t => !t.hidden).map(t => t.dataset.ref);
const tile = ref => document.getElementById(ref);

// Where a key goes from leaf `i` of `n`, `per` to a row. Off the grid it stays where it is,
// but down from the last full row reaches a short one.
function step(i, key, n, per) {
  if (key === 'Home') return 0;
  if (key === 'End') return n - 1;
  const to = i + {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -per, ArrowDown: per}[key];
  if (to < 0) return i;
  if (to < n) return to;
  return key === 'ArrowDown' && Math.floor(i / per) < Math.floor((n - 1) / per) ? n - 1 : i;
}

function goto(ref) {
  at = ref; draw();
  tile(ref)?.scrollIntoView({block: 'nearest'});
}

function move(key, more) {
  const on = shown();
  if (!on.length) return;
  const i = on.indexOf(at);
  if (i < 0) { last = on[0]; goto(on[0]); return; }
  const top = tile(on[0]).offsetTop, short = on.findIndex(r => tile(r).offsetTop !== top);
  const to = on[step(i, key, on.length, short < 0 ? on.length : short)];
  if (more) { last = last && on.includes(last) ? last : at; run(last, to); } else last = to;
  goto(to);
}

function run(from, to) {
  const on = shown(), [a, b] = [on.indexOf(from), on.indexOf(to)].sort((x, y) => x - y);
  on.slice(Math.max(a, 0), b + 1).forEach(r => picked.add(r));
}

// Enter: the picked leaves where the keys are on one of them, else that leaf alone, so a leaf
// picked and scrolled away from is never marked unseen.
function mark() {
  const on = shown();
  if (!on.includes(at)) { move('Home'); return; }
  const refs = picked.has(at) ? on.filter(r => picked.has(r)) : [at];
  const end = on.indexOf(refs.includes(at) ? refs[refs.length - 1] : at);
  const next = on.slice(end + 1).find(r => !refs.includes(r));
  refs.forEach(r => picked.delete(r));
  send(refs, type);
  last = next || at; goto(next || at);
}

function choose(kind) { type = kind; sessionStorage.setItem('leafType', kind); draw(); }

function pick(ref, more) {
  if (more && last) run(last, ref);
  else if (picked.has(ref)) picked.delete(ref); else picked.add(ref);
  last = at = ref; draw();
}

// One at a time and in order, so that Enter held down loses none.
let queue = Promise.resolve(), waiting = 0;
function send(refs, kind) {
  waiting++;
  queue = queue.then(() => post(refs, kind)).catch(e => say(`${refs.join(' ')}: ${e.message}`, 'bad'))
    .then(() => { if (!--waiting) count(); });
}
async function post(refs, kind, sure) {
  const r = await fetch(B + '/kind', {method: 'POST',
    headers: {'Content-Type': 'application/json',
      'X-Book': document.documentElement.dataset.book || ''}, body: JSON.stringify({refs, kind, sure: !!sure})});
  const got = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(got.error || got.detail || r.statusText);
  if (got.ask) {
    if (confirm(got.ask)) await post(refs, kind, true);
    else say(`${refs.join(' ')}: left as before`);
    return;
  }
  got.rows.forEach(x => { rows[x.ref] = x; });
  draw(); say(`${kind}: ${refs.join(' ')}`, 'ok');
}
async function count() {
  const r = await fetch(B + '/asked');
  if (r.ok) { asked = await r.json(); draw(); }
}

tiles.forEach(t => {
  t.addEventListener('click', e => { if (!e.target.closest('a')) pick(t.dataset.ref, e.shiftKey); });
  t.addEventListener('dblclick', () => { location = `${B}/page/${t.dataset.ref}`; });
});
document.querySelectorAll('.kind').forEach(b =>
  b.addEventListener('click', () => {
    b.blur(); choose(b.dataset.kind);
    if (!picked.size) return;
    send(Array.from(picked), type); picked.clear(); draw();
  }));
document.querySelectorAll('#show button').forEach(b => b.addEventListener('click', () => {
  show = b.dataset.show; sessionStorage.setItem('leafShow', show); draw();
  const on = shown(); if (on.length) goto(on.includes(at) ? at : last = on[0]); }));
document.getElementById('btndone').addEventListener('click', async () => {
  await fetch('/stop', {method: 'POST',
    headers: {'X-Book': document.documentElement.dataset.book || ''}}); say('you can close this tab', 'ok'); });
window.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const el = e.target.closest ? e.target : document.body, stop = () => e.preventDefault();
  if (el.closest('button, a') && (e.key === 'Enter' || e.key === ' ')) return;
  if (/^(Arrow(Left|Right|Up|Down)|Home|End)$/.test(e.key)) { stop(); move(e.key, e.shiftKey); return; }
  if (e.key === 'Enter') { stop(); mark(); return; }
  if (e.key === ' ') { stop(); if (at) pick(at, false); return; }
  if (e.key === 'Escape') { picked.clear(); draw(); return; }
  if (e.key === 'o' && at) { stop(); location = `${B}/page/${at}`; return; }
  const k = KINDS.find(x => x.key === e.key);
  if (k) { stop(); choose(k.kind); }
});
draw(); count();
// Lazy pictures move the page as they come in, so the leaf come back from is found again.
if (rows[location.hash.slice(1)]) {
  at = last = location.hash.slice(1); draw(); tile(at).scrollIntoView({block: 'center'});
} else { at = last = shown()[0] || null; draw(); }
