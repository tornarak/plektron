/* The omnibar: type where to go. Fetched the first time it is opened (`edition.js`), and so is
   its list of places, which the browser keeps: the bar opens on the copy it has and asks
   behind it whether there is a newer one.

   A row is `[kind, said, note, url, found by]`, `harness/web/omnibar.py`'s. */

const SHOWN = 60;
/* What may stand before a number or a name to ask for one kind of thing. */
const ASKS = [
  [/^(?:pp?|pages?|folio)(?:\.\s*|\s+|(?=\d))(?=[\divxlc])/i, ['page']],
  [/^(?:fig|figs|figure)\.?\s*(?=\S)/i, ['figure']],
  [/^(?:pl|plate)\.?\s*(?=\S)/i, ['plate']],
  [/^(?:ch|chap|chapter)\.?\s+(?=\S)/i, ['chapter', 'part']],
  [/^(?:tale|text|no|№)\.?\s*(?=\d)/i, ['text']],
  [/^(?:word)\s+(?=\S)/i, ['word']],
];
/* An exact number is a page before a figure, a figure before a plate or a chapter. */
const FIRST = ['page', 'figure', 'plate', 'chapter', 'part', 'text'];
const NUMBER = new Set(FIRST);
const ORDER = ['chapter', 'part', 'text', 'page of the book', 'page of the edition', 'several meanings'];
const LAST = ['section', 'figure', 'word', 'page', 'plate'];

const HAVE = {};
/* A file, from the browser's own store at once where it is there, and `fresh` called with a
   newer one if there is. */
async function get(url, fresh) {
  if (HAVE[url]) return HAVE[url];
  let store = null, had = null;
  try { store = await caches.open('omnibar'); had = await store.match(url); } catch { /* no store here */ }
  const ask = async () => {
    const r = await fetch(url, {cache: 'no-cache'});
    if (!r.ok) throw new Error(`${r.status}`);
    const same = had && r.headers.get('etag') && r.headers.get('etag') === had.headers.get('etag');
    if (same) return null;
    if (store) await store.put(url, r.clone()).catch(() => {});
    return r.json();
  };
  if (!had) return HAVE[url] = await ask();
  HAVE[url] = await had.clone().json();
  ask().then(now => { if (now) { HAVE[url] = now; fresh?.(); } }).catch(() => {});
  return HAVE[url];
}

/* As the server reads a word in plain letters. */
const plain = s => s.normalize('NFD').replace(/[\p{M}\p{Lm}˙ˊˋ]/gu, '').toLowerCase().replace(/\s+/g, ' ').trim();

/* What each row is looked for in: its name, as it is and in plain letters, then the rest. */
const LINES = new WeakMap();
function lines(row) {
  let had = LINES.get(row);
  if (!had) LINES.set(row, had = [[row[1].toLowerCase(), plain(row[1])], row[4] ? row[4].split('\n') : []]);
  return had;
}
/* How well a row answers, 0 the best: an exact number; an exact name; one that begins with
   what was typed; one with words that do; one that holds it. Half a step worse where it is not
   by the row's own name. `[how well, the other spelling that did it]`. */
function rank(row, tokens, whole, number) {
  let best = 9, by = '';
  lines(row).forEach((some, other) => some.forEach(line => {
    const r = line === whole ? (number && NUMBER.has(row[0]) ? 0 : 1 + other / 2)
      : line.startsWith(whole) ? 2 + other / 2
      : tokens.every(t => (' ' + line).includes(' ' + t)) ? 3 + other / 2
      : tokens.every(t => line.includes(t)) ? 4 + other / 2 : 9;
    if (r < best) { best = r; by = other ? line : ''; }
  }));
  return [best, by];
}
const place = (list, k) => { const i = list.indexOf(k); return i < 0 ? list.length : i; };

export function search(rows, typed) {
  let q = typed.trim(), kinds = null;
  for (const [re, ks] of ASKS) if (re.test(q)) { q = q.replace(re, ''); kinds = ks; break; }
  const whole = plain(q);
  if (!whole) return rows.filter(r => r[0].startsWith('page of') || (kinds || ['chapter', 'part']).includes(r[0]));
  const tokens = whole.split(' '), hits = [], digits = /^\d+$/.test(whole);
  const number = digits || /^[ivxlc]+$/.test(whole);
  rows.forEach((row, i) => {
    if (kinds && !kinds.includes(row[0])) return;
    const [r, other] = rank(row, tokens, whole, number);
    // A number is asked for whole: 28 is not Fig. 280.
    if (r === 9 || (digits && r > (NUMBER.has(row[0]) ? 1.5 : 3.5))) return;
    const by = r === 0 ? place(FIRST, row[0]) : place(ORDER, row[0]) + (LAST.includes(row[0]) ? 10 + place(LAST, row[0]) : 0);
    // A row nothing else is said of says what it was found by: Koryak, for “tannin”.
    hits.push([r, by, row[1].length, i, other && !row[2] ? [row[0], row[1], `“${other}”`, row[3], row[4]] : row]);
  });
  hits.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || a[3] - b[3]);
  return hits.map(h => h[4]);
}

// --- the bar itself

let box, input, list, note, at = 0, shown = [], conf, rows = null, asked = 0;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };

function make() {
  box = el('dialog'); box.id = 'omnibar'; box.setAttribute('aria-label', 'Go to, or search');
  input = el('input'); input.type = 'text'; input.autocomplete = 'off'; input.spellcheck = false;
  input.placeholder = 'a page, chapter, figure, name or word';
  for (const [k, v] of Object.entries({role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'omni-list',
    'aria-autocomplete': 'list', 'aria-label': 'Go to, or search'})) input.setAttribute(k, v);
  list = el('ul'); list.id = 'omni-list'; list.setAttribute('role', 'listbox');
  note = el('p', 'omni-note'); note.setAttribute('role', 'status');
  box.append(input, list, note);
  document.body.append(box);
  input.addEventListener('input', () => { at = 0; draw(); });
  box.addEventListener('keydown', keys);
  box.addEventListener('click', ev => {
    if (ev.target === box) return box.close();
    if (ev.target.closest('a') && !newTab(ev)) box.close();
  });
}

/* On a page that opens its links in a new tab, so does the bar: what is typed there would go. */
const apart = () => !!document.querySelector('base[target="_blank"]');
const newTab = ev => ev.ctrlKey || ev.metaKey || ev.button === 1 || apart();

function keys(ev) {
  ev.stopPropagation();                      // ← and → are the page's own keys
  const n = shown.length;
  const step = {ArrowDown: 1, ArrowUp: -1, PageDown: 8, PageUp: -8}[ev.key]
    || (ev.ctrlKey && {n: 1, j: 1, p: -1, k: -1}[ev.key]) || (ev.key === 'Tab' && (ev.shiftKey ? -1 : 1));
  if (step && n) {
    ev.preventDefault();
    at = Math.abs(step) > 1 ? Math.max(0, Math.min(n - 1, at + step)) : (at + step + n) % n;
    mark();
  } else if (ev.key === 'Enter' && shown[at]) {
    ev.preventDefault();
    const url = shown[at].href;
    box.close();
    if (newTab(ev)) window.open(url, '_blank');
    else location.href = url;
  }
}

function mark() {
  [...list.children].forEach((li, i) => li.setAttribute('aria-selected', i === at));
  const on = list.children[at];
  if (on) { input.setAttribute('aria-activedescendant', on.id); on.scrollIntoView({block: 'nearest'}); }
  else input.removeAttribute('aria-activedescendant');
}

function line(kind, said, about, href) {
  const li = el('li'), a = el('a');
  li.id = `omni-${list.children.length}`; li.setAttribute('role', 'option');
  a.href = href; a.tabIndex = -1;
  a.append(el('span', 'omni-said', said), el('span', 'omni-about', about), el('span', 'omni-kind', kind));
  li.append(a);
  list.append(li);
  shown.push({href: a.href});
  return a;
}

function draw() {
  const q = input.value.trim(), turn = ++asked;
  list.replaceChildren(); shown = [];
  if (!rows) { note.textContent = 'fetching the list of places…'; return; }
  const code = q.match(/^\d-\d{3}$/);        // a scan's own number
  if (code) line('scan', q, '', `${conf.base}/page/${q}`);
  const hits = code ? [] : search(rows, q);
  for (const [kind, said, about, url] of hits.slice(0, SHOWN)) line(kind, said, about, conf.base + url);
  if (q && conf.search) line('search', `“${q}” in the text`, '', `${conf.search}?q=${encodeURIComponent(q)}`);
  note.textContent = !q ? 'p. 28 · fig 90 · ch 12 · a name · a word'
    : hits.length > SHOWN ? `the first ${SHOWN} of ${hits.length}`
    : hits.length || code ? '' : 'no place of that name';
  mark();
  return turn;
}

export async function open(data) {
  conf = data;
  if (!box) make();
  if (box.open) { input.select(); return; }
  box.showModal();
  input.select();
  draw();
  try { rows = await get(conf.places, () => { rows = HAVE[conf.places]; draw(); }); } catch {
    note.textContent = 'the list of places could not be fetched'; return; }
  draw();
}
