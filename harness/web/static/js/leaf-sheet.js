// The book as a contact sheet (`harness leaf edit`): click leaves, then say what they are.
// A click with shift takes every leaf shown from the last one clicked.
const rows = {}, picked = new Set();
ROWS.forEach(r => { rows[r.ref] = r; });
let asked = {}, last = null, show = sessionStorage.getItem('leafShow') || 'all';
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
    t.classList.toggle('done', r.done);
    t.classList.toggle('out', r.kind !== 'text');
    t.querySelector('.what').textContent =
      (r.by === 'agents' ? r.kind + '?' : r.called ? `text; one reader says ${r.called}`
       : r.by ? r.kind : 'text?') + (r.done ? ' ✓' : '') +
      (n ? ` · ${n} question${n > 1 ? 's' : ''}` : '');
  });
  document.getElementById('picked').textContent = picked.size
    ? `${picked.size} picked: they are` : 'click a leaf, then say what it is';
}

function pick(ref, more) {
  if (more && last) {
    const on = tiles.filter(t => !t.hidden).map(t => t.dataset.ref);
    const [a, b] = [on.indexOf(last), on.indexOf(ref)].sort((x, y) => x - y);
    on.slice(Math.max(a, 0), b + 1).forEach(r => picked.add(r));
  } else if (picked.has(ref)) picked.delete(ref); else picked.add(ref);
  last = ref; draw();
}

async function send(kind, sure) {
  const refs = Array.from(picked);
  if (!refs.length) { say('no leaf is picked', 'bad'); return; }
  const r = await fetch(B + '/kind', {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({refs, kind, sure: !!sure})});
  const got = await r.json().catch(() => ({}));
  if (!r.ok) { say(got.error || got.detail || r.statusText, 'bad'); return; }
  if (got.ask) { if (confirm(got.ask)) await send(kind, true); return; }
  got.rows.forEach(x => { rows[x.ref] = x; });
  picked.clear(); draw();
  say(`${kind}: ${refs.join(' ')}`, 'ok');
  count();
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
  b.addEventListener('click', () => send(b.dataset.kind)));
document.querySelectorAll('#show button').forEach(b => b.addEventListener('click', () => {
  show = b.dataset.show; sessionStorage.setItem('leafShow', show); draw(); }));
document.getElementById('btndone').addEventListener('click', async () => {
  await fetch('/stop', {method: 'POST'}); say('stopped — you can close this tab', 'ok'); });
window.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const t = document.activeElement.closest ? document.activeElement.closest('.leaf') : null;
  if (e.key === 'Escape') { picked.clear(); draw(); return; }
  if (e.key === ' ' && t) { e.preventDefault(); pick(t.dataset.ref, false); return; }
  if (e.key === 'Enter' && t && !e.target.closest('a')) { location = `${B}/page/${t.dataset.ref}`; return; }
  const k = KINDS.find(x => x.key === e.key);
  if (k && picked.size) { e.preventDefault(); send(k.kind); }
});
draw(); count();
// Lazy pictures move the page as they come in, so the leaf come back from is found again.
if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView({block: 'center'});
