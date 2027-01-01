/* The pinned map — a selection of places, the tree that frames them, and how far out it is
 * zoomed.
 *
 * **One map per sitting, and the sitting accumulates**: there is one pane, above the
 * stack, and the map button on an entry adds the entry to it. A link to a place opens the
 * entry and leaves this alone. In the pane's tree and on its shapes a click adds a place
 * or takes it off; in the atlas's tree a first click adds it and a second opens its entry.
 *
 * **The map is composed here, in the page** (`geomap.js`), from `atlas.json` and the
 * shapes (`mapdata.js`), so a static host draws the same maps.
 *
 * **Hiding re-draws nothing**: it is a style rule. Adding, dismissing and zooming compose
 * again.
 *
 * **Every path on that map says whose it is** (`geomap.owned`), so that a name anywhere
 * on the page can light up its shape. Geometry cannot say it: two entities may share one
 * polygon.
 */
import {paneHtml} from './geomap.js';
import {composed, facts, legible} from './mapdata.js';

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
  /* How far out it is zoomed. A change of selection is a new map, close up. */
  let level = 0;
  /* Every change to the selection passes through here, so the atlas's marks follow it. */
  const save = () => {
    sessionStorage.setItem(
        KEY, JSON.stringify({sel, hidden: [...hidden], dropped: [...dropped]}));
    marks();
  };

  let atlas = null;

  /* Prefetches cards. Best-effort and silent: a failed one costs only the click. */
  function warm(root) {
    if (!window.CARDS) return;
    /* `data-ent` is what is drawn, and not what is only there to be lit. `.warm` adds every
       ancestor and descendant at any depth, which the drawing lacks: `member_shapes` stops
       at the nearest descendant *with* a shape. */
    const ids = new Set();
    for (const el of root.querySelectorAll('g:not(.extents) > [data-ent], .pin:not(.quiet)'))
      ids.add(el.dataset.ent);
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

  /* Hiding is a CSS rule, in a style element of its own that is replaced whole. The node
     stays in the tree, so it can be undone, and the frame stays where it is. */
  function unpaint() {
    let css = document.getElementById('map-hidden');
    if (!css) {
      css = document.createElement('style');
      css.id = 'map-hidden';
      document.head.append(css);
    }
    css.textContent = [...hidden].map(
        id => `#map-pane svg.map [data-ent="${CSS.escape(id)}"]{display:none}`).join('');
    /* `li.more`, the fold, holds no node of its own. */
    for (const li of pane().querySelectorAll('.map-tree li')) {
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
    try {
      atlas = await facts(p.dataset.atlas);
      ctx = await composed(p.dataset.atlas, sel, hidden, dropped, level);
    } catch (e) { return false; }
    level = ctx.level;
    p.querySelector('.body').innerHTML = paneHtml(ctx, B, atlas);
    p.hidden = false;
    legible(p);
    keepFolds(p);
    warm(p);
    unpaint();
    return true;
  }

  /* The selection changed: the map of it, or none. */
  async function repaint() {
    level = 0;
    save();
    if (sel.length) await paint(); else { pane().hidden = true; clearHidden(); }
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

  const drawn = () =>
    (pane()?.querySelector('.drawn')?.dataset.drawn || '').split(/\s+/).filter(Boolean);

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
    await repaint();
    return 'map';
  }

  /* Shift is the node and its children, shift+ctrl the node and everything under it;
     anything else is a plain click. */
  function subtreeClick(ev, ref) {
    if (!ev.shiftKey) return click(ref);
    const kin = under(ref, ev.ctrlKey || ev.metaKey);
    return clickMany([ref, ...kin]);
  }

  /* **It toggles.** `'map'` when that was done; `'card'` is the caller's cue to open the
     entry instead: there is no pane, or the atlas cannot draw the place. */
  async function click(ref) {
    if (!pane()) return 'card';   // an exempt leaf has no apparatus column
    if (sel.includes(ref)) {
      sel = sel.filter(r => r != ref);
      /* Or a place put back on the map later would arrive unpainted. */
      hidden.delete(ref);
      /* **Dismissal is recorded**: a `geo:` member joins the selection by rule, in
         `compose`, and the next paint would put it straight back. */
      dropped.add(ref);
      await repaint();
      return 'map';
    }
    const before = sel, at = level;
    sel = [...sel, ref];
    hidden.delete(ref);
    dropped.delete(ref);
    await repaint();
    if (drawn().includes(ref)) return 'map';
    /* **An entity the atlas cannot draw leaves the pane as it was**; its card says that
       there is no location. */
    sel = before;
    level = at;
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

  document.addEventListener('click', async ev => {
    const p = pane();
    if (p && ev.target.closest('#map-pane .dismiss')) {
      /* The × clears the map: the selection goes with it. */
      sel = [];
      repaint();
      return;
    }
    const zoom = ev.target.closest('#map-pane button[data-zoom]');
    if (zoom) {
      const step = zoom.dataset.zoom;
      level += Number(step);
      await paint();
      /* The button pressed is a new one now; at the last step it is the other that can be. */
      (p.querySelector(`[data-zoom="${step}"]:enabled`)
        || p.querySelector('[data-zoom]:enabled'))?.focus({preventScroll: true});
      return;
    }
    const hide = ev.target.closest('.map-tree button.hide');
    if (hide) {
      const id = hide.dataset.ref;
      if (hidden.has(id)) hidden.delete(id); else hidden.add(id);
      save();
      hide.textContent = hidden.has(id) ? '◌' : '●';
      unpaint();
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
    /* The atlas's tree. */
    const t = ev.target.closest('.atlas-tree a.ent[data-ref]');
    if (t) {
      ev.preventDefault();
      const open = () => window.EDITION.openEntity(t.dataset.ref, t.href);
      if (sel.includes(t.dataset.ref) && !ev.shiftKey) open();
      else subtreeClick(ev, t.dataset.ref).then(what => { if (what == 'card') open(); });
      return;
    }
    /* The tree's own names, and the shapes themselves: a click on a member polygon makes
       it a subject. What the map cannot take opens in the stack, or navigates where
       there is no `window.EDITION`. An entry's own map is `entrymap.js`'s. */
    const n = ev.target.closest('.map-tree a.node[data-ref], #map-pane svg.map [data-ent]');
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

  let restored = Promise.resolve();
  if (pane()) {
    marks();
    if (sel.length) restored = paint();
  }

  /* For `edition.js`, which owns the stack as this file owns the pane. `restored` settles
     when the sitting's map is back, which is not the reader asking for anything. */
  window.MAP = {restored};
}
