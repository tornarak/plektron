/* The map pane — a selection of places, the tree that frames them, and the
 * highlight that makes the whole thing answer questions.
 *
 * **One map per sitting, and the sitting accumulates**: there is one pane, above the
 * stack, and a click on another place adds it. In the running text a first click puts a
 * place on the map and a second opens its entry; in the tree and on a shape a second
 * click takes it off. An entity the atlas cannot draw (it is not in `data-drawn`) opens
 * its card at once.
 *
 * **The map is composed here, in the page** (`geomap.js`), from `atlas.json` and the
 * shapes, both fetched once per page, so a static host draws the same maps.
 *
 * **Hiding re-draws nothing.** The map is drawn into a *sheet*, the widest extent the
 * tree can reach, with the candidate frames already in sheet units (`data-frames`).
 * Adding and dismissing compose again.
 *
 * **Every path on that map says whose it is** (`geomap.owned`), so that a name anywhere
 * on the page can light up its shape. Geometry cannot say it: two entities may share one
 * polygon.
 */
import {compose, paneHtml} from './geomap.js';

{
  const B = STATE.base;
  const pane = () => document.getElementById('map-pane');

  /* Per tab: the selection survives paging through the book and dies with the tab. A
     pinned card, a deliberate act, is kept in `localStorage` instead. */
  const KEY = 'edition-map' + STATE.base;
  let sel = [], hidden = new Set(), dropped = new Set();
  try {
    const got = JSON.parse(sessionStorage.getItem(KEY) || '{}');
    sel = got.sel || [];
    hidden = new Set(got.hidden || []);
    dropped = new Set(got.dropped || []);
  } catch (e) {}
  /* Every change to the selection passes through here, so the atlas's marks follow it. */
  const save = () => {
    sessionStorage.setItem(
        KEY, JSON.stringify({sel, hidden: [...hidden], dropped: [...dropped]}));
    marks();
  };

  /* The facts and the shapes, each fetched once. A failed fetch is not memoised, so the
     next paint tries again. */
  let atlas = null;
  const shapes = new Map();
  async function facts() {
    if (!atlas) {
      const r = await fetch(pane().dataset.atlas);
      if (!r.ok) throw new Error(`atlas: HTTP ${r.status}`);
      atlas = await r.json();
    }
    return atlas;
  }
  /* By the address the atlas records for the shape (`addresses.shape`), never
     one built from its id: a shape the atlas does not list is not fetched. */
  async function fetchShape(sid) {
    const path = (await facts()).files[sid];
    if (!path) return;
    const r = await fetch(B + '/' + path);
    if (r.ok) shapes.set(sid, await r.json());
  }

  /* The first pass records every shape `compose` asks for, reading the missing ones as
     empty; the second draws once they are in hand. Which shapes a selection needs is
     never worked out here. */
  async function composed() {
    const a = await facts();
    const want = new Set();
    const get = sid => { want.add(sid); return shapes.get(sid) || {}; };
    let ctx = compose(a, get, sel, hidden, dropped);
    const missing = [...want].filter(s => !shapes.has(s));
    if (missing.length) {
      await Promise.all(missing.map(fetchShape));
      ctx = compose(a, get, sel, hidden, dropped);
    }
    return ctx;
  }

  /* Prefetches cards. Best-effort and silent: a failed one costs only the click. */
  function warm(root) {
    if (!window.CARDS) return;
    /* `data-ent` is what is drawn. `.warm` adds every ancestor and descendant at any
       depth, which the drawing lacks: `member_shapes` stops at the nearest descendant
       *with* a shape. */
    const ids = new Set();
    for (const el of root.querySelectorAll('[data-ent]')) ids.add(el.dataset.ent);
    for (const el of root.querySelectorAll('.warm[data-warm]'))
      for (const id of el.dataset.warm.split(/\s+/)) ids.add(id);
    ids.delete('');
    /* The card's address is the atlas's `path` with `partial/` after the base, as
       `CARDS.partialOf` has it. An id the atlas does not hold warms nothing. */
    const ents = (atlas && atlas.entities) || {};
    for (const id of ids) {
      const path = ents[id] && ents[id].path;
      if (path) window.CARDS.get(B + '/partial/' + path).catch(() => {});
    }
  }

  /* --- the frame, chosen out here ---
   *
   * The rule is `geomap.compose`'s and this re-runs its answer: a declared frame, else
   * the box that holds what is selected, hidden or not.
   */
  function reframe() {
    const p = pane();
    const tree = p && p.querySelector('.map-tree');
    const svg = p && p.querySelector('svg.map');
    if (!tree || !svg) return;
    let f;
    try { f = JSON.parse(tree.dataset.frames); } catch (e) { return; }
    let box = (f.order || []).map(id => f.box[id]).find(Boolean);
    if (!box) {
      const rects = Object.values(f.own || {})
          .map(v => v.split(' ').map(Number));
      if (rects.length) {
        const x0 = Math.min(...rects.map(r => r[0]));
        const y0 = Math.min(...rects.map(r => r[1]));
        const x1 = Math.max(...rects.map(r => r[0] + r[2]));
        const y1 = Math.max(...rects.map(r => r[1] + r[3]));
        box = [x0, y0, x1 - x0, y1 - y0].join(' ');
      }
    }
    /* Nothing with an extent of its own: show the whole sheet. */
    if (!box) box = svg.dataset.sheet;
    svg.setAttribute('viewBox', box);

    /* A pin is sized, and its label turned, against the *view*, which just moved. The
       constants come off the element (`geomap.PIN`), never written down again here. */
    const [vx, , vw, vh] = box.split(' ').map(Number);
    let pin;
    try { pin = JSON.parse(svg.dataset.pin); } catch (e) { return; }
    const r = Math.max(vw, vh) * pin.r;
    for (const c of svg.querySelectorAll('circle.pin')) c.setAttribute('r', r.toFixed(1));
    for (const t of svg.querySelectorAll('text.pin-label')) {
      const x = Number(t.dataset.x), y = Number(t.dataset.y);
      const flip = x > vx + vw * pin.flip;
      t.setAttribute('x', (x + (flip ? -1 : 1) * r * pin.dx).toFixed(1));
      t.setAttribute('y', (y + r * pin.dy).toFixed(1));
      t.setAttribute('text-anchor', flip ? 'end' : 'start');
      t.setAttribute('font-size', (r * pin.font).toFixed(1));
    }

    /* Hiding is a CSS rule, in a style element of its own that is replaced whole. The
       node stays in the tree, so it can be undone. */
    let css = document.getElementById('map-hidden');
    if (!css) {
      css = document.createElement('style');
      css.id = 'map-hidden';
      document.head.append(css);
    }
    css.textContent = [...hidden].map(
        id => `svg.map [data-ent="${CSS.escape(id)}"]{display:none}`).join('');
    /* `li.more`, the fold, holds no node of its own. */
    for (const li of tree.querySelectorAll('li')) {
      const a = li.querySelector('a.node');
      if (a) li.classList.toggle('off', hidden.has(a.dataset.ref));
    }
  }

  /* Which folds the reader has opened, by the node each hangs under. Not persisted, but
     it must outlive a repaint, which rebuilds the tree with every `<details>` shut. */
  let folds = new Set();

  function keepFolds(p) {
    for (const d of p.querySelectorAll('.map-tree details'))
      if (folds.has(d.dataset.fold)) d.open = true;
  }

  /* Dismissing the pane is not a setting (`_pane.html`), so `paint` always reopens it. */
  async function paint() {
    const p = pane();
    if (!p) return false;
    let ctx;
    try { ctx = await composed(); } catch (e) { return false; }
    p.querySelector('.body').innerHTML = paneHtml(ctx, B, atlas);
    p.hidden = false;
    keepFolds(p);
    warm(p);
    reframe();
    return true;
  }

  /* Marks, in the atlas's own tree, what is on the map. */
  function marks() {
    const on = new Set(sel);
    for (const a of document.querySelectorAll('.atlas-tree a.node[data-ref]'))
      a.classList.toggle('sel', on.has(a.dataset.ref));
  }

  /* `toggle` fires after the element has settled. Capture, because it does not bubble. */
  document.addEventListener('toggle', ev => {
    const d = ev.target.closest && ev.target.closest('.map-tree details[data-fold]');
    if (!d) return;
    if (d.open) folds.add(d.dataset.fold); else folds.delete(d.dataset.fold);
  }, true);

  const served = () => {
    const p = pane(), el = p && p.querySelector('.drawn');
    return el ? {
      sel: (el.dataset.sel || '').split(/\s+/).filter(Boolean),
      drawn: (el.dataset.drawn || '').split(/\s+/).filter(Boolean),
    } : {sel: [], drawn: []};
  };

  /* Every id under a tree node: its own children, or with `deep` everything below it.
     Read off the rendered tree, folded rows included. */
  function under(ref, deep) {
    const p = pane();
    const a = p && p.querySelector(`.map-tree a.node[data-ref="${CSS.escape(ref)}"]`);
    const ul = a && a.closest('li').querySelector(':scope > ul');
    if (!ul) return [];
    const sel = deep ? 'a.node[data-ref]'
                     : ':scope > li > a.node[data-ref], '
                       + ':scope > li.more > details > ul > li > a.node[data-ref]';
    return [...ul.querySelectorAll(sel)].map(n => n.dataset.ref);
  }

  /* Several at once, painted once. **The clicked node decides the direction for all of
     them**: a per-node toggle would invert a mixed subtree. */
  async function clickMany(refs) {
    if (!pane() || !refs.length) return 'card';
    const off = sel.includes(refs[0]);
    for (const r of refs) {
      if (off) { sel = sel.filter(x => x != r); hidden.delete(r); dropped.add(r); }
      else { if (!sel.includes(r)) sel.push(r); hidden.delete(r); dropped.delete(r); }
    }
    save();
    if (sel.length) await paint(); else { pane().hidden = true; clearHidden(); }
    return 'map';
  }

  /* Shift is the node and its children, shift+ctrl the node and everything under it;
     anything else is a plain click. */
  function subtreeClick(ev, ref) {
    if (!ev.shiftKey) return click(ref);
    const kin = under(ref, ev.ctrlKey || ev.metaKey);
    return clickMany([ref, ...kin]);
  }

  /* **A click on a place toggles it.** `'map'` when that was done; `'card'` is the
     caller's cue to open the entry instead: there is no pane, the atlas cannot draw the
     place, or it is already on the map and the caller asked for no toggling. */
  async function click(ref, opts) {
    if (!pane()) return 'card';   // an exempt leaf has no apparatus column
    /* `toggle: false` is the running prose's (`edition.js`). */
    if (sel.includes(ref) && opts && opts.toggle === false) return 'card';
    if (sel.includes(ref)) {
      sel = sel.filter(r => r != ref);
      /* Or a place put back on the map later would arrive unpainted. */
      hidden.delete(ref);
      /* **Dismissal is recorded**: a `geo:` member joins the selection by rule, in
         `compose`, and the next paint would put it straight back. */
      dropped.add(ref);
      save();
      if (sel.length) await paint(); else { pane().hidden = true; clearHidden(); }
      return 'map';
    }
    const before = sel;
    sel = [...sel, ref];
    hidden.delete(ref);
    dropped.delete(ref);
    save();
    await paint();
    if (served().drawn.includes(ref)) return 'map';
    /* **An entity the atlas cannot draw leaves the pane as it was**; its card says that
       there is no location. */
    sel = before;
    save();
    if (sel.length) await paint(); else pane().hidden = true;
    return 'card';
  }

  function clearHidden() {
    hidden.clear();
    dropped.clear();
    folds = new Set();
    save();
    const css = document.getElementById('map-hidden');
    if (css) css.textContent = '';
  }

  document.addEventListener('click', ev => {
    const p = pane();
    if (p && ev.target.closest('#map-pane .dismiss')) {
      /* The × clears the map: the selection goes with it. */
      sel = [];
      clearHidden();
      save();
      p.hidden = true;
      return;
    }
    const hide = ev.target.closest('.map-tree button.hide');
    if (hide) {
      const id = hide.dataset.ref;
      if (hidden.has(id)) hidden.delete(id); else hidden.add(id);
      save();
      hide.textContent = hidden.has(id) ? '◌' : '●';
      reframe();
      return;
    }
    /* The entry's `¶`, into the stack where the page has one; else the anchor's own
       href. */
    const doc = ev.target.closest('.map-tree a.entry[data-ref]');
    if (doc && window.EDITION) {
      ev.preventDefault();
      window.EDITION.openEntity(doc.dataset.ref, doc.href);
      return;
    }
    if (doc) return;
    /* `a.mapref` is "put this one on the map", on every page. */
    const m = ev.target.closest('a.mapref[data-ref]');
    if (m) { ev.preventDefault(); subtreeClick(ev, m.dataset.ref); return; }
    /* The tree's own names, and the shapes themselves: a click on a member polygon makes
       it a subject. What the map cannot take opens in the stack, or navigates where
       there is no `window.EDITION`. */
    const n = ev.target.closest('.map-tree a.node[data-ref], svg.map [data-ent]');
    if (n) {
      const ref = n.dataset.ref || n.dataset.ent;
      if (!ref) return;
      ev.preventDefault();
      /* A tree node has its own address; a shape takes the one the atlas records for its
         entity. Neither is built from the id. */
      const path = atlas && atlas.entities[ref] && atlas.entities[ref].path;
      const href = (typeof n.href == 'string' && n.href) || (path ? B + '/' + path : '');
      subtreeClick(ev, ref).then(what => {
        if (what != 'card' || !href) return;
        if (window.EDITION) window.EDITION.openEntity(ref, href);
        else window.location = href;
      });
    }
  });

  /* Highlight follows the pointer over any entity link, and finds nothing when that
     entity is not on the current map. */
  let lit = [];
  function light(ref) {
    for (const el of lit) el.classList.remove('hi');
    lit = [];
    const p = pane();
    if (!p || p.hidden || !ref) return;
    lit = [...p.querySelectorAll(`[data-ent="${CSS.escape(ref)}"]`)];
    for (const el of lit) el.classList.add('hi');
  }

  /* Any anchor naming an entity, not `a.ent` alone: the tree's node links are `a.node`. */
  document.addEventListener('mouseover', ev => {
    /* And a shape itself, which lights every other path and pin its entity owns. */
    const s = ev.target.closest('svg.map [data-ent]');
    if (s) { light(s.dataset.ent); return; }
    const a = ev.target.closest('a[data-ref]');
    light(a && !a.closest('.card.preview') ? a.dataset.ref : '');
  });

  /* **The page's own subject joins the sitting's map; it does not replace it**, and stays
     off where the reader took it off in this sitting. */
  let restored = Promise.resolve();
  const p = pane();
  if (p) {
    const subject = p.dataset.sel || '';
    if (subject && !dropped.has(subject) && !sel.includes(subject)) sel = [...sel, subject];
    save();
    if (sel.length) restored = paint();
  }

  /* For `edition.js`, which owns the stack as this file owns the pane. `restored` settles
     when the sitting's map is back, which is not the reader asking for anything. */
  window.MAP = {click, paint, restored};
}
