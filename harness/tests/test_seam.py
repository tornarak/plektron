"""Page seams — @part written from the page after the gap, onto both sides.

The fact a seam records is one bit: does an element carry across this gap. It
lands on two elements, one per page, and only the following page holds both
witnesses (the predecessor's tail, its own opening text, its own first-line
indent). So that page writes both ends.

The tests that matter are the ones about *order independence*. `@part` is two
bits — begins-before, runs-past — and each seam sets exactly one of them on each
side. Get that wrong and the second seam touching an element silently overwrites
what the first recorded, which is invisible in a single-page view and produces a
corpus where long elements lose one of their two ends.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree

from harness import seam
from harness.validate import OPENS, validate

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"


def page(tmp_path: Path, ref: str, body: str, opens: str | None = "indented") -> Path:
    """A page fixture; `opens` supplies the seam witness the gate requires.

    Note what it is *not*: `@part`, which these tests are about, is the verdict, and
    `seam` writes it from both ends of the gap. This comment is the evidence the
    collator had and the coordinator does not — the first line's indent, which lives
    only on the raster. The two coexist on a page without restating each other.
    """
    if opens is not None:
        body = re.sub(r"(<pb\b[^>]*/>)", rf"\1<!-- opens: {opens} -->", body, count=1)
    d = tmp_path / "tei"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"chukchi-{ref}.xml"
    p.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt><title>t</title>'
        f'</titleStmt><publicationStmt><p>p</p></publicationStmt>'
        f'<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>'
        f'<text><body>{body}</body></text></TEI>\n', encoding="utf-8")
    return p


def part_of(tmp_path: Path, ref: str, which: int) -> str | None:
    tree = etree.parse(str(tmp_path / "tei" / f"chukchi-{ref}.xml"))
    return seam.body_elements(tree.getroot())[which].get("part")


def two_pages(tmp_path, first='<pb n="1"/><p>a</p><p>b</p>',
              second='<pb n="2"/><p>c</p><p>d</p>'):
    page(tmp_path, "1-010", first)
    page(tmp_path, "1-011", second)


# ------------------------------------------------------------- the basic write




# --------------------------------------------- order independence, the real one




# ------------------------------------------------------------- reversing a call



# ------------------------------------------------------------------- refusals







# -------------------------------------------------------------- the gate agrees

def gate(tmp_path, ref):
    return validate(tmp_path / "tei" / f"chukchi-{ref}.xml", None)



def test_the_gate_rejects_part_in_the_middle_of_a_page(tmp_path):
    """Nothing between the first and last element can span either gap."""
    page(tmp_path, "1-010", '<pb n="1"/><p>a</p><p part="F">b</p><p>c</p>')
    assert any("neither the first nor the last" in e
               for e in gate(tmp_path, "1-010").errors)


def test_the_gate_rejects_a_value_tei_does_not_define(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p part="Y">a</p>')
    assert any("TEI allows I, M or F" in e for e in gate(tmp_path, "1-010").errors)


# ------------------------------------------------------- the previous page's tail

def test_tail_reports_the_last_element_and_its_end(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>a</p><p>and so they went on</p>')
    t = seam.tail("1-011", tmp_path)
    assert t["ref"] == "1-010" and t["element"] == "p"
    assert t["xml"].endswith("and so they went on</p>")
    assert t["ends_sentence"] is False


def test_a_predecessor_still_being_collated_does_not_crash_its_neighbour(tmp_path):
    """**Found by a live collator in a dispatched batch.** `1-032` could not run
    `tei context` at all: `1-031` was mid-collation, its body still ended with the
    generator's unanchored `<note place="bottom">`, and stripping notes out of an
    element that *is* a note dereferenced a null parent.

    A body-level note is a validate error on a finished page and the ordinary
    state of an unfinished one, so under a batch this is the common case rather
    than the odd one — which is exactly the condition dispatching the pass was
    supposed to make survivable."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the prose runs on</p>'
         '<note place="bottom">Resin, p. 156.</note>')
    t = seam.tail("1-011", tmp_path)
    assert t is not None


def test_the_tail_is_the_prose_and_not_the_footnote_apparatus(tmp_path):
    """A footnote is anchored in the running text and is not part of it, so it
    cannot be what the next page's opening continues. Answering the seam question
    with a note would give a confident wrong answer — the note usually ends on a
    full stop while the prose above it does not."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the prose runs on</p>'
         '<note place="bottom">Resin, p. 156.</note>')
    t = seam.tail("1-011", tmp_path)
    assert t["element"] == "p" and t["ends_sentence"] is False


def test_the_tail_is_markup_and_keeps_the_numbering(tmp_path):
    """The live case for why this is a subtree and not a text excerpt: whether
    the list resuming at 15 on the next page is the same list is settled by
    @n on the last item, which a flattened tail throws away."""
    page(tmp_path, "1-010",
         '<pb n="1"/><list type="gloss"><item n="13">a</item>'
         '<item n="14"><term xml:lang="ckt" resp="#llm">x</term></item></list>')
    x = seam.tail("1-011", tmp_path)["xml"]
    assert 'n="14"' in x and 'type="gloss"' in x
    assert 'xml:lang="ckt"' in x and 'resp="#llm"' in x


def test_the_tail_fragment_parses(tmp_path):
    page(tmp_path, "1-010",
         '<pb n="1"/><list>' + "".join(
             f'<item n="{i}">item number {i} with some gloss text</item>'
             for i in range(1, 40)) + '</list>')
    t = seam.tail("1-011", tmp_path)
    assert t["elided_children"] > 0
    frag = etree.fromstring(t["xml"].encode())      # well-formed, not a slice
    kept = [c.get("n") for c in frag if isinstance(c.tag, str)]
    assert kept[-1] == "39"                         # the end is what is kept


def test_elision_is_stated_not_implied(tmp_path):
    page(tmp_path, "1-010",
         '<pb n="1"/><list>' + "".join(
             f'<item n="{i}">item number {i} with some gloss text</item>'
             for i in range(1, 40)) + '</list>')
    assert "elided" in seam.tail("1-011", tmp_path)["xml"]


def test_a_short_element_is_not_trimmed_at_all(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>short</p>')
    t = seam.tail("1-011", tmp_path)
    assert t["elided_children"] == 0 and "elided" not in t["xml"]


def test_tail_is_null_when_the_predecessor_is_not_collated(tmp_path):
    """Null, not a shape with empty fields — an absent predecessor is not an
    observation about the seam, and `harness seam` refuses the same case."""
    page(tmp_path, "1-011", '<pb n="2"/><p>c</p>')
    assert seam.tail("1-011", tmp_path) is None
    assert seam.tail("1-001", tmp_path) is None


def test_a_footnote_stays_in_the_markup_but_does_not_decide_the_sentence(tmp_path):
    """The two fields answer different questions. `xml` is the page's markup and
    the note belongs to it; `ends_sentence` is about the *running* text, and a
    note's closing sentence must not stand in for the paragraph's."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the herd moved<note n="1" place="bottom">Not in winter.'
         '</note> north</p>')
    t = seam.tail("1-011", tmp_path)
    assert "Not in winter" in t["xml"]
    assert t["ends_sentence"] is False


def test_removing_a_note_keeps_the_text_after_it(tmp_path):
    """lxml's remove() takes the element's tail with it, and a note is anchored
    mid-paragraph far more often than at the end — so this silently truncated the
    paragraph at the marker, and `ends_sentence` then described the wrong
    sentence. Caught by a test, not by reading the output."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the herd moved<note n="1" place="bottom">Not in winter.'
         '</note> north and stopped.</p>')
    assert seam.tail("1-011", tmp_path)["ends_sentence"] is True


def test_tail_sees_a_terminal_stop_through_a_closing_quote(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>he said “no.”</p>')
    assert seam.tail("1-011", tmp_path)["ends_sentence"] is True



def test_a_terminal_stop_does_not_settle_the_seam(tmp_path):
    """The live case: 1-100 ends a numbered list at item 14 with a full stop and
    1-101 resumes it at 15. Absence of a stop is positive evidence; presence of
    one is only the lack of it, so the field is a hint and never a verdict."""
    page(tmp_path, "1-010", '<pb n="1"/><list><item n="14">last.</item></list>')
    t = seam.tail("1-011", tmp_path)
    assert t["ends_sentence"] is True and t["element"] == "list"


def test_part_and_next_together_are_refused(tmp_path):
    """One gap, two spellings. A fragmentable element is parted, a linkable one
    is linked, never both — otherwise the same fact can disagree with itself."""
    page(tmp_path, "1-010",
         '<pb n="1"/><list xml:id="list-1-010-1" part="I" next="#list-1-011-1">'
         '<item>x</item></list>')
    assert any("one gap, two" in e for e in gate(tmp_path, "1-010").errors)


def test_prev_next_in_the_middle_of_a_page_is_refused(tmp_path):
    page(tmp_path, "1-010",
         '<pb n="1"/><p>a</p><list next="#x"><item>y</item></list><p>c</p>')
    assert any("neither the first nor the last" in e
               for e in gate(tmp_path, "1-010").errors)


def test_a_neighbours_gloss_travels_with_its_term(tmp_path):
    """`foreign_terms_nearby` read only <foreign>, so every headword in a
    neighbouring gloss list was invisible to it — which is most of what a page
    like 1-100 contains. Still read-only reference: the gloss says what the
    neighbour's editor understood the form to mean, which is what makes a variant
    spelling worth a second look, and is exactly as unlicensed to copy as the term."""
    from harness.state import foreign_terms_nearby
    scans(tmp_path, "1-010", "1-011")
    page(tmp_path, "1-010",
         '<pb n="1"/><list><item n="1">'
         '<term xml:id="term-1-010-1" xml:lang="ckt" resp="#llm">qoˊra</term>'
         ' (<gloss target="#term-1-010-1">“reindeer”</gloss>).</item></list>')
    got = foreign_terms_nearby("1-011", tmp_path)
    assert got == [{"term": "qoˊra", "lang": "ckt", "gloss": "“reindeer”",
                    "scope": "", "ref": "1-010"}]


def test_an_unglossed_foreign_span_still_appears(tmp_path):
    """One fixed key set across the list, or TOON degrades to the nested form."""
    from harness.state import foreign_terms_nearby
    scans(tmp_path, "1-010", "1-011")
    page(tmp_path, "1-010",
         '<pb n="1"/><p><foreign xml:lang="ckt" resp="#llm">qoˊra</foreign></p>')
    assert foreign_terms_nearby("1-011", tmp_path)[0]["gloss"] == ""


# ------------------------------------------------- the ledger's boundary column

def scans(tmp_path: Path, *refs):
    """`build_ledger` walks physical scan order, so the rasters must exist."""
    d = tmp_path / "scans"
    d.mkdir(parents=True, exist_ok=True)
    for r in refs:
        (d / f"chukchi-{r}.png").write_bytes(b"")


def boundary(tmp_path: Path, ref: str) -> str:
    from harness.state import build_ledger
    return build_ledger(tmp_path)[ref]["boundary"]



def test_a_linked_list_reads_open_though_it_carries_no_part(tmp_path):
    """The half of the derivation that is easy to omit. TEI's att.fragmentable
    excludes <list>, so a run-on list is spelled with @next and a derivation
    testing only @part would call this a clean break — which is precisely what
    1-100 is not."""
    scans(tmp_path, "1-010", "1-011")
    page(tmp_path, "1-010",
         '<pb n="1"/><list next="#list-1-011-1"><item>a</item></list>')
    page(tmp_path, "1-011", '<pb n="2"/><list><item>b</item></list>')
    assert boundary(tmp_path, "1-010") == "open"


def test_both_pages_collated_and_unmarked_reads_closed(tmp_path):
    scans(tmp_path, "1-010", "1-011")
    two_pages(tmp_path)
    assert boundary(tmp_path, "1-010") == "closed"


def test_an_uncollated_successor_reads_unknown_not_closed(tmp_path):
    """`seam` refuses unless both pages exist, so nothing could have adjudicated
    this gap. Reporting "closed" would put a verdict nobody made in the ledger —
    the same defect as a zone page saved empty."""
    scans(tmp_path, "1-010", "1-011")
    page(tmp_path, "1-010", '<pb n="1"/><p>a</p>')
    assert boundary(tmp_path, "1-010") == "unknown"


def test_an_uncollated_page_reads_unknown(tmp_path):
    scans(tmp_path, "1-010", "1-011")
    page(tmp_path, "1-011", '<pb n="2"/><p>b</p>')
    assert boundary(tmp_path, "1-010") == "unknown"


def test_the_last_scan_of_a_part_has_no_gap_after_it(tmp_path):
    scans(tmp_path, "1-010", "1-011")
    two_pages(tmp_path)
    assert boundary(tmp_path, "1-011") == "unknown"


def test_entry_state_no_longer_carries_boundary_in(tmp_path):
    """It duplicated `prev_tail["part"]` — same fact, same file, two names."""
    from harness.state import entry_state
    scans(tmp_path, "1-010", "1-011")
    two_pages(tmp_path)
    assert "boundary_in" not in entry_state("1-011", tmp_path)


# ------------------------------------------------------ no space before a <note>

def test_the_whitespace_rule_around_a_note_is_gone_with_the_splice(tmp_path):
    """**Four tests stood here and all four were about an element standing *in
    place of* a printed marker.** The generator spliced each note into the prose
    at its marker and deleted the character, so the `<note>` had to set tight
    against whatever the marker had followed: the book prints a thin space ahead
    of a raised digit (`1-100`: `[albino] ¹)`), and consuming the glyph while
    leaving the space stranded it. `validate` errored on that, on the space seen
    through an intervening element, and passed a tight note and a note opening
    its parent.

    Nothing stands in place of a marker now. The note is at the foot, the marker
    is in the sentence under a `<ref type="note">`, and the thin space is simply
    the print — kept as printed, like the French spacing at keying spec 2.9, with
    no element beside it to be tight against.
    """
    page(tmp_path, "1-010",
         '<pb n="1"/><p>[albino] <ref type="note" n="1" resp="#mz">¹</ref>)</p>'
         '<note n="1" place="bottom">Pink eyes.</note>')
    assert not [e for e in gate(tmp_path, "1-010").errors if "<note" in e]


# ------------------------------------------------------- the opening witness
#
# `@part` above is the verdict and `seam` writes it from both ends of the gap. This
# is the evidence for it, and the evidence had nowhere to live: of the three
# witnesses the collation rules name, the previous page's tail and this page's
# opening text both survive into the TEI, and the first line's indent — the positive
# one — exists only on the raster. Under a dispatched batch the collator has the
# image and the coordinator writing @part does not, so the comment is the whole of
# what crosses between them.

def test_a_page_with_no_opening_witness_is_refused(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>', opens=None)
    assert any("no <!-- opens:" in e for e in gate(tmp_path, "1-010").errors)


@pytest.mark.parametrize("value", sorted(OPENS))
def test_each_of_the_three_passes(tmp_path, value):
    """`no witness` is in the set rather than expressed by the comment's absence: a
    heading or a plate has no measure to judge against, and that is an answer. Left
    to absence it would be indistinguishable from a collator that did not look."""
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>', opens=value)
    assert not [e for e in gate(tmp_path, "1-010").errors if "opens:" in e]


def test_a_witness_may_say_where_it_came_from(tmp_path):
    """The generator writes `(measured off the raster: data/opens.json)` after
    the value; the provenance is for a reader, the closed set is what is checked,
    and the seam compares the value alone."""
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>',
         opens="indented (measured off the raster: data/opens.json)")
    assert not [e for e in gate(tmp_path, "1-010").errors if "opens:" in e]


def test_a_witness_off_the_set_is_refused(tmp_path):
    """Closed because the coordinator batches `seam --continues/--fresh` off these.
    Free text would have to be read one page at a time, which is the cost that
    dispatching the pass exists to remove."""
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>',
         opens="slightly indented, hard to tell")
    assert any("is not one of the three" in e for e in gate(tmp_path, "1-010").errors)


def test_the_witness_must_lead_the_comments_after_pb(tmp_path):
    """Not "be the first node" — the folio-disagreement comment also sits right after
    <pb>, and two comments cannot both be immediate. The order is fixed instead, so
    the gate never fires on which one the author happened to write first."""
    page(tmp_path, "1-010",
         '<pb n="1"/><!-- printed folio 1 disagrees with expected 2 -->'
         '<p>text</p>', opens=None)
    assert any("no <!-- opens:" in e for e in gate(tmp_path, "1-010").errors)
    page(tmp_path, "1-011",
         '<pb n="1"/><!-- opens: indented -->'
         '<!-- printed folio 1 disagrees with expected 2 --><p>text</p>',
         opens=None)
    assert not [e for e in gate(tmp_path, "1-011").errors if "opens:" in e]


def test_the_witness_sits_after_pb_and_not_before_it(tmp_path):
    """A comment is not an element, so the "pb is the first element" check steps
    straight over one placed before it and reports nothing. If this check started at
    the first node rather than at `<pb>`, both positions would validate — a fixed
    form quietly becoming two nobody chose between."""
    page(tmp_path, "1-010",
         '<!-- opens: indented --><pb n="1"/><p>text</p>', opens=None)
    rep = gate(tmp_path, "1-010")
    assert not [e for e in rep.errors if "first element" in e], (
        "pb really is the first *element* here; that check is not the one that bites")
    assert any("no <!-- opens:" in e for e in rep.errors)


# --- the two witnesses to how a page opens -----------------------------------




