// The mount prefix, which every URL below starts with: the editors share one server.
const B = ST.base;
const T = {}, KEY = {};
CFG.types.forEach(t => { T[t.label] = t; KEY[t.key] = t.label; });
const ACT = {};
for (const [name, k] of Object.entries(CFG.actions || {}))
  if (!name.startsWith('_')) ACT[k] = name;
// The figure track's actions join the same map: the config loader refuses a key bound
// twice across the namespaces.
for (const [name, k] of Object.entries((CFG.figures || {}).actions || {}))
  if (!name.startsWith('_')) ACT[k] = name;
const FKEY = {};
((CFG.figures || {}).types || []).forEach(t => { FKEY[t.key] = t.label; });

let S = {
  zones: ST.zones.map(z => ({...z})),
  cur: null, col: 0, pending: null, hoverY: null, inside: false,
  hover: -1, sel: -1, nearEdge: null,
  // A machine proposal must open **clean**. Navigation saves whatever is dirty on the way
  // out, so a proposal dirty on arrival would let the arrow keys promote predictions into
  // ground truth unread. Promoting one takes an edit or an explicit save.
  chain: true, dirty: false, split: ST.split, exempt: ST.exempt.slice(),
  issues: [], drag: null, nudge: ST.anchor.nudge || 0,
  ink: (ST.uncovered || []).map(b => ({...b})),
  inkEx: (ST.ink_exempt || []).map(r => ({...r})),
  // ---- the figure track, parallel to everything above --------------------
  // `figTrack` switches what the pointer does, never what is drawn: both layers render,
  // the one not being edited dimmed.
  // `figsDirty` is separate from `dirty` so that a pure zone edit sends no `figs` key: see
  // `save`.
  figTrack: false, figs: (ST.figs || []).map(f => ({...f})),
  figCur: null, figSel: -1, figHover: -1, figDrag: null, figsDirty: false,
  figExempt: Object.assign({}, ST.fig_exempt || {}), figPending: null, capBeside: false,
  figResize: null, figMove: null, figGrab: null,
  hoverX: null,
};
const FT = {};
((CFG.figures || {}).types || []).forEach(t => { FT[t.label] = t; });
const FIG_ACTIONS = (CFG.figures || {}).actions || {};
let zoom = parseFloat(localStorage.getItem('zonesZoom') || '0') || 0;

const img = document.getElementById('img'), ov = document.getElementById('ov');
const stage = document.getElementById('stage'), wrap = document.getElementById('wrap');
const VIEW = Object.assign({column_margin: 0.10, edge_band_px: 80,
                            edge_overlap_px: 140}, CFG.view || {});
// The opacity of the track you are *not* editing. A page carries many more zones than
// figure boxes, so the zone layer has to go much quieter than the other way round.
const FIGV = Object.assign({dim_zones: 0.14, dim_figs: 0.45},
                           (CFG.figures || {}).view || {});

// ---- column geometry: measured on the server off this page's own ink, then shifted by
// the manual nudge. Never a per-part constant: the column's width is stable but its
// position drifts up to 236 px inside one part.
function windows() {
  return ST.columns.map(w => ({x0: w.x0 - (ST.anchor.nudge || 0) + S.nudge,
                               x1: w.x1 - (ST.anchor.nudge || 0) + S.nudge}));
}
function win() {
  const w = windows();
  return w[Math.min(S.col, w.length - 1)];
}
function zoneX(z) {
  if (z.column === null || z.column === undefined) return {x0: z.x0, x1: z.x1};
  const w = windows();
  return w[Math.min(z.column, w.length - 1)];
}

// ---- fit: default is the text column at the viewport's width, zoom steps from there
function applyZoom() {
  // The margin either side keeps the column's edges visible, so a bad anchor is obvious.
  const w = win();
  const colW = (w.x1 - w.x0) * (1 + 2 * VIEW.column_margin);
  const fit = (wrap.clientWidth - 20) / colW;
  const s = zoom ? fit * Math.pow(1.25, zoom) : fit;
  const px = Math.round(ST.page.w * s) + 'px';
  const hpx = Math.round((ST.content.y1 - ST.content.y0) * s) + 'px';
  // Only when the size changed: on every render it would fight the editor's own
  // horizontal scrolling.
  if (stage.style.width !== px || stage.style.height !== hpx) {
    stage.style.width = px;
    stage.style.height = hpx;
    // The image keeps its full height and is slid up behind the clip, so its
    // `getBoundingClientRect()`, which `yAt` reads, still describes the whole page.
    img.style.top = Math.round(-ST.content.y0 * s) + 'px';
    requestAnimationFrame(centreColumn);
  }
  return s;
}

// Centre the column horizontally, not the page: the text can sit well off-centre.
function centreColumn() {
  const r = img.getBoundingClientRect();
  if (!r.width) return;
  const w = win(), s = r.width / ST.page.w;
  const mid = (w.x0 + w.x1) / 2 * s;
  wrap.scrollLeft = Math.max(0, mid - wrap.clientWidth / 2 + 10);
}

// ---- hover the top or bottom edge to jump a screen, instantly
//
// A jump, not a scroll: at this zoom the leaf is about two screens tall.
// `edge_overlap_px` of the old view is kept so the join is readable.
//
// Armed once per entry into the band: after a jump the cursor is still inside it, and
// would page again on the next mouse move.
let edgeArmed = true;
function edgeScroll(clientY) {
  const r = wrap.getBoundingClientRect(), band = VIEW.edge_band_px;
  const inTop = clientY - r.top < band, inBot = r.bottom - clientY < band;
  if (!inTop && !inBot) { edgeArmed = true; return; }
  if (!edgeArmed) return;
  edgeArmed = false;
  const step = Math.max(80, wrap.clientHeight - VIEW.edge_overlap_px);
  wrap.scrollTop += inTop ? -step : step;
}
function edgeStop() { edgeArmed = true; }
function yAt(ev) {
  const r = img.getBoundingClientRect();
  return Math.max(0, Math.min(ST.page.h,
    Math.round((ev.clientY - r.top) * (ST.page.h / r.height))));
}
// The figure track's pointer. A pair, where a zone takes only a y from the pointer.
function ptAt(ev) {
  const r = img.getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(ST.page.w,
       Math.round((ev.clientX - r.left) * (ST.page.w / r.width)))),
    y: yAt(ev),
  };
}
// A picture's turn, as its label says it. A recorded one is a fact (`↻90°`, or `upright`
// for a ruled 0); a caption's suggestion on a box nobody has ruled gets a `?`.
function turnLabel(f) {
  if (f.label !== 'GraphicZone') return '';
  if (f.turn === 0) return ' · upright';
  if (f.turn) return ` · ↻${f.turn}°`;
  if (f.turn_hint) return ` · ↻${f.turn_hint.turn}°?`;
  return '';
}

// The arrow `render` draws from the box's centre towards a picture's top. A turn of N
// clockwise stands the picture up, so its top is N anticlockwise of the page's: 90 is the
// left edge, 180 the foot, 270 the right. Solid for a ruling, `upright` included; dashed
// and faint for a suggestion nobody has ruled. Drawn twice, a dark stroke under the type
// colour, to show over any photograph. `dim` is the layer's opacity.
function turnArrow(f, dim) {
  if (f.label !== 'GraphicZone') return '';
  const ruled = f.turn != null;
  const t = ruled ? f.turn : (f.turn_hint ? f.turn_hint.turn : null);
  if (t == null) return '';
  const [dx, dy] = {0: [0, -1], 90: [-1, 0], 180: [0, 1], 270: [1, 0]}[t] || [0, 0];
  if (!dx && !dy) return '';
  const cx = (f.x0 + f.x1) / 2, cy = (f.y0 + f.y1) / 2;
  const half = (dx ? f.x1 - f.x0 : f.y1 - f.y0) / 2;
  const len = half * 0.8, head = Math.max(40, Math.min(160, half * 0.35));
  const w = Math.max(12, head * 0.28);
  const tx = cx + dx * len, ty = cy + dy * len;         // the tip
  const bx = tx - dx * head, by = ty - dy * head;       // the head's base
  const px = -dy * head * 0.6, py = dx * head * 0.6;    // across the shaft
  const c = FT[f.label] ? FT[f.label].color : '#999';
  const dash = ruled ? '' : `stroke-dasharray="${w * 2} ${w * 1.5}"`;
  const op = ruled ? dim : dim * 0.6;
  const shaft = (col, sw) => `<line x1="${cx - dx * len * 0.5}" y1="${cy - dy * len * 0.5}"
     x2="${bx}" y2="${by}" stroke="${col}" stroke-width="${sw}"
     stroke-linecap="round" ${dash} style="opacity:${op}"/>`;
  const tip = (col, sw) => `<polygon points="${tx},${ty} ${bx + px},${by + py}
     ${bx - px},${by - py}" fill="${col}" stroke="${col === c ? 'none' : col}"
     stroke-width="${sw}" stroke-linejoin="round" style="opacity:${op}"/>`;
  return shaft('#111', w + 10) + tip('#111', 10) + shaft(c, w) + tip(c, 0);
}

// Topmost box under a point: the one drawn last.
function figHit(p) {
  for (let i = S.figs.length - 1; i >= 0; i--) {
    const f = S.figs[i];
    if (p.x >= f.x0 && p.x <= f.x1 && p.y >= f.y0 && p.y <= f.y1) return i;
  }
  return -1;
}
// Arm the caption's **first corner** off the picture just committed, and ask for the
// opposite one: `resume()` in two dimensions. Never a whole rectangle, whose height would
// be a guess, since captions run from one line to five.
//
// The corner is the picture's bottom-left, or its top-right under `caption_beside`, for
// the captions set vertically alongside.
function armCaption(fig) {
  const cap = ((CFG.figures || {}).types || [])
    .find(t => t.auto_place && t.auto_place.after === fig.label);
  if (!cap) { S.figPending = null; return; }
  S.figPending = S.capBeside
    ? {label: cap.label, x: fig.x1, y: fig.y0, from: fig}
    : {label: cap.label, x: fig.x0, y: fig.y1, from: fig};
  S.figCur = cap.label;
}
function addFig(box) {
  S.figs.push(box);
  S.figsDirty = true; S.figSel = -1;
  if (box.label === 'GraphicZone') armCaption(box); else S.figPending = null;
}
// ---- resizing a committed box
//
// Eight handles, not four corners: a caption's *height* is the commonest adjustment, and
// that wants an edge.
//
// Handles are there only on the hovered or selected box, so a plain drag anywhere else
// still means "draw a new box".
const HANDLES = [['nw', 0, 0], ['n', .5, 0], ['ne', 1, 0],
                 ['w', 0, .5], ['e', 1, .5],
                 ['sw', 0, 1], ['s', .5, 1], ['se', 1, 1]];

function grabPx() {
  // In page coordinates, scaled so the grab area keeps its size on screen at any zoom.
  const r = img.getBoundingClientRect();
  const scale = r.width ? ST.page.w / r.width : 1;
  return Math.max(12, ((CFG.figures || {}).handle_px || 14) * scale);
}

function figTarget() {
  return S.figSel >= 0 ? S.figSel : S.figHover;
}

function handleAt(p) {
  const i = figTarget();
  if (i < 0) return null;
  const f = S.figs[i], g = grabPx();
  for (const [name, fx, fy] of HANDLES) {
    const hx = f.x0 + (f.x1 - f.x0) * fx, hy = f.y0 + (f.y1 - f.y0) * fy;
    if (Math.abs(p.x - hx) <= g && Math.abs(p.y - hy) <= g)
      return {i, name};
  }
  return null;
}

// Apply a handle drag. Each letter moves the edge it names and nothing else.
function resizeTo(f, name, p) {
  if (name.includes('n')) f.y0 = p.y;
  if (name.includes('s')) f.y1 = p.y;
  if (name.includes('w')) f.x0 = p.x;
  if (name.includes('e')) f.x1 = p.x;
  // Dragging an edge past its opposite inverts the box: normalise, not clamp, so the
  // gesture carries on through the flip.
  if (f.x0 > f.x1) { const t = f.x0; f.x0 = f.x1; f.x1 = t; }
  if (f.y0 > f.y1) { const t = f.y0; f.y0 = f.y1; f.y1 = t; }
}

// The rectangle an armed corner and the cursor describe between them.
function pendingRect() {
  if (!S.figPending || S.hoverX === null || S.hoverY === null) return null;
  const p = S.figPending;
  return {label: p.label,
          x0: Math.min(p.x, S.hoverX), x1: Math.max(p.x, S.hoverX),
          y0: Math.min(p.y, S.hoverY), y1: Math.max(p.y, S.hoverY)};
}
// ---- the caption-count rule, transcribed from zones_config.fig_warnings. Keep the two in
// step: harness/tests/test_zones_ui.py checks only that the rule's id is here.
function figWarnings() {
  const on = new Set(((CFG.figures || {}).rules || []).map(r => r.id));
  const out = [];
  if (on.has('captions-lte-figures')) {
    const nf = S.figs.filter(f => f.label === 'GraphicZone').length;
    const nc = S.figs.filter(f => f.label === 'GraphicZone-FigDesc').length;
    if (nc > nf)
      out.push({rule: 'captions-lte-figures',
                detail: `${nc} captions to ${nf} ${nf === 1 ? 'picture'
                        : 'pictures'} — this book never sets more`,
                exempted: 'captions-lte-figures' in S.figExempt});
  }
  return out;
}

// ---- the order rules, transcribed from zones_config.order_warnings.
// harness/tests/test_zones_order.py reads this file and compares the rule sets both ways:
// a rule added there has to be added here, with a record of the same shape, since the
// banner is drawn from either.
function orderWarnings() {
  const on = new Set((CFG.order_rules || []).map(r => r.id));
  const rank = l => (T[l] ? T[l].rank : null);
  const zs = S.zones.slice().sort((a, b) => a.y0 - b.y0);
  const out = [];
  const warn = (rule, detail) =>
    out.push({rule, detail, exempted: S.exempt.includes(rule)});
  if (on.has('title-first')) {
    const i = zs.findIndex(z => rank(z.label) === 0);
    if (i > 0) warn('title-first',
      `${zs[i].label} at y=${zs[i].y0} is below ${zs[0].label} at y=${zs[0].y0}`);
  }
  if (on.has('rank-monotone')) {
    const r = zs.filter(z => rank(z.label) !== null && rank(z.label) !== undefined);
    for (let i = 1; i < r.length; i++)
      if (rank(r[i].label) < rank(r[i - 1].label))
        warn('rank-monotone',
          `${r[i].label} (rank ${rank(r[i].label)}) at y=${r[i].y0} follows ` +
          `${r[i-1].label} (rank ${rank(r[i-1].label)}) at y=${r[i-1].y0}`);
  }
  if (on.has('max-per-page'))
    for (const t of CFG.types) {
      if (!t.max_per_page) continue;
      const n = zs.filter(z => z.label === t.label).length;
      if (n > t.max_per_page)
        warn('max-per-page',
          `${t.label} occurs ${n} times, max_per_page is ${t.max_per_page}`);
    }
  return out;
}

// ---- render
function render() {
  applyZoom();
  const P = ST.page, C = ST.content, parts = [];
  // The viewBox is the cropped band, so everything below still draws in page coordinates.
  parts.push(`<svg xmlns="http://www.w3.org/2000/svg"
    viewBox="0 ${C.y0} ${P.w} ${C.y1 - C.y0}"
    preserveAspectRatio="none" width="100%" height="100%">`);
  // ---- how loud the *other* track is ------------------------------------
  // Dimmed, not hidden: where the text sits is how you judge where a picture ends.
  //
  // The ink bands are deliberately **not** dimmed with the zones: on the figure track an
  // unaccounted band is often the undeclared picture you are about to draw (`1-191`).
  const zoneDim = S.figTrack ? (FIGV.dim_zones ?? 0.14) : 1;
  // the live column guide, so the measure a click will use is never a surprise
  const w = win();
  parts.push(`<rect x="${w.x0}" y="${C.y0}" width="${w.x1 - w.x0}"
     height="${C.y1 - C.y0}" fill="none" stroke="var(--accent)" stroke-width="2"
     stroke-dasharray="14 10" opacity="${.38 * zoneDim}"/>`);
  parts.push(`<g opacity="${zoneDim}">`);
  const dragging = new Set((S.drag || []).map(g => g.i));
  S.zones.forEach((z, i) => {
    const g = zoneX(z), t = T[z.label], c = t ? t.color : '#999';
    const bad = z.column === null || z.column === undefined;
    const picked = i === S.sel;
    const on = picked || i === S.hover || dragging.has(i);
    parts.push(`<rect x="${g.x0}" y="${z.y0}" width="${g.x1 - g.x0}"
       height="${z.y1 - z.y0}" fill="${c}" fill-opacity="${on ? .30 : .17}"
       stroke="${c}" stroke-width="${bad ? 6 : (on ? 6 : 3)}"
       ${bad ? 'stroke-dasharray="12 8"' : ''}/>`);
    // A selection outlives the pointer, so it has a mark hovering does not give.
    if (picked)
      parts.push(`<rect x="${g.x0 + 10}" y="${z.y0 + 10}"
         width="${g.x1 - g.x0 - 20}" height="${z.y1 - z.y0 - 20}" fill="none"
         stroke="var(--fg)" stroke-width="3" stroke-dasharray="16 10"/>`);
    parts.push(`<rect x="${g.x0}" y="${z.y0}" width="${g.x1 - g.x0}" height="4"
       fill="${c}"/>`);
    parts.push(`<text x="${g.x0 + 10}" y="${z.y0 + 42}" font-size="34"
       fill="${c}" font-family="ui-sans-serif,sans-serif">${i + 1}. ${
       t ? t.name : z.label}${bad ? ' [off-measure]' : ''}</text>`);
    // **A band the review agent changed says so, and says why**: the `llm` view is the
    // machine's bands with an agent's edits applied, and an unmarked edit would read as
    // the machine's own. `why` never reaches a save.
    if (z.why && z.why.length) {
      const why = z.why.join(' · ').replace(/&/g, '&amp;').replace(/</g, '&lt;');
      parts.push(`<g><title>${why}</title><rect x="${g.x1 - 150}" y="${z.y0 + 8}"
         width="140" height="44" rx="8" fill="var(--fg)" opacity=".85"/>
         <text x="${g.x1 - 80}" y="${z.y0 + 40}" font-size="30" text-anchor="middle"
         fill="var(--bg)" font-family="ui-sans-serif,sans-serif">llm</text></g>`);
    }
    // Grab handles for the shift-drag, on the hovered or selected zone.
    if (on) {
      const hw = 46, hh = 14;
      for (const y of [z.y0, z.y1])
        parts.push(`<rect x="${(g.x0 + g.x1) / 2 - hw}" y="${y - hh / 2}"
           width="${hw * 2}" height="${hh}" rx="6" fill="${c}"
           fill-opacity=".9"/>`);
    }
  });
  parts.push('</g>');
  // Ink the zones do not account for. Under the preview, so it never hides what is being
  // placed, and hatched so it does not read as a zone. **Outside the dimming group**: see
  // `zoneDim` above.
  parts.push(`<defs><pattern id="hatch" width="18" height="18"
     patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
     <rect width="18" height="18" fill="var(--warn)" fill-opacity=".12"/>
     <line x1="0" y1="0" x2="0" y2="18" stroke="var(--warn)" stroke-width="6"
       stroke-opacity=".5"/></pattern></defs>`);
  // A `mark` is ink the check measured not to be type (a blot, a divider, the
  // leaf's edge) and raises nothing: drawn faint, like a ruling, with its reason.
  // A live band is drawn at least INK_MIN_H page px tall about its centre, or it would be
  // a sliver on the ink it marks.
  const INK_MIN_H = 60;
  S.ink.forEach(b => {
    const ex = inkExcuse(b);
    const mk = !ex && b.mark;
    const faint = ex || mk;
    const h = faint ? b.height : Math.max(b.height, INK_MIN_H);
    const y = b.vpos + b.height / 2 - h / 2;
    parts.push(`<rect x="${w.x0 - 40}" y="${y}" width="${w.x1 - w.x0 + 80}"
       height="${h}" fill="url(#hatch)" stroke="var(--warn)"
       stroke-width="${faint ? 2 : 4}" stroke-dasharray="${faint ? '10 8' : ''}"
       opacity="${faint ? (mk ? .3 : .5) : 1}"/>`);
    parts.push(`<text x="${w.x1 + 50}" y="${b.vpos + b.height / 2 + 12}"
       font-size="32" fill="var(--warn)" font-family="ui-sans-serif,sans-serif"
       opacity="${faint ? .6 : 1}">${ex ? '✓ ' + esc(ex.note)
       : mk ? 'mark: ' + esc(b.mark) : 'unaccounted ink — i'}</text>`);
  });

  // ---- the figure layer ---------------------------------------------------
  // Always drawn, dimmed when the pointer is not on this track. Free rectangles: x comes
  // from the box, never from `win()`.
  S.figs.forEach((f, i) => {
    const t = FT[f.label], c = t ? t.color : '#999';
    const on = S.figTrack && (i === S.figSel || i === S.figHover);
    const dim = S.figTrack ? 1 : (FIGV.dim_figs ?? 0.45);
    parts.push(`<rect x="${f.x0}" y="${f.y0}" width="${f.x1 - f.x0}"
       height="${f.y1 - f.y0}" fill="${c}" fill-opacity="${on ? .26 : .12}"
       stroke="${c}" stroke-width="${on ? 6 : 3}" opacity="${dim}"
       ${ST.fig_proposal ? 'stroke-dasharray="18 10"' : ''}/>`);
    parts.push(`<text x="${f.x0 + 10}" y="${f.y0 + 42}" font-size="34"
       fill="${c}" opacity="${dim}" font-family="ui-sans-serif,sans-serif"
       >${t ? t.name : f.label}${ST.fig_proposal ? ' (proposed)' : ''}${
       turnLabel(f)}</text>`);
    const up = turnArrow(f, dim);
    if (up) parts.push(up);
    // Grab handles (`HANDLES`), on the hovered or selected box only.
    if (on) {
      const g = grabPx() * 0.8;
      for (const [name, fx, fy] of HANDLES) {
        const hx = f.x0 + (f.x1 - f.x0) * fx, hy = f.y0 + (f.y1 - f.y0) * fy;
        const live = S.figGrab && S.figGrab.i === i && S.figGrab.name === name;
        parts.push(`<rect x="${hx - g}" y="${hy - g}" width="${g * 2}"
           height="${g * 2}" rx="4" fill="${live ? 'var(--fg)' : c}"
           stroke="var(--bg)" stroke-width="3"/>`);
      }
    }
  });
  // The armed corner, drawn wherever the pointer is, and the box it and the cursor
  // describe. Nothing is committed until a click.
  if (S.figPending) {
    const p = S.figPending;
    const c = FT[p.label] ? FT[p.label].color : 'var(--accent)';
    const pr = pendingRect();
    if (pr)
      parts.push(`<rect x="${pr.x0}" y="${pr.y0}" width="${pr.x1 - pr.x0}"
         height="${pr.y1 - pr.y0}" fill="${c}" fill-opacity=".18" stroke="${c}"
         stroke-width="4" stroke-dasharray="14 9"/>`);
    // The corner itself. Direction-neutral, since the opposite corner may be put anywhere;
    // ringed, to show against both a white margin and a halftone.
    parts.push(`<circle cx="${p.x}" cy="${p.y}" r="15" fill="${c}"
       stroke="var(--bg)" stroke-width="5"/>`);
  }
  if (S.figDrag) {
    const d = S.figDrag, c = S.figCur && FT[S.figCur] ? FT[S.figCur].color
                                                     : 'var(--accent)';
    parts.push(`<rect x="${d.x0}" y="${d.y0}" width="${d.x1 - d.x0}"
       height="${d.y1 - d.y0}" fill="${c}" fill-opacity=".22" stroke="${c}"
       stroke-width="4"/>`);
  }

  const pv = preview();
  if (pv && !S.figTrack) {
    const c = S.cur && T[S.cur] ? T[S.cur].color : 'var(--accent)';
    parts.push(`<rect x="${w.x0}" y="${pv[0]}" width="${w.x1 - w.x0}"
       height="${pv[1] - pv[0]}" fill="${c}" fill-opacity=".22" stroke="${c}"
       stroke-width="3"/>`);
  }
  if (S.pending !== null) {
    // The anchor, over its own band and any zone, and drawn wherever the pointer is.
    const c = S.cur && T[S.cur] ? T[S.cur].color : 'var(--accent)';
    parts.push(`<line x1="0" y1="${S.pending}" x2="${P.w}" y2="${S.pending}"
       stroke="${c}" stroke-width="4"/>`);
  }
  // The cursor guide, only while the pointer is on the page. **A crosshair on the figure
  // track, a single rule on the zone track**, where a zone takes only a y; it is also what
  // says which track is live.
  if (S.inside && S.hoverY !== null) {
    const c = S.figTrack && S.figCur && FT[S.figCur]
            ? FT[S.figCur].color : 'var(--accent)';
    parts.push(`<line x1="0" y1="${S.hoverY}" x2="${P.w}" y2="${S.hoverY}"
       stroke="${c}" stroke-width="2" opacity=".8"/>`);
    if (S.figTrack && S.hoverX !== null)
      parts.push(`<line x1="${S.hoverX}" y1="${C.y0}" x2="${S.hoverX}"
         y2="${C.y1}" stroke="${c}" stroke-width="2" opacity=".8"/>`);
  }
  parts.push('</svg>');
  ov.innerHTML = parts.join('');
  bar();
  trackChips();
  issues();
}

function bar() {
  // The track pill, and the swatch, which reads off whichever track is live.
  const tp = document.getElementById('track');
  const figT = S.figTrack ? FT[S.figCur] : null;
  tp.textContent = S.figTrack ? 'FIGURES' : 'zones';
  tp.className = 'pill' + (S.figTrack ? ' on' : '');
  tp.title = `${CFG.actions.toggle_track || (FIG_ACTIONS.toggle_track || 'b')}`
           + ' switches track';
  if (S.figTrack) tp.style.background = figT ? figT.color : '';
  else tp.style.background = '';

  const t = S.figTrack ? figT : (S.cur ? T[S.cur] : null);
  document.getElementById('swatch').style.background = t ? t.color : 'transparent';
  document.getElementById('cur').textContent =
    t ? t.name : (S.figTrack ? '(no figure type)' : '(no type)');
  const anc = document.getElementById('anchor');
  anc.textContent = (ST.anchor.measured ? 'anchored' : ST.anchor.source) +
    (S.nudge ? ` ${S.nudge > 0 ? '+' : ''}${S.nudge}` : '');
  anc.className = 'pill' + (ST.anchor.measured ? '' : ' on');
  const w = windows();
  document.getElementById('col').textContent =
    w.length > 1 ? `col ${S.col + 1}/${w.length}` : '1 col';
  const sp = document.getElementById('split');
  // `train`/`eval` are bookkeeping about a text page; a leaf kind is a ruling, and is
  // glossed.
  const leaf = (CFG.leaf_kinds || []).some(x => x.kind === S.split);
  sp.textContent = leaf ? `${S.split} — not a text page` : S.split;
  sp.className = 'pill' + (S.split === 'train' ? '' :
                           S.split === 'eval' ? ' on' : ' off');
  const ch = document.getElementById('chain');
  ch.textContent = 'chain'; ch.className = 'pill' + (S.chain ? ' on' : '');
  document.getElementById('count').textContent = S.figTrack
    ? (S.figs.length + ' box' + (S.figs.length === 1 ? '' : 'es') +
       (S.figsDirty ? ' •' : ''))
    : (S.zones.length + ' zone' + (S.zones.length === 1 ? '' : 's') +
       (S.dirty ? ' •' : ''));
  // Say what is under the cursor and what can be done to it.
  const tgt = document.getElementById('target');
  if (S.figTrack) {
    // The zone affordances below are all false on this track.
    const j = S.figSel >= 0 ? S.figSel : S.figHover;
    if (S.figPending)
      tgt.textContent = 'corner set at the picture’s '
        + (S.capBeside ? 'top-right' : 'foot')
        + ' · click the opposite corner · '
        + (FIG_ACTIONS.caption_beside || 'B') + ' moves it beside · '
        + 'right-click drops it';
    else if (j >= 0) {
      const f = S.figs[j], ft = FT[f.label];
      tgt.textContent = `${ft ? ft.name : f.label} · `
        + (S.figGrab ? 'drag the handle to resize'
           : 'drag a handle to resize · shift-drag to move')
        + (S.figSel === j ? ' · a figure key retypes it · Esc deselects' : '')
        + ' · x deletes'
        + (f.label === 'GraphicZone'
           ? ` · ${FIG_ACTIONS.turn_figure || 'R'} turns it a quarter`
             + (f.turn == null && f.turn_hint
                ? ` (suggested ↻${f.turn_hint.turn}°: ${f.turn_hint.why})` : '')
           : '');
    } else {
      tgt.textContent = figT
        ? `drag to draw a ${figT.name}`
        : 'pick a figure type first';
    }
    tgt.className = S.figSel >= 0 ? 'sel' : '';
    document.querySelectorAll('.tk').forEach(el =>
      el.classList.toggle('sel', el.dataset.track === 'fig'
                                 && el.dataset.label === S.figCur));
    return;
  }
  const i = target();
  // The boundary case first, because there a click *overrides* selecting.
  if (S.nearEdge !== null && S.pending === null) {
    tgt.textContent = `edge at ${S.nearEdge} · click starts a zone here`;
    tgt.className = 'sel';
  } else if (i >= 0) {
    const z = S.zones[i], t = T[z.label];
    tgt.textContent = `#${i + 1} ${t ? t.name : z.label} · ` +
      (S.sel === i ? 'press a type key to change it · Esc deselects'
                   : 'click to select · shift+key retypes') +
      ' · x deletes';
    tgt.className = S.sel === i ? 'sel' : '';
  } else { tgt.textContent = ''; tgt.className = ''; }
  document.querySelectorAll('.tk').forEach(el =>
    el.classList.toggle('sel', el.dataset.track !== 'fig'
                               && el.dataset.label === S.cur));
}

// The chips of the track you are not on go quiet: their keys are not live.
function trackChips() {
  document.querySelectorAll('.tk').forEach(el => {
    const mine = (el.dataset.track === 'fig') === S.figTrack;
    el.style.opacity = mine ? '1' : String(FIGV.dim_figs ?? 0.45);
  });
}

function issues() {
  const all = S.issues.length ? S.issues : orderWarnings().map(w => ({...w, kind: 'w'}));
  document.getElementById('issues').innerHTML = all.map(w =>
    `<div class="iss ${w.kind === 'e' ? 'e' : 'w'}${w.exempted ? ' x' : ''}">` +
    `${w.rule}: ${w.detail}${w.exempted ? ' — exempted' : ''}</div>`).join('');
  // `#wrap` ends above the strip, so the page's foot scrolls clear of it.
  document.body.style.setProperty('--issh',
    document.getElementById('issues').offsetHeight + 'px');
}

/* The message bar at the foot (`editor.css`). `textContent = ''` removes the child node,
   which `#msg:empty` needs to hide it; `--msgh` lifts `#issues` clear of it. */
function say(m, cls) {
  const el = document.getElementById('msg');
  el.textContent = m || '';
  el.className = m ? (cls || '') : '';
  document.body.style.setProperty('--msgh', m ? el.offsetHeight + 'px' : '0px');
}
// Click to dismiss; a message is never timed out.
document.getElementById('msg').addEventListener('click', () => say(''));

// ---- editing
// A type may declare its own height, for a shape the book repeats at one size, such as
// the running title. It is then placed with one click.
function autoH() {
  const t = T[S.cur];
  return (t && t.default_height) || 0;
}
function gapAfter(label) {
  const t = T[label];
  return (t && t.gap_after) || 0;
}
// Whether the chain carries on past this type at all. Default true; off for the types
// that end the column (footnotes, the signature line) and for the catch-all, whose
// neighbours are unpredictable.
function chainAfter(label) {
  const t = T[label];
  return !t || t.chain_after !== false;
}
// Where the chain resumes after a zone of this type: its foot plus its `gap_after`. Null
// when the type ends the chain.
function resume(label, y1) {
  return chainAfter(label) ? y1 + gapAfter(label) : null;
}

function place(y0, y1) {
  if (!S.cur) { say('pick a type first', 'bad'); return; }
  S.zones.push({label: S.cur, y0, y1, column: S.col});
  S.pending = S.chain ? resume(S.cur, y1) : null;
  S.sel = -1; S.dirty = true; S.issues = [];
  const nxt = (CFG.auto_select.after || {})[S.cur];
  if (nxt) S.cur = nxt;
  render();
}

// The band a click would commit right now, or null.
function preview() {
  const h = autoH();
  if (S.pending !== null) {
    if (h) return [S.pending, S.pending + h];
    if (S.hoverY === null) return null;
    return [Math.min(S.pending, S.hoverY), Math.max(S.pending, S.hoverY)];
  }
  // With no anchor set, a fixed-height band only tracks a pointer that is on the page.
  if (h && S.inside && S.hoverY !== null) return [S.hoverY, S.hoverY + h];
  return null;
}
function hit(y) {
  for (let i = S.zones.length - 1; i >= 0; i--)
    if (y >= S.zones[i].y0 && y <= S.zones[i].y1) return i;
  return -1;
}
function nearestEdge(i, y) {
  const z = S.zones[i];
  return Math.abs(y - z.y0) <= Math.abs(y - z.y1) ? 'y0' : 'y1';
}
// The exact y of an existing boundary within grabbing distance, or null.
//
// Deliberately stingier than `edgesAt`: the grab band is never more than a third of the
// zone's height, so that a zone's middle still selects it. Returns the boundary's own
// coordinate, not the click's, so a new zone starts flush against the old one.
function anchorAt(y) {
  const snap = 10 * pxPerScreen();
  let best = null;
  S.zones.forEach(z => {
    const band = Math.min(snap, (z.y1 - z.y0) / 3);
    for (const e of [z.y0, z.y1])
      if (Math.abs(y - e) <= band &&
          (best === null || Math.abs(e - y) < Math.abs(best - y))) best = e;
  });
  return best;
}
// Where `y` cuts zone `z`, or null where the line there already opens it.
//
// The line pointed at opens the lower half, and the cut falls midway between it and the
// line before: `zones_review.apply`'s rule for a split, and must stay so. Lines belong to
// the zone holding their centre. A zone with no lines (`lines` is empty on a page not yet
// read) is cut at the pointer itself.
function splitAt(z, lines, y) {
  const mid = l => (l[0] + l[1]) / 2;
  const mine = lines.filter(l => mid(l) >= z.y0 && mid(l) <= z.y1)
                    .sort((a, b) => mid(a) - mid(b));
  if (!mine.length) return Math.round(y);
  let k = 0;
  mine.forEach((l, i) => {
    if (Math.abs(mid(l) - y) < Math.abs(mid(mine[k]) - y)) k = i;
  });
  // Pieces of one printed row (a table's columns) stay on one side of the cut.
  while (k > 0 && mid(mine[k - 1]) >= mine[k][0]) k--;
  if (k === 0) return null;
  const up = mid(mine[k - 1]), dn = mid(mine[k]);
  const cut = Math.round((mine[k - 1][1] + mine[k][0]) / 2);
  return Math.max(Math.floor(up) + 1, Math.min(Math.ceil(dn) - 1, cut));
}
// What an edit acts on: the zone clicked, or failing that the one under the cursor.
function target() { return S.sel >= 0 ? S.sel : S.hover; }

// ---- keyboard selection
//
// `S.zones` is in the order the zones were drawn, and the array index is an identity. The
// arrows go by **reading order**, the only one visible on screen.
function byY() {
  return S.zones.map((z, i) => i).sort((a, b) => S.zones[a].y0 - S.zones[b].y0);
}
function below(i) {
  const o = byY(), k = o.indexOf(i);
  return k >= 0 && k < o.length - 1 ? o[k + 1] : -1;
}
// Clamped at both ends, not wrapped.
function stepSel(d) {
  if (!S.zones.length) return;
  const o = byY(), cur = target();
  // **From no selection, either arrow starts at the top.** `S.sel` must not be set at load
  // instead: a type key retypes the selected zone, so on arrival `p` would relabel the
  // running title.
  if (cur < 0) { S.sel = o[0]; }
  else {
    const k = o.indexOf(cur);
    S.sel = o[Math.min(o.length - 1, Math.max(0, k + d))];
  }
  S.hover = -1;
  revealZone(S.sel);
}
// Page-wise, like the edge hover. Steps until the zone is on screen; bounded, since a zone
// taller than the viewport can never satisfy the test, and then its top edge is the one
// to show.
function revealZone(i) {
  const z = S.zones[i];
  if (!z) return;
  const step = Math.max(80, wrap.clientHeight - VIEW.edge_overlap_px);
  const pad = VIEW.edge_overlap_px / 2;
  for (let n = 0; n < 40; n++) {
    // Re-read every pass, since the scroll below moves them.
    const r = img.getBoundingClientRect(), w = wrap.getBoundingClientRect();
    if (!r.height) return;
    const s = r.height / ST.page.h;
    const top = r.top + z.y0 * s, bot = r.top + z.y1 * s;
    const was = wrap.scrollTop;
    if (top < w.top + pad) wrap.scrollTop -= step;
    else if (bot > w.bottom - pad && top > w.top + pad) wrap.scrollTop += step;
    else break;
    if (wrap.scrollTop === was) break;   // hit an end; nothing more to show
  }
}

function esc(s) {
  return String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
}
// Matched on the band's midpoint, as the server does: the band is re-measured from the
// raster each run and its edges move by a pixel or two.
function inkExcuse(b) {
  const mid = b.vpos + b.height / 2;
  return S.inkEx.find(r => r.y0 <= mid && mid <= r.y1) || null;
}
function inkAt(y) {
  return S.ink.find(b => y >= b.vpos - 20 && y <= b.vpos + b.height + 20) || null;
}

// Page pixels per screen pixel.
function pxPerScreen() {
  const r = img.getBoundingClientRect();
  return r.width ? ST.page.w / r.width : 1;
}

// Every zone edge within grabbing distance of y. A partition shares its boundaries, so
// dragging one has to move both sides of it, or the drag opens a gap or an overlap.
function edgesAt(y) {
  const snap = 10 * pxPerScreen();
  const out = [];
  S.zones.forEach((z, i) => {
    if (Math.abs(y - z.y0) <= snap) out.push({i, edge: 'y0'});
    if (Math.abs(y - z.y1) <= snap) out.push({i, edge: 'y1'});
  });
  return out;
}
// The edges that *are* this boundary, rather than the ones near enough to grab.
//
// For the keyboard, which already knows which edge it holds. `edgesAt`'s window, 10 screen
// pixels, would carry along a neighbour across a small gap, and nearly half the boundaries
// in this store leave one. Coincident edges must move together: they are one boundary, and
// the store's partition check refuses an overlap.
function edgesSharing(y) {
  const out = [];
  S.zones.forEach((z, i) => {
    if (Math.abs(y - z.y0) <= 1) out.push({i, edge: 'y0'});
    if (Math.abs(y - z.y1) <= 1) out.push({i, edge: 'y1'});
  });
  return out;
}

ov.addEventListener('mousemove', e => {
  if (S.figTrack) {
    const p = ptAt(e);
    S.hoverY = p.y; S.hoverX = p.x; S.inside = true;
    if (S.figResize) {
      resizeTo(S.figs[S.figResize.i], S.figResize.name, p);
      S.figsDirty = true;
    } else if (S.figMove) {
      const f = S.figs[S.figMove.i], w = f.x1 - f.x0, h = f.y1 - f.y0;
      f.x0 = p.x - S.figMove.dx; f.y0 = p.y - S.figMove.dy;
      f.x1 = f.x0 + w; f.y1 = f.y0 + h;
      S.figsDirty = true;
    } else if (S.figDrag) {
      S.figDrag.x0 = Math.min(S.figDrag._ax, p.x);
      S.figDrag.x1 = Math.max(S.figDrag._ax, p.x);
      S.figDrag.y0 = Math.min(S.figDrag._ay, p.y);
      S.figDrag.y1 = Math.max(S.figDrag._ay, p.y);
    } else {
      // Hover is frozen mid-gesture, so the box keeps its handles.
      S.figHover = figHit(p);
      // **Never while a corner is armed**: a live handle would swallow the click that
      // finishes the caption.
      S.figGrab = S.figPending ? null : handleAt(p);
    }
    edgeScroll(e.clientY);
    render();
    return;
  }
  S.hoverY = yAt(e);
  S.inside = true;
  S.hover = hit(S.hoverY);
  // The boundary's coordinate, which the status line names and a click anchors on.
  S.nearEdge = S.drag ? S.nearEdge : anchorAt(S.hoverY);
  edgeScroll(e.clientY);
  if (S.drag) {
    // Every edge that was on this boundary moves, each clamped so a zone cannot be
    // dragged inside out.
    for (const g of S.drag) {
      const z = S.zones[g.i];
      if (g.edge === 'y0') z.y0 = Math.min(S.hoverY, z.y1 - 4);
      else z.y1 = Math.max(S.hoverY, z.y0 + 4);
    }
    S.dirty = true; S.issues = [];
  }
  render();
});
// The page range on screen, in page coordinates, within the printed content.
function visibleBand() {
  const r = img.getBoundingClientRect(), wr = wrap.getBoundingClientRect();
  const sc = ST.page.h / r.height;
  const top = (Math.max(wr.top, r.top) - r.top) * sc;
  const bot = (Math.min(wr.bottom, r.bottom) - r.top) * sc;
  return [Math.max(top, ST.content.y0), Math.min(bot, ST.content.y1)];
}

ov.addEventListener('mouseleave', e => {
  // Overshooting the top or bottom resolves to that edge, for running a zone to the first
  // or last line of the page. Leaving *sideways* keeps the last position. `hoverY` is never
  // blanked, since the anchor is still set and the next click still commits.
  const r = img.getBoundingClientRect();
  const raw = (e.clientY - r.top) * (ST.page.h / r.height);
  const [vt, vb] = visibleBand();
  if (raw < vt) S.hoverY = Math.round(vt);
  else if (raw > vb) S.hoverY = Math.round(vb);
  S.inside = false; S.hover = -1; S.nearEdge = null;
  edgeStop(); render();
});
// Right-click cancels a half-placed zone and breaks the chain, for where the next zone
// does not start at the last one's foot.
ov.addEventListener('contextmenu', e => {
  e.preventDefault();
  if (S.figTrack) { S.figPending = null; S.figSel = -1; render(); return; }
  S.pending = null;
  S.sel = -1;
  render();
});
ov.addEventListener('mousedown', e => {
  // On the figure track a plain drag draws a new box, unless it starts on a handle.
  if (S.figTrack) {
    const pt = ptAt(e);
    const grab = S.figPending ? null : handleAt(pt);
    if (grab) {
      e.preventDefault();
      S.figResize = grab; S.figSel = grab.i; S.figPending = null;
      render();
      return;
    }
    // Shift-drag moves the whole box.
    if (e.shiftKey) {
      const i = figTarget();
      if (i < 0) return;
      e.preventDefault();
      const f = S.figs[i];
      S.figMove = {i, dx: pt.x - f.x0, dy: pt.y - f.y0};
      S.figSel = i;
      render();
      return;
    }
    // With a corner armed the gesture is click-to-finish, not drag. Right-click or Esc
    // drops the corner.
    if (!S.figCur || S.figPending) return;
    e.preventDefault();
    const p = pt;
    S.figDrag = {_ax: p.x, _ay: p.y, x0: p.x, y0: p.y, x1: p.x, y1: p.y};
    return;
  }
  // Shift makes a drag an edge adjustment. A plain one must never be, since chain mode puts
  // the cursor on an existing edge constantly.
  if (!e.shiftKey) return;
  const g = edgesAt(yAt(e));
  if (!g.length) return;
  e.preventDefault();
  S.drag = g;
});
window.addEventListener('mouseup', () => {
  edgeStop();
  if (S.figResize || S.figMove) {
    // A resize below `min_size_px` is not refused, unlike a fresh box; `leaf check`'s
    // `tiny-picture` warns of it.
    const i = (S.figResize || S.figMove).i;
    const f = S.figs[i];
    f.x0 = Math.round(f.x0); f.y0 = Math.round(f.y0);
    f.x1 = Math.round(f.x1); f.y1 = Math.round(f.y1);
    S.figResize = null; S.figMove = null;
    render();
    return;
  }
  if (S.figDrag) {
    const d = S.figDrag;
    S.figDrag = null;
    // Below the floor it was a click, not a drag.
    const min = ((CFG.figures || {}).min_size_px) || 24;
    if (d.x1 - d.x0 >= min && d.y1 - d.y0 >= min)
      addFig({label: S.figCur, x0: d.x0, y0: d.y0, x1: d.x1, y1: d.y1});
    render();
    return;
  }
  if (S.drag) { S.drag = null; render(); }
});
ov.addEventListener('click', e => {
  if (S.figTrack) {
    if (e.shiftKey) return;
    // The click that ends a resize must not also select. Mouseup has already cleared the
    // gesture; `figGrab` remembers that the pointer was on a handle.
    if (S.figGrab) { render(); return; }
    // Mid-placement a click always finishes the box; only an idle one selects.
    const pr = pendingRect();
    if (pr) {
      const min = ((CFG.figures || {}).min_size_px) || 24;
      if (pr.x1 - pr.x0 >= min && pr.y1 - pr.y0 >= min) {
        S.figPending = null;
        addFig(pr);
      } else {
        say('too small — the opposite corner has to clear min_size_px', 'bad');
      }
    } else {
      S.figSel = figHit(ptAt(e));
    }
    render();
    return;
  }
  if (e.shiftKey) return;
  const y = yAt(e);
  // Mid-placement, a click always finishes the zone; only an idle one selects.
  if (S.pending === null) {
    // **A click on an existing boundary starts a zone there, it does not select.** Tested
    // before `hit`, which includes both edges of a zone.
    const at = anchorAt(y);
    if (at !== null) {
      S.sel = -1;
      const ah = autoH();
      if (ah) { place(at, at + ah); return; }
      S.pending = at; render(); return;
    }
    const i = hit(y);
    if (i >= 0) { S.sel = (S.sel === i ? -1 : i); render(); return; }
    S.sel = -1;
  }
  const h = autoH();
  if (h) {
    // Height is known, so the click settles the whole zone. A top the chain already holds
    // wins over the click's, as the preview shows.
    const top = S.pending !== null ? S.pending : y;
    place(top, top + h);
    return;
  }
  if (S.pending === null) { S.pending = y; render(); return; }
  place(Math.min(S.pending, y), Math.max(S.pending, y));
});

// ---- server
async function post(path, body) {
  const r = await fetch(path, {method: 'POST',
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  // Parsed defensively: a failure carries JSON only from an endpoint marked `@fetched`,
  // and anything else answers in HTML, whose parse error would hide the real one.
  if (!r.ok) {
    let why = r.statusText;
    try { why = (await r.json()).error || why; } catch (e) { /* not JSON */ }
    throw new Error(why);
  }
  return r.json();
}
// Writing `gt/zones/` from a view that is not `gt` is an **adoption**, not a save, and it
// must ask: the same key that saves your own work would otherwise turn a machine's word
// into ground truth.
function confirmAdoption() {
  if (!ST.proposal && ST.shown !== 'paras') return true;
  const src = ST.proposal === 'llm' ? 'the review agent, over the machine store'
    : ST.proposal ? 'the machine store' : 'the paragraph rule';
  return confirm(
    `Adopt ${S.zones.length} zones proposed by ${src} as ground truth for `
    + `${ST.ref}?\n\nThis writes gt/zones/, which is the tracked record of what a `
    + `human has been through. Nothing else writes there.`);
}

// Ruling a leaf clears both stores, since a leaf that is not text holds no zones
// (`docs/decisions.md`). So it asks first, but only when there is something to lose: a
// prompt that fires when nothing happens is one people learn to dismiss.
function confirmLeafClear() {
  const leaf = (CFG.leaf_kinds || []).some(x => x.kind === S.split);
  if (!leaf) return true;
  const gt = ST.present && ST.present.gt;
  const mz = ST.present && ST.present.mz;
  const lose = [];
  if (S.zones.length) lose.push(`${S.zones.length} zone(s) on screen`);
  if (gt) lose.push(`gt/zones/ (${gt})`);
  if (mz) lose.push(`mz/zones/ (${mz})`);
  if (!lose.length) return true;
  return confirm(
    `Rule ${ST.ref} ${S.split} — not a text page?\n\n`
    + `A leaf with no text column has no zones, so this DELETES ${lose.join(', ')}.\n`
    + `The ${S.split} mark stays and is the record that you looked.\n\n`
    + `A running title on a plate is deliberately ignored: the folio propagates `
    + `through the seam ledger, so zoning it records nothing the corpus reads.`);
}

async function save() {
  // A text page with no zones is refused here, where the remedy is a key press.
  if (!S.zones.length && !(CFG.leaf_kinds || []).some(x => x.kind === S.split)) {
    say('no zones: press ' + (CFG.actions.leaf_kind || 'K')
        + ' to say what this leaf is, or ' + (CFG.actions.delete_page || 'X')
        + ' to un-key the page', 'bad');
    return;
  }
  if (!confirmAdoption()) { say('not adopted', 'bad'); return; }
  if (!confirmLeafClear()) { say('not ruled', 'bad'); return; }
  const body = {
    ref: ST.ref, split: S.split, exempt: S.exempt, nudge: S.nudge,
    ink_exempt: S.inkEx,
    zones: S.zones.map(z => ({label: z.label, y0: z.y0, y1: z.y1,
                              column: z.column, x0: z.x0, x1: z.x1})),
  };
  // **The `figs` key goes only when the figure track was touched**: `views build w-figs-blotted` keys the
  // segmenter's training rasters off `gt/fig/`'s mtimes, so rewriting an unchanged figure
  // list would stale them.
  if (S.figsDirty) {
    body.fig_ids = ST.fig_ids;
    body.fig_exempt = S.figExempt;
    body.figs = S.figs.map(f => ({id: f.id, label: f.label,
                                  x0: f.x0, y0: f.y0, x1: f.x1, y1: f.y1,
                                  turn: f.turn ?? null}));
  }
  const res = await post(B+'/save', body);
  if (res.fig_error) { say(res.fig_error, 'bad'); return res; }
  // The bands as re-measured against what was just written.
  S.ink = (res.uncovered || []).map(b => ({...b}));
  S.dirty = false;
  S.issues = res.errors.map(e => ({...e, kind: 'e', exempted: false}))
             .concat(res.warnings.map(w => ({...w, kind: 'w'})));
  // What is on screen is ground truth from here, and the topbar and `confirmAdoption` have
  // to know it.
  // **`keyed` means settled, not "there is a file"**: a ruled leaf holds neither store and
  // is still finished, the split mark being the record. `present` says what each store
  // *holds*, so a cleared page reads `null` there and not `0`, or the selector would offer
  // a gt that was just deleted.
  ST.keyed = true;
  ST.proposal = '';
  if (res.cleared) {
    // The canvas follows the store. `S.issues` and `S.ink` are deliberately *not* cleared:
    // they hold the server's answer to this very save.
    S.zones = []; S.dirty = false;
    ST.shown = '';
    if (ST.present) { ST.present.gt = null; ST.present.mz = null; }
  } else {
    ST.shown = 'gt';
    if (ST.present) ST.present.gt = res.zones;
  }
  ST.paras_zones = res.paras_zones;
  renderStores();
  let extra = '';
  if (S.figsDirty) {
    S.figsDirty = false;
    ST.fig_proposal = ''; ST.fig_ids = 'gt';
    if (ST.fig_present) ST.fig_present.gt = res.figs_saved;
    extra = ` · ${res.figs_saved} figure box(es)`;
    // A caption's text is not keyed in this editor, so say which blocks lack one.
    if ((res.readings_missing || []).length)
      extra += ` · ${res.readings_missing.join(', ')} has no caption text yet — read it in the caption pass, then 'harness fig restore --commit'`;
    S.issues = S.issues
      .concat((res.fig_errors || []).map(e => ({...e, kind: 'e', exempted: false})))
      .concat((res.fig_warnings || []).map(w => ({...w, kind: 'w'})));
  }
  say((res.cleared
       ? `ruled ${ST.ref} ${res.split} — cleared ${res.cleared}`
         + (res.dropped ? ` (${res.dropped} zone(s))` : '')
       : `saved ${res.zones} zones to gt`) + extra +
      (res.errors.length ? ` · ${res.errors.length} error(s)` : ''),
      res.errors.length ? 'bad' : 'ok');
  render();
  return res;
}

// The selector, redrawn from `ST` after a write, by the rule the server renders it with.
function renderStores() {
  const n = {
    gt: ST.present && ST.present.gt != null ? String(ST.present.gt) : '—',
    mz: ST.present && ST.present.mz != null ? String(ST.present.mz) : '—',
    llm: ST.llm_count == null ? '—' : String(ST.llm_count),
    zones: ST.keyed ? '→gt' : (ST.present && ST.present.mz != null ? '→mz' : '—'),
    paras: ST.paras_zones == null ? '—' : String(ST.paras_zones),
  };
  for (const k in n) {
    const el = document.querySelector('#store-' + k + ' .n');
    if (el) el.textContent = n[k];
  }
  const p = document.getElementById('proposal');
  if (p && !ST.proposal) p.remove();
}
async function nav(ref) {
  if (!ref) return;
  // Dirty only: passing through a page must write nothing.
  if (S.dirty || S.figsDirty) { try { await save(); } catch (err) {
    say('not saved: ' + err.message, 'bad'); return; } }
  // The nudge rides along, since a page needing one usually has neighbours that do too.
  // A *pinned* store travels as `pin`, which the server lets yield: a pin on a proposal
  // never covers a keyed page, and one naming a store the next page has nothing in falls
  // back to the highest-provenance store it holds. An unpinned store is chosen per page.
  location = `${B}/?ref=${ref}` + (S.nudge ? `&nudge=${S.nudge}` : '') +
    (ST.pin ? `&pin=${ST.pin}` : '') + trackParam();
}

// The track travels in the URL, not `localStorage`, so it lasts for this walk and a fresh
// session opens on the zone track. The server does not read it.
function trackParam() { return S.figTrack ? '&track=fig' : ''; }

// Switching store is a navigation, never a client-side toggle: the store rule is the
// server's. It saves first when dirty, as `nav` does. **Choosing the pinned store again
// unpins it**: the page reloads on the editor's opening choice.
async function navStore(name) {
  if (S.dirty || S.figsDirty) { try { await save(); } catch (err) {
    say('not saved: ' + err.message, 'bad'); return; } }
  const unpin = ST.pin && name === ST.pin;
  location = `${B}/?ref=${ST.ref}` + (S.nudge ? `&nudge=${S.nudge}` : '') +
    (unpin ? '' : `&store=${name}`) + trackParam();
}

// ---- keys
window.addEventListener('keydown', async e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key;
  // **The kind picker, armed by `leaf_kind`, eats the next key, ahead of everything**: its
  // letters collide with the zone type keys on purpose (`p` is a plate here and a
  // paragraph there). Escape leaves the ruling alone.
  if (S.pendingKind) {
    S.pendingKind = false;
    if (k === 'Escape') { say('leaf unchanged'); e.preventDefault(); return; }
    const hit = (CFG.leaf_kinds || []).find(x => x.key === k.toLowerCase());
    if (!hit) { say(`${k} names no leaf kind`, 'bad'); e.preventDefault(); return; }
    S.split = hit.kind; S.dirty = true; S.issues = [];
    say(`ruled ${hit.kind} — not a text page`, 'ok');
    render(); e.preventDefault(); return;
  }
  // A type key retypes the **selected** zone, and only otherwise sets what the next one
  // will be. Shift does the same to the merely hovered zone.
  const retype = (e.shiftKey && S.hover >= 0) ? S.hover
               : (!e.shiftKey && S.sel >= 0 && KEY[k]) ? S.sel : -1;
  if (retype >= 0 && KEY[k.toLowerCase()]) {
    S.zones[retype].label = KEY[k.toLowerCase()];
    S.dirty = true; S.issues = [];
    render(); e.preventDefault(); return;
  }
  // The track decides which type keys are live: on the figure track, only its own.
  if (S.figTrack && FKEY[k]) {
    if (S.figSel >= 0) { S.figs[S.figSel].label = FKEY[k]; S.figsDirty = true; }
    else { S.figCur = FKEY[k]; S.figPending = null; }
    render(); e.preventDefault(); return;
  }
  if (!S.figTrack && KEY[k]) {
    S.cur = KEY[k]; S.issues = []; render(); e.preventDefault(); return;
  }
  // A named key carries its shift as a prefix, looked up before the bare name: plain
  // `ArrowUp` is a selection and `Shift+ArrowUp` a resize.
  const a = (e.shiftKey && k.length > 1 && ACT['Shift+' + k])
          || ACT[k] || ACT[k.toLowerCase()];
  if (!a) return;
  e.preventDefault();
  switch (a) {
    case 'toggle_track': {
      S.figTrack = !S.figTrack;
      // Each track drops whatever it had half-placed, or it would fire on a click meant
      // for the other.
      S.pending = null; S.sel = -1; S.figPending = null; S.figSel = -1;
      if (S.figTrack && !S.figCur) S.figCur = 'GraphicZone';
      // Announced, or the zone preview ceasing to follow the cursor reads as a freeze.
      const ft = S.figTrack && FT[S.figCur];
      say(S.figTrack
          ? `figure track — drag to draw a ${ft ? ft.name : 'box'}`
          : 'zone track — click a top, then a bottom', 'ok');
      break; }
    case 'caption_beside':
      // Toggles the armed corner between the picture's foot and its top-right, for a
      // caption set vertically beside its picture. Commits nothing.
      S.capBeside = !S.capBeside;
      if (S.figPending && S.figPending.from) armCaption(S.figPending.from);
      break;
    case 'turn_figure': {
      // A quarter turn clockwise on the selected or hovered picture, recorded as the turn
      // that stands it up. Starts from upright where nobody has ruled; a caption's hint
      // alone never reaches the store. Cycling round to 0 rules it `upright`, which
      // answers a wrong hint.
      if (!S.figTrack) break;
      const j = S.figSel >= 0 ? S.figSel : S.figHover;
      const f = j >= 0 ? S.figs[j] : null;
      if (!f || f.label !== 'GraphicZone') {
        say('point at a picture to turn it', 'bad'); break;
      }
      f.turn = ((f.turn || 0) + 90) % 360;
      S.figsDirty = true;
      say(f.turn ? `turned ↻${f.turn}° to stand upright — the arrow points at its top`
          : 'ruled upright as printed', 'ok');
      break; }
    case 'cancel': S.pending = null; S.sel = -1; S.figPending = null; break;
    case 'undo':
      if (S.zones.length) {
        S.zones.pop(); S.dirty = true; S.issues = []; S.sel = -1;
        const last = S.zones[S.zones.length - 1];
        S.pending = S.chain && last ? resume(last.label, last.y1) : null;
      }
      break;
    case 'delete': {
      if (S.figTrack) {
        const j = S.figSel >= 0 ? S.figSel : S.figHover;
        if (j < 0) break;
        S.figs.splice(j, 1);
        S.figSel = -1; S.figHover = -1; S.figPending = null; S.figsDirty = true;
        break;
      }
      const i = target();
      if (i < 0) break;
      S.zones.splice(i, 1);
      // Both cleared: every index above the removed one has shifted.
      S.sel = -1; S.hover = -1; S.dirty = true; S.issues = [];
      break; }
    // Absorb the zone below into this one. **The surviving label is this zone's**, where
    // the two differ too: `MainZone-P` swallowing the `MainZone-Continued` under it is a
    // paragraph the decoder split in two.
    case 'merge_down': {
      const i = target();
      if (i < 0) { say('nothing selected to merge', 'bad'); break; }
      const j = below(i);
      if (j < 0) { say('nothing below this zone', 'bad'); break; }
      const a1 = S.zones[i], b1 = S.zones[j];
      // On a two-column page the zone below can be in the other column, and the union
      // would be a band of nothing.
      if (a1.column !== b1.column) {
        say('the zone below is in another column', 'bad'); break;
      }
      const label = a1.label;
      a1.y0 = Math.min(a1.y0, b1.y0); a1.y1 = Math.max(a1.y1, b1.y1);
      S.zones.splice(j, 1);
      // The array shifted under the selection if the absorbed zone was drawn earlier.
      S.sel = j < i ? i - 1 : i;
      S.hover = -1; S.dirty = true; S.issues = [];
      say(b1.label === label ? 'merged' : `merged as ${label}`, 'ok');
      break; }
    // The zone **under the cursor**, never the selection: the pointer says where.
    case 'split_zone': {
      if (S.figTrack) { say('the figure track has no zones to split', 'bad'); break; }
      const i = S.inside && S.hoverY !== null ? hit(S.hoverY) : -1;
      if (i < 0) { say('point at the line that opens the new zone', 'bad'); break; }
      const z = S.zones[i], cut = splitAt(z, ST.lines || [], S.hoverY);
      if (cut === null) { say('that line already opens this zone', 'bad'); break; }
      if (cut - z.y0 < CFG.min_zone_h_px || z.y1 - cut < CFG.min_zone_h_px) {
        say('too close to the edge of the zone to split', 'bad'); break;
      }
      // Body text is split because a paragraph opens there; anything else is still
      // what it was. The new zone is left selected, so a type key corrects it.
      const body = z.label === 'MainZone-P' || z.label === 'MainZone-Continued';
      const low = {label: body ? 'MainZone-P' : z.label, y0: cut, y1: z.y1,
                   column: z.column, x0: z.x0, x1: z.x1};
      z.y1 = cut;
      S.zones.splice(i + 1, 0, low);
      S.sel = i + 1; S.hover = -1;
      S.dirty = true; S.issues = [];
      say(`split — the lower part is ${(T[low.label] || {}).name || low.label}`, 'ok');
      break; }
    case 'sel_up': stepSel(-1); break;
    case 'sel_down': stepSel(1); break;
    case 'ink_exempt': {
      if (S.hoverY === null) break;
      const b = inkAt(S.hoverY);
      if (!b) { say('no unaccounted ink under the cursor', 'bad'); break; }
      const had = inkExcuse(b);
      if (had) {   // second press takes the ruling back
        S.inkEx = S.inkEx.filter(r => r !== had);
        S.dirty = true; say('ruling withdrawn'); break;
      }
      // The reason is required: this is the only check that can see a dropped zone, so
      // each suppression is a claim that something on the paper is not printing.
      const note = (window.prompt(
        'Why is this ink not type? (e.g. "scanner smudge", "gutter blob", '
        + '"offset from facing page")') || '').trim();
      if (!note) { say('not ruled — a reason is required', 'bad'); break; }
      S.inkEx.push({y0: b.vpos, y1: b.vpos + b.height, note});
      S.dirty = true; say('ruled not type: ' + note, 'ok');
      break; }
    case 'anchor_left': S.nudge -= 4; S.dirty = true; S.issues = []; break;
    case 'anchor_right': S.nudge += 4; S.dirty = true; S.issues = []; break;
    case 'anchor_reset': S.nudge = 0; S.dirty = true; S.issues = []; break;
    case 'cycle_column':
      S.col = (S.col + 1) % windows().length; break;
    case 'toggle_split': {
      // train <-> eval; the leaf kinds have their own key. From a kind this lands on
      // `train`, which is the only way to say that the leaf is prose after all.
      const order = CFG.text_splits;
      const i = order.indexOf(S.split);
      S.split = order[(i + 1) % order.length];
      S.dirty = true; S.issues = [];
      break; }
    case 'leaf_kind': {
      // A picker, not a cycle: the next key answers it. The vocabulary is the server's.
      const kinds = CFG.leaf_kinds;
      say('what is this leaf? ' +
          kinds.map(k => `${k.key} ${k.kind}`).join('  ') +
          '  ·  Esc to cancel');
      S.pendingKind = true;
      break; }
    case 'toggle_chain': S.chain = !S.chain; break;
    case 'segment_page': {
      // Asks, because it is one key from `save` and overwrites the page's machine
      // prediction.
      const had = ST.present && ST.present.mz;
      if (!confirm(
        `Run the segmenter on ${ST.ref}?\n\n`
        + `Writes mz/zones/`
        + (had ? `, replacing the ${had} zones already predicted for it` : '')
        + `. gt/zones/ is untouched.`)) { say('not segmented', 'bad'); break; }
      say('segmenting…');
      let res;
      // `force`, since the dialog above said it replaces what is there; `single`, since
      // asking for this one page is what excuses a page ruled exempt.
      try { res = await post(B+'/predict',
                             {ref: ST.ref, force: true, single: true}); }
      catch (err) { say('segmenter: ' + err.message, 'bad'); break; }
      // Reload onto the store the prediction was written to.
      say(`segmented: ${res.zones} zones`, 'ok');
      await navStore('mz');
      return;
    }
    case 'delete_page': {
      if (!ST.keyed) { say('nothing keyed for this page', 'bad'); break; }
      // This removes the page from the tracked store, with its split and every exemption,
      // so the ref has to be typed.
      const t = prompt(
        `Un-key ${ST.ref}? This deletes it from gt/zones/ and drops its split and `
        + `exemptions. Type the ref to confirm:`);
      if (t !== ST.ref) { say('not deleted', 'bad'); break; }
      const res = await post(B+'/delete', {ref: ST.ref});
      say(`deleted ${ST.ref} (was ${res.zones} zones)`, 'ok');
      // `ST` is the page as it was served, so it has to follow the deletion.
      ST.keyed = false;
      if (ST.present) ST.present.gt = null;
      ST.paras_zones = null;
      renderStores();
      S.zones = []; S.dirty = false; S.issues = []; S.split = 'train';
      break;
    }
    case 'cycle_store':
    case 'cycle_store_back': {
      // The order the server lists them in, so a store added there is reachable.
      const order = Array.from(document.querySelectorAll('.pill.store'),
                               el => el.dataset.store);
      const i = order.indexOf(ST.store);
      const step = a === 'cycle_store' ? 1 : order.length - 1;
      await navStore(order[(i + step) % order.length]);
      return;
    }
    // Silences the first live rule of the current track on this page; with none live,
    // clears the track's exemptions. Not the page's split, which says what the leaf is.
    case 'rule_exempt': {
      if (S.figTrack) {
        const g = figWarnings().find(w => !w.exempted);
        if (g) {
          /* **No reason means no exemption**: the store keeps `{rule: ruling}` and
             `set_rule_exempt` refuses a blank one. */
          const why = (window.prompt(`Ruling for ${g.rule} — why is this all
right on this page?`) || '').trim();
          if (!why) { say('not exempted: a ruling is required', 'warn'); break; }
          S.figExempt[g.rule] = why; S.figsDirty = true;
          say(`ruled ${g.rule}`, 'ok');
        }
        else if (Object.keys(S.figExempt).length) {
          S.figExempt = {}; S.figsDirty = true;
          say('figure exemptions cleared', 'ok');
        }
        break;
      }
      const f = orderWarnings().find(w => !w.exempted);
      if (f) { S.exempt.push(f.rule); S.dirty = true;
               say(`exempted ${f.rule}`, 'ok'); }
      else if (S.exempt.length) { S.exempt = []; S.dirty = true;
                                  say('exemptions cleared', 'ok'); }
      break; }
    case 'nudge_back': case 'nudge_forward': {
      const i = target();
      if (i < 0) break;
      const d = a === 'nudge_back' ? -2 : 2;
      // A shared boundary moves whole; a neighbour across a gap stays put, so a nudge can
      // close one. With the cursor off the zone, its bottom edge is the one meant.
      const edge = S.hoverY === null || S.hover !== i
                 ? 'y1' : nearestEdge(i, S.hoverY);
      const at = S.zones[i][edge];
      for (const g of edgesSharing(at)) {
        const z = S.zones[g.i];
        if (g.edge === 'y0') z.y0 = Math.min(z.y0 + d, z.y1 - 4);
        else z.y1 = Math.max(z.y1 + d, z.y0 + 4);
      }
      S.dirty = true; S.issues = [];
      break; }
    case 'page_list':
      // Save first: the list reports what is on disk.
      if (S.dirty || S.figsDirty) { try { await save(); } catch (err) {
        say('not saved: ' + err.message, 'bad'); return; } }
      location = `${B}/list?ref=${ST.ref}`;
      return;
    case 'zoom_in': zoom += 1; localStorage.setItem('zonesZoom', zoom); break;
    case 'zoom_out': zoom -= 1; localStorage.setItem('zonesZoom', zoom); break;
    case 'save': try { await save(); } catch (err) { say(err.message, 'bad'); } return;
    case 'prev_page': await nav(ST.prev); return;
    case 'next_page': await nav(ST.next); return;
    case 'done': await done(); return;
  }
  render();
});

async function done() {
  try { if (S.dirty || S.figsDirty) await save(); } catch (err) {
    say('not saved — not stopping: ' + err.message, 'bad'); return; }
  await post(B+'/done', {});
  say('server stopped — you can close this tab', 'ok');
}

img.addEventListener('load', centreColumn);
document.querySelectorAll('.tk[data-track="zone"]').forEach(el =>
  el.addEventListener('click', () => { S.cur = el.dataset.label; render(); }));
document.getElementById('btnsave').addEventListener('click',
  () => save().catch(err => say(err.message, 'bad')));
document.getElementById('btndone').addEventListener('click', done);
document.querySelectorAll('.pill.store').forEach(el =>
  el.addEventListener('click', () => navStore(el.dataset.store)));
window.addEventListener('resize', render);
window.addEventListener('beforeunload', e => {
  if (S.dirty || S.figsDirty) { e.preventDefault(); e.returnValue = ''; }
});

// Auto-select on load: a fresh page starts on `fresh_page` (the running title), and a page
// being revised picks up after its own last zone, as after a commit.
if (!S.zones.length) {
  S.cur = CFG.auto_select.fresh_page || CFG.types[0].label;
} else {
  const last = S.zones.slice().sort((a, b) => a.y0 - b.y0).pop();
  S.cur = (CFG.auto_select.after || {})[last.label] || last.label;
}
// Arriving on the figure track, as the page before was left (`trackParam`).
if (new URLSearchParams(location.search).get('track') === 'fig') {
  S.figTrack = true;
  S.figCur = 'GraphicZone';
}
render();
requestAnimationFrame(centreColumn);
