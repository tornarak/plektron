"""Structure patches: a `MainZone-Other` band's table, list, verse or dialogue,
from `tei/patches/`, with the generator's own text laid into it.

A patch says where the band's text breaks and nothing else. Its characters must
be the band's, whitespace aside, and nothing the generator marked may be cut in
two; either failure refuses the splice and the band asks again. The elements it
sets carry its rank and name its file, and `validate` re-derives both.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from harness import generate as gen
from harness import rulings
from harness.patch import Refused, plain, report, splice
from harness.tests.test_generate import LINE_H, lines_at, stores

TEI = rulings.TEI_NS
SPEECH = ["Mother. What are you doing?", "Raven. I am digging a hole."]
BLOCKS = [("MainZone-P", lines_at(["The dialogue runs thus."])),
          ("MainZone-Other", lines_at(SPEECH, 200 + LINE_H))]
DIALOGUE = ("<sp><speaker>Mother.</speaker> <p>What are you doing?</p></sp>"
            "<sp><speaker>Raven.</speaker> <p>I am digging a hole.</p></sp>")


def _patch(body: str, status: str = "proposed", by: str = "model:x") -> rulings.Patch:
    top = etree.fromstring(f'<patch xmlns="{TEI}">{body}</patch>')
    return rulings.Patch(status, by, "s", "", tuple(top), "patches/mz_1.xml")


def _file(tmp_path: Path, a: dict, body: str, *, status="proposed",
          by="model:x", name: str | None = None, root_tag="patch") -> Path:
    d = rulings.patch_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name or a['first']}.xml"
    p.write_text(f'<{root_tag} xmlns="{TEI}" ref="{a["ref"]}" first="{a["first"]}" '
                 f'last="{a["last"]}" seen="{a["seen"]}" status="{status}" '
                 f'by="{by}">{body}</{root_tag}>', encoding="utf-8")
    return p


def _asked(tmp_path: Path) -> dict:
    stores(tmp_path, "1-021", BLOCKS)
    (got,), *_ = rulings.pending(tmp_path, ["1-021"])
    return got


# --- the splice --------------------------------------------------------------

INNER = ('1. <foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Teñ-uweˊlᴇ</seg>'
         '</foreign> (“quite black”).\n2. <rs ref="taxon:x" resp="#mz">white fox'
         '</rs> (“gray”).')


def test_the_generators_markup_lands_in_the_patchs_structure():
    out = splice(_patch("<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>"
                        "<item>2. white fox (“gray”).</item></list>"), INNER)
    assert out.strip().startswith('<list resp="#llm" source="patches/mz_1.xml">')
    assert ('<item>1. <foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">'
            'Teñ-uweˊlᴇ</seg></foreign> (“quite black”).</item>') in out
    assert '<item>2. <rs ref="taxon:x" resp="#mz">white fox</rs> (“gray”).</item>' in out


def test_whitespace_is_the_patchs_and_a_break_may_fall_without_one():
    """Inside a cell the generator's line breaks stand; between cells, the patch's own
    spacing."""
    out = splice(_patch("<list>\n  <item>1.   Teñ-uweˊlᴇ\n(“quite black”).</item>\n"
                        "  <item>2.</item><item>white fox (“gray”).</item>\n</list>"),
                 INNER)
    assert "<item>2.</item><item><rs" in out
    assert "\n  <item>1. <foreign" in out


def test_a_patch_that_changes_a_character_is_refused():
    with pytest.raises(Refused, match="not the band's"):
        splice(_patch("<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>"
                      "<item>2. white fox (“grey”).</item></list>"), INNER)


@pytest.mark.parametrize("body", [
    "<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item></list>",   # drops a word
    "<list><item>2. white fox (“gray”).</item>"                   # reorders
    "<item>1. Teñ-uweˊlᴇ (“quite black”).</item></list>",
])
def test_a_patch_cannot_drop_or_reorder_text(body):
    with pytest.raises(Refused):
        splice(_patch(body), INNER)


TABLE = ("<table><row><cell>Umiˊrit</cell><cell>Son-in-law’s father.</cell></row>"
         "<row><cell>Ñeumiˊrit (“woman”)</cell><cell>Son-in-law’s mother.</cell></row></table>")
BAND = "Umiˊrit Son-in-law’s father.\nÑeumiˊrit (“woman”) Son-in-law’s mother."


@pytest.mark.parametrize("old,new,cells", [
    ("Umiˊrit Son", "Umiˊret Son", ["Umiˊret", "Son-in-law’s father."]),       # inside a cell
    ("father.", "father", ["Umiˊrit", "Son-in-law’s father"]),                 # off its end
    ("Umiˊrit Son", "Umiˊrit, Son", ["Umiˊrit,", "Son-in-law’s father."]),     # onto its end
    ("Umiˊrit Son", "Umiˊrit “Son", ["Umiˊrit", "“Son-in-law’s father."]),     # onto a start
    ("father.", "father,", ["Umiˊrit", "Son-in-law’s father,"]),
])
def test_a_correction_inside_a_cell_keeps_the_layout(old, new, cells):
    now = BAND.replace(old, new, 1)
    assert now != BAND
    out = splice(_patch(TABLE), now, follow=True)
    assert "<row>" + "".join(f"<cell>{c}</cell>" for c in cells) + "</row>" in out
    assert "<cell>Son-in-law’s mother.</cell>" in out
    with pytest.raises(Refused):
        splice(_patch(TABLE), now)


@pytest.mark.parametrize("now", [
    BAND.replace("Umiˊrit Son", "Umiˊrit x Son", 1),            # a word of either cell
    BAND.replace("Umiˊrit Son", "UmiˊritxSon", 1),
    BAND.replace("rit Son-in-law’s father", "father", 1),       # over a boundary
    BAND.replace(" Son-in-law’s father.", "", 1),               # a cell emptied
    "Another band altogether, of about as many words as the first.",
])
def test_a_correction_no_one_cell_holds_is_refused(now):
    with pytest.raises(Refused, match="not the band's"):
        splice(_patch(TABLE), now, follow=True)


def test_a_link_cut_in_two_by_a_cell_is_refused():
    with pytest.raises(Refused, match="<rs> 'white fox' runs across"):
        splice(_patch("<table><row><cell>1. Teñ-uweˊlᴇ (“quite black”). 2. white</cell>"
                      "<cell>fox (“gray”).</cell></row></table>"), INNER)


def test_a_precomposed_patch_still_matches_the_decomposed_band():
    """Compared as NFD; the page keeps the generator's characters."""
    nfc = "<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>" \
          "<item>2. white fox (“gray”).</item></list>"
    import unicodedata
    out = splice(_patch(unicodedata.normalize("NFC", nfc)), INNER)
    assert "Teñ-uweˊlᴇ" in out


def test_plain_is_the_text_a_draft_starts_from():
    assert plain(INNER) == "1. Teñ-uweˊlᴇ (“quite black”).\n2. white fox (“gray”)."


# --- the store -----------------------------------------------------------------

@pytest.mark.parametrize("kw,body,why", [
    ({"root_tag": "ruling"}, DIALOGUE, "the root is <patch>"),
    ({"status": "maybe"}, DIALOGUE, "status"),
    ({"by": "ed"}, DIALOGUE, "a human's act"),
    ({"by": "someone"}, DIALOGUE, "`ed`, or `model:NAME`"),
    ({"name": "mz_elsewhere"}, DIALOGUE, "named for its band's first line"),
    ({}, "<p>Mother. What are you doing? Raven. I am digging a hole.</p>",
     "a rulings/band row"),
    ({}, "<sp><speaker>Mother.</speaker> <p>What <foreign>are</foreign></p></sp>",
     "is not a patch's"),
    ({}, '<sp resp="#gt"><speaker>Mother.</speaker></sp>', "a patch writes only"),
    ({}, f"stray {DIALOGUE}", "would be lost"),
    ({}, '<sp xml:id="a"><speaker>Mother.</speaker></sp>', "a <seg>'s alone"),
    ({}, '<lg><l><seg xml:id="a">Mother.</seg> <seg corresp="#b">x</seg></l></lg>',
     "names no xml:id"),
    ({}, '<lg><l><seg xml:id="a">Mother.</seg></l></lg>', "nothing in the patch points"),
    ({}, '<lg><l><seg xml:id="w.1">M</seg> <seg corresp="#w.1">x</seg></l></lg>',
     "a plain local name"),
    ({}, '<lg><l><seg xml:id="a">M</seg> <seg corresp="a">x</seg></l></lg>',
     "a pointer is #id"),
])
def test_a_malformed_patch_raises(tmp_path, kw, body, why):
    a = {"ref": "1-021", "first": "mz_1", "last": "mz_2", "seen": "s"}
    _file(tmp_path, a, body, **kw)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.patches(tmp_path)


# --- the generator, and what it reports ---------------------------------------------

def test_a_patched_band_is_its_structure_at_the_patchs_rank(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE)
    doc, rep = gen.build("1-021", tmp_path)
    src = f'source="patches/{a["first"]}.xml"'
    assert f'<sp resp="#llm" {src}><speaker>Mother.</speaker>' in doc
    assert "unresolved zone" not in doc
    assert rep["patches"] == 1 and rep["unresolved"] == 0
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["summary"]["patch"] == "1/1 live" and not r["dead"]


def test_a_refused_patch_leaves_the_band_asking_and_says_why(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE.replace("What are you doing?</p></sp><sp><speaker>Raven.",
                                       "What?</p></sp><sp><speaker>Bear."))
    doc, rep = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc and "patch refused" in doc
    assert rep["patches_refused"] == 1
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["cost"]) for d in r["dead"]] == [("patch", "report")]
    assert "not the band's" in r["dead"][0]["why"]


def test_a_line_corrected_since_keeps_its_layout(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE.replace("hole", "hule"))
    doc, rep = gen.build("1-021", tmp_path)
    assert "<p>I am digging a hole.</p>" in doc and rep["patches_refused"] == 0


def test_a_recut_band_reaches_no_patch(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a | {"last": a["first"]}, DIALOGUE)
    doc, _ = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert "no MainZone-Other band runs" in d["why"]


def test_a_draft_is_checked_and_installed_only_when_it_passes(tmp_path):
    a = _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    assert draft.exists() and row["check"].startswith("malformed: ")  # bare skeleton
    text = draft.read_text(encoding="utf-8")
    assert "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>" in text
    draft.write_text(text.replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE),
        encoding="utf-8")
    (row,) = report(tmp_path, ["1-021"], commit=True)
    assert row["state"] == "installed" and not draft.exists()
    assert (rulings.patch_dir(tmp_path) / f"{a['first']}.xml").exists()
    (row,) = report(tmp_path, ["1-021"])
    assert row["state"] == "spliced"


def _move_under(draft: Path) -> None:
    """Give the draft a `seen` that is not its band's, as if the band had moved."""
    text = draft.read_text(encoding="utf-8")
    old = text.split('seen="', 1)[1].split('"', 1)[0]
    draft.write_text(text.replace(f'seen="{old}"', 'seen="0000000000"'),
                     encoding="utf-8")


def test_a_bare_skeleton_the_band_moved_under_is_drafted_again(tmp_path):
    a = _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    _move_under(draft)
    (row,) = report(tmp_path, ["1-021"])
    assert row["check"].startswith("stale: ")     # said, even without by
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    assert f'seen="{a["seen"]}"' in draft.read_text(encoding="utf-8")
    assert row["check"].startswith("malformed: ")  # a fresh bare skeleton


def test_an_edited_draft_the_band_moved_under_is_kept_and_not_installed(tmp_path):
    _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    draft.write_text(draft.read_text(encoding="utf-8").replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE),
        encoding="utf-8")
    _move_under(draft)
    (row,) = report(tmp_path, ["1-021"], by="model:x", commit=True)
    assert row["state"] == "none" and row["check"].startswith("stale: ")
    assert "<sp>" in draft.read_text(encoding="utf-8")


def test_a_models_draft_cannot_enter_ratified(tmp_path):
    _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    draft.write_text(draft.read_text(encoding="utf-8").replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE
    ).replace('status="proposed"', 'status="ratified"'), encoding="utf-8")
    (row,) = report(tmp_path, ["1-021"], commit=True)
    assert row["state"] == "none" and "enters at proposed" in row["check"]


# --- validate ------------------------------------------------------------------------

def _patch_errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    return [e for e in errs if "patch" in e]


def test_a_patchs_rank_re_derives_from_its_file(tmp_path):
    a = _asked(tmp_path)
    p = _file(tmp_path, a, DIALOGUE, status="ratified", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert 'resp="#gt"' in doc and not _patch_errors(tmp_path, doc)
    p.write_text(p.read_text(encoding="utf-8").replace(
        'status="ratified" by="ed"', 'status="proposed" by="model:x"'), encoding="utf-8")
    assert any("does not re-derive" in e for e in _patch_errors(tmp_path, doc))


def test_structure_no_patch_set_is_refused(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE)
    doc, _ = gen.build("1-021", tmp_path)
    forged = doc.replace(f' resp="#llm" source="patches/{a["first"]}.xml"', "")
    assert any("structure no patch set" in e for e in _patch_errors(tmp_path, forged))


# --- an interlinear text -------------------------------------------------------------

GLOSSED = ["Woman, mother, grandmother.", "Wife, mamma, old", "one."]
INTERLINEAR = ('<lg type="interlinear">'
               '<l><seg xml:id="a">Woman,</seg> <seg xml:id="b">mother,</seg> '
               '<seg xml:id="c">grandmother.</seg></l>'
               '<l><seg corresp="#a">Wife,</seg> <seg corresp="#b">mamma,</seg> '
               '<seg corresp="#c">old</seg></l>'
               '<l><seg corresp="#c">one.</seg></l></lg>')


def test_an_interlinear_gloss_points_at_its_word_and_the_page_mints_the_ids(tmp_path):
    """`3-135` prints each gloss under its word, and a gloss may run to a second line.
    The patch pairs them with `@corresp` at its own local ids. The page's ids are
    positional among every `<seg>` on it, so the generator mints them."""
    from harness import tei_html
    from harness.validate import validate

    blocks = [("MainZone-P", lines_at(["The charm runs thus."])),
              ("MainZone-Other", lines_at(GLOSSED, 200 + LINE_H))]
    stores(tmp_path, "1-021", blocks)
    (a,), *_ = rulings.pending(tmp_path, ["1-021"])
    _file(tmp_path, a, INTERLINEAR)
    doc, rep = gen.build("1-021", tmp_path)
    assert rep["patches"] == 1
    assert 'xml:id="seg-1-021-1"' in doc and 'corresp="#seg-1-021-3"' in doc
    assert "mz_" not in doc.split("<lg", 1)[1].split("</lg>")[0].replace(
        f'source="patches/{a["first"]}.xml"', "")

    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    assert not [e for e in errs if "xml:id" in e or "@corresp" in e]

    html = tei_html.render(out)["html"]
    cols = html.split('<span class="il-col">')[1:]
    assert len(cols) == 3
    assert '<span class="il-src">grandmother.</span>' in cols[2]
    assert cols[2].count('class="il-gloss"') == 2       # old / one., both under it


def test_text_outside_a_seg_renders_the_lines_and_loses_only_the_alignment():
    from harness.tei_html import _interlinear
    lg = etree.fromstring(f'<lg xmlns="{TEI}" type="interlinear"><l><seg xml:id="a">'
                          f'x</seg> and</l><l><seg corresp="#a">y</seg></l></lg>')
    assert _interlinear(lg) is None


def test_an_editors_note_on_a_line_of_an_interlinear_text_is_set_below_it(tmp_path):
    """No line is set there as one, so its note was filed and never shown. `eskimo-1-049`."""
    from harness import tei_html, translation
    from harness.editorial import Note
    p = tmp_path / "tei" / "eskimo-1-049.xml"
    p.parent.mkdir(parents=True)
    p.write_text(f'<TEI xmlns="{TEI}"><teiHeader/><text xml:lang="en"><body><pb n="6"/>'
                 '<lg type="interlinear"><l><seg xml:id="a">xwa</seg></l>'
                 '<l><seg corresp="#a">now</seg></l></lg></body></text></TEI>', encoding="utf-8")
    src = translation.key(translation.blocks(p)[0])
    html = tei_html.render(p, notes={src: [Note(src, "xwa", "ratified", "ed", "a slip")]})["html"]
    assert html.index('class="lg interlinear"') < html.index("a slip")


def test_a_closer_sets_the_signature_and_the_date_with_their_english(tmp_path):
    """`<signed>` and `<dateline>` are each a translation unit with the digest the line
    had as a paragraph, so English made before the patch still matches. `1-016`."""
    from harness import tei_html, translation
    out = splice(_patch("<closer><signed>A. B.</signed><dateline>May 1900.</dateline>"
                        "</closer>"), "A. B.\nMay 1900.")
    assert out.strip().startswith('<closer resp="#llm" source="patches/mz_1.xml">')
    p = tmp_path / "tei" / "chukchi-1-016.xml"
    p.parent.mkdir(parents=True)
    p.write_text(f'<TEI xmlns="{TEI}"><teiHeader/><text xml:lang="ru"><body>'
                 f'<pb n="6"/><p>Text.</p>{out}</body></text></TEI>', encoding="utf-8")
    assert [translation.source_text(b) for b in translation.blocks(p)] == [
        "Text.", "A. B.", "May 1900."]
    en = {translation.digest("A. B."): "Ay Bee.", translation.digest("May 1900."): "May."}
    html = tei_html.render(p, flags=False, translations=en)["html"]
    assert '<div class="closer"><div class="signed"><div class="tr">' in html
    assert '<div class="dateline"><div class="tr"><p class="en" lang="en">May.</p>' in html


# --- a footnote, and a caption ---------------------------------------------------

NOTED = [("MainZone-P", lines_at(["A word.¹"])),
         ("MarginTextZone-Notes", lines_at(
             ["¹ The greetings are: —", "Mei — Wui!", "Then they enter."], 245))]


def _note(tmp_path: Path) -> dict:
    stores(tmp_path, "1-021", NOTED)
    used, _ = rulings._consult(tmp_path, ["1-021"], None)
    ((ref, first, last), (inner, seen)), = used.small.items()
    assert inner.startswith("The greetings")
    return {"ref": ref, "first": first, "last": last, "seen": seen}


def test_a_footnote_takes_a_patch(tmp_path):
    a = _note(tmp_path)
    assert rulings.dead(tmp_path, ["1-021"])["summary"]["patch"] == "0/0 live"
    _file(tmp_path, a, "<p>The greetings are: —</p><list><item>Mei — Wui!</item></list>"
                       "<p>Then they enter.</p>")
    doc, rep = gen.build("1-021", tmp_path)
    note = etree.fromstring(doc.encode()).find(f".//{{{TEI}}}note")
    assert note.get("n") == "1"
    assert [etree.QName(k).localname for k in note] == ["p", "list", "p"]
    assert rep["patches"] == 1 and rep["notes_anchored"] == 1
    assert rulings.dead(tmp_path, ["1-021"])["summary"]["patch"] == "1/1 live"


def test_a_footnote_of_two_paragraphs_is_a_patch_of_nothing_else(tmp_path):
    a = _note(tmp_path)
    _file(tmp_path, a, "<p>The greetings are: — Mei — Wui!</p><p>Then they enter.</p>")
    assert gen.build("1-021", tmp_path)[1]["patches"] == 1


def test_a_refused_patch_leaves_the_footnote_whole(tmp_path):
    a = _note(tmp_path)
    _file(tmp_path, a, "<p>The greetings are: —</p><p>Then they leave.</p>")
    doc, rep = gen.build("1-021", tmp_path)
    assert "patch refused" in doc and "Then they enter.</note>" in doc
    assert rep["patches_refused"] == 1


def test_a_footnote_is_drafted_only_where_it_is_asked_for(tmp_path):
    a = _note(tmp_path)
    assert report(tmp_path, ["1-021"], by="ed") == []
    (row,) = report(tmp_path, ["1-021"], by="ed", at=(a["first"],))
    assert row["draft"].endswith(f"{a['first']}.xml")
    assert report(tmp_path, ["1-021"])[0]["first"] == a["first"], "and then listed"
    with pytest.raises(ValueError, match="no note of these pages"):
        report(tmp_path, ["1-021"], at=("mz_9",))


def test_a_captions_paragraph_stands_bare():
    out = splice(_patch("<p>Fig. 1. Winds.</p><list><item>a (north).</item></list>"),
                 "Fig. 1. Winds. a (north).", flat=True)
    assert out.split("\n")[0].strip() == "Fig. 1. Winds." and "<list resp=" in out


def test_a_phrase_gives_way_to_an_interlinear_gloss():
    out = splice(_patch('<lg><l><seg>tan</seg> <seg>eˊmi</seg></l></lg>'),
                 '<phr xml:lang="ckt" resp="#llm"><foreign>tan</foreign> eˊmi</phr>')
    assert "<phr" not in out and "<seg><foreign>tan</foreign></seg> <seg>eˊmi</seg>" in out


def test_the_view_says_a_model_divided_the_footnote(tmp_path):
    from harness import tei_html
    a = _note(tmp_path)
    body = "<p>The greetings are: — Mei — Wui!</p><p>Then they enter.</p>"
    for status, by in (("proposed", "model:x"), ("ratified", "ed")):
        _file(tmp_path, a, body, status=status, by=by)
        doc = gen.build("1-021", tmp_path)[0]
        p = tmp_path / "tei" / "chukchi-1-021.xml"
        p.parent.mkdir(exist_ok=True)
        p.write_text(doc, encoding="utf-8")
        (note,) = tei_html.render(p)["notes"]
        assert ("proposed-band" in note["html"]) == (status == "proposed")
        assert note["html"].count("<p") == 2
