/* The reading view's one script: every page of every edition loads this file and
   no other of its own, and it acts on the markup it finds.

   **The contract is declarative.** A template says what a thing does with an
   attribute, and a page without that attribute costs nothing:

       data-lightbox, -under, data-full, data-caption    a link opens a picture
       data-lightbox-group                               the links inside are one set
       data-modal                                        a link opens a fragment
       data-toggle-class, data-toggle-store              a button toggles <html>
       data-theme-toggle                                 a button flips the theme
       data-scan='PP-NNN'                                a link or button opens that scan
       data-atlas                                        where a map's facts are
       data-ref, data-key on a link                      an entity or lexicon card
       data-ipa on a button                              says a form

   `build._derived` restates every one that asks for a URL, so a new one fails the
   static build until it is written down there too. A link keeps a real href, so a
   page with no script still goes where it says.

   **The maps load only where they are**, being large and most pages having none: the
   pinned one where there is a pane, an entry's own once an entry is on the page. They are
   ES modules beside this file.

   Each section is its own function scope; what one gives another is named below or
   published on `window`. */
const HERE = document.currentScript.src;
const module = (name, then) =>
  import(new URL(name, HERE).href).then(then).catch(e => { console.error(e); });
const MAP_READY = document.getElementById('map-pane') ? module('map.js') : Promise.resolve();
/* Draws the maps of the entries just put under `root`. */
const entryMaps = async root => {
  if (root.querySelector('.own-map:empty')) await module('entrymap.js', m => m.draw(root));
};
entryMaps(document);

/* ------------------------------------------------------------ the sidebar

   Its two fringes, which show and hide the column, and its TOC switch, which lays
   the contents over the cards. All of it works without the script: the panels are
   server-rendered, and the switch and the fringes are a checkbox and two radios the
   stylesheet reads. The script adds the memory of them for the sitting, the header link
   and the margin as ways to the contents, waking the column when something arrives in
   it, and scrolling the mark into view. A page may have no column.

   On a narrow screen the column is a sheet at the foot of the window, which a button
   opens and shuts; that, and what its bar says, are the script's. */
const SIDEBAR = (() => {
const ROOT = document.documentElement;
const SECONDARY = document.getElementById('secondary');
const PANELS = {
  entities: document.getElementById('panel-entities'),
  contents: document.getElementById('panel-contents'),
};
const SWITCH = document.getElementById('toc-switch');

/* Per sitting, not a lasting setting, as in `map.js`. The classes live on `<html>`
   because the stylesheet tests them there and the head script sets them before first
   paint. */
const SIDE_KEY = 'edition-side';
const SHOWN_KEY = 'edition-sidebar';

/* ---------------------------------------------------------- the column */

/* The header scrolls with the page and the column is sticky, so `--bar-gap` follows the
   header's bottom edge down to 0. Read once per frame however many scroll events
   arrive. */
const BAR = document.getElementById('bar');
let gapQueued = false;
function barGap() {
  gapQueued = false;
  const gap = BAR ? Math.max(0, BAR.getBoundingClientRect().bottom) : 0;
  ROOT.style.setProperty('--bar-gap', gap + 'px');
}
function queueGap() {
  if (gapQueued) return;
  gapQueued = true;
  requestAnimationFrame(barGap);
}
addEventListener('scroll', queueGap, {passive: true});
addEventListener('resize', queueGap);
barGap();

/* `#side-on` holds the column open however empty it is; `#side-off` hides it whatever it
   holds. With neither, the column is open when it holds cards or a map and collapsed
   without. The fringes are their labels, so the stylesheet answers a click on one. The
   classes say the same thing for first paint, before this script sets the radios. */
const SIDE_ON = document.getElementById('side-on');
const SIDE_OFF = document.getElementById('side-off');

function rememberSidebar() {
  const open = !!(SIDE_ON && SIDE_ON.checked), shut = !!(SIDE_OFF && SIDE_OFF.checked);
  ROOT.classList.toggle('side-open', open);
  ROOT.classList.toggle('side-dismissed', shut);
  try {
    if (open || shut) sessionStorage.setItem(SHOWN_KEY, open ? 'open' : 'closed');
    else sessionStorage.removeItem(SHOWN_KEY);
  } catch (e) {}
}

function setSidebar(open) {
  if (SIDE_ON) SIDE_ON.checked = open;
  if (SIDE_OFF) SIDE_OFF.checked = !open;
  rememberSidebar();
}

/* Neither radio, and nothing remembered. */
function letSidebarIdle() {
  if (SIDE_ON) SIDE_ON.checked = false;
  if (SIDE_OFF) SIDE_OFF.checked = false;
  rememberSidebar();
}

const sidebarShowing = () =>
  SECONDARY && getComputedStyle(SECONDARY).display !== 'none';

if (SIDE_ON) SIDE_ON.checked = ROOT.classList.contains('side-open');
if (SIDE_OFF) SIDE_OFF.checked = ROOT.classList.contains('side-dismissed');
[SIDE_ON, SIDE_OFF].forEach(r => r && r.addEventListener('change', rememberSidebar));

/* No card and the pane shut: the stylesheet's own condition for hiding the switch and
   showing the contents. Keep the two in step. */
const STACK_EL = document.getElementById('stack');
const PANE_EL = document.getElementById('map-pane');
const empty = () => !(SECONDARY && SECONDARY.querySelector('.card'))
  && !(PANE_EL && !PANE_EL.hidden);

/* A card or a map arriving shows the column again, and the last one leaving puts it
   away, unless the contents were asked for. **Only once `loaded`**: pinned cards are
   restored as this script starts, and that must not reopen a column the reader put
   away. */
let loaded = false;
let wasEmpty = empty();
function onContentsChange() {
  const now = empty();
  if (loaded && !SECONDARY.hasAttribute('data-fixed')) {
    if (wasEmpty && !now && ROOT.classList.contains('side-dismissed')) setSidebar(true);
    if (!wasEmpty && now && !asked()) letSidebarIdle();
  }
  /* The sheet does the same on every view: nothing of it is over a list until something
     is asked for, so a fixed column is no exception. */
  if (loaded && NARROW.matches) {
    if (wasEmpty && !now) setSheet(true);
    if (!wasEmpty && now && !asked()) setSheet(false);
  }
  wasEmpty = now;
  render();
}
if (STACK_EL) new MutationObserver(moves => {
  onContentsChange();
  const came = moves.flatMap(m => [...m.addedNodes]).pop();
  if (loaded && NARROW.matches) follow(came);
}).observe(STACK_EL, {childList: true});
if (PANE_EL) new MutationObserver(onContentsChange)
  .observe(PANE_EL, {attributes: true, attributeFilter: ['hidden']});
/* And not until the map has repainted the sitting's selection, which comes after a fetch
   and so after `load`: it is not a place arriving either. */
Promise.all([new Promise(r => window.addEventListener('load', r)),
             MAP_READY.then(() => window.MAP?.restored)])
  .then(() => { loaded = true; });

/* ---------------------------------------------------------- the sheet */

/* `edition.css`'s own width. The state is the bar's `aria-expanded` and is not
   remembered, as the column's is: a page arrives with its text in sight, and the sitting's
   memory of a column beside the text says nothing about one over it. */
const NARROW = matchMedia('(max-width:880px)');
const SHEET_BAR = document.getElementById('side-bar');
const HOLDS = document.getElementById('side-holds');
const SIDE_BODY = document.getElementById('side-body');

const sheetUp = () => !!SHEET_BAR && SHEET_BAR.getAttribute('aria-expanded') === 'true';
function setSheet(up) {
  if (!SHEET_BAR) return;
  SHEET_BAR.setAttribute('aria-expanded', up);
  render();
}
if (SHEET_BAR) SHEET_BAR.addEventListener('click', () => setSheet(!sheetUp()));

/* What pressing the bar shows, the contents covering the rest as in the panels below. */
function sayHolds() {
  if (!HOLDS) return;
  const cards = STACK_EL ? STACK_EL.children.length : 0;
  const held = [PANE_EL && !PANE_EL.hidden && 'Map',
                cards && `${cards} ${cards === 1 ? 'card' : 'cards'}`].filter(Boolean);
  HOLDS.textContent = PANELS.contents && (asked() || empty()) ? 'Contents' : held.join(' · ');
}

/* **The sheet stands at the top of the card that came**, and goes on doing so while the
   card fills: it arrives empty, and its text and pictures follow. Until the reader scrolls
   the sheet or presses anything in it. */
let newest = null;
const filling = new ResizeObserver(() => {
  if (newest && newest.isConnected && NARROW.matches)
    SIDE_BODY.scrollTop += newest.getBoundingClientRect().top
                         - SIDE_BODY.getBoundingClientRect().top;
});
function follow(card) {
  filling.disconnect();
  newest = card || null;
  if (newest) filling.observe(newest);
}
if (SIDE_BODY) for (const act of ['pointerdown', 'wheel', 'keydown'])
  SIDE_BODY.addEventListener(act, () => follow(null), {passive: true});

/* An entry's map button puts its place on the map, or on its own page takes it off. Off a map out of sight,
   the press would seem to do nothing, so there it shows the map instead. Capture, to come
   before `map.js`. */
if (SECONDARY) document.addEventListener('click', ev => {
  const m = ev.target.closest('a.mapref[data-ref]');
  if (!m || !NARROW.matches || sheetUp() || !PANE_EL || PANE_EL.hidden) return;
  const on = PANE_EL.querySelector('.drawn')?.dataset.sel || '';
  if (on.split(/\s+/).includes(m.dataset.ref)) { ev.preventDefault(); ev.stopPropagation(); }
  follow(null);
  setSheet(true);
  SIDE_BODY.scrollTop = 0;
}, true);

/* A link out of the sheet to a place on this page: the sheet gets out of its way. */
if (SECONDARY) document.addEventListener('click', ev => {
  const a = NARROW.matches && ev.target.closest('#secondary a[href]');
  if (a && a.hash && a.pathname === location.pathname && a.origin === location.origin)
    setSheet(false);
});

/* ---------------------------------------------------------- the panels */

/* **Which panel shows is the stylesheet's**, off `#toc-switch`: the contents when the
   box is checked or the column is empty, the entities otherwise. */
const asked = () => !!(SWITCH && SWITCH.checked);
const contentsShowing = () =>
  !!PANELS.contents && PANELS.contents.getClientRects().length > 0;

/* The box, the class first paint reads, and the store say one thing. */
function remember() {
  ROOT.classList.toggle('side-contents', asked());
  try { sessionStorage.setItem(SIDE_KEY, asked() ? 'contents' : 'entities'); } catch (e) {}
}

/* Scrolls the mark into view when the panel appears. `nearest`, so a panel already
   showing the mark does not jump. */
let wasShowing = false;
function render() {
  const now = contentsShowing();
  if (now && !wasShowing) {
    const here = PANELS.contents.querySelector('.here');
    if (here) here.scrollIntoView({block: 'nearest'});
  }
  wasShowing = now;
  sayHolds();
}

function showPanel(name) {
  if (!SWITCH) return;
  /* The contents asked for is the column asked for. */
  if (name === 'contents' && ROOT.classList.contains('side-dismissed')) setSidebar(true);
  SWITCH.checked = name === 'contents';
  remember();
  render();
}

/* The header link. An empty column shows only the contents, so there the link opens the
   column or puts it away. */
function flip() {
  if (NARROW.matches) {
    const reading = sheetUp() && contentsShowing();
    showPanel(reading ? 'entities' : 'contents');
    return setSheet(!reading);
  }
  if (!sidebarShowing()) return showPanel('contents');
  if (empty()) { showPanel('entities'); return letSidebarIdle(); }
  showPanel(asked() ? 'entities' : 'contents');
}

if (SWITCH) SWITCH.addEventListener('change', () => { remember(); render(); });

/* Bound only where there is a panel to open: elsewhere the link is still the way to the
   printed Contents and must keep working. */
const TOC_LINK = document.getElementById('toc-link');
if (TOC_LINK && PANELS.contents) {
  TOC_LINK.addEventListener('click', ev => { ev.preventDefault(); flip(); });
}

/* **The empty paper left of the text opens the contents**, on a click that lands on
   nothing else. Asking for `main` excludes every overlay, such as the lightbox's
   backdrop: they are appended to the body, and the position test alone would take
   them. A narrow screen has no such paper, only an edge a thumb rests on. */
const PRIMARY = document.getElementById('primary');
if (PRIMARY && PANELS.contents) {
  document.addEventListener('click', ev => {
    if (NARROW.matches || !ev.target.closest('main')) return;
    if (ev.target.closest('a, button, input, select, textarea, label, img, '
                          + 'figure, #secondary, #bar, .card, .notepop')) return;
    const r = PRIMARY.getBoundingClientRect();
    const textLeft = r.left + parseFloat(getComputedStyle(PRIMARY).paddingLeft);
    if (ev.clientX < textLeft && ev.clientY > r.top) showPanel('contents');
  });
}

/* **The section being read is marked as it is read.** The server marks only the division
   a view *is*, a chapter; the section within it follows the scroll, off the headings
   the text carries (`id='chI.3'`) and the rows that name them (`data-toc`).

   A heading counts once it has risen past the top third of the window. The row is
   marked with every row that holds it, and the server's own marks are never taken
   off. */
const TRACKED = PANELS.contents && PRIMARY
  ? [...PANELS.contents.querySelectorAll('li[data-toc]')]
      .map(li => [li, document.getElementById(li.dataset.toc)])
      .filter(([, h]) => h && PRIMARY.contains(h))
  : [];
const SERVED = new Set(PANELS.contents ? PANELS.contents.querySelectorAll('.here') : []);
let reading = [], trackQueued = false;

function track() {
  trackQueued = false;
  const line = innerHeight / 3;
  let cur = null, best = -Infinity;
  for (const [li, h] of TRACKED) {
    const top = h.getBoundingClientRect().top;
    if (top <= line && top > best) { best = top; cur = li; }
  }
  const path = [];
  for (let li = cur; li && PANELS.contents.contains(li); li = li.parentElement.closest('li'))
    path.push(li);
  if (path.length === reading.length && path.every((li, i) => li === reading[i])) return;
  for (const li of reading) if (!SERVED.has(li)) li.classList.remove('here');
  for (const li of path) li.classList.add('here');
  reading = path;
  /* Not `scrollIntoView`, which would move the page too, under the reader's scroll. */
  if (cur && SIDE_BODY && contentsShowing()) {
    const r = cur.getBoundingClientRect(), b = SIDE_BODY.getBoundingClientRect();
    if (r.top < b.top) SIDE_BODY.scrollTop -= b.top - r.top;
    else if (r.bottom > b.bottom) SIDE_BODY.scrollTop += r.bottom - b.bottom;
  }
}

if (TRACKED.length) {
  addEventListener('scroll', () => {
    if (trackQueued) return;
    trackQueued = true;
    requestAnimationFrame(track);
  }, {passive: true});
  track();
}

/* Set from the head script's class, not from the store, so the two cannot differ. */
if (SWITCH) SWITCH.checked = ROOT.classList.contains('side-contents');
render();
/* For a link that opens a card: shows the panel the result
   lands in, and the column if it was put away. `onContentsChange` does not wake a column
   that already holds something. */
return {show(name) {
  if (ROOT.classList.contains('side-dismissed')) setSidebar(true);
  showPanel(name);
  if (!NARROW.matches || !SECONDARY) return;
  /* At its top, where the map is, until a card comes. With nothing in it yet it opens as
     that arrives (`onContentsChange`), and not first on the contents: and the reader has
     asked, whether or not the page has done loading. */
  loaded = true;
  follow(null);
  SIDE_BODY.scrollTop = 0;
  if (!empty()) setSheet(true);
}};
})();

/* ------------------------------------------------------------ the preview */
/* Prefetch, and a preview while you decide.
 *
 * Resting on a link fetches its card; resting longer floats it beside the link. Both
 * use the *same* `/partial/` fragment the stack renders, never a second template. A
 * figure link has no fragment: the preview floats the body of `figureCard`.
 *
 * The preview never replaces the click on the link, and holds nothing the card would
 * not. It can be reached: leaving the link starts a grace period, entering the preview
 * cancels it. A link inside a preview opens no preview of its own. On touch the first
 * tap on a link is the hover and the second is the click. See `docs/edition.md`.
 */
(function () {
  const B = STATE.base;
  const FETCH_MS = 120;   // pointer crossing a dense line must not fetch a dozen
  const DWELL_MS = 400;   // both timers run from the same mouseover, not in sequence
  const GRACE_MS = 300;   // the pointer's crossing from the link into the preview

  /* Keyed by the URL, which the preview and the stack both hold. Their ids differ
     (`place:markova`, `ent:place:markova`) and would never hit. */
  const MEMO = new Map();

  function get(url) {
    let p = MEMO.get(url);
    if (!p) {
      p = fetch(url).then(r => {
        if (!r.ok) throw new Error(url + ': HTTP ' + r.status);
        return r.text();
      });
      MEMO.set(url, p);
    }
    return p;
  }
  /* **A card's fragment is its address with `/partial` after the base**: no URL here is
     built from an id. The address is the link's own `href`, written by
     `harness/addresses.py`; `build._derived` restates this rule. Null for a link that
     leaves the edition. */
  function partialOf(href) {
    const p = new URL(href, location.href).pathname;
    return p.startsWith(B + '/') ? B + '/partial' + p.slice(B.length) : null;
  }
  window.CARDS = {get, place, GRACE_MS, partialOf};

  function urlFor(a) { return partialOf(a.href); }

  /* What the preview shows for a link: the fetched fragment, or for a figure link the
     body of the card `openFigure` would push. Building that card sets the crops' `src`,
     so on the prefetch timer this warms the pictures. */
  function htmlFor(a) {
    if (!a.classList.contains('fig')) return get(urlFor(a));
    const pairs = (a.dataset.fig || '').split(',').filter(Boolean);
    return Promise.resolve(
      window.EDITION.figureCard(pairs, a.dataset.label, a.dataset.caption || '')
        .querySelector('.body').innerHTML);
  }

  /* What floats a preview. `a[data-ref]` and not `a.ent`, since the atlas tree's node
     links are `a.node`. `a.fig[data-fig]` is a figure link that resolved; an unresolved
     one carries no `data-fig` and its reason is on its `title`. */
  const PREVIEWED = 'a[data-ref], a.lex[data-key], a.fig[data-fig]';

  /* A map's own tree, the pinned one's or an entry's, where a preview would cover the map
     the hover is already lighting; and an entry's map button, whose answer is the pane and which has no fragment. */
  function unpreviewed(a) {
    /* Nor in the modal, which is above whatever would float. */
    return !!a.closest('.map-tree, .own-tree, #modal') || a.classList.contains('mapref');
  }

  /* `link` is the one the pointer is asking about, `owner` the one the box on
     screen belongs to. They differ while the next preview is in flight. */
  let box = null, owner = null, link = null, tFetch = 0, tShow = 0, tHide = 0;

  function hide() {
    clearTimeout(tFetch); clearTimeout(tShow); clearTimeout(tHide);
    tHide = 0;
    link = owner = null;
    if (box) { box.remove(); box = null; }
  }

  /* Off the link: whatever was pending is dropped, and what is showing waits
     out the grace period in case the pointer is on its way into it. */
  function linger() {
    clearTimeout(tFetch); clearTimeout(tShow);
    link = owner;
    if (box && !tHide) tHide = setTimeout(hide, GRACE_MS);
  }

  function keep() { clearTimeout(tHide); tHide = 0; }

  /* Below the link, or above it where below would run off the bottom, and never off
     either side. Takes its target as an argument because the notes section places its
     popup with it too, through `window.CARDS`.

     **Never over the link.** Where neither side has room the card takes the roomier one
     and is capped to it, scrolling inside. Above, it is pinned by its *bottom* edge, so
     a picture loading late grows it away from the link.

     A link the line broke is two boxes: the card sits under the last of them or over the
     first, starting where that fragment does. */
  function place(a, el) {
    const rs = a.getClientRects();
    const first = rs[0] || a.getBoundingClientRect(), last = rs[rs.length - 1] || first;
    el.style.maxHeight = '';
    el.style.top = el.style.bottom = '';
    const b = el.getBoundingClientRect();
    const cap = getComputedStyle(el).maxHeight;   // the stylesheet's own limit
    const below = innerHeight - last.bottom - 16, above = first.top - 16;
    const down = b.height <= below || below >= above;
    const r = down ? last : first;
    const room = (down ? below : above) + 'px';
    el.style.maxHeight = cap === 'none' ? room : `min(${cap}, ${room})`;
    if (down) el.style.top = (r.bottom + 8) + 'px';
    else el.style.bottom = (innerHeight - r.top + 8) + 'px';
    el.style.left = Math.max(8, Math.min(r.left, innerWidth - b.width - 8)) + 'px';
  }

  function show(a, html) {
    if (link !== a) return;   // the pointer moved on while the fetch was in flight
    keep();
    owner = a;
    if (!box) {
      box = document.createElement('div');
      box.className = 'card preview';
      document.body.append(box);
    }
    /* The stylesheet's cue to size the box to the picture instead of capping it. */
    box.classList.toggle('figure', a.classList.contains('fig'));
    box.innerHTML = '<div class="body">' + html + '</div>';
    place(a, box);
    /* A crop that arrives after placement changes the box's height, and with it which
       side has the room, so the box is placed again. */
    box.querySelectorAll('img').forEach(i => {
      if (!i.complete) i.addEventListener('load', () => {
        if (box && owner === a) place(a, box);
      }, {once: true});
    });
    if (box.querySelector('.own-map'))
      entryMaps(box).then(() => { if (box && owner === a) place(a, box); });
  }

  /* **On a touch screen the first tap is the hover**: it shows the preview and is
     swallowed, and a second tap on the same link goes through. Decided per tap from the
     pointer's type, not a media query, because a laptop with a touch screen has both.
     Capture on `window`, so this runs before every document-level click handler and
     stopping it stops them. */
  let touch = false;
  window.addEventListener('pointerdown', ev => { touch = ev.pointerType === 'touch'; }, true);
  window.addEventListener('click', ev => {
    if (!touch) return;
    if (box && box.contains(ev.target)) return;
    const a = ev.target.closest(PREVIEWED);
    if (!a || unpreviewed(a)) return;
    if (a === owner) return;   // previewed already: the tap is the click
    ev.preventDefault(); ev.stopPropagation();
    hide();
    link = a;
    htmlFor(a).then(h => show(a, h)).catch(() => {});
  }, true);

  document.addEventListener('mouseover', ev => {
    /* A tap fires an emulated `mouseover` too; the tap handler above has it. */
    if (touch) return;
    /* Inside the preview, its links included: it stays, and whatever the pointer crossed
       on the way is dropped. */
    if (box && box.contains(ev.target)) {
      keep(); clearTimeout(tFetch); clearTimeout(tShow);
      link = owner;
      return;
    }
    const a = ev.target.closest(PREVIEWED);
    if (!a || unpreviewed(a)) {
      linger();
      /* Fetched all the same, for the click. */
      if (a?.closest('.own-tree')) tFetch = setTimeout(() => htmlFor(a).catch(() => {}), FETCH_MS);
      return;
    }
    /* `mouseover` fires again on an `<em>` or `.flag` inside the link, which must not
       restart the timers. */
    if (a === link) { keep(); return; }
    /* A new link. The box on screen keeps its grace period: the way into a preview often
       crosses another name, and the next preview replaces this one when it arrives. */
    linger();
    link = a;
    tFetch = setTimeout(() => htmlFor(a).catch(() => {}), FETCH_MS);
    tShow = setTimeout(() => htmlFor(a).then(h => show(a, h)).catch(() => {}), DWELL_MS);
  });

  /* Capture, because a scroll inside `#secondary` does not bubble to the document. Not a
     scroll of the preview's own body, which is reading it. */
  document.addEventListener('scroll', ev => {
    if (!(box && box.contains(ev.target))) hide();
  }, true);
  /* A click in the preview off any link, such as selecting a form to copy, is reading it
     too. */
  document.addEventListener('click', ev => {
    if (box && box.contains(ev.target) && !ev.target.closest('a')) return;
    hide();
  });
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') hide(); });
})();

/* ------------------------------------------------------------ the notes */
/* A footnote read where it is referenced.
 *
 * `page.html` renders every note into `#foot`, server-side. This fetches nothing: it
 * floats a copy of the note's rendered body beside the marker that cites it.
 *
 * **The marker toggles; the jump is in the note:**
 *
 *   hover a marker            a look, gone when the pointer leaves
 *   click it                  the same thing, kept
 *   click it again            gone — the marker is a switch
 *   click anywhere else       gone
 *   `jump ↓`, in a kept note  down to the foot, where the note lives
 *
 * `.noteref` is an `<a href="#note-N">` and jumps where there is no script. Here the
 * marker swallows every click, so the note must offer the jump itself. The jump row is
 * there whether the note is kept or hovered: added on the click alone, it would make the
 * popup grow under the pointer.
 */
(function () {
  const FOOT = document.getElementById('foot');
  if (!FOOT) return;          // a page with no notes has nothing to float

  const DWELL_MS = 180;       // a marker is 7px wide; crossing one must not flash

  let box = null, link = null, pinned = false, tShow = 0, tHide = 0;

  function hide() {
    clearTimeout(tShow); clearTimeout(tHide);
    tHide = 0;
    if (box) { box.remove(); box = null; }
    if (link) link.classList.remove('open');
    link = null;
    pinned = false;
  }

  /* The note's own body, cloned out of the foot. The backlink is replaced by its bare
     numeral, since the popup already sits at the sentence it leads back to.

     Found by the id the marker links to, never by `data-n`: a chapter's foot holds every
     leaf's notes, each numbered from 1 as printed, and only the id (scoped to the leaf
     by `_scope_notes`) says which note 1 this marker means. */
  function bodyOf(a) {
    const li = FOOT.querySelector(
      `li[id="${CSS.escape(a.getAttribute('href').slice(1))}"]`);
    if (!li) return null;
    const frag = li.cloneNode(true);
    const back = frag.querySelector('a[href^="#ref-"]');
    if (back) {
      const num = document.createElement('span');
      num.className = 'note-n';
      num.textContent = back.textContent;
      back.replaceWith(num);
    }
    return frag.innerHTML;
  }

  function show(a) {
    const html = bodyOf(a);
    if (html == null) return false;
    if (!box) {
      box = document.createElement('div');
      box.className = 'card notepop';
      document.body.append(box);
    }
    /* The marker's own href, never rebuilt from `data-note`: `tei_html` owns the
       address. */
    const jump = '<a class="note-jump" href="' + a.getAttribute('href')
      + '">jump \u2193</a>';
    box.innerHTML = '<div class="body">' + html + jump + '</div>';
    link = a;
    a.classList.add('open');
    window.CARDS.place(a, box);   // the preview section's, which runs before this one
    return true;
  }

  /* A hovered note can be reached, as the preview can and on the same grace period: it
     holds links. */
  function keep() { clearTimeout(tHide); tHide = 0; }
  function linger() {
    clearTimeout(tShow);
    if (box && !tHide) tHide = setTimeout(hide, window.CARDS.GRACE_MS);
  }

  document.addEventListener('mouseover', ev => {
    if (pinned) return;   // hovering never disturbs a kept note
    /* A preview floated off one of the note's own links counts as the note. */
    if (box && (box.contains(ev.target) || ev.target.closest('.card.preview'))) {
      keep(); clearTimeout(tShow); return;
    }
    const a = ev.target.closest('a.noteref');
    if (!a) { linger(); return; }
    if (a === link) { keep(); return; }
    hide();
    tShow = setTimeout(() => show(a), DWELL_MS);
  });

  /* Capture, so this runs before the preview section's own `click → hide`. The cases are
     in the order they have to be tested. */
  document.addEventListener('click', ev => {
    /* The jump, first, since it is inside the popup. The default performs it. */
    if (ev.target.closest('.note-jump')) { hide(); return; }
    const a = ev.target.closest('a.noteref');
    if (a) {
      ev.preventDefault();
      const same = a === link && pinned;
      hide();
      if (!same && show(a)) pinned = true;
      return;
    }
    /* Anywhere else, but not inside the popup: a click on an entity link in a kept note
       must reach that link. */
    if (box && !ev.target.closest('.notepop')) hide();
  }, true);

  /* Capture, because a scroll inside `#secondary` does not bubble to the document. A
     hovered note goes; a kept one, being `position:fixed`, is placed again beside its
     marker until the marker leaves the window. */
  document.addEventListener('scroll', ev => {
    if (box && box.contains(ev.target)) return;   // reading a long note
    if (!pinned) { hide(); return; }
    const r = link.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) hide();
    else window.CARDS.place(link, box);
  }, true);
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') hide(); });
})();

/* ------------------------------------------------------------ the stack, the lightbox, the modal */
(() => {
const B = STATE.base;
// The cards. Everything here takes `STACK.children` to be cards, so the map pane must
// stay outside it.
const STACK = document.getElementById('stack');
const KEY = 'edition-pins-' + STATE.base + '-' + STATE.ref;

// Pinned cards survive a reload; everything else is per-visit and deliberately not
// stored.
let pins = [];
try { pins = JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) {}

/* A card filled from a fragment is pinned as its id and the fragment's address, and
   reopens from the address, never from the id. Other cards rebuild from their id. */
function savePins() {
  const ids = [...STACK.children].filter(c => c.classList.contains('pinned'))
                                 .map(c => c.dataset.src ? {id: c.dataset.id, src: c.dataset.src}
                                                         : c.dataset.id);
  try { localStorage.setItem(KEY, JSON.stringify(ids)); } catch (e) {}
}

/* A card already open is raised, not duplicated. Raising stops below the pinned block. */
function push(id, build) {
  let card = STACK.querySelector(`[data-id="${CSS.escape(id)}"]`);
  if (!card) { card = build(); card.dataset.id = id; }
  const firstLoose = [...STACK.children].find(c => !c.classList.contains('pinned'));
  if (card.classList.contains('pinned')) STACK.prepend(card);
  else STACK.insertBefore(card, firstLoose === card ? card.nextSibling : firstLoose);
  card.scrollIntoView({block:'nearest'});
  return card;
}

/* A thumbtack, in the ink of its button. */
const PIN = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 2h8v2l-1 1v6l4 3v2h-6v5l-1 2-1-2v-5H5v-2l4-3V5L8 4z"/></svg>`;

/* Everything but the tools lives in `.body`, so that filling a card is one assignment
   and leaves no placeholder behind. */
function card(id, title, meta, html, extra) {
  const el = document.createElement('div');
  el.className = 'card';
  el.dataset.id = id;
  el.innerHTML = `<div class="tools">
      <button data-act="pin" aria-pressed="false" title="keep this above the rest"
        aria-label="pin">${PIN}</button>
      <button data-act="close" title="remove">×</button></div>
    <div class="body"><h4>${title}</h4>${
      meta ? `<div class="meta">${meta}</div>` : ''}${html}</div>`;
  if (extra) extra(el);
  el.addEventListener('click', ev => {
    const b = ev.target.closest('button'); if (!b) return;
    if (b.dataset.act === 'close') closeCard(el);
    if (b.dataset.act === 'pin') togglePin(el);
  });
  return el;
}

/* Through the preview section's memo, so a card rested on is already fetched. A card already
   there from the same address is the one raised, whatever it was opened by. */
async function fill(id, url, title) {
  id = [...STACK.children].find(c => c.dataset.src === url)?.dataset.id ?? id;
  const c = push(id, () => card(id, title, 'loading…', ''));
  c.dataset.src = url;
  const html = await window.CARDS.get(url);
  c.querySelector('.body').innerHTML = html;
  entryMaps(c);
  return c;
}

/* A step in an entry's own map tree: the card becomes the entry stepped to, where it stands
   and pinned if it was. Where that entry has a card already, that one is raised instead. */
async function replace(c, ref, href) {
  const url = window.CARDS.partialOf(href);
  if (c.dataset.src === url) return;
  c.dataset.next = url;
  const html = await window.CARDS.get(url);
  if (c.dataset.next !== url || !c.isConnected) return;   // stepped again, or closed, meanwhile
  if ([...STACK.children].some(o => o.dataset.src === url)) {
    closeCard(c);
    await fill('ent:' + ref, url, ref);
    return;
  }
  c.dataset.id = 'ent:' + ref;
  c.dataset.src = url;
  c.querySelector('.tools .issue-flag')?.remove();         // it names the entry left
  c.querySelector('.body').innerHTML = html;
  savePins();
  c.scrollIntoView({block: 'nearest'});
  entryMaps(c);
}

function closeCard(c) { c.remove(); savePins(); }

function togglePin(c) {
  const on = c.classList.toggle('pinned'), b = c.querySelector('[data-act=pin]');
  b.setAttribute('aria-pressed', on);
  b.title = on ? 'unpin' : 'keep this above the rest';
  if (on) STACK.prepend(c);
  savePins();
}

/* By the link's own address: `ref` names the card, `href` is where it lives. */
const openEntity = (ref, href) =>
  fill('ent:' + ref, window.CARDS.partialOf(href), ref);

/* `openEntity` is for `map.js`, when a click turns out to want a card: that file owns the
   pane and this one the stack, and neither reaches into the other's DOM. `figureCard` is
   for the preview section above, which looks it up at hover time. */
/* A card by its address alone, into the stack: from the omnibar's row or the window, which
   are in front of the page until it is put there. */
function toSidebar(href) {
  const url = window.CARDS.partialOf(href);
  SIDEBAR.show('entities');
  return fill('at:' + url, url, '');
}
window.EDITION = {openEntity: (ref, href) => openEntity(ref, href), closeCard,
                  toSidebar: STACK && (href => toSidebar(href)),
                  openCard: href => openModal(window.CARDS.partialOf(href), href),
                  figureCard: (p, l, c) => figureCard(p, l, c)};

/* A recording, played where it is cited: the one outbound address the stack holds. The
   server has already validated the id against a YouTube URL. `youtube-nocookie.com`, as
   `a.out` carries `noreferrer`: the edition does not hand a reader's visit to a third
   party. Titled with the link's own text, not the video's. */
const openYouTube = (embed, title) =>
  push('yt:' + embed, () => card(
    'yt:' + embed, title || 'Recording', '',
    `<div class="embed"><iframe src="https://www.youtube-nocookie.com/embed/${embed}"
       title="${title || 'Recording'}" loading="lazy" allowfullscreen
       referrerpolicy="strict-origin-when-cross-origin"
       allow="accelerometer; clipboard-write; encrypted-media; picture-in-picture"
       frameborder="0"></iframe></div>`));

const openLexicon = (key, href) =>
  fill('lex:' + key, window.CARDS.partialOf(href), key);

/* One leaf's scan, named by whatever carries `data-scan`, under its page's number, which
   links back to the page (to its mark where this view holds it), and the scan's own. A pinned card is rebuilt from the ref alone, so the page's
   name is looked for among the marks too. */
function openScan(ref, said) {
  const id = 'scan:' + ref, leaf = 'leaf-' + ref;
  said = said || document.querySelector(`[data-scan="${CSS.escape(ref)}"][data-said]`)?.dataset.said;
  const at = document.getElementById(leaf) ? '#' + leaf : `${B}/page/${ref}`;
  push(id, () => card(id, 'The scan',
    said ? `<a href="${at}">${said}</a> · scan ${ref}` : `<a href="${at}">scan ${ref}</a>`,
    `<div class="crop"><a class="pic" href="${B}/page/${ref}.png" target="_blank"
        rel="noopener"><img src="${B}/page/${ref}.png" style="position:static;width:100%"
        alt="scan ${ref}"></a></div>`));
}

/* A figure in the stack, for a link that names one: a cross-reference, or a row of the
   List of Illustrations. A picture *already on the page* goes to the lightbox instead,
   since all that is wanted of it is to see it bigger.

   The card is rebuildable from its own id (`fig:1-112/001,1-113/003`), so a pinned
   figure survives a reload, without its label and caption. */
function openFigure(pairs, label, caption) {
  pairs = pairs.filter(Boolean);
  if (!pairs.length) return;
  push('fig:' + pairs.join(','), () => figureCard(pairs, label, caption));
}

/* The card itself, built from the link's own attributes. The preview floats this same
   one, so a look and a card cannot show two different pictures for one reference. */
function figureCard(pairs, label, caption) {
  const id = 'fig:' + pairs.join(',');
  return card(id, label || pairs.join(', '), caption || '',
    pairs.map(p => `<div class="crop-fig"><a class="pic" href="${B}/fig/${p}.png"
      target="_blank" rel="noopener"><img src="${B}/fig/${p}.png"
      alt="${label || p}"></a></div>`).join(''));
}

/* The lightbox holds a *set* of pictures (`lightboxGroup`), which the arrows walk: a
   figure card can carry several, as `1-276`'s fig. 140 does.

   **It takes the arrow keys even with one picture**: the same keys turn the page
   underneath, and → at an open picture never means "leave this page". */
let lightbox = null;
let lightbox_img = null;
let lightbox_under = null;
let lightbox_stack = null;
let lightbox_bar = null;
let lb_items = [];
let lb_i = 0;

/* Zoom. Scale 1 is fit, which `object-fit:contain` already does. Panning is in
   transformed space and deliberately not clamped, so that a map's corner can be dragged
   to the middle. */
let z_scale = 1, z_x = 0, z_y = 0, z_drag = null, z_panned = false, z_rot = 0;
const Z_MAX = 12;

function zoomReset() {
    z_rot = 0;
    zoomResetView();
}

/* Scale and pan, without the rotation: a turn survives a step through the group, since
   the leaves of a foldout plate are all bound on their sides. `setLightbox` zeroes the
   angle, so it never outlives the set. */
function zoomResetView() {
    z_scale = 1; z_x = 0; z_y = 0;
    zoomPaint();
}

/* The factor that makes a picture fit again after a quarter turn, which swaps the
   footprint it needs; 1 at 0 and 180. The container is `overflow:hidden`, so without it
   the ends would be cut off. */
function rotFit() {
    if (z_rot % 180 === 0 || !lightbox_img) return 1;
    const w = lightbox_img.clientWidth, h = lightbox_img.clientHeight;
    const box = lightbox_stack?.parentElement;
    if (!w || !h || !box) return 1;
    const cs = getComputedStyle(box);
    const cw = box.clientWidth - parseFloat(cs.paddingLeft)
        - parseFloat(cs.paddingRight);
    const ch = box.clientHeight - parseFloat(cs.paddingTop)
        - parseFloat(cs.paddingBottom);
    return Math.min(cw / h, ch / w, 1);
}

function zoomPaint() {
    if (!lightbox_stack) return;
    /* Read right to left: the picture turns, then scales, then moves. Rotating last would
       spin the pan offset with it. */
    lightbox_stack.style.transform =
        `translate(${z_x}px, ${z_y}px) scale(${z_scale * rotFit()}) `
        + `rotate(${z_rot}deg)`;
    lightbox_stack.classList.toggle('zoomed', z_scale > 1);
    const pct = lightbox_bar?.querySelector('.zoomlevel');
    if (pct) pct.textContent = Math.round(z_scale * 100) + '%';
}

/* Quarter turns only: every rotated thing in the book is square to the page. */
function rotate(d) {
    z_rot = (z_rot + d * 90 + 360) % 360;
    z_x = 0; z_y = 0;
    zoomPaint();
}

/* Zoom about the cursor, so the thing under the pointer stays under it. */
function zoomAt(factor, cx, cy) {
    const box = lightbox_stack.getBoundingClientRect();
    const ns = Math.min(Z_MAX, Math.max(1, z_scale * factor));
    if (ns === z_scale) return;
    const ox = cx - (box.left + box.width / 2);
    const oy = cy - (box.top + box.height / 2);
    z_x -= ox * (ns / z_scale - 1);
    z_y -= oy * (ns / z_scale - 1);
    z_scale = ns;
    if (z_scale === 1) { z_x = 0; z_y = 0; }
    zoomPaint();
}

function lightboxOpen() {
    return !!lightbox && !lightbox.style.visibility;
}

function setLightbox(src, group) {
    if (!lightbox) {
        lightbox_img = document.createElement('img');
        lightbox_img.className = 'top';
        lightbox_img.draggable = false;
        /* `rotFit` measures the *rendered* picture, and a swapped `src` keeps the
           outgoing one's dimensions until the new file decodes, so repaint then. */
        lightbox_img.addEventListener('load', zoomPaint);
        lightbox_under = document.createElement('img');
        lightbox_under.className = 'under';
        lightbox_under.alt = '';
        lightbox_under.draggable = false;
        lightbox_under.hidden = true;
        /* The wrapper is what transforms, so the two layers cannot drift apart. */
        lightbox_stack = document.createElement('div');
        lightbox_stack.id = 'lightbox-stack';
        lightbox_stack.append(lightbox_under, lightbox_img);
        lightbox_bar = document.createElement('div');
        lightbox_bar.id = 'lightbox-bar';
        let lightbox_container = document.createElement('div');
        lightbox_container.id = 'lightbox-image';
        lightbox = document.createElement('div');
        lightbox.id = 'lightbox';
        lightbox_container.append(lightbox_stack);
        lightbox.append(lightbox_container, lightbox_bar);
        document.body.append(lightbox);
        bindZoom(lightbox_container);
    }
    lb_items = (group && group.length) ? group : [{src, caption: ''}];
    lb_i = Math.max(0, lb_items.findIndex(it => it.src == src));
    z_rot = 0;
    lightbox.style.removeProperty('visibility');
    paintLightbox();
}

function paintLightbox() {
    const it = lb_items[lb_i];
    lightbox_img.referrerPolicy = it.referrer || '';
    lightbox_img.src = it.src;
    lightbox_img.alt = it.alt || it.caption || '';
    /* A leaf delivered as a Mixed Raster pair is *one* picture in two files, and must
       never be shown as one layer: the map without its names, or without its ethnic
       areas, still looks like the map. `edition_ui.leaf_layers` refuses a half pair on
       the server for the same reason. */
    lightbox_under.hidden = !it.under;
    if (it.under) lightbox_under.src = it.under;
    zoomResetView();
    /* The caption is a link to the file. With no caption the file name stands in, which
       names the leaf and the zone (`chukchi-1-049-002.png`). */
    const many = lb_items.length > 1;
    lightbox_bar.innerHTML = `
      <a class="cap" href="${it.full || it.src}" target="_blank" rel="noopener"
         >${it.caption || (it.full || it.src).split('/').pop()}</a>
      <div class="nav">
        <button data-lb="rotl" title="rotate left (shift R)">↺</button>
        <button data-lb="rotr" title="rotate right (R)">↻</button>
        <button data-lb="zout" title="zoom out (−)">−</button>
        <span class="count zoomlevel">100%</span>
        <button data-lb="zin" title="zoom in (+)">+</button>
        ${many ? `<button data-lb="prev" title="previous (←)">‹</button>
          <span class="count">${lb_i + 1} / ${lb_items.length}</span>
          <button data-lb="next" title="next (→)">›</button>` : ''}
      </div>`;
    zoomPaint();
}

/* Wheel to zoom, drag to pan, double-click to toggle. */
function bindZoom(container) {
    container.addEventListener('wheel', e => {
        e.preventDefault();
        zoomAt(Math.exp(-e.deltaY * 0.0016), e.clientX, e.clientY);
    }, {passive: false});

    container.addEventListener('dblclick', e => {
        e.preventDefault();
        /* The view only, not the rotation; the `0` key undoes both. */
        if (z_scale > 1) zoomResetView();
        else zoomAt(3, e.clientX, e.clientY);
    });

    container.addEventListener('pointerdown', e => {
        /* Only a drag on a zoomed picture pans; a click on the backdrop closes. */
        if (z_scale <= 1 || !e.target.closest('#lightbox-stack')) return;
        z_drag = {x: e.clientX, y: e.clientY};
        container.setPointerCapture(e.pointerId);
        container.classList.add('panning');
    });
    container.addEventListener('pointermove', e => {
        if (!z_drag) return;
        const dx = e.clientX - z_drag.x, dy = e.clientY - z_drag.y;
        if (dx || dy) z_panned = true;
        z_x += dx; z_y += dy;
        z_drag = {x: e.clientX, y: e.clientY};
        zoomPaint();
    });
    const drop = e => {
        if (!z_drag) return;
        z_drag = null;
        container.classList.remove('panning');
        try { container.releasePointerCapture(e.pointerId); } catch {}
    };
    container.addEventListener('pointerup', drop);
    container.addEventListener('pointercancel', drop);
}

function stepLightbox(d) {
    if (lb_items.length < 2) return;
    lb_i = (lb_i + d + lb_items.length) % lb_items.length;
    paintLightbox();
}

function closeLightbox() {
    if (lightbox) lightbox.style.visibility = 'hidden';
}

/* What a picture is called, from whichever of its neighbours says so. The card is asked
   before the `alt`: a figure card's images carry only the label there ("Fig. 5"), while
   the card's heading is the label and its meta line the caption. */
function captionOf(img) {
    const cap = img.closest('figure')?.querySelector('figcaption');
    if (cap?.textContent.trim()) return cap.textContent.trim();
    const card = img.closest('.card');
    if (card) {
        // `h1` where the card is a page of its own (`card.html`).
        const h = card.querySelector('.body :is(h1, h4)')?.textContent.trim() || '';
        const m = card.querySelector('.body .meta')?.textContent.trim() || '';
        const both = [h, m].filter(Boolean).join(' — ');
        if (both) return both;
    }
    // What a picture shows is read out and never shown, so its name goes first.
    return (img.dataset.name || img.alt || '').trim();
}

/* Every picture the one clicked belongs with, in page order: a card's, a plate block's,
   or in running prose all of the page's figures, not one group per figure. */
function lightboxGroup(img) {
    /* A Mixed Raster leaf is one item carrying both of its files, never a group of two
       half maps. */
    const mrc = img.closest('.leaf-mrc');
    if (mrc) return lbItems([mrc.querySelector('img:last-child')]);
    /* **A member is an `a.pic`, never a bare `img`**: a card's body also holds the
       Wikipedia and Wikidata marks. */
    const box = img.closest('.card .body') || img.closest('.plates');
    if (box) return lbItems(pics(box));
    if (img.closest('.figure')) {
        const page = img.closest('#primary') || document;
        return lbItems(pics(page, '.figure '));
    }
    return lbItems([img]);
}

function pics(root, within = '') {
    return [...root.querySelectorAll(within + 'a.pic')]
        .map(a => a.querySelector('img:last-child')).filter(Boolean);
}

function lbItems(imgs) {
    return imgs.map(i => {
        const mrc = i.closest('.leaf-mrc');
        const under = mrc?.querySelector('img:first-child');
        return {
            /* An entity's picture is a Commons thumbnail on the card and a
               larger rendition here; `data-full` is that one's address. */
            src: i.dataset.full || i.src,
            under: under && under !== i ? under.src : null,
            /* Where the caption links: the picture's own anchor. That is the master for a
               layered leaf, not the half on top, and for a Commons picture its file
               page, where the licence is stated. */
            full: i.closest('a.pic')?.href || null,
            caption: captionOf(i),
            alt: i.alt,
            /* The card hotlinks without a referrer, and so does this. */
            referrer: i.referrerPolicy || '',
        };
    });
}

document.addEventListener('click', ev => {
  if (ev.target.closest('a.out')) return;   // outbound: a real navigation
  /* These open cards; on a page with no stack the link's own href goes to the same
     thing. */
  if (!STACK && ev.target.closest('a.ent, a.lex, a.yt, a.fig')) return;
  /* On an entry's own page the page is the card, so a step in its map's tree is the next
     entry's page. */
  const step = ev.target.closest('.own-tree a.ent');
  if (step?.closest('#primary')) {
    if (step.pathname === location.pathname) ev.preventDefault();
    return;
  }
  /* Whatever it opens lands in the entities panel. Not on a ctrl/meta click, which is
     the browser's new tab and puts nothing here. */
  if (ev.target.closest('a.ent, a.lex, a.yt, a.fig') && !ev.ctrlKey && !ev.metaKey)
    SIDEBAR.show('entities');
  /* A modified click on a scan link is the browser's: the raster, in a tab. */
  const scan = ev.target.closest('[data-scan]');
  if (scan && !(ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey)) {
    ev.preventDefault();
    SIDEBAR.show('entities');
    openScan(scan.dataset.scan, scan.dataset.said);
    return;
  }
  const a = ev.target.closest('a.ent');
  /* **A link opens the entry, a place's like any other**: the entry carries its own map,
     and its button is what puts it on the pinned one. Not in the atlas's own tree, which is
     for making a map (`map.js`). */
  if (a?.closest('.atlas-tree')) return;
  const from = step?.closest('#stack > .card');
  if (from) { ev.preventDefault(); replace(from, a.dataset.ref, a.href); return; }
  if (a) { ev.preventDefault(); openEntity(a.dataset.ref, a.href); return; }
  /* A `yt` link's href is outbound, and stays real for a middle-click and no script. */
  const y = ev.target.closest('a.yt');
  if (y) {
    ev.preventDefault();
    openYouTube(y.dataset.embed, y.textContent.trim());
    return;
  }
  const x = ev.target.closest('a.lex');
  if (x) { ev.preventDefault(); openLexicon(x.dataset.key, x.href); return; }
  /* A link that names a picture, whose href is the crop: see `openFigure` for why this
     goes to the stack and not the lightbox. */
  const g = ev.target.closest('a.fig');
  if (g) {
    ev.preventDefault();
    openFigure((g.dataset.fig || '').split(','), g.dataset.label,
               g.dataset.caption || '');
    return;
  }
  /* Not handled here: `a.mapref` is `map.js`'s, and a footnote marker is the notes
     section's. A note never opens a card: it is already on the page, and the stack is for
     what a reader has to fetch.

     The lightbox closes on a click anywhere in it, image included, except on the bar at
     its foot. */
  if (lightboxOpen() && ev.target.closest('#lightbox')) {
    const step = ev.target.closest('#lightbox-bar button[data-lb]');
    if (step) {
      ev.preventDefault();
      const what = step.dataset.lb;
      if (what == 'zin' || what == 'zout') {
        const r = lightbox_stack.getBoundingClientRect();
        zoomAt(what == 'zin' ? 1.6 : 1 / 1.6,
               r.left + r.width / 2, r.top + r.height / 2);
      } else if (what == 'rotl' || what == 'rotr') {
        rotate(what == 'rotr' ? 1 : -1);
      } else stepLightbox(what == 'next' ? 1 : -1);
      return;
    }
    if (ev.target.closest('#lightbox-bar a')) return;   // to the file, in a tab
    /* A pan ends in a click, which must not close; it swallows exactly one. */
    if (z_panned) { z_panned = false; ev.preventDefault(); return; }
    /* Zoomed in, a click on the picture does not close; one on the backdrop does. */
    if (z_scale > 1 && ev.target.closest('#lightbox-stack')) return;
    ev.preventDefault(); closeLightbox(); return;
  }
  if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
  /* Declared on any link, whose href is what a reader without this script gets:
     `data-lightbox` is the picture, `data-lightbox-under` a Mixed Raster pair's
     lower layer, `data-full` the file, `data-caption` what it is called. Links
     inside a `data-lightbox-group` are one set, and the arrows walk it. */
  const shown = ev.target.closest('a[data-lightbox]');
  if (shown) {
    ev.preventDefault();
    const set = shown.closest('[data-lightbox-group]');
    setLightbox(shown.dataset.lightbox,
      (set ? [...set.querySelectorAll('a[data-lightbox]')] : [shown]).map(({dataset: d}) => (
        {src: d.lightbox, under: d.lightboxUnder || null, full: d.full || null,
         caption: d.caption || '', referrer: ''})));
    return;
  }
  /* `data-modal` is a fragment to show over the page. */
  const modalLink = ev.target.closest('a[data-modal]');
  if (modalLink) { ev.preventDefault(); openModal(modalLink.dataset.modal, modalLink.href); return; }
  /* A picture on the page. Bound to its `a.pic` and not the <figure>, so a click on the
     caption selects text. The href is the original, which a modified click opens. */
  const pic = ev.target.closest('a.pic')?.querySelector('img:last-child');
  if (pic) {
    ev.preventDefault();
    setLightbox(pic.dataset.full || pic.src, lightboxGroup(pic));
  }
});

/* One `<dialog>`, for whatever a `data-modal` link names and for a card the omnibar opens. A
   fragment that will not load sends the reader to its own page, which says the same thing.
   `trail` is the cards gone through in it, the last the one shown. */
let modal = null, trail = [];
async function openModal(src, href, on = []) {
  let html;
  try {
    const r = await fetch(src);
    if (!r.ok) throw new Error(r.status);
    html = await r.text();
  } catch {
    window.location = href;
    return;
  }
  if (!modal) {
    modal = document.createElement('dialog');
    modal.id = 'modal';
    modal.innerHTML = `<div class="modal-tools"><button class="modal-back" title="the card before"
      aria-label="back">←</button><a class="modal-page btn" title="open its page"
      aria-label="open its page">&para;</a><button class="modal-aside to-side" title="put it in the sidebar"
      aria-label="put it in the sidebar"></button><button class="modal-close"
      title="close (Esc)" aria-label="close">×</button></div><div class="modal-body body" tabindex="-1"></div>`;
    /* The dialog has no padding of its own, so a click whose target is the dialog
       itself landed on the backdrop. */
    modal.addEventListener('click', ev => {
      if (ev.target === modal || ev.target.closest('.modal-close')) return modal.close();
      if (ev.target.closest('.modal-aside')) { modal.close(); return toSidebar(trail.at(-1)[1]); }
      if (ev.target.closest('.modal-back')) {
        const [src, href] = trail.at(-2);
        return openModal(src, href, trail.slice(0, -2));
      }
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
      /* Another card opens in the window's own place. Whatever else a link or a picture in it
         does, it does on the page, which the window would be in front of. */
      const a = ev.target.closest('a, [data-scan]');
      if (!a || !trail.length) return;
      if (a.matches('a.ent, a.lex')) {
        ev.preventDefault(); ev.stopPropagation();
        openModal(window.CARDS.partialOf(a.href), a.href, trail);
      } else if (!a.matches('.out')) modal.close();
    });
    document.body.append(modal);
  }
  modal.querySelector('.modal-body').innerHTML = html;
  entryMaps(modal);
  const card = src === window.CARDS.partialOf(href);      // the Key is a page of the book
  trail = card ? [...on, [src, href]] : [];
  modal.querySelector('.modal-back').hidden = trail.length < 2;
  modal.querySelector('.modal-page').hidden = !card;
  modal.querySelector('.modal-aside').hidden = !card || !STACK;
  modal.querySelector('.modal-page').href = href;
  modal.classList.toggle('one-card', card);
  if (!modal.open) modal.showModal();
  modal.querySelector('.modal-body').focus();          // to read, and not on its first button
  modal.scrollTop = 0;
}

/* **The omnibar**, fetched with its list of places the first time it is asked for, so a page
   costs nothing for having it. Not over a scan or a window, nor from a field somebody is
   typing in. */
const OMNI = document.getElementById('omni');
const typing = ev => ev.target.closest?.('input, textarea, select, [contenteditable]');
const omnibar = () => import(OMNI.dataset.script).then(m => m.open(OMNI.dataset));
OMNI?.addEventListener('click', omnibar);
document.addEventListener('keydown', ev => {
    const asked = ev.key == '/' ? !ev.ctrlKey && !ev.altKey && !ev.metaKey
      : ev.key.toLowerCase() == 'k' && (ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.shiftKey;
    if (!asked || !OMNI || typing(ev) || lightboxOpen()) return;
    modal?.close();                          // from a card to the next
    if (document.querySelector('dialog[open]')) return;
    ev.preventDefault();
    omnibar();
});

/* **The filter over the encyclopedia and the atlas.** A row stays where its name, one of its
   spellings or what the row says of it has what is typed; what holds such a row stays too, and
   is grey. The spellings are the omnibar's list, fetched when the field is first gone to. */
const FILTER = document.getElementById('tree-filter');
if (FILTER) {
  const rows = [...document.querySelectorAll('#primary ul.tree li')].map(li => {
    const a = li.querySelector(':scope > a.node, :scope > a.lex');
    /* A word's other forms are found by their own spellings too. */
    const at = a ? [a, ...li.querySelectorAll(':scope > .others > a')].map(x => x.pathname.slice(STATE.base.length)) : [];
    return {li, a, at, up: li.parentElement.closest('li'),
            says: a ? [...li.children].filter(k => k.tagName != 'UL').map(k => k.textContent).join(' ') : ''};
  });
  const all = rows.filter(r => r.a).length;
  let bar = null, spelt = new Map();
  const draw = () => {
    const words = (bar ? bar.plain(FILTER.value) : FILTER.value.toLowerCase().trim()).split(/\s+/).filter(Boolean);
    const has = line => words.every(w => line.includes(w)), holding = new Set();
    let n = 0;
    for (const r of rows.toReversed()) {            // what is held before what holds it
      let by = '';
      const hit = !words.length || (r.a && (has(bar ? bar.plain(r.says) : r.says.toLowerCase())
        || !!(by = r.at.flatMap(x => spelt.get(x) || []).filter(has)
          .sort((a, b) => a.length - b.length)[0])));
      r.li.hidden = !hit && !holding.has(r.li);
      r.li.classList.toggle('on-the-way', !hit && holding.has(r.li));
      if (!r.li.hidden) holding.add(r.up);
      if (!r.a) continue;
      if (hit) n += 1;
      if (hit && by) r.a.dataset.by = by; else delete r.a.dataset.by;
    }
    FILTER.nextElementSibling.textContent = words.length ? `${n} of ${all}` : '';
  };
  FILTER.addEventListener('input', draw);
  FILTER.addEventListener('focus', async () => {
    const m = await import(OMNI.dataset.script);
    spelt = await m.spellings(OMNI.dataset);
    bar = m;
    draw();
  }, {once: true});
  if (FILTER.value) FILTER.focus();                 // a page gone back to keeps what was typed
}

/* By class and not by id: the neighbour block is rendered at both ends of the page, with
   the same hrefs. */
let prev = document.querySelector("a.page-prev");
let next = document.querySelector("a.page-next");

document.addEventListener('keydown', ev => {
    /* **The lightbox takes the keys first and unconditionally** while it is up. Ahead of
       the modifier guard below, because shift-R is one of its bindings. */
    if (lightboxOpen()) {
        if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
        const k = ev.key.toLowerCase();
        if (ev.key == "Escape") { ev.preventDefault(); closeLightbox(); }
        else if (ev.key == "ArrowLeft") { ev.preventDefault(); stepLightbox(-1); }
        else if (ev.key == "ArrowRight") { ev.preventDefault(); stepLightbox(1); }
        else if (k == "r") { ev.preventDefault(); rotate(ev.shiftKey ? -1 : 1); }
        else if (k == "0") { ev.preventDefault(); zoomReset(); }
        return;
    }
    /* A modal is over the page too, and the page does not turn under it. */
    if (modal?.open) return;
    if (ev.ctrlKey || ev.altKey || ev.shiftKey || ev.metaKey) return false;
    /* **Tab is the browser's**: taking it for the stack would trap focus. */
    if (ev.key == "ArrowLeft" && prev && prev.href) { ev.preventDefault(); window.location = prev.href; }
    if (ev.key == "ArrowRight" && next && next.href) { ev.preventDefault(); window.location = next.href; }
})

for (const id of pins) {
  /* A card whose address does not answer is dropped, not left saying "loading…". */
  if (id && typeof id == 'object' && id.id && id.src) {
    fill(id.id, id.src, id.id.slice(id.id.indexOf(':') + 1)).then(togglePin)
      .catch(() => { STACK.querySelector(`[data-id="${CSS.escape(id.id)}"]`)?.remove();
                     savePins(); });
    continue;
  }
  if (typeof id != 'string') continue;
  /* A browser may still hold other string pins (`ent:`, `lex:`, `note:`, `map:`), which
     name no address. They are ignored. */
  if (id.startsWith('fig:')) openFigure(id.slice(4).split(','), '', '');
  else if (id.startsWith('scan:') && id != 'scan:page') openScan(id.slice(5));
}

/* The page's figures and its cross-reference links are the server's
   (`web/edition._hang_pictures`, off `edition/_figure.html`) and must not be built here:
   a reader with no script would lose them. */
})();

/* ------------------------------------------------------------ small declared acts */

document.addEventListener('click', ev => {
  const say = ev.target.closest('button.speak');
  if (say) {
    ev.preventDefault();
    /* The sound's address is the button's (`addresses.speech`), never built here. */
    const a = new Audio(say.dataset.audio);
    a.play().catch(() => {
      say.disabled = true;
      say.title = 'no audio — espeak-ng is not installed on the host';
    });
    return;
  }
  /* A class on <html>, so it can be set before first paint (see the inline script
     in the head) and never flashes; the store is what that script reads. */
  const toggle = ev.target.closest('[data-toggle-class]');
  if (toggle) {
    const on = document.documentElement.classList.toggle(toggle.dataset.toggleClass);
    localStorage.setItem(toggle.dataset.toggleStore, on ? '1' : '');
    return;
  }
  /* Flips whatever is on screen: until the first press there is no stored value and the
     page shows the system's theme, so that is read from `matchMedia`. */
  if (ev.target.closest('[data-theme-toggle]')) {
    const root = document.documentElement;
    const dark = root.dataset.theme
      ? root.dataset.theme === 'dark'
      : matchMedia('(prefers-color-scheme: dark)').matches;
    root.dataset.theme = dark ? 'light' : 'dark';
    localStorage.setItem('edition-theme', root.dataset.theme);
  }
});

/* **A passage copied across a page turn comes out as the sentence.** `user-select` keeps
   the mark's words out of the clipboard, but the browser still writes a line break for
   the mark, so a selection that crosses one is read with the marks out of layout.
   Anything else copies as the browser would, formatting included. */
document.addEventListener('copy', ev => {
  const sel = getSelection();
  if (!sel.rangeCount) return;
  const range = sel.getRangeAt(0);
  const crosses = [...document.querySelectorAll('.leaf-at')]
    .some(m => range.intersectsNode(m));
  if (!crosses) return;
  const root = document.documentElement;
  root.classList.add('copying');
  const text = sel.toString();
  root.classList.remove('copying');
  ev.clipboardData.setData('text/plain', text);
  ev.preventDefault();
});
