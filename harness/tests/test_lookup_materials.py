"""`lexicon lookup` over a 1900 *Materials*-shaped text: Cyrillic keys, the stem
boundary, and the reading pass's `native` list as a selector."""
from __future__ import annotations

import json
import shutil
import unicodedata
from pathlib import Path

import pytest

from harness import marks
from harness.detectors import native_unmatched
from harness.lookup import index, resolve, search

REPO = Path(__file__).resolve().parents[2]
JESUP = REPO / "jesup"
MATERIALS = JESUP / "bogoras-materials"
ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
REF = "1-022"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _alto(lines: list[str]) -> str:
    body = "".join(
        f'<TextLine ID="l{i}" HPOS="700" VPOS="{600 + i * 80}" WIDTH="1400" '
        f'HEIGHT="60" BASELINE="700 {655 + i * 80} 2100 {655 + i * 80}">'
        f'<Shape><Polygon POINTS="700 {600 + i * 80} 2100 {660 + i * 80}"/></Shape>'
        f'<String CONTENT="{t}" HPOS="700" VPOS="{600 + i * 80}" WIDTH="1400" '
        f'HEIGHT="60"/></TextLine>' for i, t in enumerate(lines))
    return (f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
            f'<PrintSpace HPOS="400" VPOS="400" WIDTH="2000" HEIGHT="3000">'
            f'<TextBlock ID="r1">{body}</TextBlock></PrintSpace></Page></Layout></alto>')


LINES = [nfd("сказалъ Ајӈан̀ва́т’омъ, что"),
         nfd("а терк-арм-ора́wеðат пришли"),
         nfd("простая строка безъ формъ")]
NATIVE = {"0": nfd("Ајӈан̀ва́т’омъ"), "1": nfd("терк-арм-ора́wеðат")}


@pytest.fixture
def text(tmp_path):
    """A workspace holding the real Jesup config, and a text holding the real
    *Materials* config with one restored page and its reading."""
    ws = tmp_path / "ws"
    (ws / "config").mkdir(parents=True)
    shutil.copy(JESUP / "workspace.json", ws / "workspace.json")
    for name in ("keying.json", "handle.json", "keyboard.json"):
        shutil.copy(JESUP / "config" / name, ws / "config" / name)
    root = ws / "mat"
    (root / "config").mkdir(parents=True)
    pj = json.loads((MATERIALS / "project.json").read_text(encoding="utf-8"))
    (root / "project.json").write_text(json.dumps(
        {k: pj[k] for k in ("stem", "lang", "prose_stands", "parts")}))
    for name in ("keying.json", "handle.json", "marks.json"):
        shutil.copy(MATERIALS / "config" / name, root / "config" / name)
    gt = root / "gt" / "ocr"
    gt.mkdir(parents=True)
    (gt / f"chukchi-materials-{REF}.xml").write_text(_alto(LINES), encoding="utf-8")
    rv = root / "review" / REF
    rv.mkdir(parents=True)
    (rv / "proposal.json").write_text(json.dumps({"ref": REF, "lines": {
        str(i): {"text": t, **({"native": NATIVE[str(i)]} if str(i) in NATIVE else {})}
        for i, t in enumerate(LINES)}}, ensure_ascii=False), encoding="utf-8")
    return root


def _forms(root):
    idx = index(root)
    return {f["form"]: f["key"] for b in idx["buckets"].values()
            for f in b["forms"].values()}, idx


def test_an_inflected_form_is_indexed_as_its_stem(text):
    forms, _ = _forms(text)
    assert nfd("Ајӈан̀ва́т") in forms
    assert not any("’" in f for f in forms)


def test_an_unmarked_native_form_is_indexed_through_the_reading(text):
    """No glyph test can see a native form spelled in Russian letters; the
    reading's `native` list can."""
    forms, _ = _forms(text)
    assert nfd("терк-арм-ора́wеðат") in forms
    assert nfd("простая") not in forms


def test_a_key_resolves_to_the_exact_ratified_glyphs(text):
    t = marks.handle_table(text)
    key = marks.handle_key(nfd("Ајӈан̀ва́т"), t)
    assert key == "Ajn_1an.va't"
    assert resolve(key, text)[0] == nfd("Ајӈан̀ва́т")


def test_a_key_may_raise_a_cyrillic_forms_case(text):
    """`{T…}` asks for the capital of a form attested lowercase; the injective
    table's case pairs make the Cyrillic capital the same letter."""
    from harness.lookup import expand
    t = marks.handle_table(text)
    key = marks.handle_key(nfd("терк-арм-ора́wеðат"), t)
    out, refused = expand("{" + key[0].upper() + key[1:] + "}", text)
    assert (out, refused) == (nfd("Терк-арм-ора́wеðат"), [])


def test_a_cyrillic_query_reaches_the_form(text):
    rows = search([nfd("Ајӈан")], text)["matches"]
    assert [r["form"] for r in rows] == [nfd("Ајӈан̀ва́т")]


def test_a_listed_form_the_editor_corrected_is_reported_not_indexed(text):
    p = text / "review" / REF / "proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["lines"]["1"]["native"] = nfd("терк-арм-орáwеðат")   # a different accent
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert [u["form"] for u in native_unmatched(text)] == [nfd("терк-арм-орáwеðат")]
    assert search(["terk"], text)["native_unmatched"] == 1


def test_a_ratified_form_is_seen_and_a_slip_is_near(text):
    from harness.lookup import standing_of
    assert standing_of(nfd("Ајӈан̀ва́т’а"), text)["status"] == "seen"
    near = standing_of(nfd("Ајнанват"), text)        # hook and accents lost
    assert near["status"] == "near"
    assert [n["form"] for n in near["near"]] == [nfd("Ајӈан̀ва́т")]
    assert standing_of(nfd("Шамонъ"), text)["status"] == "new"


def test_proposal_check_warns_on_a_near_miss_and_a_listed_form_not_in_text(text):
    """A second page lists a hand-keyed slip of a ratified form, and a form its
    text does not set; both are advisories, and the ratified spelling is silent."""
    from harness.proposal_check import check
    rv = text / "review" / "1-023"
    rv.mkdir(parents=True)
    p = rv / "proposal.json"
    p.write_text(json.dumps({"ref": "1-023", "lines": {
        "0": {"text": nfd("и Ајнанват ушелъ"), "native": nfd("Ајнанват")},
        "1": {"text": nfd("про Ајӈан̀ва́т’а"), "native": nfd("Ајӈан̀ва́т’а")},
        "2": {"text": nfd("ничего"), "native": nfd("Ӄора")}}},
        ensure_ascii=False), encoding="utf-8")
    got = {(i["line"], i["issue"]) for i in check(p, "1-023", text)}
    assert ("0", "native form differs from a ratified spelling") in got
    assert ("2", "native form not in the line's text") in got
    assert not any(line == "1" and "native" in what for line, what in got)


def test_the_review_page_shows_seen_near_and_new_from_other_pages_only(text):
    from harness.review import _native_status
    prop = {0: {"native": nfd("Ајӈан̀ва́т’омъ")}, 1: {"native": nfd("Ајнанват")},
            2: {"native": nfd("Ӄора")}}
    other = _native_status("1-023", prop, text)
    assert [s["status"] for i in (0, 1, 2) for s in other[i]] == ["seen", "near", "new"]
    assert nfd("Ајӈан̀ва́т") in other[1][0]["near"]
    # The page that ratified the form is not told it has seen it.
    own = _native_status(REF, {0: {"native": nfd("Ајӈан̀ва́т’омъ")}}, text)
    assert own[0][0]["status"] == "new"


def test_the_review_page_judges_a_line_broken_form_as_its_whole(text):
    """`Му-` / `łу́wђі` (1-284 l8–9): each half alone is no ratified form, so the
    page called both new though the word was ratified mid-line."""
    from harness.review import _native_status
    prop = {"0": {"text": nfd("сказалъ Ајӈан̀-"), "native": nfd("Ајӈан̀-")},
            "1": {"text": nfd("ва́т’омъ, что"), "native": nfd("ва́т’омъ")},
            "2": {"text": nfd("и Ӄо-"), "native": nfd("Ӄо-")},
            "3": {"text": nfd("ра ушелъ"), "native": nfd("ра")}}
    got = _native_status("1-023", prop, text)
    assert [s["status"] for i in ("0", "1", "2", "3") for s in got[i]] == \
        ["seen", "seen", "new", "new"]
    assert got["1"][0]["form"] == nfd("ва́т’омъ")


def test_the_review_page_names_the_machine_reading_off_its_provenance(tmp_path):
    """The label under each line was the literal `catmus`, false of the *Materials*,
    whose `mz/ocr/` is the source PDF's text layer."""
    from harness.ns import ALTO_NS
    from harness.provenance import Producer, encode
    from harness.review import ocr_source

    def alto(*ps):
        steps = "".join(f"<processingStep><processingStepSettings>{encode(p)}"
                        "</processingStepSettings></processingStep>" for p in ps)
        f = tmp_path / f"{len(ps)}.xml"
        f.write_text(f'<alto xmlns="{ALTO_NS}"><Description><Processing>{steps}'
                     "</Processing></Description></alto>", encoding="utf-8")
        return f
    seg = Producer(step="harness ocr predict", label="baseline segmentation",
                   kind="model", version="7", model="models/blla.mlmodel", sha256="0"*64)
    rec = Producer(step="harness ocr predict", label="recognition", kind="model",
                   version="7", model="models/catmus-print-fondue-large.mlmodel",
                   sha256="0"*64)
    flat = Producer(step="tools/flatten_ocr.py", label="flatten", kind="rule",
                    version="1")
    layer = Producer(step="harness ocr import", label="text layer of the source PDF",
                     kind="model", version="pymupdf 1", model="pdfs/x.pdf",
                     sha256="0"*64)
    assert ocr_source(alto(seg, rec, flat), "mz") == "catmus-print-fondue-large"
    assert ocr_source(alto(layer), "mz") == "text layer of the source PDF"
    assert ocr_source(alto(), "mz") == "mz, producer unrecorded"
    assert ocr_source(alto(layer), "gt") == "gt"


def test_the_floor_line_says_the_reading_selects(text):
    assert "listed them as native" in search(["x"], text)["floor"]


def test_a_misread_query_finds_the_ratified_form_as_near(text):
    """The copies read Ӈ as Н and the ђ-like д as д; a reader looking up the copy's
    spelling missed a ratified form until the near pass (1-032, 1-034)."""
    r = search([nfd("Ајнанват")], text)
    rows = r["matches"]
    assert [x["form"] for x in rows] == [nfd("Ајӈан̀ва́т")]
    assert rows[0]["near"] is True and "near spelling" in rows[0]["why"]
    exact = search([nfd("Ајӈан")], text)["matches"]
    assert exact and exact[0]["near"] is False


def test_a_cyrillic_querys_latin_letters_are_not_its_reduction(text):
    """`bare` keeps ASCII only, so `ку́ркыw` once reduced to `w` and reached every
    form with a Latin `w` — here `терк-арм-ора́wеðат`, which shares nothing else."""
    assert search([nfd("ку́ркыw")], text)["matches"] == []


def test_a_form_listed_as_its_stem_is_in_the_text(text):
    """`э́рмэчын` listed for a line that sets `э́рмэчын’омъ` (1-044 l20): the stem
    is what is native, so the text sets it."""
    from harness.proposal_check import check
    rv = text / "review" / "1-024"
    rv.mkdir(parents=True)
    p = rv / "proposal.json"
    p.write_text(json.dumps({"ref": "1-024", "lines": {
        "0": {"text": nfd("главнымъ э́рмэчын’омъ т. е."), "native": nfd("э́рмэчын")}}},
        ensure_ascii=False), encoding="utf-8")
    assert not any(i["issue"] == "native form not in the line's text"
                   for i in check(p, "1-024", text))


def test_a_form_after_the_single_low_quote_is_in_the_text(text):
    """The nested quotation inside `«…»` opens with the single `‚` (1-383 l22),
    which the strip once kept, so the form after it read as not set."""
    from harness.proposal_check import check
    rv = text / "review" / "1-025"
    rv.mkdir(parents=True)
    p = rv / "proposal.json"
    p.write_text(json.dumps({"ref": "1-025", "lines": {
        "0": {"text": nfd("говори: ‚Эђэ́ј!‘» Пошелъ"), "native": nfd("Эђэ́ј")}}},
        ensure_ascii=False), encoding="utf-8")
    assert not any(i["issue"] == "native form not in the line's text"
                   for i in check(p, "1-025", text))


def test_a_page_whose_every_line_stands_is_adjudicated_without_a_decision(text):
    """It posts nothing, by design, so the file never appears; counting only the
    file sent the next-page picker back to 1-052 forever."""
    from harness.review import adjudicated
    rv = text / "review" / "1-025"
    rv.mkdir(parents=True)
    (rv / "proposal.json").write_text(json.dumps({"ref": "1-025", "lines": {
        "0": {"text": nfd("простая строка")}}}, ensure_ascii=False), encoding="utf-8")
    assert adjudicated("1-025", text)
    assert not adjudicated(REF, text), "a page with a native form still wants a ruling"


def test_a_lookup_for_a_page_is_recorded_on_it(text):
    """What a reader asked and was told can be read back, misses included."""
    from harness.lookup import ASKED, record_lookup
    r = search([nfd("Ајнанват"), nfd("нетъ-такого")], text)
    p = record_lookup("1-024", text, [nfd("Ајнанват"), nfd("нетъ-такого")], r)
    assert p.name == ASKED and p.parent.name == "1-024"
    rec = json.loads(p.read_text(encoding="utf-8").splitlines()[-1])
    assert rec["queries"] == [nfd("Ајнанват"), nfd("нетъ-такого")]
    assert [x["form"] for x in rec["reached"]] == [nfd("Ајӈан̀ва́т")]
    assert rec["reached"][0]["near"] is True


def test_a_layer_that_dropped_the_tall_l_still_reaches_the_form(text):
    """Copy A read `Кэє` for `Кэ́lє` (1-380 l4): no confusion class merges a letter
    that is not there, so the ratified side is also compared with its tall l
    taken out — and only that side, and only as a whole word."""
    t = marks.handle_table(text)
    assert marks.dropped_reductions(nfd("Кэ́lє"), t) == {marks.reduction(nfd("Кэє"), t)}
    assert marks.dropped_reductions(nfd("Ајӈан̀ва́т"), t) == set()   # no l to drop
    # Some of them, not only all: copy A kept the heading's capital L and lost
    # the final tall l, `Lýмны` for `Lѵ́мӈыl` (1-337, 2026-11-21).
    got = marks.dropped_reductions(nfd("Lѵ́мӈыl"), t)
    assert marks.reduction(nfd("Lѵ́мӈы"), t) in got
    assert marks.reduction(nfd("ѵ́мӈы"), t) in got and len(got) == 3
    lines = LINES + [nfd("съ Кэ́lє, а также")]
    (text / "gt" / "ocr" / f"chukchi-materials-{REF}.xml").write_text(
        _alto(lines), encoding="utf-8")
    p = text / "review" / REF / "proposal.json"
    doc = json.loads(p.read_text(encoding="utf-8"))
    doc["lines"]["3"] = {"text": lines[3], "native": nfd("Кэ́lє")}
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    rows = search([nfd("Кэє")], text)["matches"]
    assert [x["form"] for x in rows] == [nfd("Кэ́lє")] and rows[0]["near"] is True
    # A three-letter query reaches a form only whole, never as a substring: `оwе`
    # sits inside терк-арм-ора́wеðат's reduction and must not near-match it.
    assert not any(x["near"] for x in search([nfd("оwе")], text)["matches"])


def test_й_and_ј_are_one_class_but_и_is_not_in_it(text):
    """The editor (2026-11-16): й and ј are frequent allophones, both printed in one
    name (1-193 Акона́йке, 1-429 Акона́јке). `й` is `и` + breve after NFD and
    marks are dropped, so the class is matched on the sequence: `и` stays apart."""
    t = marks.handle_table(text)
    assert marks.reduction(nfd("Акона́йке"), t) == marks.reduction(nfd("Акона́јке"), t)
    assert marks.reduction(nfd("Аконаике"), t) != marks.reduction(nfd("Акона́јке"), t)


def test_a_reduce_class_member_is_a_letter_or_a_letter_and_one_mark(tmp_path):
    bad = {"classes": [{"letters": "́ј", "why": "a bare mark"}]}
    with pytest.raises(marks.HandleTableError):
        marks._reduce_classes(bad, "x")
    ok = marks._reduce_classes({"classes": [{"letters": "йј", "why": "w"}]}, "x")
    assert ok[nfd("й")] == ok["ј"]


def test_a_cyrillic_compounds_ratified_element_is_found_when_the_whole_misses(text):
    """`Куча-ӈэ́ўт` missed with `ӈэ́ўт` ratified: the element pass counted letters
    through `bare`, which keeps ASCII only, so no Cyrillic element ever qualified."""
    r = search([nfd("новый-Ајӈан̀ва́т")], text)
    assert [x["form"] for x in r["matches"]] == [nfd("Ајӈан̀ва́т")]
    assert nfd("Ајӈан̀ва́т") in r["split"].split()


def test_the_layers_ш_for_w_is_a_near_spelling(text):
    """Copy A reads this notation's Latin `w` as `ш` (`ӈэшан` for `ӈэwан`)."""
    rows = search([nfd("ора́шеðат")], text)["matches"]
    assert [x["form"] for x in rows] == [nfd("терк-арм-ора́wеðат")]
    assert rows[0]["near"] is True


def test_one_querys_hit_does_not_suppress_anothers_near_spelling(text):
    """The cascade runs per query: batching a page's forms, as the verb asks, lost
    every near match the moment any query hit exactly (1-386, `На́рђынен` beside
    `Јӓку́ннін`)."""
    alone = search([nfd("Ајнанват")], text)["matches"]
    both = search([nfd("Ајнанват"), nfd("терк-арм")], text)["matches"]
    assert [x["form"] for x in alone] == [nfd("Ајӈан̀ва́т")]
    assert nfd("Ајӈан̀ва́т") in [x["form"] for x in both]
    assert any(x["form"] == nfd("Ајӈан̀ва́т") and x["near"] for x in both)


def test_a_word_rejoined_across_a_line_end_meets_its_mid_line_spelling(text):
    """`Ајӈан̀-` / `ва́т` reaches the reader as `Ајӈан̀-ва́т`; the corpus sets it
    mid-line without the hyphen. Whichever pass reaches it — its elements, or
    the query without its hyphen — the ratified form comes back."""
    rows = search([nfd("Ајӈан̀-ва́т")], text)["matches"]
    assert nfd("Ајӈан̀ва́т") in [x["form"] for x in rows]


def test_copy_as_digit_1_for_the_tall_l_is_one_class_with_it(text):
    """1-232: copy A reads `1ѵмныl` where the scan has `lѵ́мӈыl` (2026-11-17)."""
    t = marks.handle_table(text)
    assert marks.reduction(nfd("1ѵмныl"), t) == marks.reduction(nfd("lѵ́мӈыl"), t)


def test_a_compound_whose_every_part_is_ratified_elsewhere_says_so(text):
    """`Ајӈан̀ва́т` is ratified as a form and `арм` as a part of `терк-арм-ора́wеðат`,
    so a compound of the two is *parts*, each part's ratified spelling named; a
    part spelled within the confusion classes is named with ≠. Never *seen*."""
    from harness.review import _native_status
    prop = {0: {"native": nfd("Ајӈан̀ва́т-арм")}, 1: {"native": nfd("Ајнанват-арм")},
            2: {"native": nfd("Ајӈан̀ва́т-кыт")}, 3: {"native": nfd("Ајӈан̀ва́тарм")}}
    got = _native_status("1-023", prop, text)
    assert [got[i][0]["status"] for i in range(4)] == ["parts", "parts", "new", "new"]
    assert got[0][0]["parts"] == nfd("Ајӈан̀ва́т + арм")
    assert got[1][0]["parts"] == nfd("Ајӈан̀ва́т") + " ≠ + " + nfd("арм")
    # The page that ratified both parts is not told it has seen them.
    own = _native_status(REF, {0: {"native": nfd("Ајӈан̀ва́т-арм")}}, text)
    assert own[0][0]["status"] == "new"
