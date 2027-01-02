/* An entry's own map, in its card, its preview and its page: the entry within what holds it,
 * in to the entry close up, and out one container at a time. It chooses nothing and remembers nothing; the map that gathers
 * places is `map.js`'s, and the button beside the entry's name puts it there.
 *
 * The server sends the place for it (`.own-map`, `_entity.html`), empty. */
import {WITHIN, entryHtml} from './geomap.js';
import {composed, facts, legible} from './mapdata.js';

async function paint(el, level) {
  const {atlas, own} = el.dataset;
  el.dataset.level = level;
  let html = '';
  try {
    const ctx = await composed(atlas, [own], new Set(), new Set(), level);
    html = entryHtml(ctx, STATE.base, await facts(atlas));
  } catch (e) { console.error(e); }
  if (Number(el.dataset.level) !== level) return;   // zoomed again while this was fetched
  el.innerHTML = html;
  el.hidden = !html;
  legible(el);
}

/* Every map under `root` not drawn yet. Settles when they are. */
export const draw = root =>
  Promise.all([...root.querySelectorAll('.own-map:empty')].map(el => paint(el, WITHIN)));

document.addEventListener('click', async ev => {
  const el = ev.target.closest('.own-map');
  if (!el) return;
  const b = ev.target.closest('button[data-zoom]');
  if (b) {
    const step = b.dataset.zoom;
    await paint(el, Number(el.dataset.level) + Number(step));
    /* The button pressed is a new one now; at the last step it is the other that can be. */
    (el.querySelector(`[data-zoom="${step}"]:enabled`)
      || el.querySelector('[data-zoom]:enabled'))?.focus({preventScroll: true});
    return;
  }
  /* A shape is its name in the tree, and does what that link does wherever the card is. */
  const ref = ev.target.closest('svg.map [data-ent]')?.dataset.ent;
  if (ref && ref !== el.dataset.own)
    el.querySelector(`.own-tree a[data-ref="${CSS.escape(ref)}"]`)?.click();
});
