"""Page seams: what the gate allows of `@part`, the previous page's tail, the ledger's
`boundary` column, and the `opens:` comment."""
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
    """A page fixture; `opens` is the comment the gate requires after `<pb>`."""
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


def two_pages(tmp_path, first='<pb n="1"/><p>a</p><p>b</p>',
              second='<pb n="2"/><p>c</p><p>d</p>'):
    page(tmp_path, "1-010", first)
    page(tmp_path, "1-011", second)


# ----------------------------------------------------------------- the gate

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
    """Its body ends with the generator's unanchored `<note place="bottom">`, and
    stripping notes out of an element that is itself a note finds no parent."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the prose runs on</p>'
         '<note place="bottom">Resin, p. 156.</note>')
    t = seam.tail("1-011", tmp_path)
    assert t is not None


def test_the_tail_is_the_prose_and_not_the_footnote_apparatus(tmp_path):
    """The next page cannot continue a footnote, which usually ends on a full stop
    where the prose above it does not."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the prose runs on</p>'
         '<note place="bottom">Resin, p. 156.</note>')
    t = seam.tail("1-011", tmp_path)
    assert t["element"] == "p" and t["ends_sentence"] is False


def test_the_tail_is_markup_and_keeps_the_numbering(tmp_path):
    """Whether a list resuming at 15 on the next page is the same list is settled by
    `@n` on the last item."""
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
    page(tmp_path, "1-011", '<pb n="2"/><p>c</p>')
    assert seam.tail("1-011", tmp_path) is None
    assert seam.tail("1-001", tmp_path) is None


def test_a_footnote_stays_in_the_markup_but_does_not_decide_the_sentence(tmp_path):
    """`xml` is the page's markup; `ends_sentence` is about the running text."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the herd moved<note n="1" place="bottom">Not in winter.'
         '</note> north</p>')
    t = seam.tail("1-011", tmp_path)
    assert "Not in winter" in t["xml"]
    assert t["ends_sentence"] is False


def test_removing_a_note_keeps_the_text_after_it(tmp_path):
    """lxml's `remove()` takes the element's tail with it, which would cut the
    paragraph off at the marker."""
    page(tmp_path, "1-010",
         '<pb n="1"/><p>the herd moved<note n="1" place="bottom">Not in winter.'
         '</note> north and stopped.</p>')
    assert seam.tail("1-011", tmp_path)["ends_sentence"] is True


def test_tail_sees_a_terminal_stop_through_a_closing_quote(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>he said “no.”</p>')
    assert seam.tail("1-011", tmp_path)["ends_sentence"] is True



def test_a_terminal_stop_does_not_settle_the_seam(tmp_path):
    """1-100 ends a numbered list at item 14 with a full stop and 1-101 resumes it at
    15, so `ends_sentence` is a hint, not a verdict."""
    page(tmp_path, "1-010", '<pb n="1"/><list><item n="14">last.</item></list>')
    t = seam.tail("1-011", tmp_path)
    assert t["ends_sentence"] is True and t["element"] == "list"


def test_part_and_next_together_are_refused(tmp_path):
    """A fragmentable element is parted, a linkable one is linked, never both."""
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
    """`foreign_terms_nearby` reads the headwords of a gloss list, not only `<foreign>`.
    For reference: neither term nor gloss may be copied."""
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
    """With an empty gloss: TOON falls back to its nested form when rows differ in
    keys."""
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
    """TEI's att.fragmentable excludes `<list>`, so a run-on list, as on 1-100, is
    spelled with `@next`."""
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
    """`seam` refuses unless both pages exist, so nothing could have settled this gap."""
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


# ------------------------------------------------------- the opening witness
#
# `@part` is the verdict; `opens:` is evidence for it, the first line's indent, which
# otherwise exists only on the raster.

def test_a_page_with_no_opening_witness_is_refused(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>', opens=None)
    assert any("no <!-- opens:" in e for e in gate(tmp_path, "1-010").errors)


@pytest.mark.parametrize("value", sorted(OPENS))
def test_each_of_the_three_passes(tmp_path, value):
    """`no witness` is one of them: a heading has no measure to judge against, and a
    missing comment would look like nobody looked."""
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>', opens=value)
    assert not [e for e in gate(tmp_path, "1-010").errors if "opens:" in e]


def test_a_witness_may_say_where_it_came_from(tmp_path):
    """The generator writes the provenance after the value; only the value is checked."""
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>',
         opens="indented (measured off the raster: data/opens.json)")
    assert not [e for e in gate(tmp_path, "1-010").errors if "opens:" in e]


def test_a_witness_off_the_set_is_refused(tmp_path):
    page(tmp_path, "1-010", '<pb n="1"/><p>text</p>',
         opens="slightly indented, hard to tell")
    assert any("is not one of the three" in e for e in gate(tmp_path, "1-010").errors)


def test_the_witness_must_lead_the_comments_after_pb(tmp_path):
    """The folio-disagreement comment also sits right after `<pb>`, so their order is
    fixed."""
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
    """The "pb is the first element" check steps over a comment placed before it, so
    this check has to start at `<pb>`."""
    page(tmp_path, "1-010",
         '<!-- opens: indented --><pb n="1"/><p>text</p>', opens=None)
    rep = gate(tmp_path, "1-010")
    assert not [e for e in rep.errors if "first element" in e], (
        "pb really is the first *element* here; that check is not the one that bites")
    assert any("no <!-- opens:" in e for e in rep.errors)


@pytest.mark.parametrize("last", ["<figure/>", "<gap/>"])
def test_the_tail_is_the_prose_above_a_picture_that_ends_the_page(tmp_path, last):
    """`1-187`. The seam falls on the last flow element, as `generate._mark_seams` has it."""
    page(tmp_path, "1-010", f'<pb n="1"/><p>the prose runs on</p>{last}')
    assert seam.tail("1-011", tmp_path)["element"] == "p"
