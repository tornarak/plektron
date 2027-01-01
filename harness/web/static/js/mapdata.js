/* What every map on a page is drawn from, each thing fetched once, and the highlight they
 * share. `map.js` is the pinned map, `entrymap.js` an entry's own; `geomap.js` composes
 * both. */
import {compose} from './geomap.js';

const B = STATE.base;
/* A failed fetch is not memoised, so the next paint tries again. */
let atlas = null;
const shapes = new Map();

export async function facts(url) {
  if (!atlas) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`atlas: HTTP ${r.status}`);
    atlas = await r.json();
  }
  return atlas;
}

/* By the address the atlas records for the shape (`addresses.shape`), never one built from
   its id: a shape the atlas does not list is not fetched. */
async function fetchShape(sid) {
  const path = atlas.files[sid];
  if (!path) return;
  const r = await fetch(B + '/' + path);
  if (r.ok) shapes.set(sid, await r.json());
}

/* The first pass records every shape `compose` asks for, reading the missing ones as
   empty; the second draws once they are in hand. Which shapes a selection needs is never
   worked out here. */
export async function composed(url, ...selection) {
  const a = await facts(url);
  const want = new Set();
  const get = sid => { want.add(sid); return shapes.get(sid) || {}; };
  const ctx = compose(a, get, ...selection);
  const missing = [...want].filter(s => !shapes.has(s));
  if (!missing.length) return ctx;
  await Promise.all(missing.map(fetchShape));
  return compose(a, get, ...selection);
}

/* Pins and their names at a size to read, whatever the map's: `compose` writes them in the
   map's own units, and how many of those a pixel is, only the page knows. */
const DOT = 4, NAME = 11;
export function legible(root) {
  for (const svg of root.querySelectorAll('svg.map')) {
    const k = svg.getScreenCTM()?.a;
    if (!k || !svg.clientWidth) continue;
    const r = DOT / k, box = svg.viewBox.baseVal;
    for (const c of svg.querySelectorAll('circle.pin')) c.setAttribute('r', r);
    /* **A name never lies over another or over a dot**: one that would is kept back until
       its place is rested on (`geomap.css`). */
    const set = [...svg.querySelectorAll('circle.pin:not(.quiet)')].map(c => c.getBBox());
    const clash = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width
        && a.y < b.y + b.height && b.y < a.y + a.height;
    for (const t of svg.querySelectorAll('text.pin-label')) {
      const x = Number(t.dataset.x), y = Number(t.dataset.y);
      t.setAttribute('font-size', NAME / k);
      /* Turned inward where it would run off the right of what shows, which is wider than
         the frame where the box is. */
      const shown = box.x + box.width / 2 + svg.clientWidth / k / 2;
      const flip = x + 2 * r + t.getComputedTextLength() > shown;
      t.setAttribute('x', x + (flip ? -2 : 2) * r);
      t.setAttribute('y', y + NAME / k / 3);
      t.setAttribute('text-anchor', flip ? 'end' : 'start');
      const at = t.getBBox(), crowded = set.some(b => clash(at, b));
      t.classList.toggle('crowded', crowded);
      if (!crowded) set.push(at);
    }
  }
}

/* **Highlight follows the pointer over any entity link**, on every map in sight, and finds
   nothing where that entity is on none. From inside a preview it is the preview's own map
   that lights: the others belong to what is under it. */
let lit = [];
function light(ref, within) {
  for (const el of lit) el.classList.remove('hi');
  lit = ref ? [...within.querySelectorAll(`svg.map [data-ent="${CSS.escape(ref)}"]`)] : [];
  for (const el of lit) el.classList.add('hi');
}
/* Any anchor naming an entity, not `a.ent` alone: the tree's node links are `a.node`. */
document.addEventListener('mouseover', ev => {
  const within = ev.target.closest('.card.preview') || document;
  /* And a shape itself, which lights every other path and pin its entity owns. */
  const on = ev.target.closest('svg.map [data-ent]');
  light(on ? on.dataset.ent : ev.target.closest('a[data-ref]')?.dataset.ref, within);
});
