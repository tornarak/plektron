/* **Wrapped, so this file declares nothing at the top level.** These are classic
   scripts and share one global scope, so a `const` here is a `const` for every
   other file on the page. `const B = STATE.base` sat at the top of this file and
   at the top of `edition.js`, and the two never met: `page.html` loaded
   `edition.js` without this one, `card.html` this one without `edition.js`. The
   day a card page needed both, the second `const B` was a `SyntaxError` that
   stopped the *whole* file — so the ratify button and everything after it went
   dead, with nothing on the page to say why.

   Nothing outside reads anything defined here, so the wrapper costs nothing and
   removes the collision as a class rather than renaming one variable. */
(() => {
const B = STATE.base;

// Delegated, like the speaker button, so it works on a card the stack injected
// as well as on a page of its own. It was an inline `onclick` with the id
// interpolated into an attribute — which meant the id had to survive being
// written into a quoted JS string inside an HTML attribute, and nothing checked
// that it did.
document.addEventListener('click', async ev => {
  const b = ev.target.closest('button.ratify');
  if (!b) return;
  ev.preventDefault();
  const r = await fetch(B + '/ratify', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({id: b.dataset.id})});
  // Status first, `lines.js:316`'s form and for its reason. `_ratify` *returns*
  // `{"error": …}` for a refusal, which this read fine; anything that raises
  // inside it answers with a page, and parsing that threw a parse error over
  // the top of the real one — so the button did nothing and said nothing.
  if (!r.ok) {
    let why = r.statusText;
    try { why = (await r.json()).error || why; } catch (e) { /* not JSON */ }
    alert(why);
    return;
  }
  const j = await r.json();
  if (j.error) { alert(j.error); return; }
  /* **Say what it did before reloading.** Ratifying is also what regenerates
     every page printing the entry's forms unlinked, and a silent reload left
     "it linked nothing" looking exactly like "it did not run". */
  const pages = j.pages || [];
  b.disabled = true;
  // A card's account links nothing, so the server says what it did instead.
  b.textContent = j.said ? `${j.said}` : pages.length
    ? `ratified — ${pages.length} page(s) regenerated: ${pages.join(', ')}`
    : 'ratified — no page prints its forms unlinked';
  setTimeout(() => location.reload(), pages.length ? 2600 : 1600);
});

})();
