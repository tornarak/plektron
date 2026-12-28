// The line track of `zones edit`: the page's printed lines, numbered as every command numbers
// them, put right on the page. Each fix is saved as it is made, by the functions behind
// `harness lines`, and the server's answer is the page's lines after it, so nothing here
// numbers a line. Also the questions the page is asked, and the editor's word on one thing.
// Loaded after `zones.js`, whose `S`, `render` and `say` it uses.

function lineHit(p) {
  // The smallest under the pointer: a line's box may reach into its neighbour's.
  const on = S.rows.filter(r => p.x >= r.x0 && p.x <= r.x1 && p.y >= r.y0 && p.y <= r.y1);
  return on.sort((a, b) => (a.y1 - a.y0) * (a.x1 - a.x0) - (b.y1 - b.y0) * (b.x1 - b.x0))[0] || null;
}
function lineBox(d) {
  return {x0: Math.min(d.x0, d.x1), y0: Math.min(d.y0, d.y1),
          x1: Math.max(d.x0, d.x1), y1: Math.max(d.y0, d.y1)};
}

// The numbers on the zone track, the boxes too on this one; print no line holds on both.
function lineLayer() {
  const live = S.lineTrack, out = [], f = 'font-family="ui-sans-serif,sans-serif"';
  S.rows.forEach(r => {
    const sel = live && S.lineSel.includes(r.i), mine = r.by === 'ed';
    const c = sel ? 'var(--accent)' : r.by ? 'var(--warn)' : 'var(--fg)';
    if (live)
      out.push(`<rect x="${r.x0}" y="${r.y0}" width="${r.x1 - r.x0}" height="${r.y1 - r.y0}"
        fill="${c}" fill-opacity="${sel ? .22 : r.by ? .12 : .04}" stroke="${c}"
        stroke-width="${sel ? 7 : 3}" ${r.by && !mine ? 'stroke-dasharray="12 7"' : ''}/>`);
    // To the left of its line, on the page's own ground so that it reads over print.
    const w = 20 * String(r.i).length + 12, y = (r.y0 + r.y1) / 2;
    out.push(`<rect x="${r.x0 - w - 6}" y="${y - 18}" width="${w}" height="36" rx="5"
        fill="var(--bg)" opacity="${live ? .95 : .75}"/>
      <text x="${r.x0 - 12}" y="${y + 12}" font-size="${live ? 34 : 28}" text-anchor="end"
        font-weight="${sel || r.by ? 700 : 400}" fill="${c}" ${f}>${r.i}</text>`);
  });
  S.unlined.forEach(u => out.push(`<rect x="${u.x0 - 6}" y="${u.y0 - 6}"
      width="${u.x1 - u.x0 + 12}" height="${u.y1 - u.y0 + 12}" fill="var(--err)"
      fill-opacity=".12" stroke="var(--err)" stroke-width="5"/>
    <text x="${u.x0}" y="${u.y0 - 14}" font-size="30" font-weight="700" fill="var(--err)"
      ${f}>in no line</text>`));
  if (live) S.omits.forEach(o => out.push(`<rect x="${o.x0}" y="${o.y0}"
      width="${o.x1 - o.x0}" height="${o.y1 - o.y0}" fill="none" stroke="var(--dim)"
      stroke-width="3" stroke-dasharray="6 6"/><text x="${o.x0}" y="${o.y1 + 30}"
      font-size="28" fill="var(--dim)" ${f}>no type: ${esc(o.note || '')}</text>`));
  if (live && S.lineDrag) {
    const b = lineBox(S.lineDrag);
    out.push(`<rect x="${b.x0}" y="${b.y0}" width="${b.x1 - b.x0}" height="${b.y1 - b.y0}"
      fill="var(--accent)" fill-opacity=".18" stroke="var(--accent)" stroke-width="4"/>`);
  }
  if (live && S.inside && S.hoverX !== null)
    out.push(`<line x1="${S.hoverX}" y1="${S.hoverY - 45}" x2="${S.hoverX}"
      y2="${S.hoverY + 45}" stroke="var(--accent)" stroke-width="3"/>`);
  return out.join('');
}

function lineMove(e) {
  const p = ptAt(e);
  S.hoverX = p.x; S.hoverY = p.y; S.inside = true;
  if (S.lineDrag) { S.lineDrag.x1 = p.x; S.lineDrag.y1 = p.y; }
}
function lineDown(e) {
  if (e.button) return;
  e.preventDefault();
  const p = ptAt(e);
  S.lineDrag = {x0: p.x, y0: p.y, x1: p.x, y1: p.y, pick: e.shiftKey};
}
// A drag is a line's box, the selected line's where there is one; a press that went nowhere
// picks the line under it. With shift, either adds lines to those selected: a column's.
async function lineUp() {
  if (!S.lineDrag) return false;
  const b = lineBox(S.lineDrag), more = S.lineDrag.pick;
  S.lineDrag = null;
  if (b.x1 - b.x0 < 12 || b.y1 - b.y0 < 8) {
    const r = lineHit({x: b.x0, y: b.y0});
    const on = r && S.lineSel.includes(r.i);
    S.lineSel = !r ? [] : !more ? (on ? [] : [r.i])
      : on ? S.lineSel.filter(i => i !== r.i) : [...S.lineSel, r.i];
    render();
    return true;
  }
  if (more) {
    const mid = r => [(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2];
    const within = S.rows.filter(r => mid(r)[0] >= b.x0 && mid(r)[0] <= b.x1
                                   && mid(r)[1] >= b.y0 && mid(r)[1] <= b.y1).map(r => r.i);
    S.lineSel = [...new Set([...S.lineSel, ...within])];
    render();
    return true;
  }
  if (S.lineSel.length > 1) { say('one line at a time is given a box', 'bad'); render(); return true; }
  await lineSend(S.lineSel.length ? {op: 'box', line: S.lineSel[0], ...b} : {op: 'add', ...b});
  return true;
}

function takeLines(st) {
  S.rows = st.rows; S.unlined = st.unlined; S.omits = st.omits; S.lineKey = st.key;
  ST.lines = st.rows.map(r => [r.y0, r.y1]);
}
async function lineSend(body) {
  try {
    const res = await post(B + '/line', {ref: ST.ref, key: S.lineKey, shown: ST.shown, ...body});
    takeLines(res);
    S.lineSel = [];
    say(res.said, 'ok');
  } catch (err) { say(err.message, 'bad'); }
  render();
}

function lineStatus(el) {
  const r = S.inside ? lineHit({x: S.hoverX, y: S.hoverY}) : null;
  const k = CFG.actions, n = S.lineSel.length;
  el.className = n ? 'sel' : '';
  el.textContent = !n
    ? (r ? `line ${r.i} · click selects · ${k.split_zone} splits at the pointer`
         : 'drag a box round a line that has no number')
    : (n > 1 ? `${n} lines selected` : `line ${S.lineSel[0]} selected`)
      + (r && !S.lineSel.includes(r.i)
         ? ` · ${k.line_before} read before ${r.i} · ${k.line_after} after ${r.i}`
         : (n > 1 ? '' : ' · drag gives it a new box')
           + ' · shift takes more · point at another to set before or after');
}

// The keys of this track. True where the key was one of them.
async function lineAct(a) {
  const p = {x: S.hoverX, y: S.hoverY}, r = S.inside ? lineHit(p) : null;
  switch (a) {
    case 'cancel': S.lineSel = []; S.lineDrag = null; render(); return true;
    case 'sel_up': case 'sel_down': {
      const o = S.rows.map(x => x.i), k = o.indexOf(S.lineSel[0]);
      if (o.length) S.lineSel = [k < 0 ? o[0]
        : o[Math.min(o.length - 1, Math.max(0, k + (a === 'sel_up' ? -1 : 1)))]];
      render(); return true; }
    case 'split_zone':
      if (!r) say('point at the line, where it should part', 'bad');
      else await lineSend({op: 'split', line: r.i, at: p.x});
      return true;
    case 'line_before': case 'line_after':
      if (!S.lineSel.length || !r || S.lineSel.includes(r.i))
        say('click the line to move, then point at the one it is read beside', 'bad');
      else await lineSend({op: 'move', lines: S.lineSel, anchor: r.i,
                           side: a === 'line_before' ? 'before' : 'after'});
      return true;
    case 'ink_exempt': {
      const u = S.unlined.find(u => p.x >= u.x0 - 10 && p.x <= u.x1 + 10
                                 && p.y >= u.y0 - 10 && p.y <= u.y1 + 10);
      if (!u && !r) { say('point at the mark', 'bad'); return true; }
      const note = (window.prompt('Why is this no type? (e.g. "smudge", "printed rule")')
                    || '').trim();
      if (!note) { say('not ruled — a reason is required', 'bad'); return true; }
      await lineSend(!u ? {op: 'drop', line: r.i, note} : {op: 'omit', x0: u.x0, y0: u.y0, x1: u.x1, y1: u.y1, note});
      return true; }
    case 'delete': case 'undo':
      if (!S.inside) say('point at what to take back', 'bad');
      else await lineSend({op: 'back', x: p.x, y: p.y});
      return true;
    case 'answer':
      if (S.lineSel.length !== 1) say('click the one line that is right as it stands', 'bad');
      else await answerSend({line: S.lineSel[0]});
      return true;
    case 'merge_down': case 'nudge_back': case 'nudge_forward': case 'toggle_chain':
    case 'cycle_column': case 'rule_exempt':
      say('that is the zone track\'s: ' + CFG.actions.toggle_lines + ' goes back', 'bad');
      return true;
  }
  return false;
}

// ---- the questions, and the editor's word on one thing

// Every zone changed since the page opened, and the one selected.
function answered() {
  const same = (z, o) => z.label === o.label && z.y0 === o.y0 && z.y1 === o.y1;
  const out = S.zones.filter((z, i) => i === S.sel || !ST.zones.some(o => same(z, o)));
  const mid = o => (o.y0 + o.y1) / 2;
  const lost = ST.zones.find(o => !S.zones.some(z => mid(o) >= z.y0 && mid(o) <= z.y1));
  return {out, lost};
}
async function answerSend(body) {
  try {
    await post(B + '/answer', {ref: ST.ref, ...body});
    S.dirty = false; S.figsDirty = false;
    // The page's zones are laid again under the answer, so it is read back.
    location = `${B}/?ref=${ST.ref}` + (ST.pin ? `&pin=${ST.pin}` : '') + trackParam();
  } catch (err) { say(err.message, 'bad'); }
}
async function answerZones() {
  if (ST.keyed) { say('the page is yours whole: Enter saves it', 'bad'); return; }
  if (S.figsDirty) { say('the figures have changed, and only saving the page keeps them', 'bad'); return; }
  const {out, lost} = answered();
  if (lost) { say(`a zone taken away (y ${lost.y0}-${lost.y1}) is no answer: give its lines `
                  + 'to another zone, or save the page', 'bad'); return; }
  if (!out.length) { say('select the zone that is right, or change one first', 'bad'); return; }
  await answerSend({zones: out.map(z => ({label: z.label, y0: z.y0, y1: z.y1}))});
}
function goTo(y0, y1) {
  const r = img.getBoundingClientRect(), s = r.height / ST.page.h;
  wrap.scrollTop += r.top + (y0 + y1) / 2 * s
                  - wrap.getBoundingClientRect().top - wrap.clientHeight / 2;
}
document.querySelectorAll('[data-y0]').forEach(el => el.addEventListener('click', () => {
  if (el.dataset.y0 !== '') goTo(+el.dataset.y0, +el.dataset.y1);
}));
const notesDone = document.getElementById('notesdone');
if (notesDone) notesDone.addEventListener('click', () => answerSend({notes: true}));

// A question about the whole book: what it would write is shown before it is written.
document.querySelectorAll('form.settle').forEach(form => {
  const shown = form.querySelector('.wording'), go = form.querySelector('.write');
  const said = commit => ({name: form.dataset.name, label: form.elements.label.value,
                           rule: form.elements.rule.value, commit});
  form.addEventListener('input', () => { go.hidden = true; shown.textContent = ''; });
  form.addEventListener('submit', async e => {
    e.preventDefault();
    try {
      const res = await post(B + '/settle', said(false));
      const n = res.places.filter(p => p.becomes).length;
      const kept = res.places.length - n;
      shown.textContent = `${res.rule}\n\n${n} place${n === 1 ? '' : 's'} will be `
        + `${res.answer}` + (kept ? `; ${kept} you have answered stay as they are` : '');
      go.hidden = false; go.focus();
    } catch (err) { say(err.message, 'bad'); }
  });
  go.addEventListener('click', async () => {
    try { await post(B + '/settle', said(true)); } catch (err) { say(err.message, 'bad'); return; }
    S.dirty = false; S.figsDirty = false;
    location = `${B}/?ref=${ST.ref}`;
  });
});
