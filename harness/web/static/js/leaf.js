// One leaf by hand (`harness leaf edit`): what it is, its pictures, its captions and what they
// say. The boxes are `boxes.js`'s. `save` sends what was changed, `whole` the leaf as it stands.
const B = ST.base;
const ACT = {};
for (const [name, k] of Object.entries(Object.assign({}, CFG.actions, FIG_ACTIONS)))
  if (!name.startsWith('_')) ACT[k] = name;
const S = Object.assign(boxState(), {
  kind: ST.kind, right: new Set(), dismissed: [], notes: false, open: ST.asked.slice(),
  exempted: false,
});
S.figCur = 'GraphicZone';
let zoom = 0;
const CAPTION = 'GraphicZone-FigDesc';

const folioN = document.getElementById('folio-n'), folioOff = document.getElementById('folio-off');
const folio = () => ({n: folioN.value.trim(), printed: !folioOff.checked});
const renumbered = () => folio().n !== ST.folio.n || (!!folio().n && folio().printed !== ST.folio.printed);
const dirty = () => renumbered() || S.figsDirty || S.kind !== ST.kind || S.right.size > 0
  || S.dismissed.length > 0 || S.notes || S.exempted;

function render() {
  // The whole leaf in the window; zoom steps in from there.
  const fit = Math.min((wrap.clientWidth - 20) / ST.page.w, (wrap.clientHeight - 20) / ST.page.h);
  const s = fit * Math.pow(1.25, zoom);
  stage.style.width = Math.round(ST.page.w * s) + 'px';
  stage.style.height = Math.round(ST.page.h * s) + 'px';
  const parts = [`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${ST.page.w} ${ST.page.h}"
    preserveAspectRatio="none" width="100%" height="100%">`];
  S.open.filter(q => q.box && q.item.startsWith('+')).forEach(q => {
    const [x0, y0, x1, y1] = q.box;
    parts.push(`<rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" fill="none"
      stroke="var(--err)" stroke-width="6" stroke-dasharray="24 14"/>`);
  });
  parts.push(boxLayer(true, 1));
  if (S.inside && S.hoverX !== null)
    parts.push(`<path d="M0 ${S.hoverY}H${ST.page.w}M${S.hoverX} 0V${ST.page.h}"
      stroke="${(FT[S.figCur] || {}).color || 'var(--accent)'}" stroke-width="2" opacity=".6"/>`);
  parts.push('</svg>');
  ov.innerHTML = parts.join('');
  boxStatus(document.getElementById('target'));
  document.getElementById('whose').textContent = (ST.done ? 'done, yours'
    : ST.saved ? 'boxes yours' : ST.read ? "a reader's" : 'nobody has read it')
    + (dirty() ? ' · changed' : '');
  document.querySelectorAll('.kind').forEach(b =>
    b.classList.toggle('on', b.dataset.kind === S.kind));
  document.querySelectorAll('.tk').forEach(el =>
    el.classList.toggle('sel', el.dataset.label === S.figCur));
  items();
}

// The list beside the scan. A caption's box is rebuilt only when the boxes themselves change,
// or typing in it would lose the cursor.
let drawn = null;
// As tall as what is typed, so that no line of a caption is out of sight.
function fit(t) { t.style.height = 'auto'; t.style.height = (t.scrollHeight + 4) + 'px'; }
function items() {
  const el = document.getElementById('items');
  if (!drawn || drawn.length !== S.figs.length || drawn.some((f, i) => f !== S.figs[i])) {
    drawn = S.figs.slice(); el.innerHTML = '';
    const fresh = [];
    drawn.forEach((f, i) => {
      const d = document.createElement('div');
      d.className = 'item'; d.innerHTML = `<div class="head"></div>`;
      if (f.label === CAPTION) {
        const t = document.createElement('textarea');
        t.value = (f.lines || []).join('\n'); t.spellcheck = false;
        t.placeholder = 'what it says, a printed line to a line; {key} makes a rare letter';
        t.addEventListener('input', () => { f.lines = t.value.split('\n'); S.figsDirty = true; fit(t); mark(); });
        t.addEventListener('focus', () => { S.figSel = i; render(); });
        d.appendChild(t); fresh.push(t);
      }
      d.addEventListener('click', e => { if (e.target.tagName !== 'TEXTAREA') { S.figSel = i; render(); } });
      el.appendChild(d);
    });
    if (!drawn.length) el.innerHTML = '<p class="none">none</p>';
    fresh.forEach(fit);
  }
  Array.from(el.querySelectorAll('.item')).forEach((d, i) => {
    const f = S.figs[i], t = FT[f.label] || {};
    d.classList.toggle('sel', i === S.figSel || (S.figSel < 0 && i === S.figHover));
    d.querySelector('.head').innerHTML = `<i style="background:${t.color}"></i>`
      + `${esc(t.name || f.label)} ${esc(f.id || 'new')}${esc(turnLabel(f))}`
      + `<em>${f.by === 'editor' || S.right.has(f.id) ? 'yours' : f.by === 'reader' ? "reader's"
                : f.by === 'pdf' ? "the PDF's" : 'yours'}</em>`;
  });
}
function mark() {
  document.getElementById('whose').textContent =
    document.getElementById('whose').textContent.replace(/ · changed$/, '') + ' · changed';
}

const SAID = {
  kind: q => `Two readers differ: <b>${esc(q.said)}</b> or <b>${esc(q.other)}</b>. Say which above.`,
  photograph: () => 'The PDF sets a photograph here (dashed) and nobody boxed it.',
  'read twice': q => q.item.startsWith('+')
    ? `A second reader boxed this (dashed)${q.other ? `: “${esc(q.other)}”` : ''}.`
    : `${esc(q.item)}: one reader has “${esc(q.said)}”, the other “${esc(q.other)}”.`,
  'whose caption': q => `${esc(q.item)}: ${esc(q.said)}.`,
  turn: q => `${esc(q.item)} may lie on its side: ${esc(q.said)}. ${esc(q.other)}° clockwise would stand it up.`,
  note: q => `The reader notes: ${esc(q.said)}`,
};
function questions() {
  const el = document.getElementById('asked');
  el.innerHTML = S.open.length ? '<h4>asked</h4>' : '';
  const button = (d, text, fn) => { const b = document.createElement('button');
    b.textContent = text; b.addEventListener('click', fn); d.appendChild(b); };
  S.open.forEach(q => {
    const d = document.createElement('div'); d.className = 'ask';
    d.innerHTML = `<p>${SAID[q.ask](q)}</p>`;
    const close = () => { S.open = S.open.filter(x => x !== q); questions(); render(); };
    if (q.ask === 'note') button(d, 'dealt with', () => {
      S.notes = true; S.open = S.open.filter(x => x.ask !== 'note'); questions(); render(); });
    else if (q.item.startsWith('+')) {
      const picture = q.item === '+picture', [x0, y0, x1, y1] = q.box;
      button(d, 'add it', () => {
        S.figs.push({id: '', label: picture ? 'GraphicZone' : CAPTION, x0, y0, x1, y1,
                     turn: null, lines: picture ? [] : [q.other], by: ''});
        S.figsDirty = true; close(); });
      button(d, 'nothing there', () => { S.dismissed.push({picture, box: q.box}); close(); });
    } else if (q.ask === 'turn')
      [['turn it', Number(q.other)], ['it stands upright', 0]].forEach(([name, deg]) =>
        button(d, name, () => {
          const f = S.figs.find(x => x.id === q.item);
          if (f) { f.turn = deg; S.figsDirty = true; } close(); }));
    else if (q.item) {
      const f = S.figs.find(x => x.id === q.item);
      button(d, 'right as it stands', () => {
        S.right.add(q.item); S.open = S.open.filter(x => x.item !== q.item); questions(); render(); });
      if (q.ask === 'read twice' && f && f.label === CAPTION && q.other !== 'nothing here')
        button(d, 'use the other', () => {
          f.lines = q.other.split(' / '); S.figsDirty = true; drawn = null; close(); });
    }
    el.appendChild(d);
  });
}

function findings(list) {
  const el = document.getElementById('wrong');
  el.innerHTML = '';
  list.forEach(f => {
    const d = document.createElement('div');
    d.className = 'iss ' + (f.kind === 'errors' ? 'e' : 'w') + (f.exempted ? ' x' : '');
    d.textContent = f.rule ? `${f.rule}: ${f.detail}` : f;
    if (f.rule && !f.exempted && f.exemptible !== false) {
      const b = document.createElement('button');
      b.textContent = 'it is right';
      b.addEventListener('click', () => {
        const why = (prompt(`Why is this right on ${ST.ref}?`) || '').trim();
        if (!why) { say('it needs a reason', 'bad'); return; }
        S.figExempt[f.rule] = why; S.exempted = true; d.classList.add('x'); b.remove(); render();
      });
      d.appendChild(b);
    }
    el.appendChild(d);
  });
}

async function save(whole, sure) {
  if (!whole && !dirty()) { say('nothing has changed'); return true; }
  const res = await post(B + '/save', {
    ref: ST.ref, mark: ST.mark, kind: S.kind, whole: !!whole, sure: !!sure,
    figs: S.figs.map(f => ({id: f.id || '', label: f.label, x0: Math.round(f.x0),
      y0: Math.round(f.y0), x1: Math.round(f.x1), y1: Math.round(f.y1),
      lines: f.lines || [], turn: f.turn ?? null})),
    right: Array.from(S.right), dismissed: S.dismissed, notes: S.notes, fig_exempt: S.figExempt,
    folio: folio()});
  if (res.ask) return confirm(res.ask) ? save(whole, true) : false;
  S.saved = res;
  return true;
}
let going = false;
async function go(url, whole) {
  if (going) return;
  going = true;
  if (whole || dirty()) say('saving…');
  try {
    const ok = whole || dirty() ? await save(whole) : true;
    if (!ok) { going = false; say(''); return; }
    // What is wrong with the leaf, or asked of it, is shown once before it is left.
    const seen = new Set(ST.findings.concat(ST.asked).map(f => JSON.stringify(f)));
    const res = S.saved || {}, bad = (res.findings || []).filter(f => !f.exempted)
      .concat(res.asked || []).filter(f => !seen.has(JSON.stringify(f)));
    if (S.saved && S.saved.stale)
      sessionStorage.setItem('leafSaid', `${ST.ref} was read with other pictures painted out `
        + `(${S.saved.stale}): harness lines predict ${ST.ref} --force`);
    S.leaving = true;
    location = bad.length && whole ? `${B}/page/${ST.ref}?found` : url;
    if (location.pathname === new URL(url, location).pathname) location.reload();
  } catch (err) { going = false; say(err.message, 'bad'); }
}
const here = `${B}/page/${ST.ref}`, sheet = `${B}/#${ST.ref}`;
const whole = () => go(ST.open ? `${B}/page/${ST.open}` : sheet, true);
const only = () => { if (dirty()) go(here, false); else say('nothing has changed'); };

ov.addEventListener('mousemove', e => { boxMove(e); render(); });
ov.addEventListener('mouseleave', () => { S.inside = false; S.figHover = -1; render(); });
ov.addEventListener('mousedown', boxDown);
window.addEventListener('mouseup', () => { boxUp(); });
ov.addEventListener('click', e => { if (document.activeElement.blur) document.activeElement.blur();
                                    boxClick(e); });
ov.addEventListener('contextmenu', e => { e.preventDefault(); S.figPending = null; S.figSel = -1; render(); });
document.querySelectorAll('.kind').forEach(b =>
  b.addEventListener('click', () => { S.kind = b.dataset.kind; render(); }));
document.querySelectorAll('.tk').forEach(el =>
  el.addEventListener('click', () => { S.figCur = el.dataset.label; S.figPending = null; render(); }));
[folioN, folioOff].forEach(el => el.addEventListener('input', render));
document.getElementById('btnsave').addEventListener('click', only);
document.getElementById('btnwhole').addEventListener('click', whole);
document.getElementById('all').addEventListener('click', e => { e.preventDefault(); go(sheet); });

window.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key;
  if (/^(TEXTAREA|INPUT)$/.test(e.target.tagName)) { if (k === 'Escape') e.target.blur(); return; }
  if (e.target.tagName === 'BUTTON' && (k === 'Enter' || k === ' ')) return;
  const stop = () => e.preventDefault();
  if (FKEY[k]) {
    if (S.figSel >= 0 && S.figs[S.figSel].label !== FKEY[k]) {
      // A picture and a caption hold different things, so a box called the other is a new one.
      const f = S.figs[S.figSel];
      S.figs[S.figSel] = {id: '', label: FKEY[k], x0: f.x0, y0: f.y0, x1: f.x1, y1: f.y1,
                          lines: [], turn: null, by: ''};
      S.figsDirty = true;
    } else { S.figCur = FKEY[k]; S.figPending = null; }
    stop(); render(); return;
  }
  const a = ACT[k];
  if (['turn_figure', 'caption_beside', 'delete'].includes(a)) { stop(); boxKey(a); render(); return; }
  if (k === 'Enter') { stop(); whole(); return; }
  if (k === 's') { stop(); only(); return; }
  if (k === 'l') { stop(); go(sheet); return; }
  if (k === 'ArrowLeft' && ST.prev) { stop(); go(`${B}/page/${ST.prev}`); return; }
  if (k === 'ArrowRight' && ST.next) { stop(); go(`${B}/page/${ST.next}`); return; }
  if (k === 'Escape') { S.figPending = null; S.figSel = -1; render(); return; }
  if (k === '+' || k === '=' || k === '-') { stop(); zoom += k === '-' ? -1 : 1; render(); return; }
  const kind = CFG.kinds.find(x => x.key === k);
  if (kind) { stop(); S.kind = kind.kind; render(); }
});
window.addEventListener('resize', render);
window.addEventListener('beforeunload', e => {
  if (dirty() && !S.leaving) { e.preventDefault(); e.returnValue = ''; } });

const said = sessionStorage.getItem('leafSaid');
if (said) { say(said); sessionStorage.removeItem('leafSaid'); }
findings(ST.wrong.concat(ST.findings));
questions(); render();
