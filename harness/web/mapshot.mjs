// One map per entity for its link preview, composed by `static/js/geomap.js` and
// never drawn a second way.
//
// **The entity alone, framed on what holds it.** The viewport is the extent of what it
// is `within`, passed to `compose` as a declared `frame:`, which sets a frame without
// selecting anything. Selecting the parent instead would draw everything it holds. An
// entity's own declared frame wins; with no parent extent it keeps the frame it would
// get alone. The context `compose` adds around a single subject (its siblings, the
// root's outline) is left unpainted by the sheet (`mapshots._sheet`).
//
// stdin:  {"atlas": <atlas.json>, "shapes": {sid: geojson}, "ids": [ident, …]}
// stdout: {ident: svg}; an entity `compose` draws nothing for is left out.
import { compose } from './static/js/geomap.js';

const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const { atlas, shapes, ids } = JSON.parse(Buffer.concat(chunks).toString('utf8'));
const E = atlas.entities;
const shape = sid => shapes[sid] || {};
const out = {};
for (const id of ids) {
  const rec = E[id];
  const up = rec && E[rec.parent];
  const framed = rec && !rec.frame && up && up.own
    ? { ...atlas, entities: { ...E, [id]: { ...rec, frame: up.own } } }
    : atlas;
  const svg = compose(framed, shape, [id]).svg;
  if (svg) out[id] = svg;
}
process.stdout.write(JSON.stringify(out));
