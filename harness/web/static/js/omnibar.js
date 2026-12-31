/* The omnibar: type where to go, or in quotation marks what the book says. Fetched the first
   time it is opened (`edition.js`), and so is its list of places; the text only when words are
   searched for. The browser keeps both: the bar opens on the copy it has and asks behind it
   whether there is a newer one.

   A place is `[kind, said, note, url, found by]`, and the text `{pages: [[said, url]], text:
   [[passage, [at, page, …]]]}`, both `harness/web/omnibar.py`'s. A book is a place too, its url
   whole, from a list of its own (`harness/web/shelf.py`). */

const SHOWN = 60, MORE = 200;
/* The words shown each side of what was found. */
const AROUND = 60;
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
const ORDER = ['book', 'chapter', 'part', 'text', 'page of the book', 'page of the edition', 'ambiguous term'];
const LAST = ['section', 'figure', 'word', 'page', 'plate', 'leaf'];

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

/* What each place is found by beside its name, by its address: for a filter over a tree. */
export const spellings = async conf => new Map((await get(conf.places)).map(r => [r[3], r[4].split('\n')]));

/* As the server reads a word in plain letters. */
const PLAIN = {ɪ: 'i', ᴇ: 'e', ᴀ: 'a', ʟ: 'l', ɵ: 'o'};
export const plain = s => s.normalize('NFD').replace(/[ɪᴇᴀʟɵ]/g, c => PLAIN[c]).replace(/[\p{M}\p{Lm}˙ˊˋ]/gu, '').toLowerCase().replace(/\s+/g, ' ').trim();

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

/* A scan's own number, `1-048`, as far as it is typed; or null. */
const scan = q => q.match(/^(?:scan\s+)?(\d-\d{0,3})$/i)?.[1] ?? null;
const SCAN = /^\d-\d{3}$/;

export function search(rows, typed) {
  const code = scan(typed.trim());
  if (code) return rows.flatMap(r => {
    const own = r[4].split('\n').find(l => SCAN.test(l));
    return own?.startsWith(code) ? [[own, [r[0], r[1], [`scan ${own}`, r[2]].filter(Boolean).join(' · '), r[3], r[4]]]] : [];
  }).sort((a, b) => a[0] < b[0] ? -1 : 1).map(x => x[1]);
  let q = typed.trim(), kinds = null;
  for (const [re, ks] of ASKS) if (re.test(q)) { q = q.replace(re, ''); kinds = ks; break; }
  const whole = plain(q);
  if (!whole) return rows.filter(r => r[0].startsWith('page of') || (!kinds && r[0] === 'book') || (kinds || ['chapter', 'part']).includes(r[0]));
  const tokens = whole.split(' '), hits = [], digits = /^\d+$/.test(whole);
  const number = digits || /^[ivxlc]+$/.test(whole);
  rows.forEach((row, i) => {
    if (kinds && !kinds.includes(row[0])) return;
    let [r, other] = rank(row, tokens, whole, number);
    // Another book stands before all but an exact name: “materials” is it, “chukchee” the people.
    if (row[0] === 'book' && r < 9) r = Math.min(r, 1.9);
    // A number is asked for whole: 28 is not Fig. 280.
    if (r === 9 || (digits && r > (NUMBER.has(row[0]) || row[0] === 'leaf' ? 1.5 : 3.5))) return;
    const by = r === 0 ? place(FIRST, row[0]) : place(ORDER, row[0]) + (LAST.includes(row[0]) ? 10 + place(LAST, row[0]) : 0);
    // A row nothing else is said of says what it was found by: Koryak, for “tannin”.
    hits.push([r, by, row[1].length, i, other && !row[2] ? [row[0], row[1], `“${other}”`, row[3], row[4]] : row]);
  });
  hits.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2] || a[3] - b[3]);
  return hits.map(h => h[4]);
}

// --- words in the text

/* What is typed in quotation marks, or null. The closing one may still be to come. */
export const quoted = typed => typed.trim().match(/^["“”]\s*(.*?)\s*["“”]?$/s)?.[1] ?? null;

/* Every place the words stand, in the book's order: `{page, before, hit, after}`. Case does not
   count, nor which apostrophe or quotation mark is typed. */
export function find(book, words) {
  const said = words.normalize('NFD').trim().split(/\s+/).join(' ');
  if (said.length < 2) return [];
  const re = new RegExp(said.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/['’]/g, "['’]").replace(/["“”]/g, '["“”]'), 'giu');
  const out = [];
  for (const [text, at] of book.text)
    for (const m of text.matchAll(re)) {
      let k = 0;
      while (k + 2 < at.length && at[k + 2] <= m.index) k += 2;
      out.push({page: book.pages[at[k + 1]], text, from: m.index, to: m.index + m[0].length,
                start: at[k], end: at[k + 2] ?? text.length});
    }
  return out;
}
const before = h => { const s = h.text.slice(Math.max(0, h.from - AROUND), h.from); return h.from > AROUND ? '…' + s.slice(s.indexOf(' ') + 1) : s; };
const after = h => { const s = h.text.slice(h.to, h.to + AROUND); return h.to + AROUND < h.text.length ? s.slice(0, s.lastIndexOf(' ')) + '…' : s; };
/* The address of the words themselves, which a browser that can will scroll to and mark; one
   that cannot goes to the page. Part of a word marks the whole of it, and a word or two each
   side on the same page say which of several. */
export function pointed(h) {
  const letter = /[\p{L}\p{M}\p{N}ˊ˙]/u, safe = s => encodeURIComponent(s).replace(/-/g, '%2D');
  let {from, to} = h;
  while (from > h.start && letter.test(h.text[from - 1]) && letter.test(h.text[from])) from--;
  while (to < h.end && letter.test(h.text[to]) && letter.test(h.text[to - 1])) to++;
  if (to > h.end) return h.page[1];          // cut by a page turn
  const some = (s, n) => { const w = s.trim().split(' '); return (n < 0 ? w.slice(n) : w.slice(0, n)).join(' '); };
  const pre = some(h.text.slice(h.start, from), -2), post = some(h.text.slice(to, h.end), 2);
  return `${h.page[1]}${h.page[1].includes('#') ? '' : '#'}:~:text=${letter.test(pre) ? safe(pre) + '-,' : ''}`
    + `${safe(h.text.slice(from, to))}${letter.test(post) ? ',-' + safe(post) : ''}`;
}

// --- the bar itself

let box, input, list, note, at = 0, shown = [], conf, rows = null, others = [], book = null, most = SHOWN;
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
  input.addEventListener('input', () => { at = 0; most = SHOWN; draw(); });
  box.addEventListener('keydown', keys);
  box.addEventListener('click', ev => {
    if (ev.target === box) return box.close();
    const i = [...list.children].indexOf(ev.target.closest('li'));
    if (i < 0) return;
    if (ev.target.closest('.to-side')) { box.close(); return shown[i].aside(); }
    const held = ev.ctrlKey || ev.metaKey || ev.shiftKey;
    if (shown[i].card && !held) { ev.preventDefault(); box.close(); shown[i].card(); }
    else if (shown[i].act) { ev.preventDefault(); shown[i].act(); input.focus(); } else if (!newTab(ev)) box.close();
  });
}

/* On a page that opens its links in a new tab, so does the bar: what is typed there would go. */
const apart = () => !!document.querySelector('base[target="_blank"]');
/* An entry or a word is a card, shown over the page rather than gone to. */
const CARD = /^\/(?:entity\/[^/]+|lexicon)\/[^/]+$/;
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
    if (shown[at].act) return shown[at].act();
    if (shown[at].aside && ev.shiftKey) { box.close(); return shown[at].aside(); }
    const url = shown[at].href;
    box.close();
    if (shown[at].card && !ev.ctrlKey && !ev.metaKey) return shown[at].card();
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

/* A row: where it leads, or what it does here. */
function line(kind, said, about, to) {
  const li = el('li'), a = el('a');
  li.id = `omni-${list.children.length}`; li.setAttribute('role', 'option');
  const act = typeof to === 'function' ? to : null;
  a.href = act ? '#' : to; a.tabIndex = -1;
  const said2 = el('span', 'omni-about');
  said2.append(...[about].flat());
  const name = el('span', 'omni-said', said);
  name.title = said;                          // a long one is cut
  a.append(name, said2, el('span', 'omni-kind', kind));
  li.append(a);
  list.append(li);
  const is = !act && CARD.test(to.slice(conf.base.length)) && window.EDITION;
  const card = is && is.openCard, aside = is && is.toSidebar;
  if (aside) {
    const b = el('button', 'to-side');
    b.type = 'button'; b.tabIndex = -1; b.title = 'put it in the sidebar (Shift-Enter)';
    b.setAttribute('aria-label', 'put it in the sidebar');
    li.append(b);
  }
  shown.push({href: a.href, act, card: card && (() => card(a.href)), aside: aside && (() => aside(a.href))});
}
const say = typed => () => { input.value = typed; at = 0; most = SHOWN; draw(); };

/* The words asked for, a row a place. The text is fetched the first time. */
function drawWords(q) {
  if (!book) {
    note.textContent = 'fetching the text…';
    get(conf.words, () => { book = HAVE[conf.words]; draw(); }).then(b => { book = b; draw(); })
      .catch(() => { note.textContent = 'the text could not be fetched'; });
    return;
  }
  const hits = find(book, q);
  for (const h of hits.slice(0, most)) {
    const hit = el('mark', '', h.text.slice(h.from, h.to));
    line('', h.page[0], [before(h), hit, after(h)], conf.base + pointed(h));
  }
  if (hits.length > most) line('more', `the next ${Math.min(MORE, hits.length - most)}`, '', () => { most += MORE; draw(true); });
  if (hits.length && conf.search) line('search', 'as a page of its own', '', `${conf.search}?q=${encodeURIComponent(q)}`);
  const n = new Set(hits.map(h => h.page)).size;
  note.textContent = q.length < 2 ? '' : hits.length ? `${hits.length} on ${n} page${n === 1 ? '' : 's'}`
    : 'the text does not say this';
}

function draw(stay) {
  const q = input.value.trim(), words = quoted(q), was = stay ? list.scrollTop : 0;
  list.replaceChildren(); shown = [];
  if (words !== null) { drawWords(words); mark(); if (stay) list.scrollTop = was; return; }
  if (!rows) { note.textContent = 'fetching the list of places…'; return; }
  const code = scan(q), hits = search([...rows, ...others], q);
  for (const [kind, said, about, url] of hits.slice(0, SHOWN)) line(kind, said, about, kind === 'book' ? url : conf.base + url);
  if (q && !code) line('search', `“${q}” in the text`, '', say(`“${q}”`));
  note.textContent = !q ? 'p. 28 · fig 90 · ch 12 · scan 1-048 · a name · “words in the text”'
    : hits.length > SHOWN ? `the first ${SHOWN} of ${hits.length}`
    : hits.length ? '' : code ? 'no scan of that number' : 'no place of that name';
  mark();
}

export async function open(data) {
  conf = data;
  if (!box) make();
  if (box.open) { input.select(); return; }
  box.showModal();
  input.select();
  draw();
  // The other books of a server that has them; one that has none says nothing of it.
  if (conf.books && !others.length) fetch(conf.books).then(r => r.json()).then(all => {
    others = all.filter(r => r[3] !== conf.base + '/'); draw(true); }).catch(() => {});
  try { rows = await get(conf.places, () => { rows = HAVE[conf.places]; draw(); }); } catch {
    note.textContent = 'the list of places could not be fetched'; return; }
  draw();
}
