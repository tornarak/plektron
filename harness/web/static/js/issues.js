/* Issues on the reading view: filed on the words chosen, or on a picture, a card or a note of
   the editor's; those still open marked in the text and listed beside it. Never in a static
   build.

   **The page's markup is not touched**: words are marked with the browser's own highlights,
   over ranges, so nothing here can break what `edition.js` finds by its structure. They are
   found by their letters, by the rule of `issues.find`: a note's raised figure, a line end and
   a page mark between them do not matter. */
(() => {
const B = STATE.base, PRIMARY = document.getElementById('primary');
if (!PRIMARY) return;
const NOT_TEXT = '.flag, sup, .leaf-at, .neighbours, .edit-en, .ann, .visually-hidden, .draft-note, '
  + '.figure-missing, .issue-flag, .issues, button, script, style';
const KEPT = /[\p{L}\p{M}\p{Nd}\p{Sk}]/u;
const letters = s => [...s.normalize('NFD')].filter(c => KEPT.test(c)).join('');
const AROUND = 60;

async function post(path, body) {
  const r = await fetch(B + path, {method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch',
      'X-Book': document.documentElement.dataset.book || ''},
    body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.error) throw new Error(j.error || j.detail || r.statusText);
  return j;
}
const got = async path => {
  const r = await fetch(B + path);
  if (!r.ok) throw new Error(r.statusText);
  const t = document.createElement('template');
  t.innerHTML = await r.text();
  return t.content;
};
const wrong = (f, m) => { const w = f.querySelector('.issue-wrong'); w.textContent = m; w.hidden = !m; };

// --- what is in view

const marks = () => [...PRIMARY.querySelectorAll('.leaf-scan[data-scan]')];
/* A chapter's `STATE.ref` is its first leaf only; the marks name every one. */
const refs = [...new Set([STATE.ref, ...marks().map(m => m.dataset.scan)])].filter(Boolean);
/* The leaf a place is on: the last page mark before it. */
function refOf(node) {
  let ref = refs[0] || '';
  for (const m of marks()) {
    if (m.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING) ref = m.dataset.scan;
    else break;
  }
  return ref;
}
/* The card this page is, where it is one: `{on, target}`. */
function ownCard() {
  const p = decodeURIComponent(location.pathname).slice(B.length).split('/').filter(Boolean);
  if (p[0] === 'entity' && p.length === 3) return {on: 'entry', target: `${p[1]}:${p[2]}`};
  if (p[0] === 'annotation' && p.length === 3) return {on: 'annotation', target: `${p[1]}:${p[2]}`};
  if (p[0] === 'lexicon' && p.length === 2) {
    const h = PRIMARY.querySelector('.card h1');
    if (h) return {on: 'word', target: h.textContent.trim()};
  }
  return null;
}
const OWN = ownCard();

// --- the text, by its letters

function textNodes(within) {
  const w = document.createTreeWalker(within, NodeFilter.SHOW_TEXT, {acceptNode: n =>
    n.parentElement.closest(NOT_TEXT) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  const out = [];
  while (w.nextNode()) out.push(w.currentNode);
  return out;
}
let READ = null;
/* `{text, at}`: the letters of the page, and where each one stands. */
function read() {
  if (READ) return READ;
  let text = '';
  const at = [];
  for (const n of textNodes(PRIMARY)) {
    let i = 0;
    for (const ch of n.data) {
      for (const c of ch.normalize('NFD')) if (KEPT.test(c)) {
        text += c;
        for (let k = 0; k < c.length; k++) at.push([n, i, i + ch.length]);
      }
      i += ch.length;
    }
  }
  return READ = {text, at};
}
const same = (a, b) => { let n = 0; while (n < a.length && n < b.length && a[n] === b[n]) n++; return n; };
const back = s => [...s].reverse().join('');

function rangeOf(li) {
  const d = li.dataset, want = letters(d.quote || '');
  if (!want) return null;
  const {text, at} = read(), left = back(letters(d.before || '')), right = letters(d.after || '');
  let best = null, like = -1;
  for (let i = text.indexOf(want); i >= 0; i = text.indexOf(want, i + 1)) {
    const on = d.on !== 'english' || at[i][0].parentElement.closest(`[data-en="${CSS.escape(d.target)}"]`);
    if (!on) continue;
    let n = 2 * (same(back(text.slice(Math.max(0, i - 2 * AROUND), i)), left)
      + same(text.slice(i + want.length, i + want.length + 2 * AROUND), right));
    if (d.on === 'words' && refOf(at[i][0]) === d.ref) n += 1;
    if (n > like) { like = n; best = i; }
  }
  if (best === null) return null;
  const r = document.createRange(), a = at[best], z = at[best + want.length - 1];
  r.setStart(a[0], a[1]);
  r.setEnd(z[0], z[2]);
  return r;
}

// --- the panel

let PANEL = null;
const RANGES = new Map();
function paint() {
  RANGES.clear();
  if (!PANEL || !CSS.highlights) return;
  for (const li of PANEL.querySelectorAll('.issue')) {
    const r = rangeOf(li);
    if (r) RANGES.set(li.dataset.id, r);
  }
  CSS.highlights.set('issue', new Highlight(...RANGES.values()));
}
async function refresh() {
  const body = document.getElementById('side-body');
  if (!body || !(refs.length || OWN)) return;
  const q = OWN ? `target=${encodeURIComponent(OWN.target)}` : `refs=${refs.join(',')}`;
  const html = await got(`/partial/issues?${q}`);
  const any = html.querySelector('.issue');
  PANEL?.remove();
  PANEL = null;
  if (any) {
    PANEL = document.createElement('section');
    PANEL.id = 'issues';
    PANEL.className = 'card';                   // what opens the column (`edition.css`)
    PANEL.append(html);
    // Below the cards: what was just asked for stays in sight.
    const cards = document.getElementById('panel-entities');
    if (cards) cards.after(PANEL); else body.prepend(PANEL);
  }
  paint();
}
function show(id, scroll) {
  const li = document.getElementById(`issue-${id}`), r = RANGES.get(String(id));
  for (const x of document.querySelectorAll('.issue.at')) x.classList.remove('at');
  li?.classList.add('at');
  if (CSS.highlights) CSS.highlights.set('issue-at', r ? new Highlight(r) : new Highlight());
  if (scroll) {
    li?.scrollIntoView({block: 'nearest'});
    if (r) {
      const el = r.startContainer.parentElement;
      el.scrollIntoView({block: 'center'});
    }
  }
}
function said() {
  const m = location.hash.match(/^#issue-(\d+)$/);
  if (m) show(m[1], true);
}

// --- filing one

let FORM = null, ABOUT = null;
async function open(about) {
  if (!FORM) {
    FORM = (await got('/partial/issue-form')).querySelector('dialog');
    document.body.append(FORM);
    FORM.querySelector('form').addEventListener('submit', file);
  }
  ABOUT = about;
  const f = FORM.querySelector('form');
  f.reset();
  wrong(f, '');
  FORM.querySelector('.issue-about').textContent = about.quote ? `“${about.quote}”` : about.called;
  f.elements.kind.value = about.kind || 'unsure';
  hint();
  FORM.showModal();
  f.elements.says.focus();
}
/* What a proposed reading is for a kind that is not read off the page. */
const HINTS = {link: 'It should read: the entry, as place:markova, or none.',
  language: 'It should read: the language’s code, as ckt, or none.',
  join: 'It should read: continues, resumes or fresh.'};
function hint() {
  FORM.querySelector('.issue-hint').textContent =
    HINTS[FORM.querySelector('form').elements.kind.value] || '';
}
async function file(ev) {
  ev.preventDefault();
  const f = ev.target, b = f.querySelector('button');
  b.disabled = true;
  wrong(f, '');
  try {
    const {called, ...about} = ABOUT;
    const j = await post('/issue/file', {quote: '', before: '', after: '', refs, ...about,
      says: f.elements.says.value, reads: f.elements.reads.value, kind: f.elements.kind.value});
    FORM.close();
    getSelection().removeAllRanges();
    await refresh();
    show(j.id, false);
  } catch (e) { wrong(f, e.message); }
  b.disabled = false;
}

/* What the words chosen are of. */
function chosen() {
  const s = getSelection();
  if (!s.rangeCount || s.isCollapsed) return null;
  const r = s.getRangeAt(0), el = n => n.nodeType === 1 ? n : n.parentElement;
  const from = el(r.startContainer), to = el(r.endContainer);
  if (!PRIMARY.contains(from) || !PRIMARY.contains(to) || from.closest('.issues, form')) return null;
  const nodes = textNodes(PRIMARY).filter(n => r.intersectsNode(n));
  const part = n => n.data.slice(n === r.startContainer ? r.startOffset : 0,
                                 n === r.endContainer ? r.endOffset : undefined);
  const quote = nodes.map(part).join('').replace(/\s+/g, ' ').trim();
  if (!letters(quote)) return null;
  if (OWN) return {...OWN, quote: '', called: OWN.target, says: quote, range: r};
  const {before, after} = around(nodes, r);
  const en = from.closest('[data-en]');
  if (en && from.closest('.en')) return {on: 'english', target: en.dataset.en, quote, before, after,
    kind: 'english', range: r};
  return {on: 'words', target: refOf(r.startContainer), quote, before, after, range: r};
}
function around(nodes, r) {
  const all = textNodes(PRIMARY), i = all.indexOf(nodes[0]), j = all.indexOf(nodes.at(-1));
  let before = nodes[0] === r.startContainer ? nodes[0].data.slice(0, r.startOffset) : '';
  for (let k = i - 1; k >= 0 && before.length < AROUND; k--) before = all[k].data + before;
  let after = nodes.at(-1) === r.endContainer ? nodes.at(-1).data.slice(r.endOffset) : '';
  for (let k = j + 1; k < all.length && after.length < AROUND; k++) after += all[k].data;
  return {before: before.slice(-2 * AROUND), after: after.slice(0, 2 * AROUND)};
}

const HERE = document.createElement('button');
HERE.id = 'issue-here';
HERE.textContent = '⚑ issue';
HERE.title = 'say what is wrong with these words';
HERE.hidden = true;
document.body.append(HERE);
let waiting = 0;
document.addEventListener('selectionchange', () => {
  clearTimeout(waiting);
  waiting = setTimeout(() => {
    const c = chosen();
    HERE.hidden = !c;
    if (!c) return;
    const box = [...c.range.getClientRects()].at(-1);
    if (!box) { HERE.hidden = true; return; }
    HERE.style.left = `${Math.min(box.right, innerWidth - 90) + scrollX}px`;
    HERE.style.top = `${box.bottom + 4 + scrollY}px`;
  }, 200);
});
HERE.addEventListener('mousedown', ev => ev.preventDefault());   // the words stay chosen
HERE.addEventListener('click', () => {
  const c = chosen();
  if (!c) return;
  const {range, says, ...about} = c;
  HERE.hidden = true;
  open(about).then(() => { if (says) FORM.querySelector('form').elements.says.value = `“${says}”: `; });
});

/* A button on what is not words. */
function flag(to, about, put = 'append') {
  if (!to || to.querySelector(':scope > .issue-flag')) return;
  const b = document.createElement('button');
  b.className = 'issue-flag';
  b.textContent = '⚑';
  b.title = 'say what is wrong with this';
  b.addEventListener('click', ev => { ev.preventDefault(); ev.stopPropagation(); open(about); });
  to[put](b);
}
function flags() {
  for (const f of PRIMARY.querySelectorAll('figure.figure')) {
    const m = (f.querySelector('img')?.getAttribute('src') || '').match(/\/fig\/([^/]+)\/([^/]+)\.png$/);
    if (m) flag(f, {on: 'figure', target: `${m[1]}/${m[2]}`, kind: 'picture',
      called: f.querySelector('figcaption')?.textContent.trim() || `a picture on ${m[1]}`});
  }
  for (const m of marks()) flag(m.closest('.leaf-at'), {on: 'page', target: m.dataset.scan,
    kind: 'layout', called: `page ${m.dataset.scan}`});
  for (const a of PRIMARY.querySelectorAll('aside.ann h5 > a')) {
    const m = a.getAttribute('href').match(/\/annotation\/([^/]+)\/([^/]+)$/);
    if (m) flag(a.parentElement, {on: 'annotation', target: `${m[1]}:${m[2]}`, kind: 'note',
      called: a.textContent.trim()});
  }
  if (OWN) flag(PRIMARY.querySelector('.card h1'), {...OWN, called: OWN.target,
    kind: OWN.on === 'annotation' ? 'note' : 'card'});
  for (const c of document.querySelectorAll('#stack > .card')) {
    const m = (c.dataset.id || '').match(/^(ent|lex):(.+)$/s);
    if (m) flag(c.querySelector('.tools'), {on: m[1] === 'ent' ? 'entry' : 'word', target: m[2],
      kind: 'card', called: m[2]}, 'prepend');
  }
}
const STACK = document.getElementById('stack');
if (STACK) new MutationObserver(flags).observe(STACK, {childList: true, subtree: true});

/* A page served by itself has no leaf mark to hang one on. */
if (refs.length === 1 && !marks().length)
  flag(document.querySelector('.page-specific-buttons'), {on: 'page', target: refs[0], kind: 'layout',
    called: `page ${refs[0]}`});

// --- settling one

const ASKS = {accept: 'It should read', fixed: 'What was done', dismissed: 'Why it is no fault',
  reply: 'Say'};
function act(li, what) {
  const f = li.querySelector('form.issue-act');
  f.hidden = false;
  f.dataset.act = what;
  unasked(f);
  wrong(f, '');
  f.querySelector('.issue-asks').textContent = ASKS[what];
  for (const x of f.querySelectorAll('.issue-kind, .issue-warns')) x.hidden = what !== 'accept';
  const t = f.elements.text;
  t.value = what === 'accept' ? t.dataset.reads : '';
  t.focus();
}
/* A yes is to what was asked: another entry or kind is asked about anew. */
function unasked(f) {
  if (f.dataset.spelling) wrong(f, '');
  delete f.dataset.spelling;
  f.querySelector('.issue-only').hidden = true;
  f.querySelector('button:not([data-issue])').textContent = 'do it';
}
document.addEventListener('input', ev => { const f = ev.target.closest('form.issue-act'); if (f) unasked(f); });
async function done(li, f, call) {
  const all = [...li.querySelectorAll('button, input, select')];
  all.forEach(x => { x.disabled = true; });
  try {
    const j = await call();
    if (j.asks) {
      all.forEach(x => { x.disabled = false; });
      wrong(f, j.asks);
      f.dataset.spelling = '1';
      f.querySelector('button:not([data-issue])').textContent = 'add the spelling and link';
      const only = f.querySelector('.issue-only');
      only.hidden = !j.name;
      only.textContent = `link only “${j.name}”, here`;
      return;
    }
    if (j.said) { all.forEach(x => { x.disabled = false; }); wrong(f, j.said); return; }
    // A fix written leaves the old words on the screen, whether or not a page was built.
    if (j.pages || !PANEL?.contains(li)) {
      if (li.matches('#issues *')) history.replaceState(null, '', location.pathname + location.search);
      location.reload();
    } else await refresh();
  } catch (e) { all.forEach(x => { x.disabled = false; }); f.hidden = false; wrong(f, e.message); }
}
document.addEventListener('click', ev => {
  const b = ev.target.closest('[data-issue]');
  if (b) {
    ev.preventDefault();
    if (b.dataset.issue === 'close') return FORM.close();
    const li = b.closest('.issue'), f = li.querySelector('form.issue-act');
    if (b.dataset.issue === 'cancel') f.hidden = true;
    else if (b.dataset.issue === 'open') done(li, f, () => post('/issue/settle', {id: +li.dataset.id, state: 'open'}));
    else act(li, b.dataset.issue);
    return;
  }
  const li = ev.target.closest('#issues .issue');
  if (li && !ev.target.closest('a, button, input, select, form')) return show(li.dataset.id, true);
  if (!PRIMARY.contains(ev.target) || ev.target.closest('a, button')) return;
  for (const [id, r] of RANGES) {
    if ([...r.getClientRects()].some(q => ev.clientX >= q.left && ev.clientX <= q.right
        && ev.clientY >= q.top && ev.clientY <= q.bottom)) {
      show(id, false);
      document.getElementById(`issue-${id}`)?.scrollIntoView({block: 'nearest'});
      return;
    }
  }
});
document.addEventListener('submit', ev => {
  const f = ev.target.closest('form.issue-act');
  if (!f) return;
  ev.preventDefault();
  const li = f.closest('.issue'), id = +li.dataset.id, text = f.elements.text.value, what = f.dataset.act,
    here = ev.submitter?.value === 'here';
  if (what === 'accept' && f.elements.kind && !f.elements.kind.value) return wrong(f, 'choose what kind it is');
  done(li, f, () => what === 'accept' ? post('/issue/accept', {id, reads: text, kind: f.elements.kind?.value || '',
      spelling: !here && !!f.dataset.spelling, here})
    : what === 'reply' ? post('/issue/reply', {id, text})
    : post('/issue/settle', {id, state: what, why: text}));
});
document.addEventListener('change', ev => { if (FORM && ev.target === FORM.querySelector('form').elements.kind) hint(); });
/* The page's own keys, ← and → among them, are not for whoever is typing here. */
document.addEventListener('keydown', ev => {
  if (ev.target.closest?.('.issue-new, .issue-act')) ev.stopPropagation();
}, true);

flags();
refresh().then(said).catch(e => console.error('issues:', e));
addEventListener('hashchange', said);
})();
