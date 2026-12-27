// The picture and caption boxes, and what every page that draws them shares: the pointer in
// page coordinates, the message bar, the server. The zone editor's figure track (`zones.js`)
// and the leaf editor (`leaf.js`) load this first; each keeps its state in its own `S`,
// opened with `boxState`.
const FKEY = {}, FT = {};
((CFG.figures || {}).types || []).forEach(t => { FKEY[t.key] = t.label; FT[t.label] = t; });
const FIG_ACTIONS = (CFG.figures || {}).actions || {};

// The opacity of the track you are *not* editing. A page carries many more zones than
// figure boxes, so the zone layer has to go much quieter than the other way round.
const FIGV = Object.assign({dim_zones: 0.14, dim_figs: 0.45},
                           (CFG.figures || {}).view || {});

const img = document.getElementById('img'), ov = document.getElementById('ov');
const stage = document.getElementById('stage'), wrap = document.getElementById('wrap');

// `figsDirty` is separate from a zone editor's `dirty` so that a pure zone edit sends no
// `figs` key: see its `save`.
function boxState() {
  return {figs: (ST.figs || []).map(f => ({...f})), figsDirty: false,
          figCur: null, figSel: -1, figHover: -1, figDrag: null, figPending: null,
          capBeside: false, figResize: null, figMove: null, figGrab: null,
          figExempt: Object.assign({}, ST.fig_exempt || {}), hoverX: null, hoverY: null,
          inside: false};
}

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

// The boxes, the armed corner and the box being dragged, as SVG in page coordinates.
// `live` is false on the track the pointer is not on.
function boxLayer(live, dim) {
  const parts = [];
  S.figs.forEach((f, i) => {
    const t = FT[f.label], c = t ? t.color : '#999';
    const on = live && (i === S.figSel || i === S.figHover);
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
  return parts.join('');
}

// What is under the pointer and what can be done to it.
function boxStatus(tgt) {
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
    const t = FT[S.figCur];
    tgt.textContent = t ? `drag to draw a ${t.name}` : 'pick a figure type first';
  }
  tgt.className = S.figSel >= 0 ? 'sel' : '';
}

function boxMove(e) {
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
}

// A plain drag draws a new box, unless it starts on a handle.
function boxDown(e) {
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
}

// True where a box gesture was what ended.
function boxUp() {
  if (S.figResize || S.figMove) {
    // A resize below `min_size_px` is not refused, unlike a fresh box; `leaf check`'s
    // `tiny-picture` warns of it.
    const i = (S.figResize || S.figMove).i;
    const f = S.figs[i];
    f.x0 = Math.round(f.x0); f.y0 = Math.round(f.y0);
    f.x1 = Math.round(f.x1); f.y1 = Math.round(f.y1);
    S.figResize = null; S.figMove = null;
    render();
    return true;
  }
  if (S.figDrag) {
    const d = S.figDrag;
    S.figDrag = null;
    // Below the floor it was a click, not a drag.
    const min = ((CFG.figures || {}).min_size_px) || 24;
    if (d.x1 - d.x0 >= min && d.y1 - d.y0 >= min)
      addFig({label: S.figCur, x0: d.x0, y0: d.y0, x1: d.x1, y1: d.y1});
    render();
    return true;
  }
  return false;
}

function boxClick(e) {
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
}

// The actions a box answers to, by their names in the config.
function boxKey(a) {
  switch (a) {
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
    case 'delete': {
      const j = S.figSel >= 0 ? S.figSel : S.figHover;
      if (j < 0) break;
      S.figs.splice(j, 1);
      S.figSel = -1; S.figHover = -1; S.figPending = null; S.figsDirty = true;
      break; }
  }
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

function esc(s) {
  return String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
}

// ---- server
async function post(path, body) {
  const r = await fetch(path, {method: 'POST',
    headers: {'Content-Type': 'application/json',
      'X-Book': document.documentElement.dataset.book || ''}, body: JSON.stringify(body)});
  // Parsed defensively: a failure carries JSON only from an endpoint marked `@fetched`,
  // and anything else answers in HTML, whose parse error would hide the real one.
  if (!r.ok) {
    let why = r.statusText;
    try { why = (await r.json()).error || why; } catch (e) { /* not JSON */ }
    throw new Error(why);
  }
  return r.json();
}
