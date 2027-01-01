"""One book as one TEI document, joined out of its pages.

`tei/` holds a file per page, each saying what its page prints. This joins them for a
reader who has only the file: what a page turn cut is whole again, the Contents nests the
text into divisions, everything a reference can point at has an id and the reference says
which, and each entity the book names has its record. The header is the text's own
(`tei/corpus-header.xml`).

**Nothing is decided here.** Whether an element runs over a page turn is `@part` and
`@next` on the pages, what a reference points at is `targets`, which picture hangs on a
figure is `figures.resolve_figures`. Where two of them do not meet, nothing is guessed:
the pages stand as they are and `Book.problems` says so.

**The page file is not touched, and this file is never read back**: it is made whole on
every run.

    leaf       a scan, its blocks and its footnotes, ids and targets written
    join       the leaves' blocks in one stream, every page turn closed
    divide     the stream under the Contents' divisions
    lists      the printed lists, out of their stores
    records    the entities the text names
    lexicon    the native words it sets
    english    its translation, beside each block (`tei_english`)
    annotated  the editor's notices and supplements
    build      the whole document, with the header and the entity records
"""
from __future__ import annotations

import copy
import math
import re
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from . import (
    addresses,
    annotations,
    apparatus,
    authorities,
    chapters,
    entities,
    figrefs,
    figures,
    folios,
    geo,
    page_names,
    picture_text,
    pictures,
    targets,
    tei_english,
)
from .layout import lang as prose_lang
from .layout import site_base, stem
from .ns import TEI_NS
from .refs import norm_ref
from .seam import NOT_FLOW, UNITS
from .state import MILESTONE_UNITS, load_toc
from .tei_text import TRANSLATION, is_translation, mark_phrases, reads, unmarked_phrases
from .validate import CORPUS_HEADER

_T = f"{{{TEI_NS}}}"
_ID = "{http://www.w3.org/XML/1998/namespace}id"
_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

#: Where `tei book` writes it. Derived, and ignored by git.
FILE = Path("tei") / "book.xml"

#: The `@type` of a heading whose words are set from the printed lists because the page
#: prints none there.
SUPPLIED = "supplied"


def _name(el) -> str:
    return etree.QName(el).localname


def _make(tag: str, text: str = "", **attrs):
    el = etree.Element(_T + tag, nsmap={None: TEI_NS})
    el.text = text or None
    for k, v in attrs.items():
        if v:
            el.set(_ID if k == "id" else _LANG if k == "lang" else k.rstrip("_"), v)
    return el


@dataclass
class Leaf:
    """One scan. `blocks` opens with its `<pb>`; `cut` is the end of a word that this
    page prints and the page before began (`text.Book.page`'s `turns`)."""

    ref: str
    blocks: list
    cut: str = ""
    notes: list = field(default_factory=list)


@dataclass
class Book:
    doc: etree._Element
    #: `{page, what, why}` for each thing left as the pages have it.
    problems: list[dict]
    counts: dict[str, int]


# ------------------------------------------------------------------- the page turn


def _flows(el) -> bool:
    return _name(el) not in NOT_FLOW | {"pb", "milestone"}


def _unit(el, last: bool):
    """The part of a container a page turn can cut: its last or first `seam.UNITS`
    child."""
    unit = UNITS.get(_name(el))
    kids = [k for k in el if isinstance(k.tag, str) and _name(k) == unit]
    return (kids[-1] if last else kids[0]) if kids else None


def _runs_out(el) -> bool:
    if _name(el) in UNITS:
        return bool(el.get("next"))
    return el.get("part") in ("I", "M")


def _runs_in(el, before) -> bool:
    """Whether `el` goes on from `before`, by what the two pages say."""
    if _name(el) != _name(before):
        return False
    if _name(el) in UNITS:
        return before.get("next") == f"#{el.get(_ID)}"
    return el.get("part") in ("F", "M")


def _append(into, nodes: list, text: str | None) -> None:
    """`nodes`, then `text`, at the end of `into`, parted from what stands there."""
    if len(into):
        into[-1].tail = (into[-1].tail or "").rstrip() + "\n"
    else:
        into.text = (into.text or "").rstrip() + "\n"
    for n in nodes:
        n.tail = None
        into.append(n)
    if nodes:
        nodes[-1].tail = (text or "").lstrip() or None
    elif text:
        if len(into):
            into[-1].tail += text.lstrip()
        else:
            into.text += text.lstrip()


def _texts(el) -> Iterator[tuple]:
    """`(element, "text" | "tail")` of every printing text in `el`, last first."""
    for kid in reversed(el):
        if (kid.tail or "").strip():
            yield kid, "tail"
        if isinstance(kid.tag, str):
            yield from _texts(kid)
    if (el.text or "").strip():
        yield el, "text"


def _mark_cut(el, pb, cut: str) -> bool:
    """Set `pb` inside the word that ends `el`, before its `cut`, which may run over
    several elements (a native word and the full stop after it). False where the text
    there does not end so."""
    left, last = cut, True
    for owner, where in _texts(el):
        text = getattr(owner, where)
        text = text.rstrip() if last else text
        last = False
        if len(text) < len(left) and left.endswith(text):
            left = left[:-len(text)]
            continue
        if not text.endswith(left):
            return False
        pb.set("break", "no")
        pb.tail = text[len(text) - len(left):]
        setattr(owner, where, text[:len(text) - len(left)])
        if where == "text":
            owner.insert(0, pb)
        else:
            up = owner.getparent()
            up.insert(up.index(owner) + 1, pb)
        return True
    return False


def _uncut(ref: str, cut: str) -> dict:
    return {"page": ref, "what": f"the word ending {cut!r}",
            "why": "the page before does not end with it, so the page mark stands after "
                   "the word"}


def _splice(a, b, floats: list, cut: str, ref: str, problems: list[dict],
            english=None) -> None:
    """Join `b`, the next page's half, onto `a`, with what stood between them."""
    if _name(a) in UNITS:
        ua, ub = _unit(a, last=True), _unit(b, last=False)
        on = (ua is not None and ub is not None
              and (ua.get("part") in ("I", "M") and ub.get("part") in ("F", "M")
                   or ua.get("next") and ua.get("next") == f"#{ub.get(_ID)}"))
        if on:
            _splice(ua, ub, floats, cut, ref, problems, english)
            b.remove(ub)
        else:
            _append(a, floats, None)
        for kid in list(b):
            a.append(kid)
        _carry(a, b)
        return
    if cut:
        pb = next((f for f in reversed(floats) if _name(f) == "pb"), None)
        if pb is not None and _mark_cut(a, pb, cut):
            floats = [f for f in floats if f is not pb]
        else:
            problems.append(_uncut(ref, cut))
    _append(a, floats, b.text)
    for kid in list(b):
        a.append(kid)
    _carry(a, b)
    if english is not None:
        english.join(a, b, targets.leaf_id(ref))


def _carry(a, b) -> None:
    """What the joined element still says of the page after `b`."""
    a.attrib.pop("part", None)
    a.attrib.pop("next", None)
    if b.get("part") == "M":
        a.set("part", "I")
    if b.get("next"):
        a.set("next", b.get("next"))


def _heading(el) -> bool:
    """A heading that ends a text: a division's, or the commentary's own."""
    if _name(el) == "milestone":
        return True
    label = _only_label(el)
    return label is not None and label.get("type") == "notes"


def _held(el) -> bool:
    """An attribution the generator set after the translation on its own page, which
    belongs at the end of its text. One a ruling placed, or the rule found there, is in
    its place already."""
    return ((el.get("rend") or "").split() == ["attribution"] and _name(el) == "p"
            and not el.get("resp"))


def join(leaves: list[Leaf], problems: list[dict], english=None) -> list:
    """The leaves' blocks as one stream. What stood between the halves of a paragraph (a
    page mark, a plate's leaf, a figure) stands inside it, where the page turned."""
    stream: list = []
    running = None                # the element the last page left unfinished
    before = None                 # the last element of the text so far
    for leaf in leaves:
        lead = next((i for i, el in enumerate(leaf.blocks) if _flows(el)), None)
        if lead is None:          # a plate, a blank: whatever runs, runs past it
            stream.extend(leaf.blocks)
            continue
        first, floats = leaf.blocks[lead], leaf.blocks[:lead]
        joined = False
        if running is not None:
            since = stream[stream.index(running) + 1:]
            if (_runs_in(first, running)
                    and not any(_name(f) == "milestone" for f in since + floats)):
                del stream[len(stream) - len(since):]
                _splice(running, first, since + floats, leaf.cut, leaf.ref, problems, english)
                stream.extend(leaf.blocks[lead + 1:])
                joined = True
            else:
                problems.append({"page": leaf.ref, "what": f"<{_name(running)}>",
                                 "why": "the page before leaves it unfinished and this "
                                        "page does not go on with it"})
        if not joined:
            pb = next((f for f in floats if _name(f) == "pb"), None)
            if leaf.cut and pb is not None and before is not None:
                # The end of the word was all that ran over: nothing here goes on.
                at = leaf.blocks.index(pb)
                if _mark_cut(before, pb, leaf.cut):
                    leaf.blocks = leaf.blocks[:at] + leaf.blocks[at + 1:]
                else:
                    problems.append(_uncut(leaf.ref, leaf.cut))
            stream.extend(leaf.blocks)
        ends = next((el for el in reversed(leaf.blocks) if _flows(el)), None)
        ends = running if joined and ends is first else ends
        running = ends if ends is not None and _runs_out(ends) else None
        before = ends if ends is not None else before
    if running is not None:
        problems.append({"page": leaves[-1].ref, "what": f"<{_name(running)}>",
                         "why": "the text ends with it unfinished"})
    out, held = [], []
    for el in stream:
        if _held(el):
            held.append(el)
            continue
        if held and _heading(el):
            # Before the page mark that brings the heading in, not after it.
            at = len(out)
            while at and _name(out[at - 1]) == "pb":
                at -= 1
            out[at:at] = held
            held = []
        out.append(el)
    return out + held


# ------------------------------------------------------------------- the divisions


def _only_label(el):
    from .tei_html import _only_label as only
    return only(el) if _name(el) == "p" else None


def _as_heads(items: list, at: int) -> tuple[list, bool]:
    """`(the printed heading's lines from items[at], whether the next block opens with a
    run-in head)`. A line is a text's number (`4.`), or a label with nothing beside it
    but a note's marker. A heading somebody ruled under one the zones gave is the next
    smaller, and no part of it."""
    from .tei_html import _front_labels, _number_line
    lines = []
    zoned = False
    for el in items[at:]:
        if _name(el) in ("gap", "figure", "pb"):
            continue
        if _name(el) != "p":
            return lines, False
        kids = [k for k in el if isinstance(k.tag, str)]
        label = _only_label(el)
        alone = label is not None or (
            _front_labels(el) == 1 and len(kids) > 1 and not (kids[0].tail or "").strip()
            and all(_name(k) == "ref" and k.get("type") == "note"
                    and not (k.tail or "").strip() for k in kids[1:]))
        if _number_line(el) or (alone and kids[0].get("type") != "notes"):
            if alone and zoned and kids[0].get("type") == "heading":
                return lines, False
            zoned = zoned or (alone and not kids[0].get("type"))
            lines.append(el)
            continue
        return lines, _front_labels(el) > 0
    return lines, False


def _run_in_below(items: list, at: int, title: str) -> bool:
    """Does the page print `title` run into the paragraph a smaller heading opens on, ahead of
    that one? `WARS. Seventeenth Century Wars. — Soon after` is the paragraph of both."""
    from .tei_html import _front_labels
    said = lambda s: " ".join(s.split()).rstrip(".").casefold()
    below = next((el for el in items[at:] if _name(el) != "milestone"), None)
    return (below is not None and items[at] is not below and _name(below) == "p"
            and _front_labels(below) > 1
            and said("".join(below.find(_T + "label").itertext())) == said(title))


def _to_head(p) -> None:
    """A printed heading's paragraph as a `<head>`, its label's words its own."""
    p.tag = _T + "head"
    label = p.find(_T + "label")
    if label is not None and not (p.text or "").strip():
        if label.get("resp"):
            p.set("resp", label.get("resp"))
        label.attrib.clear()
        etree.strip_tags(p, _T + "label")


def _title(entry: dict, lang: str) -> str:
    return chapters.title(chapters.shown(entry, lang))


def _as_contents(heads: list, title: str) -> None:
    """A chapter's heading that its page keeps only for the note on it (`tei generate` drops
    the rest, which the Contents say): worded as every other chapter's is, its mark kept."""
    if len(heads) == 1 and all(_name(k) == "ref" for k in heads[0]) \
            and _letters(heads[0].text or "") == _letters(title):
        heads[0].text = title
        heads[0].set("resp", "#mz")
        heads[0].set("type", SUPPLIED)


def divide(items: list, toc: list[dict], level: int, lang: str = "en",
           opens: dict[str, dict] | None = None) -> tuple:
    """`(front, body)`: the stream under the divisions its milestones open.

    The Contents nests them. A division no page opens, over ones that are opened, is made
    for them (the 1900 *Materials*' Sections). What comes before the first milestone is
    the front matter, unless there is none and it is all the text; `opens` is `{leaf id: {id, title}}` for a part of it that begins on
    that leaf and no milestone opens, or, after a chapter, for leaves that are none of its.

    **A heading is said once.** The page's own lines are the `<head>` where it sets one;
    one run into its paragraph stays there as `<label>`; a page that prints neither gets
    the Contents' title, marked `SUPPLIED`. So does a part the editor `called` something
    its page does not say, over the page's own heading.
    """
    by_id = {e["id"]: e for e in toc if e.get("id")}
    parents = chapters.parents(toc)
    front, body = _make("front"), _make("body")
    stack: list[tuple] = []                       # (toc id, div), outermost first

    def open_div(ident: str, into, supply: bool):
        e = by_id.get(ident) or {"id": ident, "title": ident}
        div = _make("div", id=ident, n=e.get("number") or "",
                    type=MILESTONE_UNITS.get(e.get("level") or 0, "section"))
        div.tail = "\n"
        into.append(div)
        if supply:
            head = _make("head", _title(e, lang), resp="#mz", type=SUPPLIED)
            head.tail = "\n"
            div.append(head)
        return div

    here = front
    loose = None                                  # front matter under no ToC entry
    for i, el in enumerate(items):
        if _name(el) != "milestone":
            e = (opens or {}).get(el.get(_ID) or "")
            if here is front or loose is not None or e is not None:
                if e is not None:
                    by_id.setdefault(e["id"], e)
                    lines, run_in = _as_heads(items, i + 1)
                    into = body if len(body) else front
                    here = loose = open_div(e["id"], into, not (lines or run_in) or (
                        "called" in e and _letters(e["title"]) not in {
                            _letters(_reads(p)) for p in lines}))
                    if into is front:
                        loose.set("type", "introduction")
                    stack.clear()
                    for p in lines:
                        _to_head(p)
                elif here is front and _name(el) not in ("pb", "figure", "gap"):
                    here = loose = _make("div", type="preface")
                    loose.tail = "\n"
                    front.append(loose)
            here.append(el)
            continue
        ident = el.get("n") or ""
        chain = [ident]
        while chain[0] in parents:
            chain.insert(0, parents[chain[0]])
        keep = 0
        while (keep < len(stack) and keep < len(chain) - 1
               and stack[keep][0] == chain[keep]):
            keep += 1
        # The mark of the page the heading is on belongs with it; a blank or a list's
        # leaf before that one does not.
        mark = None
        if len(here) and _name(here[-1]) == "pb" and not here[-1].get("type"):
            mark = here[-1]
            here.remove(mark)
        del stack[keep:]
        loose = None
        outer = stack[-1][1] if stack else body
        for up in chain[keep:-1]:
            outer = open_div(up, outer, True)
            stack.append((up, outer))
        lines, run_in = _as_heads(items, i + 1)
        run_in = run_in or _run_in_below(items, i + 1, _title(by_id[ident], lang)
                                         if ident in by_id else "")
        here = open_div(ident, outer, not (lines or run_in))
        stack.append((ident, here))
        for p in lines:
            _to_head(p)
        if (by_id.get(ident) or {}).get("level") == 1:
            _as_contents(lines, _title(by_id[ident], lang))
        if mark is not None:
            stack[keep][1].insert(0, mark)
    if not len(body):
        # No page opens a heading: there is no front matter to tell from the text.
        body.extend(list(front))
    for el in (*front.iter(_T + "div"), *body.iter(_T + "div")):
        for kid in el:
            kid.tail = "\n"
    return front, body


# ------------------------------------------------------------------------ the leaf


class _Pages:
    """Reads each scan into a `Leaf`: ids on, targets written, comments off."""

    def __init__(self, root: Path, store: dict, problems: list[dict]):
        from . import tei_html
        from .text import book
        from .zones import LEAF_KINDS, load_splits
        self.root, self.store, self.problems = root, store, problems
        self.english = tei_english.English(root, problems)
        self.to = targets.of(root)
        self.text = book(root)
        self.read_pages = frozenset(self.text.refs)
        self.site = origin(root) + site_base(root)
        self.described = picture_text.said(root)
        self.plates = {h["ref"]: n for n, h in self.to.by_plate.items()}
        self.source = lambda ref: tei_html.page_source(ref, root)[0]
        self.folios = folios.recorded(root)
        self.kinds = {r: k for r, k in load_splits(root).items() if k in LEAF_KINDS}
        self.shown = {r["refs"][0]: r["pictures"] for r in chapters.declared(root)
                      if r["pictures"]}
        self.lang = ""
        self.last_note = None

    def read(self, ref: str) -> Leaf:
        path = self.source(ref)
        if path is None:
            return self.bare(ref)
        doc = etree.parse(str(path)).getroot()
        self.lang = self.lang or doc.find(f"{_T}text").get(_LANG) or ""
        body = doc.find(f".//{_T}body")
        etree.strip_tags(body, etree.Comment, etree.ProcessingInstruction)
        self.pictures(ref, body)
        self.references(ref, body)
        self.english.read(ref, body)
        for el in body.iter(etree.Element):
            # A path in the repository, which the file does not come with.
            if (el.get("source") or "").startswith("patches/"):
                del el.attrib["source"]
        leaf = Leaf(ref, [])
        if ref in self.read_pages:
            turns = self.text.page(ref)["turns"]
            leaf.cut = turns[0]["at"][2] if turns else ""
        else:
            self.problems.append({"page": ref, "what": "the page's opening word",
                                  "why": "the page has no lines and zones here, so a "
                                         "word the page turn cut is not marked"})
        before = self.last_note
        for el in list(body):
            if _name(el) == "note":
                self.note(leaf, el, before)
            else:
                leaf.blocks.append(el)
        pb = next((b for b in leaf.blocks if _name(b) == "pb"), None)
        if pb is None:
            pb = _make("pb")
            leaf.blocks.insert(0, pb)
        pb.set(_ID, targets.leaf_id(ref))
        return leaf

    def note(self, leaf: Leaf, el, before) -> None:
        """A note with no number is the rest of `before`, the last note of the pages before
        this one, wherever among this page's own notes it stands: the page's file has it
        after them, and the print above. With none before it, it is a note of its own."""
        n = el.get("n")
        if not n and before is not None:
            turn = targets.leaf_id(leaf.ref)
            _append(before, [], el.text)
            # Paragraphs are not joined half to half, so the note says itself where it goes on.
            if any(_name(k) == "p" for k in (*before, *el)):
                before.append(_make("anchor", type="turn", corresp=f"#{turn}"))
            for kid in list(el):
                before.append(kid)
            self.english.join(before, el, turn)
            return
        el.set(_ID, targets.note_id(leaf.ref, n or f"u{len(leaf.notes) + 1}"))
        el.set("corresp", f"#{targets.leaf_id(leaf.ref)}")
        el.tail = "\n"
        leaf.notes.append(el)
        self.last_note = el

    def graphic(self, ref: str, key: str):
        return _graphic(f"{self.site}/fig/{ref}/{key}.png",
                        self.described.get(picture_text.figure(self.root, ref, key)))

    def piece(self, ref: str, picture: dict):
        """A picture the declaration names on a leaf that is one (`chapters.declared`): the
        editor's leaf at its address on the site, or the box of it a media fragment says."""
        from .edition_ui import leaf_source
        path, _ = leaf_source(ref, self.root)
        url = f"{self.site}/leaf/{ref}{path.suffix if path else '.png'}"
        if box := picture.get("box"):
            url += f"#xywh={','.join(map(str, box))}"
        el = _make("figure", id=targets.figure_id(f"{ref}/{picture['key']}"))
        el.append(_make("figDesc", picture["caption"]))
        el.append(_graphic(url, picture_text.Said(picture["shows"], "", "#llm")))
        return el

    def pictures(self, ref: str, body) -> None:
        figs = list(body.iter(_T + "figure"))
        if not figs:
            return
        handles = [{"n": f.get("n") or "", "i": i} for i, f in enumerate(figs)]
        for el, row in zip(figs, figures.resolve_figures(
                handles, list(self.to.figures_on(ref))), strict=True):
            if row["figure"] is None:
                self.problems.append({"page": ref, "what": f"Fig. {row['n']}".strip(". "),
                                      "why": row["why"]})
                continue
            keys = figures.crop_keys(row["figure"])
            el.set(_ID, targets.figure_id(f"{ref}/{keys[0]}"))
            el.extend(self.graphic(ref, k) for k in keys)

    def references(self, ref: str, body) -> None:
        for block in body:
            for el in block.iter(_T + "ref"):
                kind, n = el.get("type"), el.get("n")
                if kind != "note" and next(el.iterancestors(_T + "sic"), None) is not None:
                    continue            # the misprint's; the correction has its own
                if kind == "note":
                    h = {"kind": "note", "number": n or "", "plate": ""}
                else:
                    h = figrefs.unmark(kind, n, el.get("cRef"))
                    if h is None:
                        continue
                    h = dict(h, before=_before(el, block))
                ident, why = self.to.where(h, ref)
                if ident:
                    el.set("target", f"#{ident}")
                    # TEI takes one or the other.
                    el.attrib.pop("cRef", None)
                else:
                    self.problems.append(
                        {"page": ref, "what": figrefs.label(h), "why": why})

    def bare(self, ref: str) -> Leaf:
        """A leaf with no page of its own: what kind it was ruled, and its pictures."""
        from .generate import captions_marked
        kind = self.kinds.get(ref, "")
        pb = _make("pb", id=targets.leaf_id(ref), type=kind)
        if (said := self.folios.get(ref)) and said.printed:
            pb.set("n", folios.shown(said.n))
        if not kind:
            return Leaf(ref, [pb, _make("gap", reason="not transcribed", unit="page")])
        if ref in self.shown:
            return Leaf(ref, [pb, *(self.piece(ref, p) for p in self.shown[ref])])
        figs = figures.in_printed_order(list(self.to.figures_on(ref)))
        if not figs:
            return Leaf(ref, [pb])
        marked = captions_marked(ref, self.root, store=self.store)
        made = []
        for f in figs:
            keys = figures.crop_keys(f)
            el = _make("figure", id=targets.figure_id(f"{ref}/{keys[0]}"),
                       n=str(f.get("n") or ""))
            said = marked.get(figures.zone_suffix(f.get("caption_zone") or ""))
            if said:
                desc = etree.fromstring(f'<figDesc xmlns="{TEI_NS}">{said}</figDesc>')
                el.append(desc)
            el.extend(self.graphic(ref, k) for k in keys)
            for k, g in zip(keys[1:], list(el.iter(_T + "graphic"))[1:], strict=True):
                # Its own id: a plate's second picture may be a figure of its own.
                g.set(_ID, targets.figure_id(f"{ref}/{k}"))
            made.append(el)
        number = self.plates.get(ref)
        if number is not None:
            plate = _make("figure", id=targets.plate_id(number), type="plate", n=number)
            if title := self.to.plate_captions.get(number):
                plate.append(_make("head", title, resp="#mz", type=SUPPLIED))
            plate.extend(made)
            made = [plate]
        self.references(ref, made)
        return Leaf(ref, [pb, *made])


def _before(el, block) -> str:
    """The prose in front of `el` in its block, which says whose plate it is."""
    out: list[str] = []

    def walk(node) -> bool:
        if node is el:
            return True
        out.append(node.text or "")
        for kid in node:
            if walk(kid):
                return True
            out.append(kid.tail or "")
        return False
    walk(block)
    return "".join(out)[-160:]


# --------------------------------------------------------------- the entity records

#: How each class is listed: the list, one record in it, and the element its name is in.
#: A class TEI has no list of its own for is a plain list.
_RECORDS = {
    "person": ("listPerson", "person", "persName"),
    "people": ("listOrg", "org", "orgName"),
    "institution": ("listOrg", "org", "orgName"),
    "place": ("listPlace", "place", "placeName"),
    "land": ("listPlace", "place", "placeName"),
    "river": ("listPlace", "place", "placeName"),
    "water": ("listPlace", "place", "placeName"),
    "source": ("listBibl", "bibl", "title"),
    "event": ("listEvent", "event", "label"),
}
_PLAIN = ("list", "item", "name")

#: `edition_ui.gloss_html`'s closed set of elements, in TEI.
_FROM_HTML = {"p": "p", "ul": "list", "li": "item", "blockquote": "quote", "strong": "hi",
              "em": "hi", "code": "code", "h5": "label", "h6": "label"}


def _citer(root: Path, bare: Callable[[str], bool] | None = None) -> page_names.Citer:
    """The pages authored prose cites, as references to this book's leaves. A page of another
    book is named and leads nowhere: this file does not hold it. `bare` says where `1-044`
    alone means a page of this one, which a store the workspace shares never does."""
    from .web import stores
    cite = stores.citer(root, "", bare)
    find = cite.books

    def book(name: str) -> page_names.Book | None:
        got = find(name)
        return got and got._replace(link=lambda ref, _: (
            f"#{targets.leaf_id(ref)}" if name == cite.own else ""))
    cite.books = book
    return cite


def _blocks(html: str, held: set[str]) -> list:
    """The editor's prose, as the reading view sets it (`edition_ui.gloss_html`), in TEI."""
    from lxml import html as LH

    def words(into, text: str | None) -> None:
        _say(into, text or "")

    def turn(node, into) -> None:
        if node.tag == "a":
            ident, href = node.get("data-ref"), node.get("href") or ""
            aim = (f"#{targets.entity_id(ident)}" if ident in held else
                   href if not ident and href.startswith(("http", "#leaf-")) else "")
            el = (_make("ref", target=aim) if aim else
                  _make("foreign", lang=node.get("lang")) if node.get("lang") else
                  _make("seg"))
        else:
            el = _make(_FROM_HTML[node.tag])
            if node.tag in ("strong", "em"):
                el.set("rend", "bold" if node.tag == "strong" else "italic")
        into.append(el)
        words(el, node.text)
        for kid in node:
            turn(kid, el)
            words(el, kid.tail)

    out = _make("div")
    for block in LH.fragments_fromstring(html):
        if block.tag in ("h5", "h6"):
            p = _make("p")
            out.append(p)
            turn(block, p)
        else:
            turn(block, out)
    return list(out)


def _note(text: str, store: dict, held: set[str], cite: page_names.Citer, **attrs):
    from .edition_ui import gloss_html
    out = _make("note", **attrs)
    out.extend(_blocks(gloss_html(text, store, cite=cite), held))
    return out


def _say(into, text: str) -> None:
    if not text:
        return
    if len(into):
        into[-1].tail = (into[-1].tail or "") + text
    else:
        into.text = (into.text or "") + text


def _work(rec: dict, works: dict[str, dict]) -> list:
    """What the bibliography says of the work a `source` entry is: its author, its title in
    full and in English, what it is in, where and when, and the copies found, each of those
    at its own rank."""
    work = works.get(rec.get("authority") or "")
    if work is None:
        return []
    lang = work.get("lang") or ""
    # `in` is the key of the work this one is part of, which no reader knows it by.
    within = (works.get(work.get("in") or "") or {}).get("title")
    out = [_make("author", work.get("author") or ""),
           _make("title", work.get("title") or "", type="full", lang=lang),
           _make("title", work.get("title_en") or "", type="translation", lang="en"),
           *(_make("title", said or "", type="in") for said in (work.get("container"), within)),
           _make("pubPlace", work.get("place") or ""),
           _make("date", str(work.get("year_printed") or work.get("year") or ""))]
    out = [el for el in out if el.text]
    for f, label in (("doi", "DOI"), ("url", "copy")):
        if got := work.get(f):
            note = _make("note", type="see", resp=got["provenance"])
            note.append(_make("ref", label, target=got["url"]))
            out.append(note)
    return out


def on_the_map(ident: str, store: dict, root: Path) -> bool:
    """Does the atlas draw this entry? What `geomap.js`'s `compose` answers, asked without
    running it: it draws whatever has an extent (`edition_ui.atlas_data`'s `own`)."""
    return bool(geo.extent_of(ident, store, root) or store[ident]["frame"])


#: More than these on one small picture are printed over each other.
_NAMES_ON_A_MAP = 12
#: `geomap.js`'s padding and least span, and a preview's shape (`mapshots`).
_PAD, _LEAST, _ASPECT = 0.06, math.degrees(0.02), 1200 / 630


def map_view(ident: str, store: dict, root: Path) -> tuple[float, float, float, float]:
    """The longitudes and latitudes the picture of an entry's map takes in, west, south, east,
    north: framed on what holds it, as `mapshot.mjs` frames it. The projection scales
    longitude alone, so it is a box of them."""
    rec = store[ident]
    up = entities.tree_parent(rec)
    w, s, e, n = (rec["frame"] or (geo.extent_of(up, store, root) if up else None)
                  or geo.extent_of(ident, store, root))
    lon, lat = (w + e) / 2, (s + n) / 2
    shrink = math.cos(math.radians(lat))
    wide, high = (max(span, _LEAST) * (1 + 2 * _PAD) for span in ((e - w) * shrink, n - s))
    wide, high = max(wide, high * _ASPECT), max(high, wide / _ASPECT)
    return lon - wide / shrink / 2, lat - high / 2, lon + wide / shrink / 2, lat + high / 2


def map_shows(ident: str, store: dict, root: Path) -> bool:
    """Is the picture of its map worth a place in a book? The atlas has the land round
    Siberia and draws none beyond, so a map that reaches past it paints land as sea; and
    one with neither a shore, a river nor an outline in it is a dot on blank paper. The site's
    map can be moved, and read closer, where many names are printed over each other. **A
    people with no area of its own** is framed on its parent's, which a picture leaves
    unpainted."""
    rec = store[ident]
    if not on_the_map(ident, store, root):
        return False
    land = geo.shape("base:land", root)
    west, south, east, _ = geo.bounds(land) or (0, 0, 0, 0)
    w, s, e, n = map_view(ident, store, root)
    if w < west or e > east or s < south or len(geo.geo_refs(rec)) > _NAMES_ON_A_MAP:
        return False
    below = geo.children(store).get(ident, [])
    if rec["class"] == "people" and not (rec["geo"] or below):
        return False
    up = entities.tree_parent(rec)
    drawn = [rec, *(store[k] for k in below), *([store[up]] if up and not rec["frame"] else [])]
    x_edge, y_edge = (e - w) / 20, (n - s) / 20      # a shore in the corner tells nothing
    return any(map(geo.geo_shapes, drawn)) or any(
        w + x_edge < x < e - x_edge and s + y_edge < y < n - y_edge
        for ring in geo.rings(land) for x, y, *_ in ring)


def _graphic(url: str, said: picture_text.Said | None = None):
    """A picture, with what it shows where that has been said, at its rank."""
    out = _make("graphic", url=url)
    if said:
        out.append(_make("desc", said.alt, type="alt", resp=said.rank))
        if said.longer:
            out.append(_make("desc", said.longer, type="longer", resp=said.rank))
    return out


def _figure(graphic, *credit):
    fig, says = _make("figure"), _make("p")
    fig.append(graphic)
    for bit in credit:
        _say(says, bit) if isinstance(bit, str) else says.append(bit)
    fig.append(says)
    return fig


def _shows(kind: str, rank: str, graphic, *credit):
    out = _make("note", type=kind, resp=rank)
    out.append(_figure(graphic, *credit))
    return out


def _placed(rec: dict, root: Path, ledger: dict, site: str, address: str,
            widths: tuple[int, int]) -> dict | None:
    """A record's picture (`pictures`) at its whole address, the joined book being read
    away from the site."""
    pic = pictures.at(pictures.resolve(rec, ledger), root, f"{site}/{address}/image",
                      widths, site)
    if pic and pic["page"].startswith("/"):           # another book's, on the same site
        pic["page"] = origin(root) + pic["page"]
    return pic


def _credit(pic: dict) -> list:
    """What is said under a picture. **One served from here is linked from its own caption**;
    Commons' author, licence and page are each owed."""
    link = lambda said, to: _make("ref", said, target=to)
    if pic.get("local"):
        return [link(pic["caption"] or pic["credit"], pic["page"])]
    return [f"{pic['caption']} · " if pic["caption"] else "",
            f"{pic['artist'] or 'unknown author'} · ",
            link(pic["licence"], pic["licence_url"]) if pic["licence_url"] else pic["licence"],
            " · ", link(pic["credit"], pic["page"]),
            "" if pic["source"] == "editor" else ", via Wikidata"]


def _shown(rec: dict, store: dict, root: Path, ledger: dict, site: str, rank: str,
           described: dict[str, picture_text.Said]) -> list:
    """What the entry's card shows: its picture, with what is owed for it, and its map. A
    picture reached through Wikidata is a rule's pick; one the entry names is as sure as
    the entry (`rank`)."""
    from .edition_ui import ENTITY_IMAGE_WIDTHS
    out = []
    if pic := _placed(rec, root, ledger, site, addresses.entity(rec["id"]),
                      ENTITY_IMAGE_WIDTHS):
        out.append(_shows("picture", rank if pic["source"] == "editor" else "#mz",
                          _graphic(pic["full"], described.get(pic["image"])), *_credit(pic)))
    if map_shows(rec["id"], store, root):
        out.append(_shows("map", "#mz", _graphic(f"{site}/{addresses.map_preview(rec['id'])}"),
                          entities.map_text(rec["id"], store)))
    return out


def _record(rec: dict, store: dict, held: set[str], own: str, cite: page_names.Citer, works: dict[str, dict],
            shown: Callable[[dict, str], list]):
    """One entity's record: its name, the forms this book has for it, what the edition
    says of it, where it is, what it belongs to, who else describes it, and what its card
    shows."""
    _, tag, naming = _RECORDS.get(rec["class"], _PLAIN)
    rank = "#ed" if rec["review"] == "ed" else "#llm"
    el = _make(tag, id=targets.entity_id(rec["id"]), resp=rank)
    if tag in ("org", "place"):
        el.set("type", rec["class"])
    other = {(a["form"], a["lang"]) for a in rec["aliases"]
             if a["text"] in ("", own) and a["scope"] == entities.UNPRINTED}
    forms = {(a["form"], a["lang"]) for a in rec["aliases"] if a["text"] == own} - other
    # The name the entry goes by is often a form the book prints, said once.
    same = [lang for form, lang in forms if form == rec["canonical"]]
    el.append(_make(naming, rec["canonical"], lang=same[0] if len(same) == 1 else ""))
    for form, lang in sorted(forms):
        if form != rec["canonical"]:
            el.append(_make(naming, form, type="form", lang=lang))
    for form, lang in sorted(other):
        if form != rec["canonical"]:
            el.append(_make(naming, form, type=entities.UNPRINTED, lang=lang))
    el.extend(_work(rec, works))
    for g in rec["geo"]:
        if g["kind"] == "point" and tag == "place":
            loc = _make("location")
            loc.append(_make("geo", f"{g['lat']} {g['lon']}"))
            el.append(loc)
    for what in ("within", "part_of"):
        if rec.get(what) in held:
            note = _make("note", type=what.replace("_", "-"))
            note.append(_make("ref", store[rec[what]]["canonical"],
                              target=f"#{targets.entity_id(rec[what])}"))
            el.append(note)
    if rec["gloss"].strip() and rec["gloss"].strip() != entities.UNWRITTEN:
        el.append(_note(rec["gloss"], store, held, cite, type="gloss"))
    from .edition_ui import LINK_KINDS
    for link in rec["links"]:
        kind, _, rest = link.partition(":")
        if fmt := LINK_KINDS.get(kind, ("",))[0]:
            note = _make("note", type="see")
            note.append(_make("ref", "online" if kind == "url" else kind,
                              target=fmt.format(rest).replace(" ", "_")))
            el.append(note)
    el.extend(shown(rec, rank))
    if tag == "place":
        # TEI fixes the order inside a place: its names, its location, then notes.
        el[:] = sorted(el, key=lambda k: {"placeName": 0, "location": 1}.get(_name(k), 2))
    return el


def _word(card: dict, store: dict, held: set[str], cite: page_names.Citer, authored: dict):
    """A form more than one entity claims: the word, and what it may mean."""
    el = _make("item", id=targets.entity_id(card["id"]), resp="#mz")
    title = (authored or {}).get("title") or " / ".join(card["forms"])
    el.append(_make("name", title))
    members = _make("list", type="may-mean")
    for i in card["ids"]:
        item = _make("item")
        item.append(_make("ref", store[i]["canonical"], target=f"#{targets.entity_id(i)}"))
        members.append(item)
    if authored and authored.get("gloss", "").strip() not in ("", entities.UNWRITTEN):
        el.append(_note(authored["gloss"], store, held, cite, type="gloss"))
    el.append(members)
    return el


def records(named: dict[str, str], root: Path, store: dict, site: str,
            problems: list[dict]) -> tuple:
    """`(<standOff>, the entries it holds)`: a record for everything `named` (`{id: the words it is said in}`),
    and for what those records rest on (what a place is within, what a word may mean).

    A Russian form can be contested only where it declines (`Якутскомъ`, the town's or
    the people's), and no list of the store's own spellings has it. What it may mean is
    asked of the form itself, as `tei generate` asked."""
    index = entities.alias_index(store)
    words = entities.disambiguations(index)
    for i, said in named.items():
        if i not in words and i.startswith(f"{entities.DISAMBIG}:"):
            hit = next((h for h in entities.match(said, index) if h["disambig"] == i), None)
            if hit is not None:
                words[i] = {"id": i, "forms": [hit["text"]], "ids": sorted(hit["ids"])}
    held: set[str] = set()
    todo = sorted(named)
    while todo:
        i = todo.pop()
        if i in held:
            continue
        if i in words:
            held.add(i)
            todo += words[i]["ids"]
        elif i in store:
            held.add(i)
            todo += [p for p in (store[i]["within"], store[i]["part_of"]) if p in store]
        else:
            problems.append({"page": "", "what": i, "why": "the encyclopedia has no entry"})
    if not held:
        return None, held
    cards, own, cite = entities.cards(root), stem(root), _citer(root)
    works = {w["key"]: w for w in apparatus.bibliography(root)}
    ledger = pictures.load(root)
    described = picture_text.said(root)
    shown = lambda rec, rank: _shown(rec, store, root, ledger, site, rank, described)
    out = _make("standOff")
    for cls in entities.ENTITY_CLASSES:
        mine = sorted(i for i in held if i.split(":")[0] == cls)
        if not mine:
            continue
        box = _make(_RECORDS.get(cls, _PLAIN)[0], type=cls)
        for i in mine:
            box.append(_word(words[i], store, held, cite, cards.get(i) or {})
                       if i in words else _record(store[i], store, held, own, cite, works, shown))
            box[-1].tail = "\n"
        box.tail = "\n"
        out.append(box)
    return out, held


# -------------------------------------------------------------------- the lexicon

#: The ranks, the least first: a form set at two of them is said at the lower.
_RANKS = ("#llm", "#mz", "#gt", "#ed")


def _letters(title: str) -> str:
    return "".join(c for c in title.casefold() if c.isalpha())


def _reads(el) -> str:
    """A span's word as the edition reads it, single-spaced, a misprint's `<sic>` left out."""
    return _nfd(" ".join(reads(el).split()))


@dataclass
class _Set:
    """What the pages say of one form: `{language: its lowest rank}`, the phrases it stands
    in, the leaves that set it."""

    langs: dict[str, str] = field(default_factory=dict)
    phrases: set[str] = field(default_factory=set)
    leaves: set[str] = field(default_factory=set)


def _attested(root: Path) -> frozenset[str]:
    """The forms `gt/ocr/` has a card for that no page gives a language to."""
    from . import lookup
    from .marks import MarksConfigError
    from .rulings import not_native
    try:
        keyed = lookup.attested(lookup.index(root))
    except MarksConfigError:
        return frozenset()
    return frozenset(lookup.norm_form(f["form"]) for f in keyed) - not_native(root)


def _words(text, root: Path, rows: dict) -> dict[str, _Set]:
    """Every native form the text sets, keyed as its card is (`tei_html._tier1`), and each
    span pointed at the entry it will have. A phrase is one where the dictionary explains
    it, or says which it is a spelling of, marked or not (`unmarked_phrases`). The form of a misprint has none; its correction's has."""
    from .langs import is_tier1
    from .layout import native_langs
    from .marks import stemmer
    native, stem_of = native_langs(root), stemmer(root)
    out: dict[str, _Set] = {}
    handles: frozenset[str] | None = None
    leaf = ""

    def explained(form: str) -> bool:
        row = rows.get(form)
        return row is not None and bool(row.gloss or row.description or row.word)

    stood: list[tuple[str, list]] = []
    for el in text.iter(_T + "pb", *(_T + t for t in (
            "foreign", "term", "name", "phr", "figDesc", "lg"))):
        if _name(el) == "pb":
            leaf = el.get(_ID) or ""
            continue
        if _name(el) in ("figDesc", "lg"):
            for form, words in unmarked_phrases(el):
                if explained(form := _nfd(form)):
                    out.setdefault(form, _Set()).leaves.add(leaf)
                    stood.append((form, words))
            continue
        if next(el.iterancestors(_T + "sic"), None) is not None or any(
                map(is_translation, el.iterancestors())):
            continue                    # the book sets no word in its translation
        form, lang = _reads(el), el.get(_LANG)
        if _name(el) == "phr":
            if not explained(form):
                continue
        elif lang is not None:
            if not is_tier1(lang, native):
                continue
            form = stem_of(form)
        else:
            if el.get("index") is None:
                continue
            form = stem_of(form)
            handles = _attested(root) if handles is None else handles
            if form not in handles:
                continue
        if not form:
            continue
        el.set("corresp", f"#{targets.word_id(form)}")
        got = out.setdefault(form, _Set())
        got.leaves.add(leaf)
        if lang:
            rank = el.get("resp") or _RANKS[0]
            got.langs[lang] = min(rank, got.langs.get(lang, rank), key=_RANKS.index)
        if _name(el) != "phr" and (up := next(el.iterancestors(_T + "phr"), None)) is not None:
            got.phrases.add(_reads(up))
    for phrase, words in stood:
        for form in (stem_of(_reads(w)) for w in words):
            if form in out:
                out[form].phrases.add(phrase)
    return out


def lexicon_div(text, root: Path, store: dict, held: set[str], problems: list[dict]):
    """`<div type="lexicon">`: an entry for every native form the text sets, and for every
    word one of them is a spelling or a plural of. None where the text sets none. **Every span is pointed at its entry on the way.**

    What the site's card says, off the same reading (`word_cards`): the dictionary's rows
    `#llm`, the sound `#mz`, a longer note `#ed` once its row is approved. The same word in another
    book is that book's to say."""
    from . import addresses, ipa, word_cards
    from .rulings import LANG_RANK, dictionary, headword, languages, tei_lang
    rows, ruled = dictionary(root), languages(root)
    words = _words(text, root, rows)
    if not words:
        return None
    todo = sorted(words)
    while todo:
        form = todo.pop()
        if (more := headword(rows, form)) not in words:
            words[more] = _Set()
            todo.append(more)
        if not words[form].langs and form in ruled:
            lang, status = ruled[form]
            words[form].langs[tei_lang(lang)] = LANG_RANK[status]
    index = entities.alias_index(store)

    def linked(el, said: str, form: str):
        """`said` in `el`, each native word of it that has an entry pointed there."""
        for text, to in word_cards.parts(said, form, words.keys()):
            if to:
                el.append(_make("ref", text, target=f"#{targets.word_id(to)}", resp="#mz"))
            elif len(el):
                el[-1].tail = text
            else:
                el.text = text
        return el

    def pointer(kind: str, resp: str, form: str, means: str = ""):
        xr = _make("xr", type=kind, resp=resp)
        xr.append(_make("ref", form, target=f"#{targets.word_id(form)}"))
        if means:
            xr.append(_make("gloss", means))
        return xr

    def entry(form: str):
        said = word_cards.reading(rows, form, words.keys())
        el = _make("entry", id=targets.word_id(form))
        head = _make("form")
        langs = words[form].langs or {"und": "#mz"}
        for lang in word_cards.tongues(langs, ruled.get(form, ("",))[0]):
            head.append(_make("orth", form, lang=lang, resp=langs.get(lang) or langs["mul"]))
        if (sound := ipa.impute(form)).complete and sound.ipa:
            head.append(_make("pron", sound.ipa, notation="ipa", resp="#mz"))
        el.append(head)
        if said["tags"]:
            gram = _make("gramGrp")
            gram.append(_make("gram", said["tags"], resp="#llm"))
            el.append(gram)
        if said["reading"]:
            sense = _make("sense", resp="#llm")
            for tag, key in (("gloss", "gloss"), ("def", "note")):
                if said["reading"][key]:
                    sense.append(linked(_make(tag), said["reading"][key], form))
            el.append(sense)
        if said["word"]:
            el.append(pointer("form-of" if said["tags"] else "spelling-of", "#llm",
                              said["word"], said["word_means"]))
        for phrase in sorted(words[form].phrases & words.keys()):
            el.append(pointer("in-phrase", "#mz", phrase))
        for word, to in word_cards.words_of(form, words.keys()) if " " in form else ():
            if to:
                el.append(pointer("has-word", "#mz", word))
        hit = next((h for h in entities.match(form, index)
                    if h["start"] == 0 and h["end"] == len(form)), None)
        for ident in (i for i in (hit["ids"] if hit else ()) if i in held):
            xr = _make("xr", type="names", resp="#mz")
            xr.append(_make("ref", (store.get(ident) or {}).get("canonical") or form,
                            target=f"#{targets.entity_id(ident)}"))
            el.append(xr)
        if note := said["remark"]:
            # Bare, a scan is this book's where the word stands on it.
            on = words[form].leaves
            el.append(_note(note["text"], store, held,
                            _citer(root, lambda ref: targets.leaf_id(ref) in on),
                            type="editor", resp="#ed" if note["approved"] else "#llm"))
        el.tail = "\n"
        return el

    div = _make("div", type="lexicon", id="lexicon")
    div.append(_make("head", "Lexicon"))
    div.extend(entry(f) for f in sorted(words, key=lambda f: (
        addresses.sort_key(f), f)))
    return div


# ---------------------------------------------------------- the editor's annotations


def _prose(rec: dict) -> dict[str, str]:
    """An annotation's authored texts, each link it names spelled out."""
    from .annotations import expand_links
    return {part: expand_links(rec[part], rec["links"]) for part in ("summary", "full")}


def _annotated(notes: dict[str, dict]) -> dict[str, str]:
    """`{entity: the words it is said in}`: what the annotations attach to or name, which
    then has a record though no page names it."""
    from .edition_ui import WIKILINK
    out = {}
    for rec in notes.values():
        out |= {t["value"]: "" for t in rec["attaches"] if t["kind"] == "entity"}
        for text in _prose(rec).values():
            out |= {m[1]: "" for m in WIKILINK.finditer(text)}
    return out


def annotations_div(doc, root: Path, notes: dict[str, dict], store: dict, held: set[str],
                    site: str, problems: list[dict]):
    """`<div type="annotations">`: the editor's notices and supplements, each once and
    whole. What one attaches to points at it (`@ana`): the text is Bogoras's, so nothing is
    set inside it. None where the text has none."""
    from html import escape

    from . import addresses
    from .edition_ui import ANNOTATION_IMAGE_WIDTHS, gloss_html, inline_html
    if not notes:
        return None
    ids = {e.get(_ID): e for e in doc.iter(etree.Element) if e.get(_ID)}
    ledger, described = pictures.load(root), picture_text.said(root)
    cite = _citer(root, lambda ref: targets.leaf_id(ref) in ids)
    aim = {"page": targets.leaf_id, "entity": targets.entity_id, "toc": str}
    out = _make("div", type="annotations", id="annotations")
    out.append(_make("head", "Notices and supplements"))
    for ident, rec in sorted(notes.items()):
        name = targets.annotation_id(ident)
        div = _make("div", type=rec["class"], id=name, resp="#ed")
        div.append(_make("head", rec["title"]))
        for part, text in _prose(rec).items():
            if text.strip():
                box = _make("div", type=part)
                box.extend(_blocks(gloss_html(text, store, cite=cite), held))
                div.append(box)
        if rec["links"]:
            box, rows = _make("div", type="links"), _make("list", type="links")
            for r in rec["links"]:
                said = f", {inline_html(r['note'], store, cite=cite)}" if r["note"] else ""
                item, = _blocks(f'<li><a href="{escape(r["url"])}">'
                                f'{inline_html(r["title"], store)}</a>{said}</li>',
                                held)
                rows.append(item)
            box.append(rows)
            div.append(box)
        if rec["image"] and (pic := _placed(
                pictures.of(rec), root, ledger, site, addresses.annotation(ident),
                ANNOTATION_IMAGE_WIDTHS)):
            div.append(_figure(_graphic(pic["full"], described.get(pic["image"])),
                               *_credit(pic)))
        div.tail = "\n"
        out.append(div)
        for t in rec["attaches"]:
            at = ids.get(aim[t["kind"]](t["value"]))
            if at is None:
                problems.append({"page": "", "what": f"{ident} on {t['raw']}",
                                 "why": "the book has no such place, so nothing there "
                                        "points at it"})
                continue
            at.set("ana", " ".join(sorted({*(at.get("ana") or "").split(), f"#{name}"})))
    return out


def _point_words(doc) -> None:
    """A native word in the edition's own prose, pointed at its entry where there is one; and
    a phrase there or in a translation, which no page marks, marked and pointed at its own."""
    ids = set(doc.xpath("//t:entry/@xml:id", namespaces={"t": TEI_NS}))
    for el in doc.iter(_T + "foreign"):
        if not el.get("corresp") and (word := targets.word_id(_reads(el))) in ids:
            el.set("corresp", f"#{word}")
    phrases = {form: e.get(_ID) for e in doc.iter(_T + "entry")
               if " " in (form := _reads(e.find(f".//{_T}orth")))}
    set_apart = {_T + n for n in ("phr", "figDesc", "lg", "sic", "entry")}
    for el in {f.getparent(): None for f in doc.iter(_T + "foreign")} if phrases else ():
        if el.tag not in set_apart and next(el.iterancestors(*set_apart), None) is None:
            mark_phrases(el, phrases, "#mz")


# ----------------------------------------------------------------------- the book


def origin(root: Path) -> str:
    """Where the edition is published, off the header's own `<ptr>`."""
    head = etree.parse(str(Path(root) / CORPUS_HEADER))
    ptr = head.find(f".//{_T}publicationStmt/{_T}ptr")
    return "" if ptr is None else (ptr.get("target") or "").rstrip("/")


def _header(root: Path):
    """The text's header, its working comments off, an entity's prefix pointing at the
    record here and not at a file in the repository."""
    head = etree.parse(str(Path(root) / CORPUS_HEADER)).getroot()
    head = copy.deepcopy(head)
    etree.strip_tags(head, etree.Comment, etree.ProcessingInstruction)
    for p in head.iter(_T + "prefixDef"):
        p.set("replacementPattern", f"#{p.get('ident')}.$1")
    return head


def _contents(toc: list[dict], title: str, lang: str, ids: set[str], marks: dict[str, object],
              folios: dict[str, str], said_of: Callable[[int], str] = "Part {}".format):
    """The book's Contents as a list, each entry pointing at its division. **Its leaves'
    page marks (`marks`, by leaf) move into it**, as the other printed lists' do."""
    div = _make("div", type="contents", id="contents")
    waiting = sorted(marks)
    if waiting:
        _move_mark(marks[waiting.pop(0)], div, folios)
    div.append(_make("head", title))
    top = _make("list")
    div.append(top)
    stack: list[tuple] = [(0, top)]
    part = None
    for e in toc:
        depth = max(e.get("level") or 0, 1)
        if e.get("part") not in (None, part):
            part = e["part"]
            stack = [(0, top)]
            top.append(_make("item", said_of(part), rend="part"))
        while stack[-1][0] >= depth:
            stack.pop()
        into = stack[-1][1]
        if _name(into) == "item":
            box = into.find(_T + "list")
            if box is None:
                box = _make("list")
                into.append(box)
            into = box
        item = _make("item", n=str(e.get("page_start") or ""))
        if e.get("id") in ids:
            item.append(_make("ref", _title(e, lang), target=f"#{e['id']}"))
        else:
            item.text = _title(e, lang)
        while waiting and e.get("ref") and waiting[0] <= norm_ref(e["ref"]):
            _move_mark(marks[waiting.pop(0)], into, folios)
        into.append(item)
        stack.append((depth, item))
    for ref in waiting:
        _move_mark(marks[ref], top, folios)
    return div


#: The printed lists set out of their stores, and the `@type` of each one's division.
LISTS = {"loi": "illustrations", "authorities": "authorities", "alphabet": "alphabet"}


def _illustration(e: dict, to: targets.Targets, ids: set[str], problems: list[dict]):
    """One entry of the List of Illustrations: each number pointing at its picture and the
    page at its leaf, where the edition knows which. A native form in it was read off the
    scan by a model and checked by no one."""
    plate = e["kind"] == "plate"
    numbers = [str(e["number"])] if plate else [str(n) for n in e["numbers"]]
    item = _make("item", n=" ".join(numbers))
    label = _make("label", "Plate " if plate else "Figs. " if len(numbers) > 1 else "Fig. ")
    on_plates = {h["ref"] for h in to.by_plate.values() if h.get("ref")}
    for i, n in enumerate(numbers):
        hits = [h for h in to.by_number.get(n) or [] if h["ref"] not in on_plates]
        aim = (targets.plate_id(n) if plate else
               targets.figure_id(f"{hits[0]['ref']}/{hits[0]['keys'][0]}")
               if len(hits) == 1 else "")
        if aim not in ids:
            why = f"{len(hits)} pictures have this number" if len(hits) > 1 else (
                "no picture is known to be it")
            problems.append({"page": e["ref"], "what": f"{'Plate' if plate else 'Fig.'} {n} "
                             "in the List of Illustrations", "why": why})
            aim = ""
        _say(label, ", " if i else "")
        label.append(_make("ref", n, target=f"#{aim}" if aim else ""))
    _say(label, ".")
    item.append(label)
    rest = f" {_nfd(e['caption'])}"
    for form in map(_nfd, e.get("tier1_spans") or ()):
        before, found, rest = rest.partition(form)
        _say(item, before)
        if found:
            item.append(_make("foreign", form, resp="#llm"))
    _say(item, rest)
    folio = e.get("folio") or e.get("opposite_folio")
    if folio:
        leaf, why = to.folio(folio)
        if not leaf:
            problems.append({"page": e["ref"], "what": f"page {folio} in the List of "
                             "Illustrations", "why": why})
        _say(item, ", opp. p. " if plate else ", p. ")
        item.append(_make("ref", str(folio),
                          target=f"#{targets.leaf_id(leaf)}" if leaf else ""))
    return item


def _authority(e: dict, entry: str):
    """One work of Authorities Quoted, as the page prints it, once a language, with the
    correction of each word it misprints (`misprints`)."""
    item = _make("item", id=targets.authority_id(e["key"]),
                 corresp=f"#{targets.entity_id(entry)}" if entry else "")
    for b in e["printed"]:
        bibl = _make("bibl", type=b["kind"], lang=b["lang"])
        rest = _nfd(authorities.as_printed(e, b["text"]))
        for sic, corr in b.get("misprints", ()):          # in the order they stand
            before, found, rest = rest.partition(_nfd(sic))
            if not found:
                raise ValueError(f"{e['key']}: no {sic!r} is printed there, or not in order")
            choice = _make("choice")
            choice.extend((_make("sic", _nfd(sic)), _make("corr", _nfd(corr), resp="#llm")))
            _say(bibl, before)
            bibl.append(choice)
        _say(bibl, rest)
        item.append(bibl)
    return item


def _alphabet(run: dict, root: Path) -> tuple[list, list, list]:
    """`(what stands before the table, its rows with the leaf of each, what stands after)`:
    the key this book prints, and beside each sign the edition's IPA, by rule (`#mz`): what
    Bogoras's account comes to, and what a current description calls the sound. Signs one
    line explains together have a row each, but for those with no value. The store has
    another volume's key too, and glosses the page does not print (`unprinted`)."""
    from . import alphabet, ipa
    doc = alphabet.load(root)
    ours = {k["id"]: k for k in doc["keys"] if not k.get("external")}
    lead = [_make("p", _nfd(k["opening"])) for k in ours.values() if k.get("opening")]
    worth = {_nfd(s): f"[{out}]" + (f" ~ [{alt}]" if alt else "")
             for s, out, _grade, alt in ipa.RULES if any(map(str.isalpha, out))}
    today = {_nfd(s): f"/{said}/" for s, (said, _note) in ipa.MODERN.items() if said} | {
        _nfd(s): why for s, why in ipa.NOT_TODAY.items()}
    signs = {_nfd(s): f"[{out}]" for s, out in ipa.SIGNS.items()}

    def row(*cells: str, **how):
        el = _make("row", **how)
        for i, c in enumerate(cells):
            el.append(_make("cell", _nfd(c), role="" if i or how else "label",
                            resp="#mz" if i in (1, 2) and not how else ""))
        return el

    rows, seen = [], set()
    for e in doc["sorts"]:
        sign = _nfd(e["sort"])
        for g in e["glosses"]:
            group = (e["sort"], *(g.get("shared_with") or ()))
            if sign in worth:
                group = (e["sort"],)
            if (g["key"] not in ours or g.get("unprinted")
                    or (frozenset(group), g["text"]) in seen):
                continue
            seen.add((frozenset(group), g["text"]))
            if not rows:
                rows.append((e["ref"], row("Sign", "His sound", "Today", "In his words",
                                           role="label")))
            value = worth.get(sign) or ", ".join(
                signs[_nfd(s)] for s in group if _nfd(s) in signs) or "—"
            rows.append((e["ref"], row(", ".join(group), value,
                                       today.get(sign, "—"), g["text"])))
    tail = [_make("p", _nfd(r["text"])) for r in doc["rules"] if r["key"] in ours]
    if rows:
        said = {"type": "edition", "resp": "#llm", "lang": "en"}
        lead.append(_make("ab", _nfd(ipa.HOW_TO_READ), **said))
        tail.append(_make("ab", _nfd(ipa.UNSAID), **said))
    return lead, rows, tail


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def printed_lists(text, root: Path, to: targets.Targets, store: dict,
                  problems: list[dict]) -> dict[str, str]:
    """The List of Illustrations, Authorities Quoted and the alphabet key, each a division
    set where its first leaf stands. **Its leaves' page marks move into it**, each before
    what is printed there first: no page of the text holds them.

    Returns the works the list names, as `records` takes them."""
    named: dict[str, str] = {}
    entry_of = {r["authority"]: i for i, r in store.items() if r.get("authority")}
    ids = set(text.xpath("//@xml:id"))
    for run in apparatus.load_runs(root):
        kind = run.get("kind")
        held = apparatus.store_for(run, root) if kind in LISTS else {"entries": []}
        if not held["entries"]:
            continue
        source, refs = held["source"], [norm_ref(r) for r in run["refs"]]
        lead, tail = [], []
        if kind == "alphabet":
            lead, rows, tail = _alphabet(run, root)
        else:
            rows = []
            for e in held["entries"]:
                if not e.get("ref") or norm_ref(e["ref"]) not in refs:
                    continue                 # a work the list does not print
                if kind == "loi":
                    rows.append((e["ref"], _illustration(e, to, ids, problems)))
                else:
                    entry = entry_of.get(e["key"], "")
                    named |= {entry: ""} if entry else {}
                    rows.append((e["ref"], _authority(e, entry)))
            if source.get("closing_note"):
                tail = [_make("p", _nfd(source["closing_note"]))]
        marks = {p.get(_ID): p for p in text.iter(_T + "pb")}
        folios = _folios(refs, source)
        div = _make("div", type=LISTS[kind], id=run.get("toc_id") or run["id"])
        div.append(_make("head", run.get("title") or LISTS[kind].capitalize()))
        first = marks.get(targets.leaf_id(refs[0]))
        if first is None:
            text.find(_T + "front").append(div)
        else:
            at = first
            while _name(at.getparent()) not in ("front", "body"):
                at = at.getparent()
            while at.getnext() is not None and at.getnext().get("type") in LISTS.values():
                at = at.getnext()
            at.addnext(div)
        box = _make("table" if kind == "alphabet" else "list", type=LISTS[kind]
                    if kind != "alphabet" else "")
        waiting = list(refs)
        for ref, row in rows:
            while waiting and waiting[0] <= norm_ref(ref):
                if (pb := marks.get(targets.leaf_id(waiting.pop(0)))) is not None:
                    _move_mark(pb, box, folios)
            row.tail = "\n"
            box.append(row)
        for ref in waiting:
            if (pb := marks.get(targets.leaf_id(ref))) is not None:
                _move_mark(pb, box, folios)
        # Before the heading, which is on that leaf, or the division would open a leaf early.
        if len(box) and _name(box[0]) == "pb":
            div.insert(0, box[0])
        div.extend([*lead, box, *tail])
        for kid in div:
            kid.tail = "\n"
        div.tail = "\n"
    return named


def _folios(refs: list[str], source: dict) -> dict[str, str]:
    """The page number each leaf of a list prints, where its store has one for each."""
    said = source.get("printed_folios") or []
    return dict(zip(refs, said, strict=True)) if len(said) == len(refs) else {}


def _move_mark(pb, into, folios: dict[str, str]) -> None:
    remove(pb)
    folio = folios.get(pb.get(_ID).removeprefix("leaf-"))
    if folio and not pb.get("n"):
        pb.set("n", folio)
    pb.tail = "\n"
    into.append(pb)


def _notes_home(text, notes: list, level: int) -> None:
    """Each footnote at the end of the division a text is read in that holds its mark,
    else that holds its page."""
    unit = MILESTONE_UNITS[level]
    marks: dict[str, object] = {}
    for r in text.iter(_T + "ref"):
        if r.get("type") == "note" and r.get("target"):
            marks.setdefault(r.get("target")[1:], r)
    leaves = {p.get(_ID): p for p in text.iter(_T + "pb")}
    for note in notes:
        at = marks.get(note.get(_ID))
        if at is None:
            at = leaves[note.get("corresp")[1:]]
        divs = list(at.iterancestors(_T + "div"))
        home = next((d for d in divs if d.get("type") == unit),
                    divs[-1] if divs else None)
        if home is None:
            home = at.getparent()
        home.append(note)


def _commentary(text, level: int, problems: list[dict]) -> None:
    """An id on each of the book's own end-notes, by the text it is on, and by the tale
    where a text is several: `а) 1 (стр. 1).` opens the first one's notes and `b) 1 …` the
    second's. The part is counted, since the print's letter may be of either alphabet."""
    unit = MILESTONE_UNITS[level]
    seen: set[str] = set()
    parts: dict[str, int] = {}
    for note in text.iter(_T + "note"):
        if note.get("type") != "commentary" or note.find(_T + "label") is None:
            continue
        home = next((d for d in note.iterancestors(_T + "div")
                     if d.get("type") == unit), None)
        if home is None or not note.get("n"):
            continue
        of = home.get(_ID)
        if re.match(r"\s*\w\) ", "".join(note.find(_T + "label").itertext())):
            parts[of] = parts.get(of, 0) + 1
        ident = targets.commentary_id(of, note.get("n"),
                                      chr(ord("a") - 1 + parts[of]) if of in parts else "")
        if ident in seen:
            problems.append({"page": "", "what": ident,
                             "why": "two notes of one text have this number"})
            continue
        seen.add(ident)
        note.set(_ID, ident)


def _drop_dangling(doc, problems: list[dict]) -> None:
    """A pointer nothing in the file answers to is taken off, and said."""
    ids = set(doc.xpath("//@xml:id"))
    for r in doc.iter(etree.Element):
        for at in ("target", "corresp", "ana"):
            aims = (r.get(at) or "").split()
            lost = [i for i in aims if i.startswith("#") and i[1:] not in ids]
            if not lost:
                continue
            if left := [i for i in aims if i not in lost]:
                r.set(at, " ".join(left))
            else:
                del r.attrib[at]
            what = f"{r.get('type') or _name(r)} {r.get('n') or ''}".strip()
            problems += [{"page": "", "what": what,
                          "why": f"nothing in the book is {i[1:]}"} for i in lost]


def _front_parts(root: Path, toc: list[dict], leaves: list[Leaf]) -> dict[str, dict]:
    """`{leaf id: {id, title}}`: where each piece no milestone opens begins, by the editor's
    declaration (`edition/runs.json` `text_runs`), else by the page the Contents gives
    it."""
    by_id = {e["id"]: e for e in toc if e.get("id")}
    folios: dict[str, list[str]] = {}
    for leaf in leaves:
        for b in leaf.blocks:
            if _name(b) == "pb" and b.get("n"):
                folios.setdefault(b.get("n"), []).append(b.get(_ID))
    # A printed list is set out of its store, and has its own division (`printed_lists`).
    lists = {r.get("toc_id") for r in apparatus.load_runs(root)}
    out = {at[0]: e for e in toc if (e.get("level") or 0) == 0 and e.get("id")
           and e["id"] not in lists and len(at := folios.get(str(e.get("page_start")), [])) == 1}
    # A leaf that is only a picture, the folded map, would head an empty division.
    text = {leaf.ref for leaf in leaves if len(leaf.blocks) > 1}
    for r in chapters.declared(root):
        if r["refs"][0] not in text:
            continue
        out[targets.leaf_id(r["refs"][0])] = (
            by_id.get(r["toc_id"]) or {"id": r["id"], "title": r["title"], "called": True})
    return out


def _leaves(root: Path, problems: list[dict]) -> list[str]:
    from . import tei_html
    from .paths import all_scans
    refs = {*tei_html.readable(root), *tei_html.exempt(root)}
    try:
        refs |= set(all_scans(root))
    except FileNotFoundError:                 # a clone: `scans/` is not in git
        problems.append({"page": "", "what": "scans/",
                         "why": "not here, so a page nobody has transcribed is not "
                                "marked as missing"})
    return sorted(map(norm_ref, refs))


def build(root: Path, tick: Callable | None = None) -> Book:
    """The whole book, made from the stores as they stand."""
    from .edition_ui import inline_html
    from .parallel import ptrack
    from .text import held as text_held
    root = Path(root)
    problems: list[dict] = []
    store, toc = entities.load(root), load_toc(root)
    with text_held():
        pages = _Pages(root, store, problems)
        leaves = [pages.read(r) for r in ptrack(_leaves(root, problems), tick)]
    level, lang = pages.to.level, prose_lang(root)
    notes = [n for leaf in leaves for n in leaf.notes]
    opens = _front_parts(root, toc, leaves)
    front, body = divide(join(leaves, problems, pages.english), toc, level, lang, opens)
    text = _make("text", lang=pages.lang or lang)
    if len(front):
        text.append(front)
    text.append(body)
    _notes_home(text, notes, level)
    _commentary(text, level, problems)
    cited = printed_lists(text, root, pages.to, store, problems)
    run = next((r for r in apparatus.load_runs(root) if r.get("kind") == "toc"), None)
    if run is not None and toc:
        refs = [norm_ref(r) for r in run["refs"]]
        on = {p.get(_ID): p for p in front if _name(p) == "pb"}
        marks = {r: on[targets.leaf_id(r)] for r in refs if targets.leaf_id(r) in on}
        ids, place = set(text.xpath("//@xml:id")), 0
        if marks:
            place = front.index(marks[min(marks)])
        source = apparatus.store_for(run, root).get("source") or {}
        front.insert(place, _contents(toc, run.get("title") or "Contents", lang, ids, marks,
                                      _folios(refs, source),
                                      lambda n: chapters.part_said(root, n)))
    pages.english.lay(text, toc, lang)
    doc = etree.Element(_T + "TEI", nsmap={None: TEI_NS})
    doc.append(_header(root))
    notes_on = annotations.renderable(annotations.load(root))
    named: dict[str, str] = {}
    for el in text.xpath("//*[@ref]"):
        for i in el.get("ref").split():
            named.setdefault(i, " ".join("".join(el.itertext()).split()))
    named = _annotated(notes_on) | pages.english.names() | cited | named
    stand, held = records(named, root, store, pages.site, problems)
    if stand is not None:
        doc.append(stand)
    pages.english.fill(lambda words: _blocks(
        f"<p>{inline_html(words, store)}</p>", held))
    words = lexicon_div(text, root, store, held, problems)
    doc.append(text)
    extra = annotations_div(doc, root, notes_on, store, held, pages.site, problems)
    back = _make("back")
    back.extend(d for d in (extra, words) if d is not None)
    if len(back):
        text.append(back)
    _point_words(doc)
    _drop_dangling(doc, problems)
    english = f"ancestor::t:seg[@type='{TRANSLATION}']"
    count = lambda path: int(doc.xpath(f"count({path})", namespaces={"t": TEI_NS}))
    return Book(doc, problems, {
        "leaves": count("//t:text//t:pb"), "divisions": count("//t:text/*[not(self::t:back)]//t:div"),
        "notes": len(notes), "figures": count("//t:text//t:figure"),
        "references": count(f"//t:text//t:ref[not(ancestor::t:sic) and not({english})]"),
        "resolved": count(f"//t:text//t:ref[@target and not({english})]"),
        "records": count("//t:standOff/*/*"),
        "words": count("//t:back//t:entry"),
        "annotations": len(notes_on),
        **({"translated": pages.english.count} if pages.english.kept else {}),
        "listed": sum(count(f"//t:text/t:front/t:div[@type='{t}']/*/*[not(self::t:pb)]")
                      for t in LISTS.values())})


def remove(el) -> None:
    """Take `el` out and leave the text that follows it, which lxml would take too."""
    up, i = el.getparent(), el.getparent().index(el)
    if el.tail:
        if i:
            up[i - 1].tail = (up[i - 1].tail or "") + el.tail
        else:
            up.text = (up.text or "") + el.tail
    el.tail = None
    up.remove(el)


def spaced(el) -> Iterator[str]:
    """`el`'s words as text, a page mark inside a word parting nothing and every block
    parting what it stands between."""
    inline = {"pb", "ref", "rs", "name", "foreign", "seg", "hi", "label", "unclear",
              "sic", "corr", "choice", "gloss", "term", "bibl", "title", "supplied",
              "date", "num", "q", "persName", "placeName", "orig", "reg", "emph", "phr"}
    gap = "" if _name(el) in inline and not is_translation(el) else " "
    yield gap + (el.text or "")
    for kid in el:
        if isinstance(kid.tag, str):
            yield from spaced(kid)
        yield kid.tail or ""
    yield gap


def errors(book: Book, root: Path) -> list[str]:
    """Why this is not TEI, empty where it is: the schema's own words. The one gate, and
    both the command and the site ask it before a byte leaves."""
    from . import schema
    return schema.check(book.doc, root)


def serialize(book: Book) -> str:
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            + etree.tostring(book.doc, encoding="unicode") + "\n")
