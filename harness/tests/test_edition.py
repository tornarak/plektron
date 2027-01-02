"""The reading view: the renderer, and the server that writes the store.

The renderer must show what the file says is unfinished. The server writes
`edition/entities/` without `--commit`, so it must not leave the store in a state
`entity check` rejects.
"""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from pathlib import Path
from urllib.parse import quote

import pytest
from conftest import write_project, write_zones
from markupsafe import escape
from test_entities import entry

from harness import addresses, edition_ui, entities, langs, speech, tei_html
from harness.entities import DISAMBIG, ENTITY_CLASSES
from harness.layout import native_langs
from harness.tests.test_generate import ruled


def lex(form: str) -> str:
    """A form's card, at the one address every link to it is written with."""
    return "/" + addresses.lexicon(unicodedata.normalize("NFD", form))

TEI_NS = "http://www.tei-c.org/ns/1.0"
CSS = Path(__file__).resolve().parent.parent / "web" / "static" / "css" / "edition.css"
JS = Path(__file__).resolve().parent.parent / "web" / "static" / "js"


def _section(title: str) -> str:
    """One section of the merged script."""
    src = (JS / "edition.js").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^/\* -{10,} ", src)
    return next(p for p in parts if p.startswith(title))


def page(root: Path, ref: str, body: str) -> Path:
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt><title>t</title>'
        f"</titleStmt><publicationStmt><p>p</p></publicationStmt>"
        f"<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"
        f"<text><body>{body}</body></text></TEI>", encoding="utf-8")
    return p


def attest(root: Path, form: str, ref: str = "1-090", lang: str = "ckt") -> str:
    """Put `form` on a collated page as a judged Tier-1 span, which is what makes
    it one of the lexicon's forms, and return its card's address."""
    page(root, ref, f'<p><foreign xml:lang="{lang}" resp="#ed">{form}</foreign></p>')
    return lex(form)


def note(root: Path, form: str, text: str = "a note") -> str:
    """A longer note on `form` in the dictionary, which makes it one of the lexicon's forms
    whether or not any page sets it; returns its card's address."""
    ruled(root, "dictionary", f"{form} | | | | | | {text}")
    return lex(form)


def draft(root: Path, ref: str, body: str) -> Path:
    """A generated page in `tei/`; the same place `page` writes."""
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt><title>t</title>'
        f"</titleStmt><publicationStmt><p>p</p></publicationStmt>"
        f"<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"
        f"<text><body>{body}</body></text></TEI>", encoding="utf-8")
    return p


def render(root: Path, body: str) -> dict:
    return tei_html.render(page(root, "1-021", f'<pb n="1"/>{body}'))


# ------------------------------------------------------------- the renderer

def test_prose_becomes_prose(tmp_path):
    got = render(tmp_path, "<p>They went to Markova.</p>")
    # The leaf's first paragraph carries how it opens; this fixture witnesses nothing.
    assert got["ok"]
    assert '<p class="opens-unwitnessed">They went to Markova.</p>' in got["html"]


def test_the_keyed_zone_says_whether_the_leaf_opens_a_paragraph(tmp_path):
    fresh = render(tmp_path, "<!-- zone-opens: fresh (from the zone label) -->"
                             "<p>The first slaughtering is performed</p>")
    assert '<p class="opens-fresh">' in fresh["html"]
    cont = render(tmp_path, "<!-- zone-opens: continued (from the zone label) -->"
                            "<p>of the herd, and the women</p>")
    assert '<p class="opens-continued">' in cont["html"]


def test_the_measured_indent_outranks_the_zone_label(tmp_path):
    """`opens:` is the one measured off the ink."""
    got = render(tmp_path, "<!-- opens: indented -->"
                           "<!-- zone-opens: continued (from the zone label) -->"
                           "<p>Then the younger people</p>")
    assert '<p class="opens-fresh">' in got["html"]


def test_an_adjudicated_seam_outranks_both(tmp_path):
    """`@part` is the seam; `ruling answer page_join`, not the renderer, reports a disagreement."""
    got = render(tmp_path, "<!-- opens: indented -->"
                           '<p part="F">of the herd, and the women</p>')
    assert '<p class="opens-continued">' in got["html"]


def test_no_seam_written_yet_is_not_a_claim_that_one_opens(tmp_path):
    """The absence of `@part` is an unwritten seam, not `part="I"`."""
    got = render(tmp_path, "<!-- zone-opens: continued (from the zone label) -->"
                           "<p>of the herd, and the women</p>")
    assert '<p class="opens-continued">' in got["html"]


def test_a_plate_at_the_head_of_the_leaf_decides_nothing(tmp_path):
    """The paragraph under a figure may still be the one begun on the page before."""
    got = render(tmp_path, "<!-- zone-opens: continued (from the zone label) -->"
                           '<figure n="87"><figDesc>Reindeer-Harness</figDesc>'
                           "</figure><p>of the herd, and the women</p>")
    assert '<p class="opens-continued">' in got["html"]


def test_a_leaf_opening_on_a_heading_marks_no_paragraph(tmp_path):
    """A head is the break, so the paragraph under it needs no witness."""
    got = render(tmp_path, '<milestone unit="section" n="chVII.13"/>'
                           "<p>The Chukchee reckon the year</p>")
    assert "<p>The Chukchee reckon the year</p>" in got["html"]
    assert "opens-" not in got["html"]


def test_only_the_leafs_own_first_paragraph_is_marked(tmp_path):
    got = render(tmp_path, "<!-- zone-opens: fresh (from the zone label) -->"
                           "<p>calling,</p><quote><p>Ho hok hok hok!</p></quote>"
                           "<p>which is quite like the usual call</p>")
    assert '<p class="opens-fresh">calling,</p>' in got["html"]
    assert got["html"].count("opens-") == 1


def test_a_quotation_the_turn_cut_opens_its_leaf_with_its_own_paragraph(tmp_path):
    """3-123: the seam is on the quotation's first `<p>`, so the class is too."""
    got = render(tmp_path, '<quote><p part="F">to St. Lawrence Island.</p>'
                           "<p>“After four years</p></quote><p>This is</p>")
    assert '<p class="opens-continued">to St. Lawrence Island.</p>' in got["html"]
    assert got["html"].count("opens-") == 1


@pytest.mark.parametrize("resp", ["", ' resp="#llm"'])
def test_a_quotation_the_turn_cut_is_one_quotation_again(tmp_path, resp):
    """3-122 to 3-123: the cut paragraph closes, the next stays its own, and a
    quotation that only follows another stays a second one."""
    from lxml import html as LH

    from harness.page_names import Name
    from harness.web import edition

    def chapter(second: str) -> list:
        htmls = [render(tmp_path, f"<p>Tale.</p><quote{resp}><p part='I'>“They sailed</p></quote>"),
                 render(tmp_path, f"<quote{resp}>{second}<p>“After four years</p></quote>"
                                  "<p>This is</p>")]
        body = edition._chapter_body([
            {"kind": "text", "ref": r, "name": Name("", r, r, ""), "doc": h}
            for r, h in zip(("1-021", "1-022"), htmls, strict=True)])
        return LH.fragment_fromstring(body, create_parent="div").findall(".//blockquote")

    [quote_] = chapter('<p part="F">to the island.</p>')
    cut, after = quote_.findall("p")
    assert cut.text_content().startswith("“They sailed")
    assert cut.text_content().endswith(" to the island.")
    assert after.text_content() == "“After four years"
    assert len(chapter("<!-- opens: indented --><p>Another.</p>")) == 2


@pytest.mark.parametrize("before,after,ref,links", [
    ("Reindeer", "Chukchee", "people:reindeer-chukchi", ["Reindeer Chukchee"]),
    # Another entry; a word between; and two whole names side by side.
    ("Reindeer", "Chukchee", "people:chukchi", ["Reindeer", "Chukchee"]),
    ("Reindeer", "and Chukchee", "people:reindeer-chukchi", ["Reindeer", "Chukchee"]),
    ("Chaucu", "chaucu", "people:reindeer-chukchi", ["Chaucu", "chaucu"])])
def test_a_name_the_turn_parted_is_one_link(tmp_path, before, after, ref, links):
    """3-133 to 3-134. The mark holds links, so it stands after the name and not in it."""
    from lxml import html as LH

    from harness.page_names import Name
    from harness.web import edition

    def link(text: str, to: str) -> str:
        *lead, name = text.split()
        return f'{" ".join([*lead, ""])}<rs ref="{to}" resp="#mz">{name}</rs>'

    docs = [render(tmp_path, f'<p part="I">Among the {link(before, "people:reindeer-chukchi")}</p>'),
            render(tmp_path, f'<p part="F">{link(after, ref)}, in all cases.</p>')]
    store = {"people:reindeer-chukchi": {"canonical": "Reindeer Chukchi", "aliases": [
        {"form": "Reindeer Chukchee"}, {"form": "Chaucu"}]},
        "people:chukchi": {"canonical": "Chukchi", "aliases": []}}
    [p] = LH.fragment_fromstring(edition._chapter_body([
        {"kind": "text", "ref": r, "name": Name("", r, r, ""), "doc": d}
        for r, d in zip(("1-021", "1-022"), docs, strict=True)], store),
        create_parent="div").findall("p")
    assert [a.text_content() for a in p.find_class("ent")] == links
    [mark] = p.find_class("leaf-at")
    assert not any(e.tag == "a" for e in mark.iterancestors())
    said = re.sub(r"\[[^]]*\]", "", p.text_content())
    assert " ".join(said.split()) == f"Among the {before} {after}, in all cases."


def test_notices_of_untranscribed_lines_in_a_row_are_one(tmp_path):
    """A tale of the 1900 *Materials* has one a leaf, over a paragraph every turn cut."""
    from harness.page_names import Name
    from harness.web import edition

    def leaf(ref: str, n: int, part: str, lines: int, why: str = "not transcribed") -> dict:
        doc = render(tmp_path, f'<gap reason="{why}" unit="line" quantity="{lines}"/>'
                               f'<p part="{part}">Tale {n}</p>')
        doc["html"] = doc["html"].replace('data-scan="1-021"', f'data-scan="{ref}"')
        return {"kind": "text", "ref": ref, "name": Name(str(n), f"p. {n}", ref, ""), "doc": doc}

    body = edition._chapter_body([leaf("1-021", 7, "I", 12), leaf("1-022", 8, "M", 19),
                                  leaf("1-023", 9, "F", 3)])
    assert body.count('class="gap"') == 1
    assert "34 printed lines not transcribed here" in body
    for said in ("p. 7</a>", "p. 8</a>", "p. 9</a>"):
        assert said in body
    # Two that say different things stay two, and a lone one keeps its own words.
    body = edition._chapter_body([leaf("1-021", 7, "I", 12),
                                  leaf("1-022", 8, "F", 19, "illegible")])
    assert body.count('class="gap"') == 2 and body.count("see the scan</a>") == 2


@pytest.mark.parametrize("tag,one,two", [
    ("list", "<item>14. White-eyed.</item>", "<item>15. One leg.</item>"),
    ("table", "<head>Kin.</head><row><cell>a</cell><cell>b</cell></row>",
     "<row><cell>c</cell><cell>d</cell></row>"),
    ("quote", "<p>“He ran on.</p>", "<p>“Then they came.”</p>")])
def test_a_block_that_goes_on_over_the_turn_is_one_block(tmp_path, tag, one, two):
    """1-100 to 1-101, 3-004 to 3-005, 3-115 to 3-116: cut between two items, rows or
    paragraphs, and linked by `@next`. With no link they are two."""
    from lxml import html as LH

    from harness.page_names import Name
    from harness.web import edition

    def chapter(link: str):
        band = 'resp="#llm" source="patches/{}.xml"'
        docs = [render(tmp_path, f"<{tag} {band.format('a')}{link}>{one}</{tag}><note n='1'>n</note>"),
                render(tmp_path, f"<{tag} {band.format('b')} xml:id='x'>{two}</{tag}><p>After.</p>")]
        return LH.fragment_fromstring(edition._chapter_body([
            {"kind": "text", "ref": r, "name": Name("", r, r, ""), "doc": d}
            for r, d in zip(("1-021", "1-022"), docs, strict=True)]), create_parent="div")

    html = {"list": "ul", "table": "table", "quote": "blockquote"}[tag]
    whole = chapter(' next="#x"')
    [block] = whole.iter(html)
    unit = {"list": "li", "table": "tr", "quote": "p"}[tag]
    assert len(list(block.iter(unit))) == 2
    _, mark = whole.find_class("leaf-at")
    assert block in mark.iterancestors()
    [frame] = whole.find_class("proposed-band")          # and it names both patches
    assert "patches/a.xml" in frame.get("title") and "patches/b.xml" in frame.get("title")
    assert len(list(chapter("").iter(html))) == 2


def test_the_folio_is_reported(tmp_path):
    assert render(tmp_path, "<p>x</p>")["folio"] == "1"


def test_an_entity_link_is_a_link_with_its_ref(tmp_path):
    """A link and not a button, so middle-click and open-in-new-tab work."""
    got = render(tmp_path, '<p><rs ref="place:markova" resp="#mz">M</rs></p>')
    assert 'href="/edition/entity/place/markova"' in got["html"]
    assert got["refs"] == ["place:markova"]


def test_an_entity_reference_over_a_tier1_handle_is_one_anchor(tmp_path):
    """HTML has no anchor inside an anchor: a browser closes the outer one and the
    entity link is lost. So the entity link stands, and the handle inside it keeps
    only its class and `data-key`."""
    got = render(tmp_path,
                 '<p><rs ref="place:uelen" resp="#mz">'
                 '<foreign xml:lang="ckt" resp="#gt">Uweˊlen</foreign>'
                 "</rs></p>")
    html = got["html"]
    assert 'href="/edition/entity/place/uelen"' in html
    assert "/edition/lexicon/" not in html
    assert 'data-key="Uweˊlen"' in html          # still a known form
    assert not re.search(r"<a\b[^>]*>(?:(?!</a>).)*<a\b", html, re.S)
    # The form is still counted in the lexicon's census.
    assert "Uweˊlen" in got["forms"]


def test_a_tier1_handle_outside_an_entity_reference_still_links_to_the_lexicon(tmp_path):
    got = render(tmp_path,
                 '<p><foreign xml:lang="ckt" resp="#gt">Kuluˊči</foreign></p>')
    assert "/edition/lexicon/" in got["html"]


def test_a_tier1_name_the_store_has_no_entry_for_falls_back_to_the_lexicon(tmp_path):
    """A native toponym with no `@ref`; 1-359, a gazetteer, is a page of them."""
    got = render(tmp_path,
                 '<p><name type="hydronym" xml:lang="eve" resp="#gt">'
                 "Buks˙unda</name></p>")
    assert "/edition/lexicon/" in got["html"]
    assert 'data-type="hydronym"' in got["html"]


def test_a_name_with_an_entity_still_links_to_the_entity(tmp_path):
    got = render(tmp_path,
                 '<p><name type="toponym" ref="place:markova" xml:lang="ckt" '
                 'resp="#gt">Uweˊlen</name></p>')
    assert "/edition/entity/place/markova" in got["html"]
    assert "/edition/lexicon/" not in got["html"]


def test_a_tables_head_becomes_its_caption(tmp_path):
    """1-359 has seven tables whose only titles are their heads."""
    got = render(tmp_path,
                 "<p>x</p><table><head>Gishiga Bay.</head>"
                 "<row><cell>a</cell><cell>b</cell></row></table>")
    assert "<caption>Gishiga Bay.</caption>" in got["html"]
    # First child of the table, which is where HTML requires a caption.
    assert re.search(r'<table class="text">\s*<caption>', got["html"])


def test_a_table_keeps_its_trailing_matter_too(tmp_path):
    """The schema allows a `<trailer>` in a `<table>`. It is rendered after it, because
    HTML admits no element between `<table>` and `<tr>`."""
    got = render(tmp_path,
                 "<p>x</p><table><row><cell>a</cell></row>"
                 "<trailer>after the table</trailer></table>")
    assert "after the table" in got["html"]
    assert got["html"].index("</table>") < got["html"].index("after the table")


def test_no_element_loses_its_text_between_the_tei_and_the_page(tmp_path):
    """A method that filters its children by name silently drops the ones it does not
    name. Words are compared as a multiset, since a renderer may reorder them."""
    import unicodedata as u
    from collections import Counter

    from lxml import etree

    body = ("<p>lead in</p>"
            "<table><head>a caption</head>"
            "<row><cell cols='2'>a wide cell</cell></row>"
            "<row><cell>left</cell><cell>right</cell></row>"
            "<trailer>trailing matter</trailer></table>"
            "<list type='gloss'><head>a list head</head>"
            "<item><term xml:id='term-1-021-1'>a term</term>"
            "<gloss target='#term-1-021-1'>a gloss</gloss></item></list>")
    got = render(tmp_path, body)

    def words(t):
        return Counter(u.normalize("NFD", t).split())

    # Tags become a space; `strip_markup` would weld `</caption><td>` into one token.
    src = etree.fromstring(f'<body xmlns="{TEI_NS}">{body}</body>'.encode())
    missing = (words(" ".join(src.itertext()))
               - words(re.sub(r"<[^>]+>", " ", got["html"])))
    assert not missing, f"lost between the TEI and the page: {sorted(missing)}"


def test_a_cell_spanning_the_measure_says_so(tmp_path):
    """TEI spells it `@cols`, HTML `colspan`."""
    got = render(tmp_path,
                 "<p>x</p><table><row><cell cols='2'>wide</cell></row>"
                 "<row><cell rows='2'>tall</cell></row></table>")
    assert '<td colspan="2">wide</td>' in got["html"]
    assert '<td rowspan="2">tall</td>' in got["html"]


def test_a_label_row_is_the_tables_head(tmp_path):
    """Leading `<row role="label">`s become `<thead>`; a later one stays in place, still
    `<th>`."""
    got = render(tmp_path,
                 "<p>x</p><table><row role='label'><cell/><cell cols='2'>A</cell>"
                 "</row><row><cell>w</cell><cell>1</cell><cell>2</cell></row>"
                 "<row role='label'><cell>B</cell></row></table>")["html"]
    assert re.search(r'<thead><tr><th></th><th colspan="2">A</th></tr></thead>'
                     r'<tbody><tr><td>w</td>', got)
    assert "<tr><th>B</th></tr></tbody>" in got
    plain = render(tmp_path, "<p>x</p><table><row><cell>w</cell></row></table>")
    assert "<thead>" not in plain["html"]


def test_an_indented_cell_keeps_its_indent(tmp_path):
    """`3-004` sets some kinship terms in under others, and `@rend` is the only record."""
    got = render(tmp_path, "<p>x</p><table><row><cell rend='indent'>t</cell>"
                           "<cell>g</cell></row></table>")["html"]
    assert '<td class="indent">t</td><td>g</td>' in got


def test_an_unsettled_rank_is_marked_and_a_settled_one_is_not(tmp_path):
    unsettled = render(tmp_path, '<p><rs ref="a:b" resp="#mz">M</rs></p>')["html"]
    settled = render(tmp_path, '<p><rs ref="a:b" resp="#ed">M</rs></p>')["html"]
    assert "unsettled" in unsettled and "unsettled" not in settled


def test_a_proposed_span_is_marked_apart_from_a_rules(tmp_path):
    """`#mz` and `#llm` are both unsettled, and only `#llm` is proposed."""
    llm = render(tmp_path, '<p><choice><sic>a</sic><corr resp="#llm">b</corr>'
                           '</choice></p>')
    mz = render(tmp_path, '<p><rs ref="a:b" resp="#mz">M</rs></p>')
    assert "proposed" in llm["html"].split("title=")[0]
    assert "proposed" not in mz["html"]


@pytest.mark.parametrize("tag,title", [
    ("ckt", "Chukchi-language text"),
    ("ypk", "Yupik-language text (the book’s “Eskimo”)"),
    ("mul", "text in several languages"),
    ("und", "language undetermined"),
])
def test_a_language_span_says_its_language_and_is_not_framed(tmp_path, tag, title):
    """The editor does not ratify language rulings one by one, so a model's is not
    framed as awaiting a check."""
    from html import escape
    got = render(tmp_path, f'<p><foreign xml:lang="{tag}" resp="#llm">x</foreign></p>')
    assert f'title="{escape(title.replace("’", chr(39)))}"' in got["html"]
    assert "proposed" not in got["html"] and "unsettled" not in got["html"]


def test_a_patch_is_one_proposed_band_and_a_ruling_is_one_each(tmp_path):
    """Elements sharing a patch's `@source` are framed together, across a comment; two
    `rulings/band` blocks in a row are two frames; a ratified patch is none."""
    src = 'source="patches/mz_1-021_l3.xml"'
    got = render(tmp_path, (
        f'<p>before</p><p resp="#llm" {src}>a</p><!-- unresolved: x -->'
        f'<table resp="#llm" {src}><row><cell>c</cell></row></table>'
        f'<quote resp="#llm"><p>q1</p></quote><quote resp="#llm"><p>q2</p></quote>'
        f'<p><label type="heading" resp="#llm">HEAD</label></p>'
        f'<table resp="#ed" source="patches/mz_1-021_l9.xml"><row><cell>d</cell>'
        f'</row></table><p>after</p>'))["html"]
    bands = re.findall(r'<div class="proposed-band"[^>]*>(.*?)</div>', got, re.S)
    assert len(bands) == 4
    assert "a</p>" in bands[0] and '<table class="text">' in bands[0] and "flag" in bands[0]
    assert "q1" in bands[1] and "q2" in bands[2] and "HEAD" in bands[3]
    assert "mz_1-021_l3.xml" in got and "mz_1-021_l9" not in got
    for outside in ("before", "after", "<td>d</td>"):
        assert not any(outside in b for b in bands)


def test_an_editorial_comment_survives_as_a_flag(tmp_path):
    got = render(tmp_path, "<p>x<!-- entity candidate: 'Chukchee' -->y</p>")
    assert 'class="flag question"' in got["html"]


def test_a_note_is_a_body_at_the_foot_and_its_marker_is_where_the_print_set_it(tmp_path):
    """The `<ref type="note">` in the sentence draws the marker, and the first one
    carries the id the foot links back to."""
    got = render(tmp_path, '<p>x<ref type="note" n="1" resp="#mz">¹</ref></p>'
                           '<note n="1" place="bottom">See Boas.</note>')
    assert 'class="noteref"' in got["html"] and 'href="#note-1"' in got["html"]
    assert 'id="ref-1"' in got["html"]
    assert got["notes"][0]["n"] == "1" and "See Boas." in got["notes"][0]["html"]


def test_a_note_referenced_twice_draws_two_markers_and_one_body(tmp_path):
    """`1-147` and `1-226` print one note against two markers."""
    got = render(tmp_path,
                 '<p>a<ref type="note" n="1" resp="#mz">¹</ref> and '
                 'b<ref type="note" n="1" resp="#mz">¹</ref></p>'
                 '<note n="1" place="bottom">Once.</note>')
    assert got["html"].count('class="noteref"') == 2
    assert got["html"].count('id="ref-1"') == 1, "only the first carries the id"
    assert len(got["notes"]) == 1


def test_an_unfilled_handle_is_shown_as_one(tmp_path):
    """An empty handle is an open question on the page."""
    got = render(tmp_path, '<p><foreign index="1"/></p>')
    assert 'class="flag question"' in got["html"]


def test_a_page_that_will_not_parse_costs_that_page_and_not_the_server(tmp_path):
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True)
    p.write_text("<TEI><body>", encoding="utf-8")
    got = tei_html.render(p)
    assert not got["ok"] and got["why"]


def test_markup_in_the_source_text_is_escaped(tmp_path):
    got = render(tmp_path, "<p>a &lt;script&gt; tag</p>")
    assert "<script>" not in got["html"] and "&lt;script&gt;" in got["html"]


def test_a_crop_is_all_ratios(tmp_path):
    """At a fixed pixel width, a panel narrower than that cuts off the right-hand end."""
    css = tei_html.crop_style((100, 200, 300, 400), (1000, 2000), pad=0)
    assert css["outer"] == "aspect-ratio:200/200"
    assert "%" in css["inner"] and "px" not in css["inner"]


def test_a_tier1_form_becomes_a_lexicon_link(tmp_path):
    """The key is the bare form: the language rides as `lang=` and does not decide which
    card opens."""
    got = render(tmp_path, '<p><foreign xml:lang="ckt" resp="#ed">Uweˊlen</foreign></p>')
    assert 'class="tier1 lex' in got["html"] and "lang=\"ckt\"" in got["html"]
    assert "ckt%3A" not in got["html"]
    assert got["forms"] == [unicodedata.normalize("NFD", "Uweˊlen")]


def test_a_phrase_holds_its_words_links_and_is_keyed_single_spaced(tmp_path):
    """A `<phr>` set across a printed line keeps each word's own link inside,
    and its key is the table's spelling, the line break folded to a space."""
    got = render(tmp_path, '<p><phr resp="#llm"><foreign xml:lang="ckt" resp="#llm">'
                           'Qoˊrên</foreign>\n  <foreign xml:lang="ckt" resp="#llm">'
                           'vaˊɪrg̣ɪn</foreign></phr></p>')
    key = unicodedata.normalize("NFD", "Qoˊrên vaˊɪrg̣ɪn")
    assert f'<span class="phrase" data-key="{key}"' in unicodedata.normalize(
        "NFD", got["html"])
    assert got["html"].count('class="tier1 lex') == 2


def test_an_unjudged_handle_links_the_same_word_to_the_same_card(tmp_path):
    """A handle lacks only the language, which the lexicon does not key on."""
    judged = render(tmp_path,
                    '<p><foreign xml:lang="ckt" resp="#ed">Uweˊlen</foreign></p>')
    draft = render(tmp_path, '<p><foreign index="1">Uweˊlen</foreign></p>')
    assert 'class="tier1 lex' in draft["html"]
    assert judged["forms"] == draft["forms"]
    assert "lang=" not in draft["html"]


def test_a_langless_span_without_a_handle_is_not_a_lexicon_link(tmp_path):
    """The test is `@index`, not a missing language, which would link unmarked German."""
    got = render(tmp_path, "<p><foreign>Döring</foreign></p>")
    assert "lex" not in got["html"] and got["forms"] == []


def test_a_non_tier1_foreign_is_not_a_lexicon_link(tmp_path):
    from conftest import write_project
    path = tmp_path / "chukchi-1-001.xml"
    path.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body>'
                    '<p><foreign xml:lang="de">Döring</foreign></p></body></text></TEI>',
                    encoding="utf-8")
    got = tei_html.render(path, text_root=write_project(tmp_path))
    assert "lex" not in got["html"]


def test_a_lexicon_key_is_nfd(tmp_path):
    got = render(tmp_path, '<p><foreign xml:lang="ckt" resp="#ed">'
                           + unicodedata.normalize("NFC", "ré") + "</foreign></p>")
    assert got["forms"] == [unicodedata.normalize("NFD", "ré")]


# --------------------------------------------------------- authored markup

def test_an_entry_names_another_in_double_brackets(tmp_path):
    store = {"person:x": {"canonical": "Waldemar X"}}
    got = edition_ui.gloss_html("worked with [[person:x]] there", store)
    assert 'href="/edition/entity/person/x"' in got and "Waldemar X" in got


def test_a_gloss_is_escaped_before_anything_else(tmp_path):
    got = edition_ui.gloss_html("a <script>alert(1)</script> tag", {})
    assert "<script>" not in got and "&lt;script&gt;" in got


def test_a_gloss_becomes_paragraphs_and_not_preformatted_text(tmp_path):
    """The records are hard-wrapped for editing; those breaks are not the author's."""
    got = edition_ui.gloss_html("one line\nwrapped here\n\nsecond para", {})
    assert got.count("<p>") == 2
    assert "<br" not in got


def test_a_gloss_may_be_written_as_a_list(tmp_path):
    got = edition_ui.gloss_html("three groups:\n\n- one\n- two\n- three", {})
    assert got.count("<li>") == 3
    assert "<ul>" in got and got.count("<p>") == 1
    assert "- one" not in got


def test_a_wrapped_bullet_stays_one_item(tmp_path):
    """Decided per block: per line, a paragraph wrapping onto a dash would be a list."""
    got = edition_ui.gloss_html("- one item that runs\n  onto a second line\n- two", {})
    assert got.count("<li>") == 2
    assert "runs onto a second line" in got


def test_inline_markup_survives_the_line_break_it_was_wrapped_on(tmp_path):
    """The inline rules exclude a newline, so a hard-wrapped paragraph is joined into one
    line before they run."""
    got = edition_ui.gloss_html("is **clinal and\ncontinuous**, not typed", {})
    assert "<strong>clinal and continuous</strong>" in got
    assert "**" not in got

    got = edition_ui.gloss_html("see [the\npaper](https://e.test/a) for it", {})
    assert 'href="https://e.test/a"' in got and ">the paper</a>" in got

    got = edition_ui.gloss_html("an *emphasis that\nwraps* here", {})
    assert "<em>emphasis that wraps</em>" in got


def test_no_gloss_in_the_store_shows_a_literal_asterisk_pair(tmp_path):
    """Over the real records, whose line lengths no fixture covers."""
    from harness import entities as ents

    store = ents.load(Path("."))
    assert store, "read an empty store"
    bad = [k for k, r in store.items()
           if "**" in r["gloss"] and "**" in edition_ui.gloss_html(r["gloss"], store)]
    assert not bad, f"literal ** left in {bad}"


def _top_level_names(src: str) -> set[str]:
    """`const`/`let`/`class`/`function` names declared at brace depth 0.

    A declaration inside a wrapper is not a global. Strings and comments are skipped so
    a brace inside either cannot shift the depth.
    """
    names, depth, i = set(), 0, 0
    while i < len(src):
        c = src[i]
        if c in "\"'`":
            q, i = c, i + 1
            while i < len(src) and src[i] != q:
                i += 2 if src[i] == "\\" else 1
        elif src.startswith("//", i):
            i = src.find("\n", i)
            if i == -1:
                break
        elif src.startswith("/*", i):
            i = src.find("*/", i + 2) + 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0:
            m = re.compile(r"(?:const|let|class|function)\s+([A-Za-z_$][\w$]*)").match(src, i)
            if m and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] in "_$.")):
                names.add(m.group(1))
                i = m.end()
                continue
        i += 1
    return names


def test_no_two_scripts_on_one_page_declare_the_same_global(tmp_path):
    """Classic scripts share one global scope: a `const` declared twice on a page is a
    `SyntaxError` that kills the whole second file."""
    tpl_dir = REPO / "harness" / "web" / "templates" / "edition"
    js_dir = REPO / "harness" / "web" / "static" / "js"
    src = {p.stem: _top_level_names(p.read_text(encoding="utf-8"))
           for p in js_dir.glob("*.js")}

    problems = []
    for tpl in sorted(tpl_dir.glob("*.html")):
        loaded = re.findall(r'src="/static/js/([\w-]+)\.js"',
                            tpl.read_text(encoding="utf-8"))
        seen = {}
        for f in loaded:
            for name in src.get(f, ()):
                if name in seen:
                    problems.append(f"{tpl.name}: `{name}` declared by both "
                                    f"{seen[name]}.js and {f}.js")
                seen[name] = f
    assert not problems, "\n".join(problems)


def test_a_youtube_link_becomes_an_embed_and_keeps_its_playlist(tmp_path):
    """The last shape is an album's per-track link; with `list`, the album plays on."""
    e = edition_ui.youtube_embed
    assert e("https://youtu.be/j_GLEh8EYYk") == "j_GLEh8EYYk"
    assert e("https://www.youtube.com/playlist?list=OLAK5uy_k7wp4QTiM") \
        == "videoseries?list=OLAK5uy_k7wp4QTiM"
    assert e("https://www.youtube.com/watch?v=j_GLEh8EYYk&list=OLAK5uy_k7wp4QTiM"
             "&index=1") == "j_GLEh8EYYk?list=OLAK5uy_k7wp4QTiM"


def test_an_escaped_ampersand_does_not_lose_the_playlist(tmp_path):
    """`_link_html` runs on already-escaped text, so every `&` arrives as `&amp;`."""
    got = edition_ui.youtube_embed(
        "https://www.youtube.com/watch?v=j_GLEh8EYYk&amp;list=OLAK5uy_k7wp4QTiM")
    assert got == "j_GLEh8EYYk?list=OLAK5uy_k7wp4QTiM"


def test_only_youtube_reaches_the_embed(tmp_path):
    """The iframe `src` is built from the matched ids, never from the URL as given, or a
    `## links` row could frame any page."""
    for url in ("https://archive.org/details/chukchi-eskimo/",
                "https://evil.test/x?v=aaaaaaaaaaa&list=PLaaaaaaaaaaaa",
                'https://www.youtube.com/watch?v=abc"onload=x',
                "javascript:alert(1)"):
        assert edition_ui.youtube_embed(url) is None, url

    got = edition_ui.gloss_html(
        "[hear it](https://www.youtube.com/watch?v=j_GLEh8EYYk)", {})
    assert 'class="yt"' in got and 'data-embed="j_GLEh8EYYk"' in got
    # The href stays the real watch URL, so middle-click and no-JS still work.
    assert 'href="https://www.youtube.com/watch?v=j_GLEh8EYYk"' in got


def test_a_subheading_renders_and_only_from_three_hashes(tmp_path):
    """Both authored stores slice their files on `##`, so it never reaches a renderer."""
    got = edition_ui.gloss_html("### What replaced it\n\nBody.", {})
    assert "<h5>What replaced it</h5>" in got and "###" not in got
    assert "<h6>" in edition_ui.gloss_html("#### Deeper\n\nMore.", {})
    # Escaping still applies inside a heading.
    got = edition_ui.gloss_html("### <script>alert(1)</script>", {})
    assert "<script>" not in got and "&lt;script&gt;" in got


def test_a_native_form_is_a_link_that_names_its_language(tmp_path):
    """An explicit mark, because detecting forms in prose would link `rôle` and `Müller`."""
    got = edition_ui.gloss_html("called [lɪˊê-oraˊwêʟ̣at](#lang-ckt) there", {})
    form = unicodedata.normalize("NFD", "lɪˊê-oraˊwêʟ̣at")
    assert 'class="tier1 lex" lang="ckt"' in got
    assert f'href="/edition{lex(form)}"' in got
    # The key is NFD whatever arrived; the text is shown as written.
    assert f'data-key="{form}"' in got and ">lɪˊê-oraˊwêʟ̣at</a>" in got
    # The lexicon holds only the Tier-1 codes; another is printed as written.
    assert edition_ui.gloss_html("[Müller](#lang-xx)", {}) == "<p>[Müller](#lang-xx)</p>"
    assert "lex" not in edition_ui.gloss_html("[x](#lang-zz)", {})


def test_a_block_quotation_renders_and_stays_escaped(tmp_path):
    got = edition_ui.gloss_html(
        "Before.\n\n> Socially, the shaman\n> does not belong\nto either.\n>\n> Second.\n\nAfter.", {})
    assert got.count("<blockquote>") == 1 and "&gt;" not in got
    assert "<p>Socially, the shaman does not belong to either.</p><p>Second.</p>" in got
    assert got.count("<p>") == 4
    got = edition_ui.gloss_html("> <script>alert(1)</script>", {})
    assert "<script>" not in got and "&lt;script&gt;" in got
    # Only a block that opens on `>` is a quotation.
    assert "<blockquote>" not in edition_ui.gloss_html("a > b\n> c", {})


def test_a_gloss_may_link_out_and_only_over_http(tmp_path):
    """`escape()` does not stop a `javascript:` scheme, so schemes are allowlisted."""
    got = edition_ui.gloss_html("see [Eskaleut](https://en.wikipedia.org/wiki/E)", {})
    assert 'href="https://en.wikipedia.org/wiki/E"' in got
    assert 'rel="noopener noreferrer"' in got and "Eskaleut" in got

    bad = edition_ui.gloss_html("see [click](javascript:alert(1))", {})
    assert "<a" not in bad and "javascript" in bad   # shown, never linked


def test_a_gloss_takes_strong_before_em(tmp_path):
    """`*em*` tried first would leave a stray asterisk either side."""
    got = edition_ui.gloss_html("**bold** and *italic*", {})
    assert "<strong>bold</strong>" in got and "<em>italic</em>" in got
    assert "*" not in got


def test_the_search_index_still_sees_text_and_not_markup(tmp_path):
    html = edition_ui.gloss_html("- see [Anadyr](https://example.org/a) basin", {})
    assert "Anadyr basin" in edition_ui.strip_markup(html)


def test_a_link_row_holds_an_identifier_and_not_a_url(tmp_path):
    """So a site that moves its paths costs one line."""
    got = edition_ui.link_html("wikipedia:Chukchi_people")
    assert "https://en.wikipedia.org/wiki/Chukchi_people" in got
    assert "/static/site/wikipedia.svg" in got and 'target="_blank"' in got.replace("'", '"')


def test_a_russian_wikipedia_link_says_so():
    got = edition_ui.link_html("wikipedia-ru:Мерячение")
    assert "https://ru.wikipedia.org/wiki/Мерячение" in got
    assert "Wikipedia (Russian)" in got


def test_an_unknown_link_kind_is_shown_rather_than_dropped(tmp_path):
    got = edition_ui.link_html("doi:10.1234/x")
    assert "doi:10.1234/x" in got


# ------------------------------------------------------------- the server

#: Set by the `server` fixture; `get`/`post` reach for it.
_CLIENT = None


@pytest.fixture
def server(tmp_path):
    """The app over a `TestClient`; what concerns a socket is `test_web_shell.py`'s."""
    global _CLIENT
    entry(tmp_path, "place:markova", review="mz",
          aliases=[("Markova", True)])
    page(tmp_path, "1-021", '<pb n="1"/><p>At '
         '<rs ref="place:markova" resp="#mz">Markova</rs>.</p>')

    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    _CLIENT = TestClient(
        create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    # The reading view's mount prefix; the four tools share one app.
    yield "/edition", tmp_path
    _CLIENT = None


class HTTPError(Exception):
    """Carries the status in its message."""


def _client():
    """The fixture's client, or a clear failure."""
    assert _CLIENT is not None, "get/post used outside the `server` fixture"
    return _CLIENT


def get(url: str) -> str:
    r = _client().get(url)
    if r.status_code >= 400:
        raise HTTPError(f"HTTP {r.status_code} for {url}")
    return r.text


def post(url: str, obj) -> dict:
    r = _client().post(url, json=obj)
    if r.status_code >= 400:
        raise HTTPError(f"HTTP {r.status_code} for {url}")
    return r.json()


def test_the_index_lists_collated_pages(server):
    base, _ = server
    assert "1-021" in get(base + "/")


def test_a_page_renders_with_its_link(server):
    base, _ = server
    assert 'data-ref="place:markova"' in get(base + "/page/1-021")


def test_an_uncollated_page_says_so_rather_than_showing_the_baseline(server):
    base, _ = server
    with pytest.raises(Exception) as e:
        get(base + "/page/2-999")
    assert "404" in str(e.value)


def test_a_ref_shaped_like_a_path_is_refused(server):
    base, _ = server
    with pytest.raises(Exception) as e:
        get(base + "/page/..%2F..%2Fetc%2Fpasswd")
    assert "404" in str(e.value)


def test_a_page_carries_its_neighbours_at_both_ends(server):
    """Two copies, so neither may carry an `id`."""
    base, root = server
    for r in ("1-020", "1-022"):
        page(root, r, '<pb n="1"/><p>x</p>')
    body = get(base + "/page/1-021")
    assert body.count("class='neighbours'") == 2
    assert "prev-page" not in body and "next-page" not in body
    assert body.count("page-prev") == 2 and body.count("page-next") == 2


def test_a_page_with_no_neighbour_still_says_which_page_it_is(server):
    """The row carries the scan ref and the printed folio, so only its links are
    conditional."""
    base, _ = server
    body = get(base + "/page/1-021")
    assert body.count("class='neighbours'") == 2
    assert "1-021" in body
    assert "page-prev" not in body and "page-next" not in body


def test_the_neighbours_claim_no_tabindex(server):
    """The arrow keys go to a neighbour directly; the numbered walk is for the text's
    own links, and a missing neighbour would leave a gap in it."""
    base, root = server
    page(root, "1-022", '<pb n="1"/><p>x</p>')
    body = get(base + "/page/1-021")
    assert "class='neighbours'" in body
    assert 'tabindex="1"' not in body and 'tabindex="2"' not in body


def test_every_entity_class_has_exactly_one_link_colour():
    """A class the stylesheet misses falls back to the accent silently; one named in two
    families takes whichever rule comes last."""
    css = CSS.read_text(encoding="utf-8")
    for cls in ENTITY_CLASSES:
        assert css.count(f'[data-ref^="{cls}:"]') == 1, cls


def test_no_link_colour_names_a_class_the_store_no_longer_has():
    import re
    css = CSS.read_text(encoding="utf-8")
    named = set(re.findall(r'\[data-ref\^="([a-z]+):"\]', css))
    assert named <= set(ENTITY_CLASSES), named - set(ENTITY_CLASSES)


def test_every_link_colour_is_defined_in_both_themes():
    """A token missing from a dark block inherits the light value. The family tokens are
    read off the `--link` rules; the apparatus tokens, which no such rule names, are
    listed."""
    css = CSS.read_text(encoding="utf-8")
    families = set(re.findall(r"--link:\s*var\((--[a-z]+)\)", css))
    assert families, "no --link family rules found; the selector shape moved"
    # Three blocks: light on `:root`, dark under `prefers-color-scheme`, dark again
    # under `[data-theme="dark"]`. CSS cannot union a media query with a selector.
    for token in families | {"--lex", "--basin", "--hi", "--mark", "--sel"}:
        assert len(re.findall(rf"{token}\s*:", css)) == 3, token


def test_the_two_dark_palettes_are_the_same_palette():
    """One for a reader whose system asks for dark, one for a reader who set the toggle."""
    css = CSS.read_text(encoding="utf-8")
    blocks = re.findall(
        r"(?::root:not\(\[data-theme=\"light\"\]\)|:root\[data-theme=\"dark\"\])"
        r"\s*\{(.*?)\}", css, re.S)
    assert len(blocks) == 2, f"expected two dark blocks, found {len(blocks)}"

    def decls(b):
        return sorted(d.strip() for d in b.split(";") if d.strip())

    assert decls(blocks[0]) == decls(blocks[1]), (
        "the two dark palettes have drifted apart")


@pytest.mark.parametrize("path", ["/entity/place/uelen", "/partial/entity/place/uelen"])
def test_an_entry_that_can_be_drawn_carries_a_map_of_its_own(server, path):
    """On its page and in the fragment the stack and the preview show: the place for it,
    which `entrymap.js` draws in."""
    base, root = server
    entry(root, "place:uelen", extra="- geo: 66.16 -169.8\n")
    body = get(base + path)
    assert (f"<div class='own-map' data-own='place:uelen' data-atlas='{base}/geo/atlas.json'>"
            "</div>") in body
    # The script loads what the page needs; the page has no tag for it.
    assert "/static/js/map.js" not in body and "entrymap.js" not in body
    src = (JS / "edition.js").read_text(encoding="utf-8")
    assert "module('map.js')" in src and "module('entrymap.js'" in src


def test_only_a_map_button_puts_a_place_on_the_pinned_map(server):
    """A link opens the entry, and an entry's own page pins nothing."""
    base, root = server
    entry(root, "place:uelen", extra="- geo: 66.16 -169.8\n")
    body = get(base + "/entity/place/uelen")
    assert "<div id='map-pane' hidden" in body and "data-sel=" not in body
    src = (JS / "edition.js").read_text(encoding="utf-8")
    assert "if (a) { ev.preventDefault(); openEntity(a.dataset.ref, a.href); return; }" in src
    assert "closest('a.mapref[data-ref]')" in (JS / "map.js").read_text(encoding="utf-8")


def test_a_point_can_be_opened_on_a_map_that_is_not_ours(server):
    """So a wrong coordinate can be checked; the marker is dropped at the point."""
    base, root = server
    entry(root, "place:uelen", extra="- geo: 66.16 -169.8\n")
    body = get(base + "/entity/place/uelen")

    assert "66.1600, -169.8000" in body, "the value still leads; links follow it"
    assert ("https://www.openstreetmap.org/?mlat=66.1600&amp;mlon=-169.8000"
            "#map=10/66.1600/-169.8000") in body
    assert ("https://www.google.com/maps/search/?api=1&amp;"
            "query=66.1600,-169.8000") in body
    assert ">OpenStreetMap</a>" in body and ">Google Maps</a>" in body


def test_a_map_link_leaves_the_edition_without_handing_it_the_referrer(server):
    """The referrer would name the page being read."""
    base, root = server
    entry(root, "place:uelen", extra="- geo: 66.16 -169.8\n")
    body = get(base + "/entity/place/uelen")
    for anchor in re.findall(r"<a class='maplink'[^>]*>", body):
        assert "rel='noreferrer'" in anchor and "target='_blank'" in anchor


def test_an_entry_with_nothing_to_draw_has_no_map_of_its_own(server):
    """The pane is shipped shut, not absent: another entry's button needs it."""
    base, _ = server
    body = get(base + "/entity/place/markova")
    assert "<div id='map-pane' hidden" in body
    assert "own-map" not in body


def test_the_fragment_the_stack_and_the_preview_use_carries_no_pane(server):
    """There is one pane a page, above the stack the fragment goes into."""
    base, root = server
    entry(root, "place:uelen", extra="- geo: 66.16 -169.8\n")
    bare = get(base + "/partial/entity/place/uelen")
    assert "Uelen" in bare and "map-pane" not in bare


def test_the_page_view_ships_the_pane_shut_and_the_stack_apart_from_it(server):
    """`edition.js` treats every one of `STACK.childNodes` as a card."""
    base, _ = server
    body = get(base + "/page/1-021")
    assert "id='map-pane' hidden" in body
    assert "id='stack'" in body


# ------------------------------------------------ the sidebar's two tabs

#: `page_start` is a printed folio, so these are the `<pb n>` values below and not
#: scan refs.
_PANEL_TOC = {"source": {"refs": ["1-007"], "printed_folios": ["v"]},
              "entries": [
    {"level": 0, "chapter": None, "number": None, "title": "Introductory",
     "page_start": 1, "id": "front.intro", "ref": "1-007"},
    {"level": 1, "chapter": "I", "number": "I", "title": "Names and Habitat",
     "page_start": 2, "id": "chI", "ref": "1-007"},
    {"level": 2, "chapter": "I", "number": None, "title": "Ancient Habitat",
     "page_start": 4, "id": "chI.2", "ref": "1-007"},
    # Two sections on one folio, as `1-249` prints "Animal Food" and "Methods of
    # Cooking".
    {"level": 2, "chapter": "I", "number": None, "title": "Present Habitat",
     "page_start": 4, "id": "chI.3", "ref": "1-007"},
    {"level": 3, "chapter": "I", "number": None, "title": "The Ai'wan",
     "page_start": 5, "id": "chI.3a", "ref": "1-007"},
    {"level": 1, "chapter": "II", "number": "II", "title": "Neighbors",
     "page_start": 10, "id": "chII", "ref": "1-007"},
    {"level": 2, "chapter": "II", "number": None, "title": "Appearance",
     "page_start": 11, "id": "chII.1", "ref": "1-007"},
]}


def _toc(root: Path) -> None:
    import json
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / "edition/toc.json").write_text(json.dumps(_PANEL_TOC), encoding="utf-8")


def _panel(body: str) -> str:
    """The contents panel alone. Bounded at both ends: the neighbours row uses
    `class='here'` too."""
    return body.split("id='panel-contents'")[1].split("</aside>")[0]


def _row(panel: str, title: str) -> str:
    """From the last `<li` before a title to the title, which holds that row's marks and
    no enclosing row's."""
    return "<li" + panel.split(title)[0].rsplit("<li", 1)[1]


def test_the_sidebar_ships_its_switch_with_the_contents_shut(server):
    """The switch is an unchecked checkbox the stylesheet reads, so the contents open
    with no script. Nothing may come between the column and the text: the idle rule's
    selector is `#secondary + #primary`."""
    base, root = server
    _toc(root)
    body = get(base + "/page/1-021")
    switch = re.search(r"<input type='checkbox' id='toc-switch'[^>]*>", body)
    assert switch and "checked" not in switch.group(0)
    assert re.search(r"<label for='toc-switch' id='toc-toggle'[^>]*>.*TOC.*</label>",
                     body, re.S)
    assert body.index("id='secondary'") < body.index("id='toc-switch'") \
        < body.index("id='toc-toggle'") < body.index("</aside>")
    assert re.search(r"</aside>\s*<div id='primary'", body)
    assert "<div id='panel-contents'>" in body, "the panel is the stylesheet's to show"
    # Labels for one radio group; neither checked means the column decides for itself.
    for state, fringe in (("side-on", "side-show"), ("side-off", "side-hide")):
        radio = re.search(rf"<input type='radio' name='side' id='{state}'[^>]*>", body)
        assert radio and "checked" not in radio.group(0)
        assert f"<label for='{state}' id='{fringe}'" in body
    assert "id='side-tabs'" not in body
    assert "id='map-pane' hidden" in body and "id='stack'" in body


@pytest.mark.parametrize("url", ["/page/1-021", "/entities", "/atlas"])
def test_the_sheets_bar_is_a_shut_button_in_front_of_the_column(server, url):
    """On a narrow screen the bar is all that shows at first, on a list as on a page. The
    stylesheet hides what follows it while `aria-expanded` says false."""
    base, root = server
    _toc(root)
    body = get(base + url)
    bar = re.search(r"<button [^>]*id='side-bar'[^>]*>", body)
    assert bar and "aria-expanded='false'" in bar.group(0)
    assert "aria-controls='side-col'" in bar.group(0)
    assert body.index("id='secondary'") < bar.start() < body.index("id='side-col'")


def test_the_contents_panel_opens_the_division_holding_this_page(server):
    """Folio 2 opens chapter I."""
    base, root = server
    _toc(root)
    page(root, "1-034", '<pb n="2"/><p>The chapter opens.</p>')
    panel = _panel(get(base + "/page/1-034"))
    assert "toc-d1 here'" in panel and panel.count("<details open>") >= 1
    assert " here'" not in _row(panel, "Introductory"), \
        "the front matter is not where this page is"


def test_a_deeper_division_marks_its_chapter_too(server):
    """Folio 5 is `chI.3a`, three levels down."""
    base, root = server
    _toc(root)
    page(root, "1-030", '<pb n="5"/><p>In the chapter.</p>')
    panel = _panel(get(base + "/page/1-030"))
    for depth in (1, 2, 3):
        assert f"toc-d{depth} here'" in panel, f"depth {depth} unmarked"


def test_both_heads_printed_on_one_page_are_marked(server):
    """The containing chain holds one entry per level, so the entries whose `page_start`
    is this folio are marked alongside it."""
    base, root = server
    _toc(root)
    page(root, "1-032", '<pb n="4"/><p>Two heads open here.</p>')
    panel = _panel(get(base + "/page/1-032"))
    assert panel.count("toc-d2 here'") == 2
    for title in ("Ancient Habitat", "Present Habitat"):
        assert " here'" in _row(panel, title), f"{title} is not marked"


def test_the_division_you_are_in_is_unrolled_whole(server):
    """Not just the path down to the marked row, which would hide its neighbours."""
    base, root = server
    _toc(root)
    page(root, "1-033", '<pb n="4"/><p>Inside chapter I.</p>')
    panel = _panel(get(base + "/page/1-033"))
    # chI and the section carrying the subsection are open; chapter II is shut, a
    # plain row whose section is not carried at all.
    assert panel.count("<details open>") == 2
    assert "The Ai&#39;wan" in panel, "the open division is unrolled whole"
    assert "Appearance" not in panel and "<details>" not in panel


def test_every_division_is_shown_and_nothing_under_a_shut_one(server):
    """The rows inside a shut division are left out for size: ~77 KB on every page."""
    base, root = server
    _toc(root)
    panel = _panel(get(base + "/page/1-021"))
    for title in ("Introductory", "Names and Habitat", "Neighbors"):
        assert title in panel, f"{title} is missing from the outline"
    for title in ("Ancient Habitat", "Present Habitat", "The Ai&#39;wan", "Appearance"):
        assert title not in panel, f"{title} is folded away and still carried"
    # Folio 1 is the front matter, which has nothing under it.
    assert panel.count(" here'") == 1
    assert "<details" not in panel


def test_a_page_whose_folio_nothing_witnesses_marks_nothing(server):
    """It says so, because an unmarked panel alone would not."""
    base, root = server
    _toc(root)
    page(root, "1-031", "<p>No pb, so no folio.</p>")
    panel = _panel(get(base + "/page/1-031"))
    assert " here'" not in panel and "<details open>" not in panel
    assert "Nothing places this leaf in the printed Contents." in panel


def test_an_entity_marks_every_division_it_is_mentioned_in(server):
    """The card shows eight mentions; the panel folds the untruncated list, since an
    unmarked chapter reads as one the entity is absent from."""
    base, root = server
    _toc(root)
    # Eleven pages, folios 1–11: eight of them inside the card's cap and in the
    # front matter and chapter I, three past it and in chapter II.
    for i, folio in enumerate(range(1, 12)):
        page(root, f"1-{100 + i}", f'<pb n="{folio}"/><p>At '
             f'<rs ref="place:markova" resp="#mz">Markova</rs>.</p>')
    body = get(base + "/entity/place/markova")
    panel = _panel(body)
    assert "Neighbors" in panel
    # Every division holds mentions, so every one of them opens and counts.
    for title in ("Introductory", "Names and Habitat", "Neighbors"):
        assert title in panel
    assert panel.count("<details open>") == 3
    # Chapter I runs folios 2–9, eight of the twelve mentions (eleven pages plus the
    # fixture's own 1-021 at folio 1).
    hits = re.findall(r"class='hits' title='(\d+) mention", panel)
    assert hits and sum(int(h) for h in hits) > 8


def test_a_lexicon_card_marks_where_the_form_is_attested(server):
    """A count of pages, not of occurrences: `_attestations` dedupes on `(form, lang)`
    per page."""
    base, root = server
    _toc(root)
    # Folio 4 is chapter I's "Ancient Habitat"; folio 11 is chapter II's "Appearance".
    for ref, folio in (("1-040", 4), ("1-041", 11)):
        page(root, ref, f'<pb n="{folio}"/><p>The form is '
             f'<foreign xml:lang="ckt" resp="#ed">o\u02cara\u02c8w\u01ddʟ\u0323at</foreign>.</p>')
    panel = _panel(get(base + lex("oˊraˈwǝʟ̣at")))
    hits = [int(n) for n in re.findall(r"class='hits' title='(\d+) mention", panel)]
    assert hits, "the form is attested and nothing was marked"
    # Two sections and their two chapters, one page each.
    assert sorted(hits) == [1, 1, 1, 1], hits
    assert " here'" not in panel, "a form has no position, only attestations"


FORM = 'oˊraˈwǝʟ̣at'
_FOREIGN = ('<p>The form is <foreign xml:lang="ckt" resp="#ed">oˊraˈwǝ'
            'ʟ̣at</foreign>.</p>')


def test_a_mention_tree_holds_only_the_rows_with_a_count_and_what_holds_them(server):
    base, root = server
    _toc(root)
    page(root, "1-040", f'<pb n="11"/>{_FOREIGN}')
    panel = _panel(get(base + lex(FORM)))
    assert "Neighbors" in panel and "Appearance" in panel
    for elsewhere in ("Introductory", "Names and Habitat", "Ancient Habitat"):
        assert elsewhere not in panel, elsewhere
    assert "not placed" not in panel, "everything was placed, so nothing is said"


def test_a_mention_tree_counts_what_it_could_not_place(server):
    """A missing row reads as "not in this chapter"."""
    base, root = server
    _toc(root)
    page(root, "1-040", f'<pb n="11"/>{_FOREIGN}')
    page(root, "1-042", _FOREIGN)
    panel = _panel(get(base + lex(FORM)))
    assert "Appearance" in panel
    assert "1 page of 2 not placed in the printed Contents." in panel


def test_a_leaf_keeps_the_whole_outline(server):
    """Only an entry's or a form's panel thins: a page is asking where it is."""
    base, root = server
    _toc(root)
    page(root, "1-040", '<pb n="4"/><p>x</p>')
    panel = _panel(get(base + "/page/1-040"))
    assert "Names and Habitat" in panel and "Neighbors" in panel


def test_a_form_the_corpus_does_not_attest_blames_no_contents(server):
    """The "not placed" sentence needs a page to place. Only a form with an editor's note
    and no attesting page has a card and none."""
    base, root = server
    _toc(root)
    panel = _panel(get(base + note(root, "Uweˊlen")))
    assert "printed Contents" not in panel
    assert " here'" not in panel


def test_a_form_placed_nowhere_says_so(server):
    base, root = server
    _toc(root)
    # Attested, and on a page carrying no `<pb>`, so nothing witnesses its folio.
    page(root, "1-050", '<p>Here is <foreign xml:lang="ckt" '
         'resp="#ed">qoraˈŋy</foreign>.</p>')
    panel = _panel(get(base + lex("qoraˈŋy")))
    assert "No attestation of this form is placed in the printed Contents." in panel


def test_an_entity_with_no_map_still_has_a_sidebar(server):
    """It still has the contents, which say where in the book it is mentioned."""
    base, root = server
    _toc(root)
    entry(root, "person:bogoras", review="mz")
    body = get(base + "/entity/person/bogoras")
    assert "id='secondary'" in body and "id='panel-contents'" in body
    assert "<div id='map-pane' hidden" in body


@pytest.mark.parametrize("path", ["/atlas", "/entities", "/entity/person/bogoras"])
def test_a_reference_view_carries_the_sidebar_fixed_open(server, path):
    """A click on a name there asks for the map or the card, so the column cannot be put
    away."""
    base, root = server
    _toc(root)
    entry(root, "person:bogoras", review="mz")
    body = get(base + path)
    assert "<aside id='secondary' data-fixed>" in body
    assert "id='stack'" in body and "id='map-pane'" in body
    assert "id='side-hide'" not in body and "id='side-show'" not in body
    assert "/static/js/edition.js" in body and "data-atlas=" in body
    assert "atlas?at=" not in body


@pytest.mark.parametrize("kind", ["entity", "lexicon"])
def test_a_card_fragment_is_its_own_path(server, kind):
    """A static host serves by path and drops the query, so `?partial=1` would collide
    with the page itself."""
    base, root = server
    _toc(root)
    entry(root, "person:bogoras", review="mz")
    path = "/entity/person/bogoras" if kind == "entity" else attest(root, "Uweˊlen")
    page = get(base + path)
    assert "<html" in page.lower()
    assert "<html" not in get(base + "/partial" + path).lower()
    sep = "&" if "?" in path else "?"
    assert "<html" in get(base + path + sep + "partial=1").lower()


# --------------------------------------------------- the footnote popup


def test_the_note_popup_runs_after_the_preview(server):
    """The notes place their popup with the preview's `place`."""
    base, _ = server
    assert "/static/js/edition.js" in get(base + "/page/1-021")
    src = (JS / "edition.js").read_text(encoding="utf-8")
    assert src.index("window.CARDS = {get") < src.index("const FOOT = ")


def test_hover_publishes_the_placement_it_shares(server):
    """A note and a preview share the placement, which takes its box as an argument, and
    the grace period."""
    src = _section("the preview")
    assert "window.CARDS = {get, place, GRACE_MS, partialOf}" in src
    assert "function place(a, el)" in src
    assert "window.CARDS.GRACE_MS" in _section("the notes")


def test_the_note_popup_reads_the_foot_and_fetches_nothing(server):
    src = _section("the notes")
    assert "getElementById('foot')" in src
    assert "fetch(" not in src, "the note is in the DOM; nothing is fetched"


def test_the_marker_is_a_switch_and_the_note_carries_the_jump(server):
    """`.noteref` is an `<a href="#note-N">` and jumps where there is no script. With one,
    a click toggles the popup, so the jump is offered at the note's foot."""
    src = _section("the notes")
    assert "ev.preventDefault()" in src
    assert 'class="note-jump"' in src
    # The jump's href is the anchor's own: `tei_html` owns the address.
    assert "a.getAttribute('href')" in src
    # The jump sits within the popup, so the click handler has to test for it first.
    click = src.split("document.addEventListener('click'")[1]
    assert click.index(".note-jump'") < click.index("closest('.notepop')")


def test_the_note_is_one_shape_hovered_or_kept(server):
    """A jump row added on the click alone would make the popup grow under the pointer, so
    `show` takes no "is it kept" flag."""
    src = _section("the notes")
    assert "function show(a) {" in src
    assert "kept" not in src.split("function show(a) {")[1].split("\n  }")[0]


def test_the_jump_row_is_ruled_off_and_sits_left(server):
    """Dashed, because a solid rule reads as part of the note. Left, because the popup is
    `width:max-content` and its right edge moves with every note."""
    css = CSS.read_text(encoding="utf-8")
    row = css.split(".card.notepop .note-jump{")[1].split("}")[0]
    assert "dashed" in row
    assert "text-align" not in row, "the block's own left edge, not an alignment"


def test_the_note_popup_and_the_preview_can_both_be_reached(server):
    """Both hold links of their own. The preview also has to stay open while the pointer
    crosses the gap from its link."""
    css = CSS.read_text(encoding="utf-8")
    for sel in (".card.notepop{", ".card.preview{"):
        assert "pointer-events:none" not in css.split(sel)[1].split("}")[0], sel
    src = _section("the preview")
    assert "GRACE_MS" in src and "box.contains(ev.target)" in src
    # On touch the first tap previews; only a capture on `window` comes before every
    # document-level click handler.
    assert "ev.pointerType === 'touch'" in src
    assert "window.addEventListener('click'" in src and "stopPropagation" in src


def test_the_served_page_holds_what_the_popup_reaches_for(server):
    """The script finds a note by the id its marker's `href` names, not by `li[data-n]`,
    since a chapter's foot holds every leaf's note 1. A selector that a rename killed
    would fail silently."""
    base, root = server
    page(root, "1-060", '<p>x<ref type="note" n="1" resp="#mz">¹</ref></p>'
                        '<note n="1" place="bottom">See Boas.</note>')
    body = get(base + "/page/1-060")
    assert "id='foot'" in body
    assert "data-n='1'" in body and "id='note-1'" in body
    assert 'class="noteref"' in body and 'data-note="1"' in body
    # `tei_html` writes double quotes and `page.html` single ones.
    assert re.search(r"""href=["']#note-1["']""", body)
    assert re.search(r"""href=["']#ref-1["']""", body)

    src = _section("the notes")
    assert "li[id=" in src and "getAttribute('href')" in src
    assert 'a[href^="#ref-"]' in src


def test_a_page_with_no_notes_binds_nothing(server):
    src = _section("the notes")
    head = src.split("addEventListener")[0]
    assert "if (!FOOT) return;" in head


def test_the_entity_panel_is_the_same_content_bare(server):
    base, _ = server
    whole = get(base + "/entity/place/markova")
    bare = get(base + "/partial/entity/place/markova")
    assert "<main" in whole and "<main" not in bare
    assert "Markova" in bare


def test_an_entity_card_says_where_it_is_mentioned(server):
    """A linked mention is one the page carries an `@ref` for; an unlinked one is an alias
    hit nobody has resolved, shown with the prose either side of it."""
    base, root = server
    page(root, "1-030", "<pb n='2'/><p>They wintered at Markova that year.</p>")
    body = get(base + "/entity/place/markova")

    assert "2 time(s), on 2 of the 2 page(s) available'>on 2 page(s):" in body
    assert "1-021" in body and "1-030" in body
    assert "1 linked" in body                     # the 1-021 `<rs>`
    assert "<mark>Markova</mark>" in body         # the 1-030 alias hit
    assert "wintered at" in body                  # the window before it


def test_a_name_two_entries_have_is_on_both_cards_apart_from_their_own_mentions(server):
    base, root = server
    for who in ("person:stepan", "source:his-book"):
        entry(root, who, canonical=who, aliases=[("Krash", False)])
    page(root, "1-030", "<pb n='2'/><p>From <rs ref='disambig:krash' resp='#mz'>Krash</rs> on.</p>")
    for who in ("person/stepan", "source/his-book"):
        body = get(f"{base}/entity/{who}")
        assert "which may mean this or another entry, on 1 page(s):" in body
        assert "<mark>Krash</mark>" in body and "not mentioned" in body
    assert "may mean this" not in get(base + "/entity/place/markova")


def test_a_link_says_what_it_leads_to_and_is_in_the_pages_order(server):
    base, root = server
    entry(root, "person:stepan", canonical="Stepan", aliases=[("Krash", False)],
          gloss="A botanist. He wrote a book.")
    entry(root, "source:his-book", canonical="His Book", aliases=[("Krash", False)],
          gloss="(unwritten)")
    page(root, "1-030", "<pb n='2'/><p><rs ref='person:stepan' resp='#mz'>Stepan</rs> and "
                        "<rs ref='disambig:krash' resp='#mz'>Krash</rs> and "
                        "<rs ref='source:his-book' resp='#llm'>it</rs>.</p>")
    body = get(base + "/page/1-030")
    assert 'title="Stepan: A botanist."' in body
    assert 'title="One of 2: Stepan; His Book"' in body
    assert 'title="His Book: source (proposed, not yet checked)"' in body
    assert "by rule" not in body and not re.search(r"""tabindex=["']?[1-9]""", body)


def test_no_mention_says_how_many_pages_it_looked_at(server):
    """A bare zero may only mean that few pages were available."""
    base, root = server
    entry(root, "person:ghost", aliases=[("Nobody", True)])
    body = get(base + "/entity/person/ghost")
    assert "on none of the 1 page(s) available'>not mentioned" in body


def test_a_linked_mention_is_not_also_counted_unlinked(server):
    """`_unlinked_text` leaves the linked instances out of the alias match."""
    from harness.web import stores

    _, root = server
    got = stores.occurrences(root)["place:markova"]
    assert [r["ref"] for r in got["linked"]] == ["1-021"]
    assert got["unlinked"] == []
    assert got["linked"][0]["rank"] == "edition"


def test_the_mention_list_is_capped_and_says_what_it_left_out(server):
    """A silently truncated list would read as the whole one."""
    from harness.web.edition import MENTIONS

    base, root = server
    for i in range(MENTIONS + 3):
        page(root, f"1-1{i:02}", f"<pb n='{i}'/><p>Past Markova, mile {i}.</p>")
    body = get(base + "/entity/place/markova")

    # `MENTIONS` rows, of which 1-021 sorts first and is the linked one.
    assert body.count("<mark>Markova</mark>") == MENTIONS - 1
    assert f"on {MENTIONS + 4} of the {MENTIONS + 4} page(s)" in body
    assert f"and {4} more page(s)" in body
    assert "harness entity" not in body


def test_several_mentions_on_one_page_are_one_row_with_a_count(server):
    base, root = server
    page(root, "1-030", "<pb n='2'/><p>Markova, and beyond Markova, and "
                        "past Markova again.</p>")
    body = get(base + "/entity/place/markova")

    assert "4 time(s), on 2 of the 2 page(s)" in body
    assert "3 unlinked" in body
    assert body.count("title='scan 1-030'>p. 2</a>") == 1


# ------------------------------------------------- the card's own tree

def _taxa(root: Path) -> dict:
    """A four-level `part-of:` chain with siblings on the bottom two."""
    entry(root, "taxon:animalia", canonical="Animalia")
    entry(root, "taxon:salmonidae", canonical="Salmonidae",
          extra="- part-of: taxon:animalia\n")
    entry(root, "taxon:oncorhynchus", canonical="Oncorhynchus",
          extra="- part-of: taxon:salmonidae\n")
    entry(root, "taxon:thymallus", canonical="Thymallus", review="mz",
          extra="- part-of: taxon:salmonidae\n")
    for sp in ("keta", "nerka"):
        entry(root, f"taxon:oncorhynchus-{sp}", canonical=f"O. {sp}",
              extra="- part-of: taxon:oncorhynchus\n")
    from harness.web import stores
    return stores.load(root)


def test_the_card_tree_is_the_spine_from_the_top_of_the_class_down(tmp_path):
    """Every ancestor, each holding only the child on the path; `taxon:thymallus` is a
    sibling off it."""
    store = _taxa(tmp_path)
    tree = edition_ui.kin_tree("taxon:oncorhynchus", store)

    ids, node = [], tree[0]
    while True:
        ids.append(node["id"])
        if not node["children"]:
            break
        node = node["children"][0]
    assert ids[:3] == ["taxon:animalia", "taxon:salmonidae",
                       "taxon:oncorhynchus"]
    assert "taxon:thymallus" not in str(tree)


def test_the_card_tree_marks_the_entry_and_lists_what_it_holds(tmp_path):
    store = _taxa(tmp_path)
    tree = edition_ui.kin_tree("taxon:oncorhynchus", store)
    subject = tree[0]["children"][0]["children"][0]

    assert subject["selected"] and subject["id"] == "taxon:oncorhynchus"
    assert [k["id"] for k in subject["children"]] == [
        "taxon:oncorhynchus-keta", "taxon:oncorhynchus-nerka"]
    # What an ancestor holds is given as a count.
    assert tree[0]["below"] == 5


def test_the_card_tree_takes_part_of_where_the_atlas_takes_within(tmp_path):
    """`people:naukans` hangs from a village by `within:` and from a people by
    `part-of:`."""
    entry(tmp_path, "people:yupik", canonical="Yupik")
    entry(tmp_path, "place:naukan", canonical="Naukan")
    entry(tmp_path, "people:naukans", canonical="Naukans",
          extra="- within: place:naukan\n- part-of: people:yupik\n")
    from harness.web import stores

    store = stores.load(tmp_path)
    assert edition_ui.kin_tree("people:naukans", store)[0]["id"] == "people:yupik"
    assert [n["id"] for n in edition_ui.kin_tree("place:naukan", store)] == []


def test_a_card_tree_of_one_node_is_not_drawn(tmp_path):
    entry(tmp_path, "person:bogoras", canonical="Bogoras")
    from harness.web import stores

    assert edition_ui.kin_tree("person:bogoras", stores.load(tmp_path)) == []


def test_a_long_child_list_goes_behind_a_fold_that_says_its_size(tmp_path):
    entry(tmp_path, "taxon:aves", canonical="Aves")
    for i in range(edition_ui.KIN_FOLD + 1):
        entry(tmp_path, f"taxon:bird-{i:02}", canonical=f"Bird {i}",
              extra="- part-of: taxon:aves\n")
    from harness.web import stores

    node = edition_ui.kin_tree("taxon:aves", stores.load(tmp_path))[0]
    assert node["children"] == []
    assert len(node["folded"]) == edition_ui.KIN_FOLD + 1
    assert node["summary"] == f"{edition_ui.KIN_FOLD + 1} in it"


def test_the_card_carries_its_tree_and_the_stack_fragment_carries_it_too(tmp_path):
    _taxa(tmp_path)
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    for url in ("/edition/entity/taxon/oncorhynchus",
                "/edition/partial/entity/taxon/oncorhynchus"):
        body = c.get(url).text
        assert "kin-tree" in body
        assert "/edition/entity/taxon/salmonidae" in body
        assert "/edition/entity/taxon/oncorhynchus-keta" in body


def _labels(trail: dict) -> list[str]:
    return [s["label"] for s in trail["steps"]]


def test_a_card_has_one_trail_per_index_and_each_follows_its_own_edge(tmp_path):
    """`people:naukans` is under Yupik in the encyclopedia and Naukan in the atlas."""
    entry(tmp_path, "people:yupik", canonical="Yupik")
    entry(tmp_path, "place:naukan", canonical="Naukan", extra="- geo: 66.0 -169.8\n")
    entry(tmp_path, "people:naukans", canonical="Naukans",
          extra="- within: place:naukan\n- part-of: people:yupik\n")
    from harness.web import stores

    store = stores.load(tmp_path)
    enc, atlas = edition_ui.entity_trails("people:naukans", store, tmp_path)
    assert _labels(enc) == ["Encyclopedia", "people", "Yupik", "Naukans"]
    assert _labels(atlas) == ["Atlas", "place", "Naukan", "Naukans"]
    # The class step goes to that class's heading in the atlas; the entry itself is no
    # link.
    assert atlas["steps"][1]["href"] == "/edition/atlas#place"
    assert atlas["steps"][-1]["href"] == ""
    assert enc["steps"][2]["ref"] == "people:yupik"


def test_there_is_no_atlas_trail_where_the_atlas_does_not_draw_the_entry(tmp_path):
    """The atlas keeps a node only where it is located at every level."""
    entry(tmp_path, "person:bogoras", canonical="Bogoras")
    from harness.web import stores

    trails = edition_ui.entity_trails("person:bogoras", stores.load(tmp_path),
                                      tmp_path)
    assert [t["name"] for t in trails] == ["Encyclopedia"]
    assert _labels(trails[0]) == ["Encyclopedia", "person", "Bogoras"]


def test_the_trail_is_on_the_card_page_and_not_in_the_stack(tmp_path):
    _taxa(tmp_path)
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    body = c.get("/edition/entity/taxon/oncorhynchus").text
    assert "<nav class='crumbs' aria-label='Encyclopedia'>" in body
    assert "href='/edition/entity/taxon'>taxon</a>" in body
    assert "<span aria-current='page'>Oncorhynchus</span>" in body
    assert "crumbs" not in c.get("/edition/partial/entity/taxon/oncorhynchus").text


def test_both_trees_are_drawn_by_one_stylesheet_rule(tmp_path):
    """`ent-tree` is the shape; `map-tree` is only the map's controls."""
    geomap = CSS.parent / "geomap.css"
    css = CSS.read_text(encoding="utf-8")
    assert ".ent-tree li.sel > a.node" in css and ".kin-tree {" in css
    for rule in ("li { padding", "ul ul { border-left", "a.node { color"):
        assert rule not in geomap.read_text(encoding="utf-8")


def test_the_encyclopedia_is_a_tree_over_the_whole_class_vocabulary(server):
    """Including the classes nothing is filed under."""
    base, _ = server
    body = get(base + "/entities")
    for cls in ENTITY_CLASSES:
        if cls == DISAMBIG:
            # Derived from the others' claims, so it holds no entry to count.
            assert f">{cls}</code>" not in body
            continue
        assert f">{cls}</code>" in body, cls
    assert "(1)" in body and "(0)" in body


def test_an_unapproved_entry_stands_in_its_place_and_says_so(server):
    """The filter finds them all by the word."""
    base, root = server
    entry(root, "place:anadyrsk", review="ed", aliases=[("Anadyrsk", True)])
    body = get(base + "/entities")
    assert body.index("place:anadyrsk") < body.index("place:markova")
    assert body.count("<span class='pill'>proposed</span>") == 1 and "awaiting review" in body


def test_the_encyclopedia_nests_a_people_inside_a_people(server):
    base, root = server
    entry(root, "people:chukchi", aliases=[("Chukchi", True)])
    entry(root, "people:maritime-chukchi", extra="- within: people:chukchi\n")
    body = get(base + "/entities")

    parent = body.index("data-ref='people:chukchi'")
    child = body.index("data-ref='people:maritime-chukchi'")
    assert parent < child
    # Nested, not merely adjacent: a `<ul>` opens between the two.
    assert "<ul>" in body[parent:child]


def test_a_parent_in_another_class_does_not_nest(server):
    """Or the rivers would be filed under *place*. Such a child sits at the top of its own
    class."""
    base, root = server
    entry(root, "place:chukotka", aliases=[("Chukotka", True)])
    entry(root, "water:anadyr", extra="- within: place:chukotka\n")
    body = get(base + "/entities")

    water = body.index(">water</code>")
    assert body.index("water:anadyr") > water
    # Not drawn under `place` as well.
    assert body.count("data-ref='water:anadyr'") == 1


def test_ratifying_writes_the_store(server):
    """The click is the human act, so there is no `--commit`."""
    base, root = server
    got = post(base + "/ratify", {"id": "place:markova"})
    # Every page printing the entry's forms is rebuilt. This one has no text to rebuild
    # it from, so it is named and the ratifying stands.
    assert got["ok"] and got["pages"] == ["1-021"]
    assert "- review: ed" in (
        root / "edition" / "entities" / "place" / "markova.md").read_text(encoding="utf-8")


def test_an_entry_is_changed_in_the_form_on_its_card(server):
    base, root = server
    assert "data-entry='edit'" in get(base + "/entity/place/markova")
    form = get(base + "/entity-form/place:markova")
    assert "data-was='Markova'" in form and "<option selected>place</option>" in form
    said = {"id": "place:markova", "cls": "place", "slug": "markovo", "name": "Markovo",
            "spellings": [{"was": "Markova", "form": "Markova", "auto": "yes"}]}
    assert "an entry already" not in (got := post(base + "/entity/save", said)).get("error", "")
    assert got["href"].endswith("/entity/place/markovo")
    text = (root / "edition/entities/place/markovo.md").read_text(encoding="utf-8")
    assert "— Markovo" in text and "- review: ed" in text
    assert post(base + "/entity/delete", {"id": "place:markovo"})["id"] == ""
    assert not (root / "edition/entities/place/markovo.md").exists()


def test_a_write_that_would_break_the_store_is_rolled_back(server):
    base, root = server
    entry(root, "water:markova", aliases=[("Markova", True)])
    got = post(base + "/ratify", {"id": "place:markova"})
    assert "refused" in got.get("error", "")
    assert "- review: mz" in (
        root / "edition" / "entities" / "place" / "markova.md").read_text(encoding="utf-8")


def test_search_finds_the_text_and_the_encyclopedia(server):
    base, _ = server
    got = get(base + "/search?q=Markova")
    assert "in the text" in got and "in the encyclopedia" in got


def test_a_form_with_no_editors_note_still_has_a_card(server):
    base, root = server
    got = get(base + "/partial" + attest(root, "Uweˊlen"))
    assert "Chukchi" in got


def test_every_field_in_a_record_reaches_the_card(tmp_path):
    """A wrong value nothing displays is never noticed. A new field fails here until
    `PROPERTY_FIELDS` renders it or `SHOWN_ELSEWHERE` lists it."""
    from harness import entities
    text = (tmp_path / "x.md")
    text.write_text(
        # `parse` refuses `geo:` beside `area:`, but the record dict carries every key
        # whether or not the file sets it.
        "# place:x — X\n\n- by: ed\n- review: mz\n- since: 1-021\n"
        "- within: place:y\n- area: watershed:anadyr\n"
        "- frame: 160.0 60.0 170.0 70.0\n"
        "- authority: k\n- link: wikidata:Q1\n\n## aliases\n\n"
        "| form | lang | auto | note |\n|---|---|---|---|\n| X | | no | |\n\n"
        "## gloss\n\nx\n", encoding="utf-8")
    rec = entities.parse(text.read_text(encoding="utf-8"))
    covered = set(edition_ui.SHOWN_ELSEWHERE) | set(edition_ui.PROPERTY_FIELDS)
    assert set(rec) <= covered, f"nothing displays {sorted(set(rec) - covered)}"


#: Fields of an `authorities.json` record the card handles by name rather than
#: through `AUTHORITY_FIELDS`, because they are not plain strings.
AUTHORITY_BY_NAME = {
    "key", "cited_as", "printed", "doi", "url", "author_printed", "year_printed",
    "folio",
}


def test_every_field_of_a_transcluded_authority_reaches_the_card():
    """Over the real `edition/authorities.json`, whose rare fields (`year_printed`) a
    fixture would miss."""
    from harness import authorities
    works = authorities.load(PROJECT)
    assert works
    shown = {f for f, _ in edition_ui.AUTHORITY_FIELDS} | AUTHORITY_BY_NAME
    keys = {k for w in works for k in w}
    assert keys <= shown, f"nothing displays {sorted(keys - shown)}"


def test_a_work_only_another_book_lists_is_named_by_its_key(tmp_path):
    """The entries are the workspace's and each list is its book's: Parry's second voyage,
    which *The Koryak* alone cites, stopped the build of *The Chukchee* (2027-01-01)."""
    (tmp_path / "ws").mkdir()
    (tmp_path / "ws" / "workspace.json").write_text('{"title": "W"}')
    for stem, key in (("one", "a1900"), ("two", "b1900")):
        root = write_project(tmp_path / "ws" / stem, stem=stem)
        (root / "edition").mkdir()
        (root / "edition" / "authorities.json").write_text(json.dumps({"authorities": [
            {"key": key, "title": "T", "folio": 3, "ref": "1-003"}]}))
        (root / "edition" / "runs.json").write_text(json.dumps({"runs": [
            {"id": "works", "kind": "authorities", "title": "Works", "refs": ["1-003"],
             "source": "edition/authorities.json"}]}))
    one = tmp_path / "ws" / "one"
    assert edition_ui._authority_rows("b1900", one) == [
        {"kind": "authority", "label": "authority", "id": "b1900", "title": ""}]
    with pytest.raises(KeyError, match="c1900"):
        edition_ui._authority_rows("c1900", one)


def test_a_ranked_url_carries_its_rank_onto_the_card():
    """`doi` and `url` are `{url, provenance}`: a scan a model found must not look like
    one somebody opened."""
    rows = edition_ui._authority_rows("nelson1899", PROJECT)
    ranked = [r for r in rows if r["kind"] == "sourced"]
    assert ranked and all(r["resp"].startswith("#") for r in ranked)
    assert all(r["value"].startswith("http") for r in ranked)


def test_the_printed_block_is_on_the_card_and_the_siglum_with_it():
    """The siglum comes first because it is what a reader arrives holding."""
    rows = edition_ui._authority_rows("maydell1893", PROJECT)
    labels = [r["label"] for r in rows]
    assert "cited as" in labels and "printed" in labels
    assert labels.index("cited as") < labels.index("printed")
    cited = next(r for r in rows if r["label"] == "cited as")
    assert "Maydell, I" in cited["value"] and "Maydell, II" in cited["value"]


def test_the_properties_block_shows_the_geography(tmp_path):
    entry(tmp_path, "place:y", aliases=[("Y", False)])
    p = tmp_path / "edition" / "entities" / "place" / "x.md"
    p.write_text("# place:x — X\n\n- by: ed\n- review: ed\n- since: 1-021\n"
                 "- within: place:y\n- geo: 66.0 170.0\n\n## aliases\n\n"
                 "| form | lang | auto | note |\n|---|---|---|---|\n\n## gloss\n\nx\n",
                 encoding="utf-8")
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    got = c.get("/edition/partial/entity/place/x").text
    assert "within" in got and "66.0000, 170.0000" in got
    # The map button stands in the heading, with the class and the ref `map.js` reads.
    head = got.split("</h4>")[0]
    assert "class='btn mark mapref' data-ref='place:x'" in head
    assert "href='/edition/entity/place/x'" in head and "aria-label='show on the map" in head
    assert "<div class='meta'><code>place:x</code></div>" in got
    # The inverse, on the parent's card.
    assert "contains" in c.get("/edition/partial/entity/place/y").text


def test_a_geo_member_reads_both_ways(tmp_path):
    """A people's `geo:` names its villages and is written on its side only. One row each
    way, however many members."""
    entry(tmp_path, "place:y", aliases=[("Y", False)])
    entry(tmp_path, "place:z", aliases=[("Z", False)])
    p = tmp_path / "edition" / "entities" / "people" / "x.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# people:x — X\n\n- by: ed\n- review: ed\n- since: 1-021\n"
                 "- geo: place:y\n- geo: place:z\n\n## aliases\n\n"
                 "| form | lang | auto | note |\n|---|---|---|---|\n\n## gloss\n\nx\n",
                 encoding="utf-8")
    store = entities.load(tmp_path)
    rows = edition_ui.property_rows(store["people:x"], store, tmp_path)
    located = [r for r in rows if r["label"] == "located"]
    assert len(located) == 1
    assert [e["id"] for e in located[0]["entries"]] == ["place:y", "place:z"]
    back = edition_ui.property_rows(store["place:y"], store, tmp_path)
    assert [r["entries"] for r in back if r["label"] == "location of"] == [
        [{"id": "people:x", "name": "X"}]]


def test_a_lexicon_card_carries_the_imputed_pronunciation(server):
    """Labelled `imputed`: the IPA is a rule table's output, and espeak has no Chukchi
    voice."""
    base, root = server
    path = attest(root, "Uweˊlen")
    got = get(base + "/partial" + path)
    assert "/uːweːleːn/" in got
    assert "imputed" in got
    assert "class='speak'" in got
    # The button names the sound by the form's own address, never by its IPA.
    assert f"data-audio='{base}{path}/speech.wav'" in got


def test_a_partial_imputation_is_withheld_and_names_what_it_could_not_read(server):
    """Shown, it would carry the unread letters between the slashes as if they were
    IPA."""
    base, root = server
    got = get(base + "/partial" + attest(root, "Poša"))
    assert "no rule reaches" in got
    assert "class='ipa'" not in got and "class='speak'" not in got


@pytest.mark.skipif(shutil.which(speech.ESPEAK) is None,
                    reason="espeak-ng is not installed")
def test_a_form_speaks_under_its_own_card(server):
    base, root = server
    r = _client().get(base + attest(root, "Uweˊlen") + "/speech.wav")
    assert r.headers["content-type"] == "audio/wav"
    assert r.content[:4] == b"RIFF"


def test_the_atlas_lists_only_located_roots(server):
    """Otherwise every person and source would be an atlas root."""
    base, root = server
    entry(root, "person:nobody", aliases=[("Nobody", False)])
    got = get(base + "/atlas")
    assert "Nobody" not in got


def test_the_atlas_travels_as_facts_the_store_already_answers(server):
    """The browser composes maps from answers, and never re-runs a rule."""
    import json

    base, root = server
    entry(root, "place:parent", aliases=[("P", False)])
    p = root / "edition" / "entities" / "place" / "kid.md"
    p.write_text("# place:kid — Kid\n\n- by: ed\n- review: ed\n- since: 1-021\n"
                 "- within: place:parent\n- geo: 66.0 170.0\n\n## aliases\n\n"
                 "| form | lang | auto | note |\n|---|---|---|---|\n\n## gloss\n\nx\n",
                 encoding="utf-8")
    ents = json.loads(get(base + "/geo/atlas.json"))["entities"]
    kid, parent = ents["place:kid"], ents["place:parent"]
    assert kid["parent"] == "place:parent" and kid["ancestors"] == ["place:parent"]
    assert parent["children"] == ["place:kid"]
    assert kid["points"] == [[170.0, 66.0]]            # lon first, in the window
    assert parent["own"] == kid["own"]                 # framed by what is beneath
    assert parent["basis"] == {"kind": "framed"}


def test_a_shape_is_addressed_by_its_indexed_file_and_an_unknown_one_is_a_404(server):
    base, _ = server
    with pytest.raises(HTTPError, match="404"):
        get(base + "/geo/shape/watershed/nowhere.json")
    with pytest.raises(HTTPError, match="404"):
        get(base + "/geo/shape/watershed:nowhere.json")


def test_a_form_with_no_imputation_has_no_sound(server):
    """`□□` is a reader's mark for two unread glyphs, which no rule reaches. The second
    address is no form's."""
    base, root = server
    c = _client()
    assert c.get(base + attest(root, "□□") + "/speech.wav").status_code == 404
    assert c.get(base + "/lexicon/x-00000000/speech.wav").status_code == 404


def test_only_a_forms_own_address_opens_its_card(server):
    """A wrong stem, an unknown hash, the bare form, its handle key and `lang:form` are
    all 404s: a card for an arbitrary string would invent a word."""
    base, root = server
    good = attest(root, "Uweˊlen")
    assert "Uwe" in get(base + "/partial" + good)
    h = addresses.form_hash(unicodedata.normalize("NFD", "Uweˊlen"))
    for bad in (f"/lexicon/wrong-{h}", "/lexicon/uwelen-00000000",
                "/lexicon/" + quote(unicodedata.normalize("NFD", "Uweˊlen")),
                "/lexicon/Uwe'len", "/lexicon/ckt%3AUwe%CB%8Alen", "/lexicon/notaform"):
        assert _client().get(base + "/partial" + bad).status_code == 404, bad


def test_the_site_marks_are_served(server):
    base, _ = server
    assert "<svg" in get(base + "/static/wikipedia.svg")


def test_an_arbitrary_static_path_is_refused(server):
    base, _ = server
    with pytest.raises(Exception) as e:
        get(base + "/static/..%2F..%2Fetc%2Fpasswd")
    assert "404" in str(e.value)


# --- the lexicon, which does not wait on collation ----------------------------
#
# A form's sound follows from the notation by rule, whatever its language, so ground
# truth alone is enough for a card. An entry adds only what nothing derives.

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _gt(root: Path, ref: str, lines: list[str]) -> None:
    """A ground-truth page, plus the corpus's own `config/marks.json`, the fold table
    `lookup.index` needs."""
    (root / "config").mkdir(parents=True, exist_ok=True)
    shutil.copy(PROJECT / "config" / "marks.json", root / "config")
    p = root / "gt" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextLine ID="l{i}" HPOS="400" VPOS="{300 + i * 60}" WIDTH="1774" '
        f'HEIGHT="50"><String CONTENT="{unicodedata.normalize("NFD", t)}"/>'
        "</TextLine>" for i, t in enumerate(lines))
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>'
        f'<TextBlock ID="b1">{body}</TextBlock>'
        "</PrintSpace></Page></Layout></alto>", encoding="utf-8")


def test_an_unwritten_unjudged_form_still_renders_a_card(server):
    """No entry, no generated page and no language: the card still carries the lines the
    form was printed on."""
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the", "second settlement"])
    got = get(base + "/partial" + lex("Kuluˊči"))
    assert "class='meta'>Chukchi" not in got
    assert "south of" in got and "1-042" in got


def test_a_tier1_alias_links_to_its_card_only_where_the_lexicon_holds_it(server):
    """A Tier-1 alias no page sets has no card."""
    base, root = server
    entry(root, "people:kavralit", aliases=[("Kavraˊlɪn", True, "ckt"),
                                            ("kavraˊlɪn", True, "ckt")])
    attest(root, "Kavraˊlɪn")
    card = get(base + "/partial/entity/people/kavralit")
    assert f"href='{base}{lex('Kavraˊlɪn')}'" in card
    assert lex("kavraˊlɪn") not in card
    assert "kavraˊlɪn" in unicodedata.normalize("NFC", card) or \
        unicodedata.normalize("NFD", "kavraˊlɪn") in card


def test_the_index_links_the_address_and_the_tooltip_has_the_key(server):
    """The handle key is what an editor types into `reading lookup`; it opens nothing."""
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the"])
    got = get(base + "/lexicon")
    assert f"href='{base}{lex('Kuluˊči')}'" in got
    assert "title='typed Kulu&#39;c^i'" in got
    assert _client().get(base + "/partial/lexicon/Kulu'c^i").status_code == 404


def test_forms_differing_only_in_a_superscript_have_two_addresses(server):
    """`ᵋ` U+1D4B and `ᵉ` U+1D49 are both inventory glyphs. The stem drops both, so only
    the hash tells the two apart."""
    base, root = server
    _gt(root, "1-042", ["the keᵋlin here", "and the keᵉlin there"])
    assert lex("keᵋlin") != lex("keᵉlin")
    one = get(base + "/partial" + lex("keᵋlin"))
    two = get(base + "/partial" + lex("keᵉlin"))
    assert unicodedata.normalize("NFD", "keᵋlin") in one
    assert unicodedata.normalize("NFD", "keᵉlin") in two


def test_forms_differing_only_in_case_have_two_lowercase_addresses(server):
    """`Aiˊwan` and `aiˊwan` are both attested. A case-folding disk cannot hold their keys
    apart, so the addresses share a lowercase stem and differ in the hash."""
    base, root = server
    _gt(root, "1-042", ["the Aiˊwan came", "and the aiˊwan went"])
    up, low = lex("Aiˊwan"), lex("aiˊwan")
    assert up != low and up.lower() == up and low.lower() == low
    assert unicodedata.normalize("NFD", "Aiˊwan") in get(base + "/partial" + up)
    assert unicodedata.normalize("NFD", "aiˊwan") in get(base + "/partial" + low)


def test_the_index_lists_the_unjudged_and_no_language_without_a_word(server):
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the"])
    got = get(base + "/lexicon")
    # The names carry apostrophes, and the page is autoescaped.
    for code, name in langs.LANGS.items():
        if langs.is_tier1(code, native_langs(root)):
            assert escape(name) not in got.split("glossary")[1]
    assert "unassigned" in got.lower()
    assert unicodedata.normalize("NFD", "Kuluˊči") in got


def test_the_lexicon_index_has_the_encyclopedias_column_and_measure(server):
    """A click on a form asks for its card, so the column is always there to take it."""
    base, _ = server
    for route in ("/lexicon", "/entities"):
        got = get(base + route)
        assert "<aside id='secondary' data-fixed>" in got
        assert "<div id='stack'>" in got
        assert "<div id='primary'>" in got


def test_an_editors_note_reaches_the_card(server):
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the"])
    path = note(root, "Kuluˊči", "A bay on the [[place:markova]] side.")
    got = get(base + "/partial" + path)
    assert "A bay on the" in got and ">proposed</span>" in got
    ruled(root, "dictionary", "Kuluˊči | | | | | | A bay.", by="ed")
    got = get(base + "/partial" + path)
    assert "A bay." in got and "proposed" not in got


def test_the_language_tables_reading_reaches_the_card_as_a_models(server):
    """The gloss and description out of `rulings/dictionary`, tagged `#llm`;
    a spelling shows its word's, and each card names the other."""
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the", "Kuluˊčɪ shore"])
    ruled(root, "language", "Kuluˊči | ckt", "Kuluˊčɪ | ckt")
    ruled(root, "dictionary", "Kuluˊči | | bay | a bay on the coast", "Kuluˊčɪ | Kuluˊči | |")
    head = unicodedata.normalize("NFC", get(base + "/partial" + lex("Kuluˊči")))
    assert "“bay” — a bay on the coast" in head and ">#llm</span>" in head
    assert "also spelled" in head
    spelt = unicodedata.normalize("NFC", get(base + "/partial" + lex("Kuluˊčɪ")))
    assert "“bay”" in spelt and "another spelling of" in spelt


def test_a_plural_says_of_which_word_and_what_that_means(server):
    """`#plural` in the table, "plural of X (what X means)" to a reader: no click needed."""
    from harness.web import stores
    base, root = server
    _gt(root, "1-042", ["south of Kuluˊči Bay lies the", "Kuluˊčɪt and Kuluˊčet shore"])
    ruled(root, "language", *(f"{f} | ckt" for f in ("Kuluˊči", "Kuluˊčɪt", "Kuluˊčet")))
    ruled(root, "dictionary", "Kuluˊči | | bay |", "Kuluˊčɪt | Kuluˊči | plural | |",
          "Kuluˊčet | | #plural | the bays |")
    of = lambda f: unicodedata.normalize("NFC", get(base + "/partial" + lex(f)))
    many, one = of("Kuluˊčɪt"), of("Kuluˊči")
    assert "plural of" in many and "(“bay”)" in many and "another spelling" not in many
    assert "plural <a" in one and "also spelled" not in one
    assert "plural: “the bays”" in " ".join(of("Kuluˊčet").split())
    hover = {unicodedata.normalize("NFC", f): unicodedata.normalize("NFC", s)
             for f, s in stores.glosses(root).items()}
    assert hover["Kuluˊčɪt"] == "plural of Kuluˊči (“bay”)"


@pytest.mark.parametrize("gloss, description, says", [
    ("master", "the principal man of a camp", "“master”"),
    ("“spirits” … monster", "on the Pacific side", "“spirits”; “monster”"),
    ("бурый медвѣдь", '"brown bear"; in the tales a woman\'s suitor', "“brown bear”"),
    ("духъ", '"spirit", "ghost"; it kills', "“spirit”, “ghost”"),
    ("", "a man’s name: the hero of a tale", "a man’s name"),
    ("", "a word of taˊn˙ñɪn vaˊɪrg̣ɪn", "")])
def test_what_a_plurals_word_means_is_said_shortly(gloss, description, says):
    """Its own card has the rest."""
    from harness.rulings import Meaning, described, gloss_line
    rows = {"a": Meaning("a", "", gloss, description), "b": Meaning("b", "a", "", "", "plural")}
    assert gloss_line(rows, rows["b"]) == "plural of a" + (f" ({says})" if says else "")
    assert described(description.partition(";")[0]) in gloss_line(rows, rows["a"])


def test_a_form_and_a_phrase_show_their_gloss_on_hover(tmp_path):
    key = unicodedata.normalize("NFD", "Uweˊlen")
    got = tei_html.render(
        page(tmp_path, "1-021", '<pb n="1"/><p><phr resp="#llm"><foreign '
             'xml:lang="ckt" resp="#llm">Uweˊlen</foreign> <foreign xml:lang="ckt" '
             'resp="#llm">Uweˊlen</foreign></phr></p>'),
        glosses={key: "“a village”", f"{key} {key}": "“twice”"})
    assert "Chukchi-language text — “a village”" in unicodedata.normalize("NFC", got["html"])
    assert "a phrase — “twice”" in got["html"]


def test_the_column_does_not_wake_for_a_map_coming_back():
    """The sitting's selection repaints after `load`; read as a place arriving, that would
    reopen a column the reader had put away."""
    src = (JS / "edition.js").read_text(encoding="utf-8")
    assert "window.MAP?.restored" in src
    assert "restored = paint()" in (JS / "map.js").read_text(encoding="utf-8")


def test_a_disambiguation_card_lists_the_claimants(tmp_path):
    """Each with the opening of its gloss to choose by."""
    entry(tmp_path, "people:eskimo", canonical="Eskimo",
          aliases=[("Eskimo", True)], gloss="The umbrella term.\n\nMore.")
    entry(tmp_path, "people:yupik", canonical="Yupik",
          aliases=[("Eskimo", False)], gloss="The Asiatic Eskimo.")
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    bare = c.get("/edition/partial/entity/disambig/eskimo").text
    assert "people:eskimo" in bare and "people:yupik" in bare
    assert "The umbrella term." in bare and "More." not in bare
    whole = c.get("/edition/entity/disambig/eskimo").text
    assert "<main" in whole and "Yupik" in whole
    # The class page lists the cards, each with its members and whether it has an account.
    listed = c.get("/edition/entity/disambig")
    assert listed.status_code == 200
    assert "data-ref='disambig:eskimo'" in listed.text and "no account" in listed.text
    assert "Eskimo, Yupik" in listed.text or "Yupik, Eskimo" in listed.text
    assert "data-ref='disambig:eskimo'" in c.get("/edition/entities").text


def test_a_card_sets_the_editors_account_and_the_senses_in_its_order(tmp_path):
    """`taˊn˙ñɪt` named the Koryak and the rest by extension, so the file lists the Koryak
    first, out of alphabetical order; each member's own card links back to the word."""
    for slug, name in (("americans", "Americans"), ("koryak", "Koryak"),
                       ("russians", "Russians")):
        entry(tmp_path, f"people:{slug}", canonical=name, gloss=f"The {name}.")
    card = tmp_path / "edition" / "entities" / "disambig" / "tannit.md"
    card.parent.mkdir(parents=True)
    card.write_text("# disambig:tannit\n\n- by: ed\n- review: mz\n- title: Tannit\n"
                    "- members: people:koryak people:russians people:americans\n\n"
                    "## forms\n\n| form | lang |\n|---|---|\n| Tannit | ckt |\n"
                    "| таньги | ru |\n| Tannitan | ckt |\n\n"
                    "## gloss\n\nFirst the [[people:koryak]], then others.\n",
                    encoding="utf-8")
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    bare = c.get("/edition/partial/entity/disambig/tannit").text
    assert "First the" in bare and "proposed" in bare
    order = [bare.index(f"data-ref='people:{s}'>") for s in ("koryak", "russians",
                                                              "americans")]
    assert order == sorted(order)
    assert "the usual sense first" in bare
    # And every spelling, under its language.
    assert re.search(r"<th>Chukchi</th><td>Tannit, Tannitan</td>", bare)
    assert re.search(r"<th>Russian</th><td>таньги</td>", bare)
    # The member's own card names the word and points to its card.
    own = c.get("/edition/partial/entity/people/americans").text
    assert "one sense of" in own and "data-ref='disambig:tannit'" in own
    assert "/entity/disambig/tannit'>Tannit</a>" in own
    assert "the word's card" in own
    assert "button data-entry='approve' data-id='disambig:tannit'" in bare
    r = c.post("/edition/ratify", json={"id": "disambig:tannit"}).json()
    assert r == {"ok": True, "pages": [], "said": "account approved"}
    assert "- by: ed\n- review: ed\n" in card.read_text(encoding="utf-8")
    bare = c.get("/edition/partial/entity/disambig/tannit").text
    assert "class='ratify'" not in bare and "pill proposed" not in bare
    # Twice is refused, and so is a card with no account written.
    assert "is approved already" in c.post(
        "/edition/ratify", json={"id": "disambig:tannit"}).json()["error"]
    assert "no account written" in c.post(
        "/edition/ratify", json={"id": "disambig:other"}).json()["error"]


def test_a_disambiguation_nobody_contests_says_so(tmp_path):
    entry(tmp_path, "people:eskimo", aliases=[("Eskimo", True)])
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    c = TestClient(create_app(tmp_path, Sessions(root=tmp_path), editor="edition"))
    assert "No two entries claim" in c.get(
        "/edition/partial/entity/disambig/eskimo").text


def test_a_second_set_of_notes_says_which_it_is(tmp_path):
    """The *Materials*' text 29 is two tales, each with its notes from 1."""
    def note(n, label):
        return (f'<ab type="commentary"><note type="commentary" n="{n}">'
                f'<label>{label}</label> x</note></ab>')
    got = render(tmp_path, note(1, "a) 1 (стр. 1).") + note(2, "2 (стр. 10).")
                 + note(1, "b) 1 (стр. 6)."))["html"]
    assert "a) 1 (line 1)." in got and ">2 (line 10)." in got and "b) 1 (line 6)." in got
    assert got.count('id="c-1"') == 1


def test_two_texts_notes_on_one_leaf_each_keep_their_ids(tmp_path):
    """A leaf may end one text's notes and hold the next one's: a run drops the
    neighbour's, so its own must be there."""
    def notes(n):
        return (f'<p><label type="notes">Примѣчанія къ № {n}.</label></p>'
                '<ab type="commentary"><note type="commentary" n="1">'
                '<label>1 (стр. 1).</label> x</note></ab>')
    assert render(tmp_path, notes(4) + notes(5))["html"].count('id="c-1"') == 2



def test_a_note_below_either_half_of_a_cut_paragraph_is_kept():
    """1-399, 1-403 and 1-431: three of the editor's notes were on no tale's page."""
    from lxml import html as LH

    from harness.web import edition
    a, b = (LH.fragment_fromstring(
        f'<div class="tr"><p class="en">{n} one.</p><div class="inotes"><p>On {n}.</p></div>'
        f'<p class="en">{n} two.</p><p class="src">{n} src.</p></div>') for n in ("A", "B"))
    edition._join_translated(a, b, '<span class="leaf-at">[2]</span>')
    assert [" ".join(k.text_content().split()) for k in a] == [
        "A one.", "On A.", "A two.[2] B one.", "On B.", "B two.", "A src.[2] B src."]


def test_a_commentary_note_the_turn_cut_is_one_note_again():
    """Note 11 runs from 1-083 onto 1-084, the second half with no label and
    `opens-continued`. English joins English and source joins source; a note never joins
    a paragraph."""
    from lxml import html as LH

    from harness.page_names import Name
    from harness.web import edition

    def note(cls, label, en, src):
        return LH.fragment_fromstring(
            f'<div class="commentary{cls}">{label}<span class="tr">'
            f'<span class="en">{en}</span><span class="src">{src}</span></span></div>')

    a = note("", '<span class="c-n">11 (line 49).</span>', "are called", "называются")
    b = note(" opens-continued", "", "the rest, but", "остальные, но")
    assert edition._halves(b) is not None
    edition._join_translated(a, b, '<span class="leaf-at">[2]</span>')
    assert [s.text_content() for s in a.iter("span") if s.get("class") in ("en", "src")] \
        == ["are called[2] the rest, but", "называются[2] остальные, но"]
    leaves = [{"kind": "text", "ref": r, "name": Name("", r, r, ""), "doc": {"ok": True, "html": h}}
              for r, h in (("1-083", '<div class="commentary"><span class="tr">'
                            '<span class="en">x</span><span class="src">y</span></span></div>'),
                           ("1-084", '<div class="tr"><p class="opens-continued en">z</p>'
                            '<p class="opens-continued src">w</p></div>'))]
    assert edition._chapter_body(leaves).count("<div") == 2




def test_a_words_card_links_the_words_its_meaning_names_and_says_its_languages(server):
    base, root = server
    ruled(root, "dictionary", "Kuluˊči | | bay | a bay by Uweˊlen’s spit",
          "Uweˊlen | | black earth |")
    ruled(root, "language", "Kuluˊči | ckt kpy", "Uweˊlen | ckt")
    page(root, "1-022", unicodedata.normalize("NFD", (
        '<p><foreign xml:lang="mul" resp="#llm">Kuluˊči</foreign> and '
        '<foreign xml:lang="ckt" resp="#llm">Uweˊlen</foreign></p>')))
    card = get(base + lex("Kuluˊči").replace("/lexicon/", "/partial/lexicon/"))
    to = unicodedata.normalize("NFD", "Uweˊlen")
    assert re.search(rf"a bay by <a class='tier1 lex'\s+data-key='{to}'\s+href='[^']+'>{to}</a>’s spit",
                     card)
    assert "Chukchi" in card and "Koryak" in card and "several" not in card


def _phrased(root: Path) -> tuple[str, str, str]:
    """A phrase the book sets across a line end, with a row, one of its words known only from
    it; and the same page's other phrase, which the dictionary has no row for."""
    phrase, one, two = (unicodedata.normalize("NFD", f)
                        for f in ("Qoˊrên vaˊɪrg̣ɪn", "Qoˊrên", "vaˊɪrg̣ɪn"))
    _gt(root, "1-022", ["they call it Qoˊrên", "vaˊɪrg̣ɪn in their songs"])
    write_zones(root, "1-022", [("MainZone-P", 280, 480)], x0=300, x1=2300)
    ruled(root, "dictionary", f"{phrase} | | the Reindeer Being |", f"{one} | | reindeer |",
          f"{two} | | | a word of {phrase}")
    ruled(root, "language", f"{phrase} | ckt", f"{one} | ckt", f"{two} | ckt")
    f = '<foreign xml:lang="ckt" resp="#llm">{}</foreign>'.format
    page(root, "1-022", f'<p>call it <phr resp="#llm">{f(one)}\n{f(two)}</phr> in '
                        f'<phr resp="#llm">{f(two)} {f(one)}</phr></p>')
    return phrase, one, two


def test_a_phrase_has_a_card_with_its_meaning_pages_lines_and_words(server):
    base, root = server
    phrase, one, two = _phrased(root)
    card = get(base + "/partial" + lex(phrase))
    assert f"<h4 lang='ckt' class='tier1'>{phrase}</h4>" in card
    assert "“the Reindeer Being”" in card and "Chukchi" in card
    assert "1-022" in card.split("on <a")[1]
    assert f"<span>they call it {one} / {two} in their songs</span>" in card
    for w in (one, two):
        assert f"href='{base}{lex(w)}'>{w}</a>" in card
    assert get(base + lex(phrase)) and get(base + lex(phrase) + "/speech.wav")


def test_a_words_card_leads_to_the_phrase_it_is_in_once(server):
    base, root = server
    phrase, one, two = _phrased(root)
    for w in (one, two):
        card = get(base + "/partial" + lex(w))
        assert card.count(f"href='{base}{lex(phrase)}'") == 1, w
    assert "in the phrase" in get(base + "/partial" + lex(one))


def test_the_index_leads_to_a_phrase_and_does_not_count_it(server):
    base, root = server
    phrase, *_ = _phrased(root)
    got = get(base + "/lexicon")
    assert got.count(f"href='{base}{lex(phrase)}'") == 1
    assert "2 words · 2 forms" in got


def test_a_phrase_the_dictionary_has_no_row_for_has_no_card(server):
    base, root = server
    _phrase, one, two = _phrased(root)
    assert _client().get(base + lex(f"{two} {one}")).status_code == 404


def test_a_phrase_with_another_forms_hash_is_refused(server, monkeypatch):
    from harness.web import stores
    _base, root = server
    phrase, one, _two = _phrased(root)
    was = addresses.form_hash
    monkeypatch.setattr(addresses, "form_hash", lambda f: was(one if f == phrase else f))
    with pytest.raises(stores.AddressCollision):
        stores.lexicon_addresses(root)


def test_a_site_with_a_mark_is_a_button_and_the_rest_are_lines():
    got = edition_ui.link_button("wikidata:Q10443")
    assert "href='https://www.wikidata.org/wiki/Q10443'" in got and "aria-label='Wikidata'" in got
    assert "/site/wikidata.svg" in got and 'target="_blank"' in got.replace("'", '"')
    assert edition_ui.link_button("geonames:12") == edition_ui.link_button("doi:1/x") == ""


def test_the_pinned_map_is_headed_map_and_asks_for_no_cards(server):
    """Painting it once fetched a card for everything near what was on it, and the card a
    reader clicked waited behind them."""
    base, _ = server
    body = get(base + "/page/1-021")
    assert "<div class='map-head'><h4>Map</h4>" in body
    assert "CARDS" not in (JS / "map.js").read_text(encoding="utf-8")
