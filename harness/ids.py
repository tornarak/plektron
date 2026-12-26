"""Structural ids for page files: `{kind}-{PP-NNN}-{ordinal}`.

`term-1-100-4`, `list-1-100-1`:

- **The kind prefix is required**: an XML Name cannot begin with a digit.
- **The ref is embedded and zero-padded to three**, so ids cannot collide when pages
  assemble into one document, and the hyphenated form parses back apart.
- **All-ASCII**, so corpus-wide NFD never touches an id.

**The ordinal is a position, not a counter**: the element's 1-based index among *all*
same-kind elements on the page in document order, whether or not they carry an id. Ids
are therefore sparse. Under a counter, minting one would renumber others that something
already points at. **It is not the printed item number**: `1-100`'s item 4 holds two
`<term>`s, `term-1-100-4` and `term-1-100-5`.

**The kind set is exactly the elements something can point at** (`KINDS`). Not `gloss`,
which nothing references.

**Nothing outside the corpus may cite one of these ids**: ordinals move when content is
inserted. Pointers inside a page or across one seam are safe, since pointer and target
move together.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from lxml import etree

from .layout import page_files
from .ns import TEI_NS, XML_ID
from .parallel import ptrack
from .refs import norm_ref

# Each kind has a referrer. `term` and `name`: a `<gloss target>` (1-101 glosses a proper
# noun).
#
# `seg`: an interlinear gloss (`3-135`'s incantations) is a `<seg corresp>` pointing at
# the source word it is set under. Its ordinal counts every `<seg>` on the page, the
# Tier-1 glyph holders inside a `<foreign>` included, so a structure patch writes only
# local ids and the generator mints these (`generate._mint_ids`).
#
# `list`, `table`, `quote`, `item`, `row`: a seam's `@next` (`generate._mark_seams`).
# They are outside `att.fragmentable`, so a link is their only spelling. The target is
# the next page's first of its kind, ordinal 1.
KINDS = ("term", "name", "list", "table", "seg", "quote", "item", "row")
ID_RE = re.compile(rf"^({'|'.join(KINDS)})-(\d+)-(\d{{3}})-(\d+)$")
# Attributes that name an id. `target` and `corresp` resolve inside the page;
# `prev`/`next` resolve into the adjacent one.
IN_FILE_POINTERS = ("target", "corresp")
CROSS_FILE_POINTERS = ("prev", "next")

# Pages a run-on list's scope is followed back over: a runaway guard, not a limit anyone
# should hit.
SCOPE_HOPS = 16


def localname(el) -> str:
    return etree.QName(el).localname


def parse_id(value: str) -> dict | None:
    """`term-1-100-4` -> {kind, ref, ordinal}, or None if it is not of the scheme."""
    m = ID_RE.match(value or "")
    if not m:
        return None
    kind, part, idx, ordinal = m.groups()
    return {"kind": kind, "ref": f"{int(part)}-{idx}", "ordinal": int(ordinal)}


def canonical_map(root_el, ref: str) -> dict:
    """Every id-bearing-capable element on the page -> the id it must have.

    Keyed by the element object. Covers elements whether or not they carry an id,
    because the ordinal is a position among all of them.
    """
    ref = norm_ref(ref)
    seen = Counter()
    out = {}
    for el in root_el.iter():
        if not isinstance(el.tag, str):
            continue
        name = localname(el)
        if name in KINDS:
            seen[name] += 1
            out[el] = f"{name}-{ref}-{seen[name]}"
    return out


def ids_in(root_el) -> dict:
    """Every `xml:id` on the page -> its element."""
    return {el.get(XML_ID): el for el in root_el.iter()
            if isinstance(el.tag, str) and el.get(XML_ID)}


def pointers_in(root_el, attrs=IN_FILE_POINTERS + CROSS_FILE_POINTERS) -> list:
    """Every id-naming attribute on the page, as {element, attr, id}.

    `@target` and friends are space-separated URI lists in TEI, so a single
    attribute can name several ids and each is reported separately.
    """
    out = []
    for el in root_el.iter():
        if not isinstance(el.tag, str):
            continue
        for attr in attrs:
            value = el.get(attr)
            if value is None:
                continue
            for tok in value.split():
                out.append({"el": el, "attr": attr, "id": tok.lstrip("#")})
    return out


def referenced_ids(root_el, attrs=IN_FILE_POINTERS + CROSS_FILE_POINTERS) -> set:
    return {p["id"] for p in pointers_in(root_el, attrs)}


def renumber(root_el, ref: str) -> dict:
    """Rewrite this page's ids to canonical form. Returns {old: new}, changed only.

    Mutates the tree: every `xml:id` that is not what its position says, plus every
    pointer at one in this file. Pointers into this page from another file are *not*
    handled; the caller (`check_page`) reports them.
    """
    canonical = canonical_map(root_el, ref)
    moves = {}
    for el, want in canonical.items():
        have = el.get(XML_ID)
        if have and have != want:
            moves[have] = want
    if not moves:
        return {}
    for el, want in canonical.items():
        if el.get(XML_ID):
            el.set(XML_ID, want)
    for p in pointers_in(root_el):
        if p["id"] in moves:
            el, attr = p["el"], p["attr"]
            el.set(attr, " ".join(
                f"#{moves.get(t.lstrip('#'), t.lstrip('#'))}"
                for t in el.get(attr).split()))
    return moves


def text_of(el) -> str:
    """The element's running text, with `<note>` subtrees removed.

    A footnote can be anchored *inside* the text it belongs to (`1-100`'s `<gloss>` for
    `Ilhɪ-lileˊ`), where a bare `itertext()` would read it as part of the definition.
    lxml's `remove()` takes the element's `.tail` with it, so the tail is moved first, or
    everything after the marker is silently lost.
    """
    # with_tail=False, or the text *following* the element is serialized too and
    # re-parsing fails.
    copy = etree.fromstring(etree.tostring(el, with_tail=False))
    for note in list(copy.iter(f"{{{TEI_NS}}}note")):
        parent = note.getparent()
        # The element *is* a note, which `iter` yields as the root: its own text is its
        # text.
        if parent is None:
            continue
        if note.tail:
            prev = note.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or "") + note.tail
            else:
                parent.text = (parent.text or "") + note.tail
        parent.remove(note)
    return " ".join("".join(copy.itertext()).split())


def wholly_supplied(el) -> bool:
    """Is every word of this element editorial rather than transcribed?

    Checks `el.text` and every child's `.tail` as well as the children:
    `<supplied>of a reindeer</supplied>, roughly` is only part editorial.
    """
    loose = (el.text or "") + "".join(g.tail or "" for g in el)
    return (not loose.strip() and len(el) > 0
            and all(isinstance(g.tag, str)
                    and g.tag == f"{{{TEI_NS}}}supplied" for g in el))


def _head_of(list_el) -> tuple[str, bool] | None:
    """A list's `<head>` as (text, wholly_supplied), or None if it has none."""
    for ch in list_el:
        if isinstance(ch.tag, str) and ch.tag == f"{{{TEI_NS}}}head":
            return text_of(ch), wholly_supplied(ch)
    return None


def list_scope(el, ref: str, root: Path = Path("."),
               cache: dict | None = None) -> tuple[str, bool]:
    """The frame a glossed term inherits from the list it sits in.

    A gloss list states its entries' shared frame once, as a supplied `<head>` (`Qeˊñu`,
    "white mixed with brown", means nothing without it). It is looked for:

    - **up the ancestor lists, innermost first**, since a list nested in an `<item>`
      normally carries no head of its own;
    - **across the seam, via `@prev`**, since a list running onto the next page carries no
      second head.

    The target page comes from the id itself and not from `prev_ref(ref)`, so a corpus
    that has drifted resolves to nothing rather than to the wrong page.

    Returns `("", False)` when nothing supplies a frame, the ordinary case.
    """
    from .seam import tei_path

    cache = {} if cache is None else cache
    lists, node = [], el
    while node is not None:
        if isinstance(node.tag, str) and localname(node) == "list":
            lists.append(node)
        node = node.getparent()
    if not lists:
        return "", False

    for lst in lists:                      # innermost first
        got = _head_of(lst)
        if got is not None:
            return got

    seen, cur, hops = set(), lists[-1], 0
    while hops < SCOPE_HOPS:
        hops += 1
        prev = (cur.get("prev") or "").lstrip("#")
        if not prev or prev in seen:
            break
        seen.add(prev)
        parsed = parse_id(prev)
        if parsed is None:
            break
        pref = parsed["ref"]
        if pref not in cache:
            path = tei_path(pref, root)
            try:
                cache[pref] = etree.parse(str(path)).getroot()
            except (etree.XMLSyntaxError, OSError):
                cache[pref] = None
        if cache[pref] is None:
            break
        cur = ids_in(cache[pref]).get(prev)
        if cur is None:
            break
        got = _head_of(cur)
        if got is not None:
            return got
    return "", False


def glossed_ids(root_el) -> set[str]:
    """Every `xml:id` on this page that a `<gloss>` points at.

    The one implementation of "is this term glossed", for this page's dictionary and for
    `validate`.

    `@target` is a space-separated URI list, and one printed span can gloss two terms
    (1-101's age list): read whole, every such gloss would be silently dropped. Only a
    target that resolves to a `<term>` or a `<name>` counts.
    """
    by_id = ids_in(root_el)
    out = set()
    for gl in root_el.iter(f"{{{TEI_NS}}}gloss"):
        for target in (gl.get("target") or "").split():
            target = target.lstrip("#")
            el = by_id.get(target)
            if el is not None and localname(el) in ("term", "name"):
                out.add(target)
    return out


def page_glossary(root_el, ref: str, root: Path = Path("."),
                  cache: dict | None = None) -> dict:
    """Resolved term↔gloss pairs on one page, plus what is *not* resolved.

    Pairs come from `@target` and from nothing else: falling back to containment would
    infer which gloss is whose. Unlinked terms are counted rather than guessed at.
    """
    by_id = ids_in(root_el)
    seen_terms = glossed_ids(root_el)
    linked = []
    for gl in root_el.iter(f"{{{TEI_NS}}}gloss"):
        # Which targets count is `glossed_ids`'.
        for target in (gl.get("target") or "").split():
            target = target.lstrip("#")
            if target not in seen_terms:
                continue
            term = by_id[target]
            scope, scope_supplied = list_scope(gl, ref, root, cache)
            linked.append({
                "term": text_of(term),
                # Which element was glossed, so a proper name is separable from a
                # common noun.
                "kind": localname(term),
                "lang": term.get(
                    "{http://www.w3.org/XML/1998/namespace}lang") or "",
                "gloss": text_of(gl),
                # What kind of gloss the *book* says it is: unmarked is the sense,
                # `literal` its "literally, …". `supplied` is who wrote it.
                "type": gl.get("type") or "",
                "supplied": wholly_supplied(gl),
                "scope": scope,
                "scope_supplied": scope_supplied,
                "ref": norm_ref(ref),
            })
    # <term> only: an unlinked headword is a gap in the dictionary, while most proper
    # nouns are never glossed at all.
    unlinked = sum(1 for t in root_el.iter(f"{{{TEI_NS}}}term")
                   if t.get(XML_ID) not in seen_terms)
    return {"pairs": linked, "unlinked_terms": unlinked}


def glossary(root: Path = Path("."), tick: Callable | None = None) -> dict:
    """Every resolved term↔gloss pair in `tei/`, corpus-wide."""
    from .layout import ref_of as _n

    # One cache across the whole sweep, for `list_scope`'s walk back through @prev.
    pairs, unlinked, pages, cache = [], 0, 0, {}
    for p in ptrack(sorted(page_files(root / "tei", ".xml", root)), tick):
        try:
            ref = _n(p.stem, root)
        except ValueError:
            continue
        try:
            tree = etree.parse(str(p))
        except (etree.XMLSyntaxError, OSError):
            continue
        cache[ref] = tree.getroot()
        got = page_glossary(tree.getroot(), ref, root, cache)
        pairs += got["pairs"]
        unlinked += got["unlinked_terms"]
        pages += 1
    return {"pages": pages, "pairs": pairs,
            # Not a defect on its own, but a rising count means terms are being written
            # without their glosses being linked.
            "unlinked_terms": unlinked}


def check_page(ref: str, root: Path = Path(".")) -> dict:
    """The ids on one page that are not canonical, and the pointers into them.

    A move is reported with every neighbour pointer that names the old id. Nothing is
    written: the generator mints the ids (`generate._mint_ids` and its emitters), so a
    move here is a defect to fix there.
    """
    from .seam import next_ref, prev_ref, tei_path

    ref = norm_ref(ref)
    path = tei_path(ref, root)
    if not path.exists():
        raise ValueError(f"no TEI for {ref} at {path}")
    moves = renumber(etree.parse(str(path)).getroot(), ref)
    out = {"ref": ref, "moves": [{"from": k, "to": v} for k, v in moves.items()],
           "neighbours": []}
    if not moves:
        return out
    for nref in (prev_ref(ref), next_ref(ref)):
        npath = tei_path(nref, root) if nref else None
        if not npath or not npath.exists():
            continue
        touched = sum(1 for p in pointers_in(etree.parse(str(npath)).getroot(),
                                              CROSS_FILE_POINTERS)
                      if p["id"] in moves)
        if touched:
            out["neighbours"].append({"ref": nref, "pointers": touched})
    return out
