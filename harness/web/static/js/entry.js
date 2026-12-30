/* An entry's card, worked on: approved, or changed in the form that takes its place; and the
   way from a block of English to the screen it is edited on. Never in a static build. Wrapped, so this file declares nothing at the top level: classic
   scripts share one global scope, and a `const` two files declare stops the second. */
(() => {
const B = STATE.base;

async function post(path, body) {
  const r = await fetch(B + path, {method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Requested-With': 'fetch',
      'X-Book': document.documentElement.dataset.book || ''},
    body: JSON.stringify(body)});
  // A refusal is JSON; what raises on the server may answer with a page.
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.error) throw new Error(j.error || j.detail || r.statusText);
  return j;
}

/* What was done, before the page is loaded again: the pages rebuilt behind it, since "it
   changed no page" must not look like "it did not run". */
function said(what, pages) {
  return pages.length ? `${what} — ${pages.length} page(s) rebuilt: ${pages.join(', ')}`
    : `${what} — no page changes`;
}
function again(pages, to) {
  setTimeout(() => { if (to) location.href = to; else location.reload(); }, pages.length ? 2600 : 1600);
}

async function approve(b) {
  b.disabled = true;
  try {
    const j = await post('/ratify', {id: b.dataset.id}), pages = j.pages || [];
    b.textContent = j.said || said('approved', pages);     // a card's account links nothing
    again(pages);
  } catch (e) { b.disabled = false; alert(e.message); }
}

// --- the form

const wrong = (f, m) => { const w = f.querySelector('.entry-wrong'); w.textContent = m; w.hidden = !m; };

async function edit(b) {
  const body = b.closest('.body'), r = await fetch(`${B}/entity-form/${encodeURIComponent(b.dataset.id)}`);
  if (!r.ok) { alert(r.statusText); return; }
  const t = document.createElement('template');
  t.innerHTML = await r.text();
  const f = t.content.querySelector('form');
  for (const c of body.children) c.hidden = true;
  body.append(f);
  f.elements.name.focus();
}
function cancel(f) {
  const body = f.parentElement;
  f.remove();
  for (const c of body.children) c.hidden = false;
}
function spelling(f) {
  const rows = f.querySelector('.spellings');
  rows.append(f.querySelector('template').content.cloneNode(true));
  rows.lastElementChild.querySelector('[data-of=form]').focus();
}
function filled(f) {
  const v = n => f.elements[n].value;
  return {id: f.dataset.id, cls: v('cls'), slug: v('slug'), name: v('name'), inside: v('inside'),
    position: v('position'), description: v('description'),
    spellings: [...f.querySelectorAll('.spellings > li')].map(li => {
      const of = k => li.querySelector(`[data-of=${k}]`);
      return {was: li.dataset.was || '', form: of('form').value, lang: of('lang').value,
        auto: of('auto').value, note: of('note').value, shared: of('shared').checked};
    })};
}
const own = id => location.pathname.startsWith(`${B}/entity/`)
  && decodeURIComponent(location.pathname).endsWith(id.replace(':', '/'));

async function send(f, what, body, done) {
  const all = [...f.elements], was = all.map(x => x.disabled);
  all.forEach(x => { x.disabled = true; });
  wrong(f, '');
  try {
    const j = await post(what, body);
    f.querySelector('.entry-done').textContent = said(done, j.pages);
    const gone = j.id !== f.dataset.id, tools = f.closest('.card')?.querySelector('[data-act=close]');
    if (gone && tools) tools.click();                       // its pin names what is no more
    again(j.pages, gone && own(f.dataset.id) ? (j.href || `${B}/entities`) : '');
  } catch (e) { all.forEach((x, i) => { x.disabled = was[i]; }); wrong(f, e.message); }
}

// A text put into English: each block opens on the screen its English is done on.
for (const x of STATE.edits === false ? [] : document.querySelectorAll('[data-en]')) {
  const a = document.createElement('a');
  a.className = 'edit-en'; a.href = `${B}/edit-english/${x.dataset.en}`; a.target = '_blank';
  a.textContent = 'edit'; a.title = 'edit this block\'s English';
  x.append(a);
}

// Delegated, so it works on a card the stack injected as well as on a page of its own.
document.addEventListener('click', ev => {
  const b = ev.target.closest('[data-entry]');
  if (!b) return;
  ev.preventDefault();
  const f = b.closest('form.entry-form');
  ({approve, edit, cancel: () => cancel(f), spelling: () => spelling(f),
    unspell: () => b.closest('li').remove(),
    delete: () => { if (confirm(`Delete ${f.dataset.id}?`)) send(f, '/entity/delete', {id: f.dataset.id}, 'deleted'); },
  })[b.dataset.entry](b);
});
document.addEventListener('submit', ev => {
  const f = ev.target.closest('form.entry-form');
  if (!f) return;
  ev.preventDefault();
  send(f, '/entity/save', filled(f), 'saved');
});
document.addEventListener('keydown', ev => {
  const f = ev.target.closest?.('form.entry-form');
  if (!f) return;
  if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); cancel(f); }
  if (ev.key === 's' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); f.requestSubmit(); }
}, true);

})();
