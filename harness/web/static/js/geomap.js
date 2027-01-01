/* A selection of places, composed into one map — in the page, for any host.
 *
 * **The composition lives here and nowhere else; the facts do not.** What the store can
 * answer about one entity on its own (its extent, what lies beneath it, what holds it,
 * what its outline rests on) arrives in `atlas.json` (`edition_ui.atlas_data`), each from
 * the Python function that owns the rule. Only what depends on the *selection* is done
 * here.
 *
 * Shapes are asked for by id through `shape(sid)`, synchronously, and a shape not yet in
 * hand reads as empty. So a caller runs `compose` once to learn what it asks for, fetches
 * that, and runs it again; which shapes a map needs is never worked out a second way.
 *
 * Numbers are rounded as Python rounds them (`fixed`, `pymod`, `DEG`).
 */

/* --- the projection ---
 *
 * **Equidistant cylindrical, standard parallel per map.** x is longitude scaled by cos of
 * the frame's mid-latitude, y is latitude, so a lat/lon box is a rectangle, which the
 * frames rest on. `docs/decisions.md` has the trade. */

/* Layer order, back to front. `extents` last: only the highlight paints it, and it must
   lie over the shapes. */
export const LAYERS = ['sea', 'land', 'lakes', 'members', 'parent', 'subject',
                       'rivers', 'extents'];
/* Padding round the framed extent, as a fraction of the larger dimension. */
export const PAD = 0.06;
/* Below this many projected units a frame is widened: a point has no extent. */
export const MIN_SPAN = 0.02;
/* Pin and label sizes as fractions of the map's longer side, so a marker
   keeps its size whatever the frame. They travel on the root element
   (`data-pin`) for `mapshots.py`, which draws them larger. */
export const PIN = {r: 0.012, dx: 1.4, dy: 0.5, font: 2.2, flip: 0.72};
/* Every viewBox is this many units on its longer side, so one decimal place is
   right at every zoom. */
export const SPAN = 1000.0;
/* Margin, in longer sides of the map, before a ring is culled as off-frame: a ring whose
   vertices all sit outside can still cross it, and the page's box, which is not the
   frame's shape (`geomap.css`), shows what lies beside it. */
export const CULL = 1.0;

/* `x * DEG`, not `x * PI / 180`: CPython's `math.radians` multiplies by the
   one constant, and the two round differently in the last place. */
const DEG = Math.PI / 180;

/* Python's float `%`: the sign of the divisor. */
function pymod(a, b) {
  const m = a % b;
  return m !== 0 && (m < 0) !== (b < 0) ? m + b : m;
}

export function project(lon, lat, lon0, lat0) {
  /* Wrapped into (−180, 180] so the antimeridian has no seam: a cylindrical
     projection is linear in longitude, and Chukotka crosses 180. */
  const dl = pymod(lon - lon0 + 180.0, 360.0) - 180.0;
  return [dl * DEG * Math.cos(lat0 * DEG), -(lat * DEG)];
}

export function unionBox(boxes) {
  const bs = boxes.filter(Boolean);
  if (!bs.length) return null;
  return [Math.min(...bs.map(b => b[0])), Math.min(...bs.map(b => b[1])),
          Math.max(...bs.map(b => b[2])), Math.max(...bs.map(b => b[3]))];
}

/* `f"{v:.{d}f}"`. `toFixed` agrees except on an exact tie (`x.25`), where Python rounds
   half to even and `toFixed` away from zero. The tie is found on the exact expansion of
   the double, which `toFixed(60)` gives, never on `v * 10`, which rounds. */
export function fixed(v, d) {
  const exact = Math.abs(v).toFixed(60);
  const dot = exact.indexOf('.');
  const tail = exact.slice(dot + 1 + d);
  if (!(tail[0] === '5' && /^0*$/.test(tail.slice(1)))) return v.toFixed(d);
  const digits = (exact.slice(0, dot) + exact.slice(dot + 1, dot + 1 + d))
      .replace(/^0+(?=\d)/, '');
  let n = BigInt(digits);
  if (n % 2n) n += 1n;
  let s = n.toString().padStart(d + 1, '0');
  if (d) s = s.slice(0, -d) + '.' + s.slice(-d);
  return (v < 0 ? '-' : '') + s;
}

/* One decimal, trailing zeros dropped, and never `-0`, which a frame's own left edge
   rounds to. */
export function fmt(v) {
  let s = fixed(v, 1);
  if (s.includes('.')) s = s.replace(/0+$/, '').replace(/\.$/, '');
  return s === '-0' || s === '' ? '0' : s;
}

function pathD(points, close) {
  if (!points.length) return '';
  return 'M' + points.map(([x, y]) => `${fmt(x)},${fmt(y)}`).join(' L')
      + (close ? 'Z' : '');
}

/* `geo.rings` and `geo.lines`: Polygon and MultiPolygon flattened together;
   rivers are the `rivers` layer's lines with their Strahler order. */
export function rings(doc) {
  const out = [];
  for (const f of (doc && doc.features) || []) {
    const g = f.geometry;
    const polys = g.type === 'Polygon' ? [g.coordinates]
        : g.type === 'MultiPolygon' ? g.coordinates : [];
    for (const poly of polys) for (const ring of poly) out.push(ring);
  }
  return out;
}

function lines(doc) {
  const out = [];
  for (const f of (doc && doc.features) || []) {
    if ((f.properties || {}).layer !== 'rivers') continue;
    const g = f.geometry;
    const parts = g.type === 'LineString' ? [g.coordinates]
        : g.type === 'MultiLineString' ? g.coordinates : [];
    for (const part of parts) out.push([part, f.properties.sorder || 0]);
  }
  return out;
}

const STEPS = 24;

/* A lon/lat box walked along its edges. The corners alone under-report a
   curved edge: at these latitudes the top of a wide box bows past them. */
function edges(box) {
  const [w, s, e, n] = box, out = [];
  for (let i = 0; i <= STEPS; i++) {
    const t = i / STEPS;
    out.push([w + (e - w) * t, s], [w + (e - w) * t, n],
             [w, s + (n - s) * t], [e, s + (n - s) * t]);
  }
  return out;
}

/* A projection centre plus the projected extent it draws into. */
export class Frame {
  constructor(box) {
    this.box = box;
    this.lon0 = (box[0] + box[2]) / 2.0;
    this.lat0 = (box[1] + box[3]) / 2.0;
    const ps = edges(box).map(([lon, lat]) => project(lon, lat, this.lon0, this.lat0));
    const xs = ps.map(p => p[0]), ys = ps.map(p => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    const y0 = Math.min(...ys), y1 = Math.max(...ys);
    /* The viewBox takes the frame's own aspect, and the scale its longer side. */
    const wp = Math.max(x1 - x0, MIN_SPAN) * (1 + 2 * PAD);
    const hp = Math.max(y1 - y0, MIN_SPAN) * (1 + 2 * PAD);
    this.scale = SPAN / Math.max(wp, hp);
    this.width = wp * this.scale;
    this.height = hp * this.scale;
    this.cx = (x0 + x1) / 2;
    this.cy = (y0 + y1) / 2;
    this.viewbox = `0 0 ${fmt(this.width)} ${fmt(this.height)}`;
  }

  at(lon, lat) {
    const [x, y] = project(lon, lat, this.lon0, this.lat0);
    return [this.width / 2 + (x - this.cx) * this.scale,
            this.height / 2 + (y - this.cy) * this.scale];
  }

  /* One ring's points, or null if it cannot touch the frame. The cull keeps the map
     small. */
  ring(ring) {
    const pts = ring.map(c => this.at(c[0], c[1]));
    if (!pts.length) return null;
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]), m = CULL * SPAN;
    if (Math.max(...xs) < -m || Math.min(...xs) > this.width + m
        || Math.max(...ys) < -m || Math.min(...ys) > this.height + m) return null;
    return pts;
  }

  paths(doc) {
    const out = [];
    for (const r of rings(doc)) {
      const pts = this.ring(r), d = pts && pathD(pts, true);
      if (d) out.push(d);
    }
    return out;
  }

  rivers(doc) {
    const out = [];
    for (const [line, order] of lines(doc)) {
      const pts = this.ring(line), d = pts && pathD(pts, false);
      if (d) out.push([d, order]);
    }
    return out;
  }

  /* A lon/lat box as a closed ring — an extent, drawn. */
  viewport(box) {
    const [w, s, e, n] = box, edge = [];
    for (let i = 0; i <= STEPS; i++) edge.push([w + (e - w) * i / STEPS, s]);
    for (let i = 1; i <= STEPS; i++) edge.push([e, s + (n - s) * i / STEPS]);
    for (let i = 1; i <= STEPS; i++) edge.push([e - (e - w) * i / STEPS, n]);
    for (let i = 1; i <= STEPS; i++) edge.push([w, n - (n - s) * i / STEPS]);
    const pts = this.ring(edge);
    return pts ? pathD(pts, true) : '';
  }

  point(lon, lat) { return this.at(lon, lat); }
}

/* `html.escape`, quotes included — every string that reaches markup. */
export function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
}

/* `Frame.paths` output tagged with the entity it belongs to and the *shape's* kind: a
   drainage divide, open water or a speaker area, which the entity class cannot say. Both
   are empty for the coastline, which no record owns. */
export const owned = (paths, ent = '', kind = '') => paths.map(d => [d, ent, kind]);

/* One map. **Every path says whose it is**, since nothing about its geometry leads back
   to a record. Rivers arrive as `[d, order]` so the trunk can be drawn heavier. A pin with
   no label is a place the tree lists and nobody chose: there, and unpainted until its name
   is rested on. `mark` is the caller's to set: a basin is never inferred from a ring's
   shape. */
export function render(frame, layers, pins = [], mark = '') {
  const of = (ent, kind = '') => (ent ? ` data-ent='${esc(ent)}'` : '')
      + (kind ? ` data-kind='${esc(kind)}'` : '');
  const parts = [];
  for (const name of LAYERS) {
    const got = layers[name];
    if (!got || !got.length) continue;
    if (name === 'rivers') {
      const top = Math.max(...got.map(([, s]) => s));
      parts.push("<g class='rivers'>" + got.map(([d, s]) => s >= top - 1
          ? `<path d='${d}' style='stroke-width:${fixed(0.10 + 0.10 * (s - top + 2), 2)}%'/>`
          : `<path d='${d}'/>`).join('') + '</g>');
    } else {
      parts.push(`<g class='${name}'>`
          + got.map(([d, e, k]) => `<path d='${d}'${of(e, k)}/>`).join('') + '</g>');
    }
  }
  const r = Math.max(frame.width, frame.height) * PIN.r;
  for (const [x, y, label, ent] of pins) {
    parts.push(`<circle class='pin${label ? '' : ' quiet'}'${of(ent)} cx='${fmt(x)}' `
        + `cy='${fmt(y)}' r='${fixed(r, 1)}'/>`);
    if (!label) continue;
    /* Turned inward near the right edge, so no name is cut off. `data-x`/`data-y` let
       `mapshots.py` place it again at its own size. */
    const flip = x > frame.width * PIN.flip;
    parts.push(`<text class='pin-label' data-x='${fmt(x)}' data-y='${fmt(y)}' `
        + `x='${fmt(x + (flip ? -r * PIN.dx : r * PIN.dx))}' `
        + `y='${fmt(y + r * PIN.dy)}' `
        + `text-anchor='${flip ? 'end' : 'start'}' `
        + `font-size='${fixed(r * PIN.font, 1)}'>${esc(label)}</text>`);
  }
  /* Spaced as Python's `json.dumps` spaces it. */
  const pin = JSON.stringify(PIN).replace(/([:,])/g, '$1 ');
  return `<svg class='map${mark ? ' ' + esc(mark) : ''}' `
      + `viewBox='${frame.viewbox}' data-pin='${esc(pin)}' `
      + "preserveAspectRatio='xMidYMid meet' role='img'>" + parts.join('') + '</svg>';
}

/* --- composition --- */

const uniq = xs => [...new Set(xs)];
const kindOf = sid => sid.split(':')[0];
const hasDoc = d => !!d && Object.keys(d).length > 0;
/* Orders tuples as Python does: False first, strings by code point. (`<` compares UTF-16
   units, the same order for every name outside the astral planes.) */
function cmp(a, b) {
  for (let i = 0; i < a.length; i++) {
    if (a[i] < b[i]) return -1;
    if (a[i] > b[i]) return 1;
  }
  return 0;
}

/* **A legend for the map: every record it drew, and what holds them**, from the container
   the map is zoomed out to down (`held`, nearest first), plus the direct children of a
   chosen node and of each container, whether drawn or not. What is on the map is open, what
   is merely on offer is folded, **a sibling with an outline like any other**; a node
   carrying a selection and a non-geographical child are never folded. Hidden nodes stay, so
   a click can undo the hiding. */
function mapTree(atlas, sel, hidden, held, onMap) {
  const E = atlas.entities, GEO = new Set(atlas.geo_classes);
  const offered = [...sel, ...held].flatMap(i => E[i].children);
  const stop = held[held.length - 1] || '';
  const nodes = new Set([...sel, ...held, ...onMap, ...offered].filter(i => i in E));
  for (const i of [...nodes]) {
    let chain = E[i].ancestors;
    if (stop) {
      /* A node that *is* the root climbs no further, and one not under the
         root is its own root. */
      if (i === stop || !chain.includes(stop)) continue;
      chain = chain.slice(0, chain.indexOf(stop) + 1);
    }
    for (const a of chain) nodes.add(a);
  }
  const kids = {};
  for (const n of nodes) {
    const up = E[n].parent;
    if (nodes.has(up)) (kids[up] = kids[up] || []).push(n);
  }
  /* Non-geographical rows first (a people is an overlay on the containment tree, not a
     rung of it), then by the name a reader sees. */
  const rank = id => [GEO.has(E[id].cls), E[id].canonical, id];
  const byName = ids => [...ids].sort((a, b) => cmp(rank(a), rank(b)));
  const shown = c => [GEO.has(c.cls), !c.selected, c.canonical];
  const build = id => {
    const rec = E[id], chosen = sel.includes(id);
    const below = byName(kids[id] || []).map(build);
    const open = [], folded = [];
    for (const c of below)
      (c.carries || c.drawn || !GEO.has(c.cls) ? open : folded).push(c);
    open.sort((a, b) => cmp(shown(a), shown(b)));
    return {id, canonical: rec.canonical, cls: rec.cls, selected: chosen,
            hidden: hidden.has(id), drawn: onMap.has(id),
            carries: chosen || below.some(c => c.carries),
            children: open, folded};
  };
  const built = byName([...nodes].filter(n => !nodes.has(E[n].parent))).map(build);
  return built.sort((a, b) => cmp(shown(a), shown(b)));
}

/* What contains every one of these, strictly and nearest first. */
function commonAncestors(atlas, ids) {
  if (!ids.length) return [];
  const E = atlas.entities;
  const chains = ids.slice(1).map(i => new Set(E[i].ancestors));
  return E[ids[0]].ancestors.filter(a => a in E && chains.every(c => c.has(a)));
}

/* The smallest land whose extent covers most of a box, and what holds it. For a people, which no
   record says is inside anything and whose villages may share no container, and for several
   places that share none: **it widens the view and claims nothing**, so it is neither
   outlined nor in the tree. */
function around(atlas, known, box) {
  const E = atlas.entities;
  const size = b => (b[2] - b[0]) * (b[3] - b[1]);
  /* Most of it, and not all: the islands of the strait lie just past the edge of every land
     there is. Larger than it, or the step would show nothing more. */
  const covers = b => b && size(b) > size(box)
      && Math.max(0, Math.min(b[2], box[2]) - Math.max(b[0], box[0]))
         * Math.max(0, Math.min(b[3], box[3]) - Math.max(b[1], box[1])) >= size(box) / 2;
  const [id] = Object.keys(E).filter(i => E[i].cls === 'land' && !known.includes(i) && covers(E[i].own))
      .sort((a, b) => cmp([size(E[a].own), a], [size(E[b].own), b]));
  return id ? [id, ...E[id].ancestors.filter(a => a in E)] : [];
}

/* A selection on one map, with the tree that frames it.
 *
 * `sel` is what the reader chose, `hidden` what they asked not to be painted
 * (drawn, and framed on), `dropped` what they took off that a rule would
 * otherwise put back. `level` is how far out the map is zoomed: 0 the selection close up,
 * then one container of it a step, `out.views` naming them all. */
export function compose(atlas, shape, sel, hidden = new Set(), dropped = new Set(), level = 0) {
  const E = atlas.entities, GEO = new Set(atlas.geo_classes);
  sel = uniq(sel);
  const out = {ident: sel[0] || '', rec: null, svg: '', parent: null, basis: {},
               absent_note: '', warm: [], subjects: [], drawn: [], tree: [],
               views: [], level: 0};
  let known = sel.filter(i => i in E);
  if (!known.length) return out;
  /* **A `geo:` member joins the selection, unless it was dropped**: the map of a people
     that names its villages *is* those villages. Without `dropped` this rule would put
     back a member the reader took off. One level, not transitively. */
  known = uniq([...known, ...known.flatMap(i => E[i].refs)
                                  .filter(m => m in E && !dropped.has(m))]);
  /* A hidden node is drawn and not painted, **and it still frames**, so hiding never
     moves the map. */
  const live = known.filter(i => !hidden.has(i));
  const boxes = Object.fromEntries(known.map(i => [i, E[i].own]));
  out.drawn = known.filter(i => boxes[i]);
  /* The cards to prefetch: what a reader may open next, not only what is drawn. */
  const warm = new Set(known.flatMap(i => [...E[i].relatives, ...E[i].refs]));
  out.warm = [...warm].filter(w => !known.includes(w)).sort();

  const solo = known.length === 1 ? known[0] : '';
  const rec = solo ? {id: solo, ...E[solo]} : null;
  out.rec = rec;
  out.subjects = known.map(i => ({id: i, rec: {id: i, ...E[i]}, hidden: hidden.has(i),
                                  drawn: !!boxes[i], basis: E[i].basis}));
  if (rec) out.basis = rec.basis;
  /* A people is inside nothing, and its villages' containers are still theirs. */
  const placed = known.filter(i => GEO.has(E[i].cls) || E[i].ancestors.length);
  const order = commonAncestors(atlas, placed);

  if (!known.some(i => boxes[i])) {
    /* The tree is built anyway: it is the only way back to a node. */
    out.tree = mapTree(atlas, known, hidden, order.slice(0, 1), new Set());
    if (rec) out.absent_note = rec.absent;
    return out;
  }

  /* **Close up, the frame is the box that holds what is selected, and nothing else**,
     unless the one selected entity declares a `frame:`. Zoomed out, it is what holds that. */
  const close = (solo && E[solo].frame) || unionBox(Object.values(boxes));
  const steps = (order.length || (sel.length === 1 && placed.includes(sel[0])) ? order
      : around(atlas, known, close)).filter(a => E[a].own);
  out.views = [{id: '', name: sel.length === 1 ? E[sel[0]].canonical : `${known.length} places`},
               ...steps.map(a => ({id: a, name: E[a].canonical}))];
  out.level = Math.max(0, Math.min(level, steps.length));
  const reached = steps.slice(0, out.level);
  const frame = new Frame(unionBox([close, ...reached.map(a => E[a].own)]));
  /* The containers the map and its tree go out to. The nearest is there close up too: it is
     what the siblings share. */
  const last = reached.length ? order.indexOf(reached[reached.length - 1]) : 0;
  const held = order.slice(0, last + 1);

  /* Every record the map draws, collected as it is drawn; the tree is built from it. */
  const onMap = new Set();
  const own = (paths, ent = '', kind = '') => {
    if (ent) onMap.add(ent);
    return owned(paths, ent, kind);
  };
  const drawShapes = id => E[id].shapes.flatMap(
      sid => own(frame.paths(shape(sid)), id, kindOf(sid)));

  const layers = {};
  /* **The sea goes as far as the coastline was cut** and no further: past that the store
     does not know land from water, and the map is blank. */
  if (atlas.window) layers.sea = owned([frame.viewport(atlas.window)].filter(Boolean));
  for (const [name, id] of [['land', 'base:land'], ['lakes', 'base:lakes']]) {
    if (!(atlas.base || []).includes(id)) continue;
    const doc = shape(id);
    if (hasDoc(doc)) layers[name] = own(frame.paths(doc));
  }
  /* The containers' outlines, dashed, as pure context; a hidden one is skipped. */
  const holder = order.slice(0, 1).find(a => !hidden.has(a)) || '';
  if (holder && E[holder].shapes.length) out.parent = {id: holder, ...E[holder]};
  const outlined = held.filter(a => !hidden.has(a) && E[a].shapes.length);
  if (outlined.length) layers.parent = outlined.flatMap(drawShapes);
  /* **An inherited extent is drawn as someone else's outline, dashed.** A subgroup with no
     shape and no village (the Reindeer Chukchi) is framed on its people's extent
     (`_basis` says `inherited`), reached by `part-of:`, which the holder above never
     sees: it climbs `within:`. Context and never subject, because nobody claimed that
     boundary for the subgroup. */
  const lent = new Set(live.map(i => E[i].basis).filter(b => b.kind === 'inherited')
                           .map(b => b.id)
                           .filter(id => id in E && !held.includes(id) && !known.includes(id)));
  for (const id of lent) layers.parent = [...(layers.parent || []), ...drawShapes(id)];
  /* `drawn` keeps a subject from being drawn again as a member. */
  const drawn = new Set(), subject = [];
  for (const i of known)
    for (const sid of E[i].shapes) {
      subject.push(...own(frame.paths(shape(sid)), i, kindOf(sid)));
      drawn.add(i);
    }
  if (subject.length) layers.subject = subject;
  /* What lies beneath, drawn: for a node with no boundary of its own this is
     the whole map. */
  const members = [];
  for (const i of known)
    for (const [ent, sid] of E[i].members) {
      if (drawn.has(ent)) continue;
      drawn.add(ent);
      members.push(...own(frame.paths(shape(sid)), ent, kindOf(sid)));
    }
  if (members.length) layers.members = members;
  /* The subjects' own drainage, or the holder's when no subject has a shape. */
  if (known.some(i => E[i].shapes.length)) {
    const rivers = known.flatMap(i => E[i].shapes.flatMap(sid => frame.rivers(shape(sid))));
    if (rivers.length) layers.rivers = rivers;
  } else if (holder && E[holder].shapes.length) {
    layers.rivers = E[holder].shapes.flatMap(sid => frame.rivers(shape(sid)));
  }
  /* Every descendant no other layer identifies, transparent until highlighted. */
  const extents = [], seen = new Set();
  for (const i of known)
    for (const [ent, box] of E[i].extents) {
      if (drawn.has(ent) || seen.has(ent)) continue;
      seen.add(ent);
      const d = frame.viewport(box);
      if (d) extents.push(...own([d], ent));
    }
  /* **A pin for a place that was chosen, and for no other.** */
  const pins = [], plotted = new Set();
  for (const i of known)
    for (const [lon, lat] of E[i].points) {
      if (plotted.has(i)) continue;
      plotted.add(i);
      const [x, y] = frame.point(lon, lat);
      pins.push([x, y, E[i].canonical, i]);
      onMap.add(i);
    }
  /* What the tree lists besides, unpainted until its name is rested on, and not *on the
     map*: that is what folds its row. */
  for (const i of uniq([...held, ...[...known, ...held].flatMap(a => E[a].children)])) {
    if (!(i in E) || !E[i].own || onMap.has(i)) continue;
    if (E[i].points.length && !E[i].shapes.length)
      pins.push([...frame.point(...E[i].points[0]), '', i]);
    else {
      const d = frame.viewport(E[i].own);
      if (d) extents.push(...owned([d], i));
    }
  }
  layers.extents = extents;

  out.tree = mapTree(atlas, known, hidden, held, onMap);
  /* `basin` where every live subject's shape is a watershed. `every` on an empty list is
     true, so emptiness is tested first. */
  const shapes = live.flatMap(i => E[i].shapes);
  const mark = shapes.length && shapes.every(s => s.startsWith('watershed:')) ? 'basin' : '';
  out.svg = render(frame, layers, pins, mark);
  return out;
}

/* --- the markup: the pane, and an entry's own map --- */

/* Each entry's address is the one the atlas records (`addresses.entity`), never one
   built here from its id. */
const addressed = (base, atlas) => id => {
  const e = atlas && atlas.entities[id];
  return e && e.path ? `${base}/${e.path}` : '';
};

/* **Out one container at a time, and back**, with the name of what the map shows: the
   container and what it was zoomed out from, never the whole chain, which is the tree's. */
function zoomHtml({views, level}) {
  if (views.length < 2) return '';
  const shows = views.slice(Math.max(0, level - 1), level + 1).reverse();
  const button = (step, sign, said) => {
    const to = views[level + step];
    return `<button data-zoom='${step}'${to ? ` title='${said} ${esc(to.name)}'` : ' disabled'} `
        + `aria-label='${to ? `${said} ${esc(to.name)}` : said}'>${sign}</button>`;
  };
  return `<div class='map-zoom'>${button(1, '−', 'zoom out to')}${button(-1, '+', 'zoom in to')}`
      + `<span aria-live='polite'>${shows.map(v => esc(v.name)).join(' › ')}</span></div>`;
}

/* The tree, one `row` a node before its class. `data-fold` is what the page reopens a fold
   by after a repaint. */
function treeHtml(tree, cls, row) {
  const node = n => {
    const id = esc(n.id);
    let li = `<li class='${n.selected ? 'sel' : ''} ${n.hidden ? 'off' : ''}'>${row(n, id)} `
        + `<span class='pill cls' data-ref='${id}'>${esc(n.cls)}</span>`;
    if (n.children.length || n.folded.length) {
      li += '<ul>' + n.children.map(node).join('');
      if (n.folded.length)
        li += `<li class='more'><details data-fold='${id}'><summary>${n.folded.length} more`
            + `</summary><ul>${n.folded.map(node).join('')}</ul></details></li>`;
      li += '</ul>';
    }
    return li + '</li>';
  };
  return tree.length ? `<div class='ent-tree ${cls}'><ul>${tree.map(node).join('')}</ul></div>` : '';
}

/* An entry's own map, in its card and its preview: nothing in it chooses or hides, and a
   name in its tree is a link like any other. What the outline rests on is said where it is
   not the entry's own, whose source the card's rows give. */
export function entryHtml(ctx, base, atlas) {
  if (!ctx.svg) return '';
  const ref = addressed(base, atlas);
  const {basis} = ctx.subjects[0];
  const said = ['shape', 'point'].includes(basis.kind) ? '' : basisHtml(basis);
  return ctx.svg + zoomHtml(ctx) + (said ? `<div class='meta'>${said}</div>` : '')
      + treeHtml(ctx.tree, 'own-tree', (n, id) =>
          `<a class='node ent' data-ref='${id}' href='${esc(ref(n.id))}'>${esc(n.canonical)}</a>`);
}

/* The pane's markup. Every string from the store goes through `esc`. */
export function paneHtml(ctx, base, atlas) {
  const ref = addressed(base, atlas);
  let h = '';
  /* Whose cards to fetch, beyond the `data-ent`s below. */
  if (ctx.warm.length) h += `<span hidden class='warm' data-warm='${esc(ctx.warm.join(' '))}'></span>`;
  /* What the map accepted, not what was asked for: a click opens the card when its place
     is not in here. */
  h += `<span hidden class='drawn' data-drawn='${esc(ctx.drawn.join(' '))}' `
     + `data-sel='${esc(ctx.subjects.map(s => s.id).join(' '))}'></span>`;
  if (!ctx.subjects.length) return h + `<p>No entry for <code>${esc(ctx.ident)}</code>.</p>`;
  const rec = ctx.rec;
  h += rec ? `<h4>${esc(rec.canonical)}</h4>` : `<h4>${ctx.subjects.length} places</h4>`;
  if (!ctx.svg) {
    h += "<p class='meta'>" + (rec
        ? 'Nothing to draw: no location is recorded for this or for anything beneath it.'
          + (ctx.absent_note ? ' ' + esc(ctx.absent_note) : '')
        : 'Nothing to draw: everything on this map is hidden, or has no location recorded.')
        + '</p>';
  } else {
    if (rec) h += `<div class='meta'>${basisHtml(ctx.basis)}${ctx.parent
        ? ` · inside <a class='ent' data-ref='${esc(ctx.parent.id)}' href='${esc(ref(ctx.parent.id))}'>`
          + `${esc(ctx.parent.canonical)}</a>` : ''}</div>`;
    h += ctx.svg + zoomHtml(ctx);
  }
  /* **The name toggles, the `¶` reads, the `●` paints.** */
  return h + treeHtml(ctx.tree, 'map-tree', (n, id) => {
    const href = esc(ref(n.id));
    return `<a class='entry' data-ref='${id}' href='${href}' title='the entry'
            aria-label='the entry'>&para;</a>`
        + `<button class='hide' data-ref='${id}' title='${n.hidden ? 'paint this again'
            : 'do not paint this'}' aria-label='${n.hidden ? 'paint this again'
            : 'do not paint this'}'>${n.hidden ? '◌' : '●'}</button>`
        + `<a class='node' data-ref='${id}' href='${href}'>${esc(n.canonical)}</a>`;
  });
}

/* The caption says what the outline rests on (`edition_ui._basis`). Each kind is named; an
   unknown one says nothing, never another kind's claim. */
function basisHtml(b) {
  const more = b.more ? ` and ${b.more} more` : '';
  switch (b.kind) {
    case 'shape':
      return `${esc(b.name || 'outline')}${b.km2 ? ` · ${esc(b.km2)} km²` : ''} · `
          + `${esc(b.source)}${b.more ? ` · and ${b.more} more` : ''}`;
    case 'point':
      return `a point at ${esc(b.lat)}, ${esc(b.lon)} — no source draws a boundary for it`;
    case 'transcluded':
      return `shown at the extent of ${esc(b.name)}${more} — the boundary drawn is `
          + 'theirs and not one claimed for this';
    case 'inherited':
      return `shown at the extent of ${esc(b.name)} — a subgroup lives inside `
          + "its people's area, so this bounds it without drawing a boundary anybody "
          + 'has claimed';
    case 'framed':
      return 'framed by what lies beneath it — no source draws a boundary for this';
    default:
      return '';
  }
}
