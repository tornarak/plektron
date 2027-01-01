"""Splice a structure patch into the band the generator built.

A patch (`rulings.patches`, `tei/patches/`) says where the text of a `MainZone-Other` band,
a footnote or a caption breaks into rows and cells, items, lines, speeches or paragraphs. Its structure is kept, and **every
character of text in it is replaced by the generator's own**, markup included, cut at the
patch's boundaries.

Two refusals:

- **The text must be the band's.** The patch's characters, whitespace aside, must be the
  generator's, in order. A patch cannot correct, supply, drop or reorder a word: a word
  is `gt/ocr/`'s, an order is the column ruling's. **A line corrected since is followed**
  (`_followed`): the generator, laying an installed patch, moves its boundaries with the
  text, where it is plain which cell the correction is in. A draft must match to the letter.
- **Nothing the generator marked may cross a boundary**: choosing which cell keeps a
  split link or form is a reading. But for a phrase of the dictionary (`<phr>`), which an
  interlinear gloss takes apart word by word: it is left unmarked there.

Note markers are wrapped later, by `generate._mark_notes`, in whatever cell they fall.
"""
from __future__ import annotations

import copy
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from lxml import etree

from .rulings import PATCH_STRUCTURE, TEI_NS, Patch
from .rulings import PATCH_XML_ID as XML_ID


class Refused(ValueError):
    """A patch whose splice would change what the page says."""


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


#: An erratum's correction (`rulings/misprint`). Not the band's text: a patch is
#: written against what the page prints, which `<sic>` keeps.
_CORR = f"{{{TEI_NS}}}corr"


def _text(el) -> str:
    """An element's printed text, without its tail. Comments contribute nothing,
    and nor does an erratum's `<corr>`."""
    if not isinstance(el.tag, str) or el.tag == _CORR:
        return ""
    return (el.text or "") + "".join(_text(k) + (k.tail or "") for k in el)


def _ink(s: str) -> int:
    return sum(1 for c in s if not c.isspace())


def plain(inner: str) -> str:
    """The text a patch is written against: the band as the generator built it,
    markup stripped. `ruling patch` puts it in a draft."""
    return _text(etree.fromstring(f'<p xmlns="{TEI_NS}">{inner}</p>'))


def _slots(elements) -> list[tuple[object, str, int, int]]:
    """Every place a patch holds text — an element's `text`, a child's `tail` —
    in document order, as `(owner, "text"|"tail", start, end)` over the ink
    (non-whitespace characters) before it. A top-level element's tail is the
    patch's own whitespace between elements and holds nothing."""
    out, at = [], 0

    def walk(el) -> None:
        nonlocal at
        n = _ink(el.text or "")
        out.append((el, "text", at, at + n))
        at += n
        for k in el:
            if isinstance(k.tag, str):
                walk(k)
            n = _ink(k.tail or "")
            out.append((k, "tail", at, at + n))
            at += n

    for el in elements:
        walk(el)
    return out


def _where(ink: str, i: int) -> str:
    return f"…{ink[max(0, i - 20):i]}⟨{ink[i:i + 1]}⟩{ink[i + 1:i + 20]}…"


def _assign(slots, s: int, e: int) -> int:
    """The slot an item spanning ink `[s, e)` falls in, or -1 if it crosses one."""
    for k, (_, _, a, b) in enumerate(slots):
        if a <= s < b:
            return k if e <= b else -1
    if s == e:      # zero-width, after the last ink: the last slot reaching it
        for k in range(len(slots) - 1, -1, -1):
            if slots[k][3] == s:
                return k
    return -1


#: The least share of a patch's characters that must still stand in the band for its
#: boundaries to be moved with the text: less is another text, not a corrected one.
_SAME = 0.75


def _followed(slots, have: str, want: str, breaks: set[int]) -> list | None:
    """The slots of a patch written against `have`, over the band's text as it is now,
    `want`; `None` where that is a guess. `breaks` are the places in `want` with whitespace
    before them.

    A correction inside a slot moves what follows. One that ends or begins at a boundary
    belongs to the side it is printed against, which the whitespace tells; with none there,
    or on both sides, it is refused, and so is a change that runs over a boundary or
    empties a slot."""
    ops = SequenceMatcher(None, have, want, autojunk=False).get_opcodes()
    if sum(i2 - i1 for op, i1, i2, _, _ in ops if op == "equal") < _SAME * max(
            len(have), len(want)):
        return None
    to = {0: 0, len(have): len(want)}
    for b in {x for *_, s, e in slots for x in (s, e)} - set(to):
        met = [o for o in ops if o[1] <= b <= o[2]]
        changed = [o for o in met if o[0] != "equal"]
        if not changed:
            _, i1, _, j1, _ = met[0]
            to[b] = j1 + b - i1
            continue
        if any(i1 < b < i2 for _, i1, i2, _, _ in changed):
            return None
        ends = {j for _, i1, i2, j1, j2 in changed
                for j, at in ((j1, i1), (j2, i2)) if at == b} & breaks
        if len(ends) != 1:
            return None
        to[b] = ends.pop()
    if any(s < e and to[s] >= to[e] for *_, s, e in slots):
        return None
    return [(owner, which, to[s], to[e]) for owner, which, s, e in slots]


def _breaks(text: str) -> set[int]:
    """How much ink stands before each run of whitespace."""
    out, at = set(), 0
    for c in text:
        if c.isspace():
            out.add(at)
        else:
            at += 1
    return out


def splice(patch: Patch, inner: str, indent: str = "      ", flat: bool = False,
           follow: bool = False) -> str:
    """The patch's elements with the generator's marked-up `inner` laid into
    them, each top-level element carrying the patch's rank (`@resp`) and its
    file (`@source`). Raises `Refused`. `flat` is a caption's: a `<figDesc>` takes a list
    and no `<p>`, so a paragraph's words stand in it bare. `follow` lets the band have been
    corrected since the patch was written (`_followed`)."""
    gen = etree.fromstring(f'<p xmlns="{TEI_NS}">{inner}</p>')
    elements = [copy.deepcopy(e) for e in patch.elements]
    # Both sides counted in one form; the band's text is NFD already.
    for el in (e for top in [gen, *elements] for e in top.iter()):
        el.text = _nfd(el.text) if el.text else el.text
        el.tail = _nfd(el.tail) if el.tail else el.tail
    slots = _slots(elements)

    want = "".join(c for c in _nfd(_text(gen)) if not c.isspace())
    have = "".join(c for c in _nfd("".join(
        (getattr(o, "text" if w == "text" else "tail") or "")
        for o, w, _, _ in slots)) if not c.isspace())
    if want != have and follow and (
            moved := _followed(slots, have, want, _breaks(_nfd(_text(gen))))):
        slots = moved
    elif want != have:
        i = next((i for i, (a, b) in enumerate(zip(want, have, strict=False)) if a != b),
                 min(len(want), len(have)))
        raise Refused(f"the patch's text is not the band's at ink {i}: band "
                      f"{_where(want, i)}, patch {_where(have, i)}")

    # What goes in each slot: runs of the generator's text, and its elements
    # whole. Whitespace between two slots is the patch's, so it is dropped here.
    fill: list[list] = [[] for _ in slots]

    def put(k: int, item) -> None:
        if isinstance(item, str) and fill[k] and isinstance(fill[k][-1], str):
            fill[k][-1] += item
        else:
            fill[k].append(item)

    # Whitespace waits until the next ink: inside one slot it is the band's and
    # kept, across two it is where the patch breaks and the patch's own stands.
    state = {"slot": None, "space": "", "at": 0}

    def place(k: int, item) -> None:
        if state["slot"] == k and state["space"]:
            put(k, state["space"])
        state["slot"], state["space"] = k, ""
        put(k, item)

    def text(s: str) -> None:
        for c in s:
            if c.isspace():
                state["space"] += c
                continue
            place(_assign(slots, state["at"], state["at"] + 1), c)
            state["at"] += 1

    def lay(el) -> None:
        text(el.text or "")
        for child in el:
            width = _ink(_text(child))
            k = _assign(slots, state["at"], state["at"] + width)
            name = etree.QName(child).localname if isinstance(child.tag, str) else "comment"
            if k < 0 and name == "phr":
                lay(child)
            elif k < 0:
                raise Refused(f"<{name}> {' '.join(_text(child).split())!r} runs across "
                              "a boundary of the patch's structure")
            else:
                item = copy.deepcopy(child)
                item.tail = None
                place(k, item)
                state["at"] += width
            text(child.tail or "")

    lay(gen)

    for (owner, which, a, b), items in zip(slots, fill, strict=True):
        old = (owner.text if which == "text" else owner.tail) or ""
        if a == b and not items:
            continue                        # the patch's own whitespace stays
        lead = old[:len(old) - len(old.lstrip())]
        trail = old[len(old.rstrip()):] if old.strip() else ""
        strs = [lead]
        els = []
        for it in items:
            if isinstance(it, str):
                if els:
                    els[-1].tail = (els[-1].tail or "") + it
                else:
                    strs[0] += it
            else:
                els.append(it)
        if els:
            els[-1].tail = (els[-1].tail or "") + trail
        else:
            strs[0] += trail
        if which == "text":
            owner.text = strs[0]
            for i, el in enumerate(els):
                owner.insert(i, el)
        else:
            owner.tail = strs[0]
            parent = owner.getparent()
            at = parent.index(owner)
            for i, el in enumerate(els, 1):
                parent.insert(at + i, el)

    # Two patches on one page may both say `w1`, so each id is prefixed with the patch's
    # name; `generate._mint_ids` turns it into the page's positional id once the page is
    # whole.
    stem = Path(patch.source).stem
    for el in (e for top in elements for e in top.iter() if isinstance(e.tag, str)):
        if (ident := el.get(XML_ID)) is not None:
            el.set(XML_ID, f"{stem}.{ident}")
        if (ptr := el.get("corresp")) is not None:
            el.set("corresp", " ".join(f"#{stem}.{t[1:]}" for t in ptr.split()))

    out = []
    for el in elements:
        el.tail = None
        bare = flat and etree.QName(el).localname == "p"
        if not bare:
            el.set("resp", patch.rank)
            el.set("source", patch.source)
        xml = etree.tostring(el, encoding="unicode").replace(f' xmlns="{TEI_NS}"', "", 1)
        out.append(indent + (xml.partition(">")[2].rpartition("</")[0] if bare else xml))
    return "\n".join(out)


# ------------------------------------------------------------- drafts, `ruling patch`

#: Where a patch is drafted before it enters `tei/patches/`: beside the page's
#: other review files, ignored. Named as the store names it, so the one loader
#: checks both.
DRAFTS = "patches"


def draft_dir(ref: str, root) -> Path:
    from .paths import review_dir
    return review_dir(ref, root) / DRAFTS


#: What the draft of a text beside its translation says of itself.
COLUMNS = "each paragraph beside the one that opens level with it"
#: What a glossed block's draft says of itself.
GLOSSED = "each gloss under the word it is printed under, by its place on the scan"


def skeleton(ref: str, first: str, last: str, seen: str, inner: str, by: str,
             glossed: str = "", columns: str = "") -> str:
    """A draft for one band: its anchor, and its text as one `<p>` — which the
    store refuses (no structure), so an unedited draft cannot be installed. With `glossed`,
    a block a rule could set whole (`glossed.structure`), which is ready to install, and so
    with `columns` (`columns.structure`)."""
    from xml.sax.saxutils import escape, quoteattr
    status = "ratified" if by == "ed" else "proposed"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f"<!-- The structure of band {first}…{last} on {ref}. Replace the <p> with "
        f"what the scan sets — {', '.join(PATCH_STRUCTURE)}, with p or quote beside them — "
        "keeping every character of the text in order; whitespace is yours. Then "
        f"`harness ruling patch {ref}` checks it, and with its commit flag installs "
        "it. -->\n"
        f'<patch xmlns="{TEI_NS}" ref={quoteattr(ref)} first={quoteattr(first)} '
        f"last={quoteattr(last)} seen={quoteattr(seen)} status={quoteattr(status)} "
        f'by={quoteattr(by)} note="{GLOSSED if glossed else COLUMNS if columns else ""}">\n'
        f"  {glossed or columns or f'<p>{escape(plain(inner))}</p>'}\n"
        "</patch>\n")


def _check(path, key, inner: str) -> str:
    """'' if the file loads and splices into this band, else why not."""
    from .rulings import Malformed, load_patch
    try:
        got, p = load_patch(path, str(path))
    except Malformed as e:
        return f"malformed: {e}"
    if got != key:
        return f"malformed: anchored {got[0]} {got[1]}…{got[2]}, not this band"
    try:
        splice(p, inner)
    except Refused as e:
        return f"refused: {e}"
    return ""


def _stale(path: Path, key: tuple[str, str, str], seen: str) -> tuple[str, bool]:
    """Why a draft no longer answers its band, and whether it is still a bare
    skeleton. `("", …)` when it was drafted against the band as it stands.

    A band moves under its draft when `gt/ocr/` is corrected or a reading-order ruling
    lands; the draft keeps the `seen` and the anchor it was written against."""
    try:
        el = etree.parse(str(path)).getroot()
    except etree.XMLSyntaxError:
        return "", False
    bare = (el.get("note", "") == "" and len(el) == 1
            and etree.QName(el[0]).localname == "p")
    anchor = (el.get("ref"), el.get("first"), el.get("last"))
    if anchor != key:
        return (f"stale: drafted for {anchor[1]}…{anchor[2]}, the band now runs "
                f"{key[1]}…{key[2]}"), bare
    if el.get("seen") != seen:
        return (f"stale: drafted against seen {el.get('seen')}, the band is now "
                f"{seen}; its text or order has moved"), bare
    return "", bare


def report(root, refs: list[str], by: str | None = None, commit: bool = False,
           tick=None, at: tuple[str, ...] = ()) -> list[dict]:
    """Every band on `refs` a patch could set: its patch and draft, each checked. A
    footnote or a caption, most of which are one paragraph, only where it has one of the
    two, or its anchor is named in `at`: a note's first line, a caption's box.

    `by` writes a skeleton draft for each band holding neither, or a refused
    patch's copy to revise; a bare skeleton the band has moved under is drafted
    again, and an edited draft it has moved under is reported stale rather than
    overwritten. `commit` installs each draft that loads and splices, and removes
    it from `review/`; a model's draft enters at `proposed` only."""
    import shutil

    from . import columns
    from .glossed import structure
    from .rulings import _consult, load_patch, patch_dir, patches
    root = Path(root)
    used, _ = _consult(root, refs, tick)
    store = patches(root)
    rows = []
    small = {k: v for k, v in used.small.items()
             if k in store or k[1] in at or (draft_dir(k[0], root) / f"{k[1]}.xml").exists()}
    if missing := sorted(set(at) - {k[1] for k in small}):
        raise ValueError(f"{', '.join(missing)}: no note of these pages begins on that line, "
                         "and no caption is in that box")
    for key, (inner, seen) in (used.bands | small).items():
        ref, first, last = key
        installed = patch_dir(root) / f"{first}.xml"
        state = ("spliced" if key in used.patches else
                 f"refused: {used.refused[key]}" if key in used.refused else
                 "none")
        draft = draft_dir(ref, root) / f"{first}.xml"
        stale, bare = _stale(draft, key, seen) if draft.exists() else ("", False)
        if by and stale and bare:
            draft.unlink()
            stale = ""
        if by and not draft.exists() and key not in used.patches:
            draft.parent.mkdir(parents=True, exist_ok=True)
            if key in store and installed.exists():
                shutil.copyfile(installed, draft)
            else:
                draft.write_text(skeleton(
                    ref, first, last, seen, inner, by, structure(root, ref, first, last),
                    columns.structure(root, ref, first, last)), encoding="utf-8")
        check = stale or (_check(draft, key, inner) if draft.exists() else "")
        if draft.exists() and not check and commit:
            _, p = load_patch(draft, str(draft))
            if p.status == "ratified" and p.by != "ed":
                check = "refused: a model's patch enters at proposed; a human ratifies it"
            else:
                installed.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(draft, installed)
                draft.unlink()
                state = "installed"
        rows.append({"ref": ref, "first": first, "last": last, "seen": seen,
                     "patch": f"tei/patches/{first}.xml" if key in store else "",
                     "state": state,
                     "draft": str(draft.relative_to(root)) if draft.exists() else "",
                     "check": check or ("ok" if draft.exists() else "")})
    return rows
