"""Links from one text of a workspace into another.

*The Chukchee* cites the 1900 *Materials* 85 times, nearly always by page —
`Bogoras, Chukchee Materials, p. 350` — and names six of its tales. Both books
are editions here, so a citation can land on the page it cites.

**The editor says which text a source is.** An entity card carries
`- link: text:NAME`, `NAME` a sibling text's folder (`bogoras-materials`), and a
tale's card `text:NAME/TOC-ID`. Nothing infers it: a card titled like a book is
not thereby that book's edition.

**A citation is linked by rule** (`#mz`), at render time and stored nowhere:
`p. N` (or `pp. N…`) directly after an `<rs>` whose entity has a `text:` link
becomes a link to wherever folio N of that text is shown. The folio resolves
through the other text's own locator (`apparatus.locate`), so it lands where
that edition says the folio is, and a folio it cannot place gets no link —
plain text, which is what the print gives.

**The address is resolved, not `/folio/N`.** Each text's static site is crawled
from its own index, and a folio route nothing in that text links is never
written; a run is. So the link names the run and its folio anchor, and the
citing text's build counts the cited text as upstream (`site.upstream`), so a
folio that comes to be placed later reaches the citing pages at the next build.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import apparatus, layout

#: The `link:` kind that names a sibling text.
KIND = "text"


def texts(root: Path) -> dict[str, Path]:
    """The workspace's texts by folder name, this one included."""
    ws = layout.workspace_root(Path(root))
    if ws is None:
        return {}
    return {p.parent.name: p.parent for p in sorted(ws.glob(f"*/{layout.PROJECT_JSON}"))}


def target(value: str, root: Path) -> tuple[Path, str] | None:
    """`NAME` or `NAME/TOC-ID` → (the text's root, the ToC id or ""), or None
    for a name the workspace does not hold."""
    name, _, tid = value.partition("/")
    t = texts(root).get(name)
    return (t, tid) if t is not None else None


def _located(t: Path) -> dict:
    from .web import stores
    return {"index": stores.served_folios(t), "among": stores.runs(t),
            "heads": stores.heads(t), "frags": stores.fragments(t)}


def _address(t: Path, out: dict) -> str | None:
    url = out.get("url")
    if not url:
        return None
    return (layout.site_base(t) + url
            + (f"#{out['anchor']}" if out.get("anchor") else ""))


def url(value: str, root: Path) -> str | None:
    """Where a `text:` link goes: the text's index, or the run its ToC id opens,
    or None for a text or an entry this workspace cannot place."""
    hit = target(value, root)
    if hit is None:
        return None
    t, tid = hit
    if not tid:
        return layout.site_base(t) + "/"
    from .web import stores
    run = next((r for r in stores.runs(t) if r.get("toc_id") == tid), None)
    if run is not None:
        return layout.site_base(t) + apparatus.run_url(run)
    return _address(t, apparatus.locate(t, toc_id=tid, **_located(t)))


def folio_url(t: Path, n: int) -> str | None:
    """Where folio `n` of text `t` is shown, or None where that edition cannot
    place it."""
    return _address(t, apparatus.locate(t, folio=n, **_located(t)))


def sources(root: Path) -> dict[str, Path]:
    """`{entity id: text root}` for every entity whose card names a whole text."""
    from .web import stores
    out = {}
    for ident, rec in stores.load(root).items():
        for link in rec.get("links") or []:
            kind, _, val = link.partition(":")
            if kind == KIND and "/" not in val and (hit := target(val, root)):
                out[ident] = hit[0]
    return out


#: An entity link to a source, then its page: `, p. 350`, `, pp. 75- 76`,
#: `,. p. 120`, `, p 33`. Only the first number is the address.
#: **Or the page in parentheses after the title**, quoted or not: `my “Chukchee
#: Materials” (p. 60)` (3-036), `(p. 52)` (1-068) — the one other shape the book
#: gives a page of the Materials, two citations of the 85.
#: The span's body may hold no other link: a lazy `.*?` would otherwise stretch
#: past its own `</a>` to a later one and hand that one's page to this source.
_CITE = re.compile(
    r'(<a class="rs ent[^"]*"[^>]*\bdata-ref="(?P<ref>[^"]+)"[^>]*>'
    r'(?:(?!</?a[\s>]).)*</a>)'
    r'(?P<sep>,\.?\s*|[”’]?\s*\(\s*)(?P<p>pp?\.?\s*)(?P<n>\d+)', re.S)


def link_citations(html: str, root: Path, cited: dict[str, Path] | None = None) -> tuple[str, int, int]:
    """`html` with each page citation of a text-linked source made a link.
    Returns the html, how many were linked, and how many named a folio the
    cited edition cannot place (left as print)."""
    cited = sources(root) if cited is None else cited
    if not cited or "data-ref=" not in html:
        return html, 0, 0
    linked = unplaced = 0

    def sub(m: re.Match) -> str:
        nonlocal linked, unplaced
        t = cited.get(m["ref"])
        if t is None:
            return m[0]
        href = folio_url(t, int(m["n"]))
        if href is None:
            unplaced += 1
            return m[0]
        linked += 1
        return (f'{m[1]}{m["sep"]}<a class="pageref intertext" target="_blank" '
                f'href="{href}">{m["p"]}{m["n"]}</a>')

    return _CITE.sub(sub, html), linked, unplaced
