"""Page seams: which element runs across the gap, and the page's tail before it.

A gap has one fact — does a paragraph or quotation run across it — and the fact
lands on two elements, one on each side, as `@part`. **The generator writes it**
(`generate._mark_seams`), from `generate.seam_verdict`: the two independent
witnesses, the first line's measured indent (`data/opens.json`) and the zone
label, where they agree, and a ruling in `rulings/seams.md` where they do not.
`harness tei gaps` lists the gaps neither settles; `harness tei seam` rules one.
It was once written into signed pages by hand; no page is signed now
(`docs/decisions.md`, "The TEI is a join").

`@part` is two independent bits — does this element begin before this page, does it
end after it — and TEI spells the four combinations as nothing / I / M / F:

    begins here, ends here      no @part
    begins here, runs past      I   (initial fragment)
    began earlier, ends here    F   (final fragment)
    began earlier, runs past    M   (medial fragment)

What stays here is what reads a seam back: the flow elements a seam marks, the
neighbouring refs, and the predecessor's tail `tei context` hands a reader.
"""
from __future__ import annotations

from pathlib import Path

from lxml import etree

from .atomic import write_atomic
from .layout import stem_for
from .ns import TEI_NS
from .refs import parse_ref


def tei_path(ref: str, root: Path = Path(".")) -> Path:
    return root / "tei" / f"{stem_for(ref, root)}.xml"

# bit pair -> @part value. (begins_before, runs_past)
PART_OF_BITS = {(False, False): None, (True, False): "F",
                (False, True): "I", (True, True): "M"}


def _q(tag: str) -> str:
    return f"{{{TEI_NS}}}{tag}"


def body_elements(root) -> list:
    """Top-level content elements of <body>, in document order.

    <pb> and <milestone> are excluded: they are points in the text, not containers,
    so nothing spans a page boundary *as* one of them. Comments and PIs likewise.
    """
    body = root.find(f".//{_q('body')}")
    if body is None:
        return []
    skip = {_q("pb"), _q("milestone")}
    return [el for el in body
            if isinstance(el.tag, str) and el.tag not in skip]


#: Top-level elements that stand beside the prose and never carry it across a gap:
#: the footnote apparatus at the foot, a picture, an untranscribed stream.
NOT_FLOW = {"note", "figure", "gap"}


def part_bearer(el, edge: str):
    """The element that carries a seam's `@part` for flow element `el` at the page's
    `edge` (`"first"` or `"last"`): `el` itself, or — for a `<quote>`, which TEI
    leaves out of `att.fragmentable` — its first or last `<p>`, the paragraph that
    actually runs across the gap. `None` where there is no such paragraph."""
    if el is None or etree.QName(el).localname != "quote":
        return el
    ps = [k for k in el if isinstance(k.tag, str) and etree.QName(k).localname == "p"]
    return (ps[0] if edge == "first" else ps[-1]) if ps else None


#: A linked container and the unit inside it a page turn can cut: a quotation's
#: paragraph, a list's item, a table's row. A container is linked by `@next`
#: under `continues` and `resumes` alike; its unit only under `continues`.
UNITS = {"quote": "p", "list": "item", "table": "row"}


def unit_bearer(el, edge: str):
    """The unit of container `el` at the page's `edge` — its first or last direct
    child of the `UNITS` kind — or `None` where `el` is no container or holds
    none. Direct children only: a nested list's item is inside the item that
    runs across, never itself the one at the edge."""
    if el is None or (unit := UNITS.get(etree.QName(el).localname)) is None:
        return None
    ks = [k for k in el if isinstance(k.tag, str) and etree.QName(k).localname == unit]
    return (ks[0] if edge == "first" else ks[-1]) if ks else None


def flow_elements(root) -> list:
    """`body_elements` less the apparatus beside the prose: the elements a seam
    can mark. A page's footnotes sit after its last paragraph, so the paragraph
    a gap runs out of is the last *flow* element, not the last element — the one
    rule `generate._mark_seams` writes by, `validate` checks and the ledger reads."""
    return [el for el in body_elements(root)
            if etree.QName(el).localname not in NOT_FLOW]


def prev_ref(ref: str) -> str | None:
    """The preceding scan in the same part. Gaps never cross a part boundary."""
    part, idx = parse_ref(ref)
    return f"{part}-{idx - 1:03d}" if idx > 1 else None


def next_ref(ref: str) -> str:
    """The following scan in the same part.

    No upper bound is checked here: a part's last scan has no successor *file*,
    which every caller discovers by the path not existing. Encoding the per-part
    maxima (362/268/202) in a second place would be one more fact to drift.
    """
    part, idx = parse_ref(ref)
    return f"{part}-{idx + 1:03d}"


def _load(path: Path):
    return etree.parse(str(path))


def _save(tree, path: Path) -> None:
    """Through a temp and a rename, like every other page-scale writer here.

    This was the one exception — a bare `write_text` over a **committed** TEI
    page, under `--commit`. `review.py`, `corrections.py`, `zones.py` and
    `recognize.py` all write their pages temp-then-rename; an interruption here
    left a truncated page in `tei/`, which is gitignored while the generator is
    being rewritten, so git is not the backstop it is for `gt/`.
    """
    text = etree.tostring(tree, encoding="unicode", xml_declaration=False)
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    write_atomic(path, head + text.rstrip("\n") + "\n")


# Soft cap on the serialized tail. Elision drops whole leading children, so the
# fragment stays well-formed and a single oversized trailing child may exceed it.
TAIL_CHARS = 600


def _running_text(el) -> str:
    """The element's text with `<note>` subtrees removed — see `ids.text_of`.

    A footnote is anchored inside the running text but is not part of it, so
    leaving it in would put the note's last sentence at the end of the tail and
    make `ends_sentence` describe the wrong thing entirely.
    """
    from .ids import text_of
    return text_of(el)


def _ser(el) -> str:
    return etree.tostring(el, encoding="unicode")


def _fragment(el, cap: int = TAIL_CHARS) -> tuple[str, int]:
    """The element as XML, trimmed from the front, still well-formed.

    Markup, not a text excerpt, because the markup carries the witnesses. A
    flattened tail loses `<item n="14">` — which is precisely what settles whether
    the list resuming at 15 on the next page is the same list — along with every
    `xml:lang`/`@resp` on the Tier-1 spans in play at the seam, and any `@part`
    already recorded on a nested element.

    Trimming drops whole leading children rather than slicing characters, so the
    result is always parseable and the elision is stated rather than implied. A
    single oversized trailing child can therefore exceed the cap; that is the
    right trade, since a fragment cut mid-element would have to be repaired by
    whatever read it.
    """
    copy = etree.fromstring(etree.tostring(el))
    copy.tail = None
    elided = 0
    while len(copy) and len(_ser(copy)) > cap:
        copy.text = None
        copy.remove(copy[0])
        elided += 1
    # No children left to drop and still long: the element is one text run, so
    # trim that from the front instead. Marked, for the same reason.
    if len(_ser(copy)) > cap and copy.text and len(copy.text) > cap:
        copy.text = "… " + copy.text[-cap:]
    if elided:
        copy.insert(0, etree.Comment(
            f" {elided} earlier child element(s) elided "))
    return _ser(copy), elided


def tail(ref: str, root: Path = Path(".")) -> dict | None:
    """The end of the previous page, for deciding whether this page continues it.

    `None` when the predecessor is not collated (or there is none) — the honest
    answer, and the one `set_seam` gives for the same case, rather than a record
    with empty fields that reads like an observation.

    `ends_sentence` is a hint and never a verdict. A paragraph can end on a full
    stop and still run on, and the live case says so: `1-100` closes its numbered
    list at item 14 with a stop, and `1-101` resumes it at 15. Absence of a
    terminal stop is positive evidence; presence of one is only the lack of it.
    """
    pref = prev_ref(ref)
    if pref is None:
        return None
    path = tei_path(pref, root)
    if not path.exists():
        return None
    els = body_elements(etree.parse(str(path)).getroot())
    if not els:
        return None
    # **The last element of the running prose, not the last element.** A body-level
    # `<note>` is a validate error on a finished page and the ordinary state of an
    # unfinished one — the generator leaves the footnote apparatus at the foot for
    # the collator to anchor. Reading it as the predecessor's tail would answer the
    # seam question with a footnote, which is apparatus and not the prose the gap
    # runs through. Under a dispatched batch the predecessor is routinely
    # half-collated, so this is the common case rather than the odd one.
    prose = [e for e in els if etree.QName(e).localname != "note"]
    el = (prose or els)[-1]
    # Computed on note-stripped text: a footnote is anchored in the running text
    # but is not part of it, so its closing sentence must not decide this.
    stripped = _running_text(el).rstrip("”’\")] ")
    xml, elided = _fragment(el)
    return {
        "ref": pref,
        "element": etree.QName(el).localname,
        # A verdict already recorded for this gap, if `harness tei seam` has run.
        "part": el.get("part"),
        "ends_sentence": bool(stripped) and stripped[-1] in ".!?",
        "elided_children": elided,
        "xml": xml,
    }


#: What each `opens:` value implies about the gap, and what each `zone-opens:` value
#: does. `no witness` maps to nothing: a page opening on a heading has no measure to
#: judge, which is a third answer rather than a missing one. Public because
#: `tei_html.page_opens` reads the same comment for the other purpose — how to set
#: the leaf's first paragraph — and two copies of this vocabulary could drift.
OPENS_MEANS = {"indented": "fresh", "flush to the measure": "continued"}
