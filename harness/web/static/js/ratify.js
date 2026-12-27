/* **Wrapped, so this file declares nothing at the top level.** Classic scripts share
   one global scope: a `const` declared by two files on a page is a `SyntaxError` that
   stops the whole second file. */
(() => {
const B = STATE.base;

// Delegated, so it works on a card the stack injected as well as on a page of its own.
document.addEventListener('click', async ev => {
  const b = ev.target.closest('button.ratify');
  if (!b) return;
  ev.preventDefault();
  const r = await fetch(B + '/ratify', {method: 'POST',
    headers: {'Content-Type': 'application/json',
      'X-Book': document.documentElement.dataset.book || ''},
    body: JSON.stringify({id: b.dataset.id})});
  // Status before parsing, as every save here does: a refusal is JSON
  // (`{"error": …}`), but anything that raises on the server may answer with a page.
  if (!r.ok) {
    let why = r.statusText;
    try { why = (await r.json()).error || why; } catch (e) { /* not JSON */ }
    alert(why);
    return;
  }
  const j = await r.json();
  if (j.error) { alert(j.error); return; }
  /* Say what it did before reloading: ratifying also regenerates every page printing
     the entry's forms unlinked, and "it linked nothing" must not look like "it did not
     run". */
  const pages = j.pages || [];
  b.disabled = true;
  // A card's account links nothing, so the server says what it did instead.
  b.textContent = j.said ? `${j.said}` : pages.length
    ? `ratified — ${pages.length} page(s) regenerated: ${pages.join(', ')}`
    : 'ratified — no page prints its forms unlinked';
  setTimeout(() => location.reload(), pages.length ? 2600 : 1600);
});

})();
