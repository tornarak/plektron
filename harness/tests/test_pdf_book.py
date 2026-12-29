"""The whole book as what the typesetter is given (`harness/pdf/book.py`)."""
from __future__ import annotations

import copy
from collections import Counter

from lxml import etree

from harness.pdf import book
from harness.pdf.lists import Row
from harness.pdf.shape import Shape
from harness.pdf.sheet import Shown, said
from harness.tests import test_epub_back as back
from harness.tests.test_epub import HEADER, PLATE

ADDRESS, WHEN = "https://plectrum.example/a/b", "2026-12-27T10:00:00Z"
SECTIONS = ('<div type="section" xml:id="chI.1"><p>See <rs ref="person:pavlutsky">Pavlutsky</rs>'
            '’s <foreign corresp="#word-anqa-1">aˊñqᴀ</foreign>.<ref type="note" n="1" '
            'target="#note-1-045-1">¹</ref></p></div><div type="section" xml:id="chI.2">'
            '<pb n="17" xml:id="leaf-1-045"/><p>He was <choice><sic>spririts</sic>'
            '<corr>spirits</corr></choice>, by <ref target="#fig-1-046-001">Fig. 1</ref>.</p>'
            f'<pb type="plate" xml:id="leaf-1-046"/>{PLATE.replace("1-045", "1-046")}'
            '<pb type="blank" xml:id="leaf-1-047"/><pb type="map" xml:id="leaf-1-048"/></div>'
            f"{back.FOOT}")


def _doc(ana: str = ' ana="#notice.souls"'):
    doc = back._doc(SECTIONS, ana)
    doc.insert(0, etree.fromstring(HEADER))
    doc.find(f".//{back.T}head[.='I. Names']").set("type", "supplied")
    front = doc.find(f"{back.T}text/{back.T}front")
    front.append(etree.fromstring(f'<pb xmlns="{back.TEI_NS}" xml:id="leaf-1-001" type="cover"/>'))
    front.append(etree.fromstring(
        f'<div xmlns="{back.TEI_NS}" type="contents" xml:id="contents"><head>Contents</head><list>'
        '<item><ref target="#chI">I. Of names</ref><list><item><ref target="#chI.1">Of the people'
        '</ref></item><item><ref target="#chI.2">Of the spirits</ref></item></list></item></list>'
        "</div>"))
    return doc


def _rec(i, words, zone="MainZone-P"):
    return {"text": words, "hpos": 366, "width": 1780, "zone": zone, "index": i,
            "baseline": f"366 {518 + 60 * i} 2146 {518 + 60 * i}"}


LEAVES = {
    "1-044": [_rec(1, "I. — NAMES."), _rec(2, "See Pavlutsky’s aˊñqᴀ.¹")],
    "1-045": [_rec(0, "17", "RunningTitleZone"), _rec(1, "He was spririts, by Fig. 1."),
              _rec(2, "¹ See Sauer.", "MarginTextZone-Notes")]}
SHOWN = {"1-046": [Shown((300, 300, 2000, 1000), "a.png"),
                   Shown((300, 1350, 2000, 60), words=["Fig. 1. A camp."])]}


def _made(doc=None, leaves=LEAVES, **more) -> dict:
    return book.document(doc if doc is not None else _doc(), leaves, SHOWN,
                         scans=lambda ref: f"scan/{ref}.png",
                         picture=lambda url: (f"pic/{url}", 100, 50),
                         measure=lambda words, size: 427 * size / 15, address=ADDRESS,
                         modified=WHEN, **more)


def _nodes(n):
    if isinstance(n, dict):
        yield n
        for k in n["k"]:
            yield from _nodes(k)


def _own(made) -> list[dict]:
    return [n for group in [*made["front"], *made["back"]] for part in group["parts"]
            for n in _nodes(part["node"])]


def _all(n) -> str:
    return n if isinstance(n, str) else "".join(map(_all, n["k"]))


def _leaf(made, ref) -> dict:
    return next(x for x in made["leaves"] if x["ref"] == ref)


def _targets(x):
    """Every place a page's links lead to."""
    if isinstance(x, dict):
        yield from (v for k, v in x.items() if k == "to")
        for v in x.values():
            yield from _targets(v)
    elif isinstance(x, list):
        if len(x) == 3 and isinstance(x[0], str) and isinstance(x[2], list):
            yield x[0]
        elif len(x) == 2 and all(isinstance(i, str) for i in x):
            yield x[1] if x[1].startswith("#") else ""
        for v in x:
            yield from _targets(v)


def test_the_leaves_are_in_order_and_none_is_left_out():
    assert [(x["ref"], x["kind"]) for x in _made()["leaves"]] == [
        ("1-001", "scan"), ("1-044", "text"), ("1-045", "text"), ("1-046", "plate"),
        ("1-047", "blank"), ("1-048", "scan")]


def test_every_link_lands_and_no_id_is_said_twice():
    made = _made()
    ids = Counter([i for x in made["leaves"] for i in [f"leaf-{x['ref']}", *x["ids"]]]
                  + [n["id"] for n in _own(made) if n.get("id")])
    assert [i for i, n in ids.items() if n > 1] == []
    links = [t for t in _targets([made["leaves"], made["front"], made["back"]])
             if t and not t.startswith("http")]
    assert len(links) > 10
    assert [t for t in links if not t.startswith("#") or t[1:] not in ids] == []


def test_the_ids_stand_on_their_own_leaves():
    at = {i: x["ref"] for x in _made()["leaves"] for i in x["ids"]}
    assert (at["chI"], at["chI.1"], at["chI.2"]) == ("1-044", "1-044", "1-045")
    assert at["note-1-045-1"] == "1-045"
    assert at["fig-1-046-001"] == at["plate-I"] == "1-046"


def test_a_running_head_is_where_the_print_has_one():
    made = _made()
    assert _leaf(made, "1-044")["over"] == []
    assert [h["words"] for h in _leaf(made, "1-045")["over"]] == [
        "I. Of names", "OF THE SPIRITS.", "17"]


def test_an_annotation_is_whole_at_the_back_and_marked_once():
    made = _made()
    assert [(x["ref"], x["marks"]["said"]) for x in made["leaves"] if x.get("marks")] == [
        ("1-044", [["Notice: Souls", "#notice.souls"]])]
    whole, = [n for n in _own(made) if n.get("id") == "notice.souls"]
    assert "At length." in _all(whole)


def test_a_printed_list_is_set_and_not_its_scan():
    doc = _doc()
    front = doc.find(f"{back.T}text/{back.T}front")
    front[-1].insert(0, etree.fromstring(
        f'<pb xmlns="{back.TEI_NS}" xml:id="leaf-1-007" type="apparatus" n="v"/>'))
    leaf = _leaf(_made(doc), "1-007")
    assert leaf["kind"] == "list" and "picture" not in leaf
    assert "Of the spirits" in [said(runs) for r in leaf["body"] for _, runs in r["cells"]]


def test_a_misprint_is_listed_at_the_back_by_page():
    made = _made()
    row, = [n for n in _nodes(made["back"][-2]["parts"][0]["node"]) if n["t"] == "li"]
    assert " ".join(_all(row).split()) == "p. 17: spririts, for spirits"
    assert [t for t in _targets(row) if t] == ["#leaf-1-045"]


def test_a_footnotes_misprint_is_listed_at_its_page():
    """The notes stand after the text in the joined book."""
    doc = _doc()
    note = next(n for n in doc.iter(f"{back.T}note") if n.get("place") == "bottom")
    note.set("corresp", "#leaf-1-044")
    note.append(etree.fromstring(f'<choice xmlns="{back.TEI_NS}"><sic>Saur</sic>'
                                 "<corr>Sauer</corr></choice>"))
    rows = [" ".join(_all(n).split()) for n in _nodes(_made(doc)["back"][-2]["parts"][0]["node"])
            if n["t"] == "li"]
    assert rows == ["p. 16: Saur, for Sauer", "p. 17: spririts, for spirits"]


def test_the_back_pages_are_numbered_on_from_the_last():
    assert _made()["after"] == 18


def test_each_kind_of_back_matter_has_its_name_over_it():
    assert [(g["kind"], g["over"]) for g in _made()["back"]][:2] == [
        ("annotations", "Notices and supplements"), ("entities", "Encyclopedia")]


def test_a_short_note_stands_in_front_and_the_licences_at_the_very_end():
    made = _made()
    title, about = made["front"]
    said_ = _all(about["parts"][0]["node"])
    assert "Brill" in said_ and "Charis" not in said_ and "#llm" in said_
    assert "CC0" not in said_ and len(said_.split()) < 170
    last = made["back"][-1]
    assert last["over"] == "Sources and licences" and "CC0" in _all(last["parts"][0]["node"])
    assert "Waldemar Bogoras" in _all(title["parts"][0]["node"])


def test_the_file_says_what_it_is():
    about = _made()["about"]
    assert (about["title"], about["author"]) == ("The Chukchee", "Waldemar Bogoras")
    assert about["lang"] == "en" and about["description"]


def test_a_bookmark_stands_on_the_page_it_names():
    made = _made()
    assert _leaf(made, "1-044")["starts"] == [[1, "I. Of names"], [2, "Of the people"]]
    assert _leaf(made, "1-045")["starts"] == [[2, "Of the spirits"]]
    first = made["back"][0]["parts"][0]
    assert first["starts"] == [[1, "Notices and supplements"], [2, "Souls"]]
    assert [p["starts"] for g in made["front"] for p in g["parts"]] == [
        [[1, "Title page"]], [[1, "About this edition"]]]


def test_a_links_colour_is_the_epubs():
    colours = _made()["colours"]
    assert colours["people"] == "#076b28" and colours["word"] == "#b8104e"
    assert colours["a"] == "#076b28" and "xref" not in colours


def test_the_document_given_is_left_as_it_was():
    doc = _doc()
    before = etree.tostring(doc)
    _made(doc)
    assert etree.tostring(doc) == before


def test_the_labels_are_the_prints_own_numbers():
    assert book.labels(_doc()) == [
        ("title", "Title page"), ("about", "About this edition"), ("leaf-1-001", "1-001"),
        ("leaf-1-044", "16"), ("leaf-1-045", "17"), ("leaf-1-046", "Plate I"),
        ("leaf-1-047", "1-047"), ("leaf-1-048", "1-048"), ("notice.souls", "18")]


def test_the_contents_are_the_books_and_then_the_back():
    rows = book.contents(_doc())
    assert rows[:5] == [(1, "Title page", "title"), (1, "About this edition", "about"),
                        (1, "Contents", "contents"), (1, "I. Of names", "chI"),
                        (2, "Of the people", "chI.1")]
    assert (1, "Notices and supplements", "notice.souls") in rows
    assert (2, "Persons", "entities-person") in rows
    assert rows[-2:] == [(1, "Misprints", "misprints"),
                         (1, "Sources and licences", "sources")]


def test_a_printed_list_the_contents_leave_out_has_its_bookmark():
    doc = _doc()
    front = doc.find(f"{back.T}text/{back.T}front")
    front[-1].insert(0, etree.fromstring(
        f'<pb xmlns="{back.TEI_NS}" xml:id="leaf-1-007" type="apparatus" n="v"/>'))
    assert book.contents(doc)[2:4] == [(1, "Contents", "contents"), (1, "I. Of names", "chI")]


def test_every_page_with_words_is_held_to_them():
    made = _made()
    at = {f"leaf-{x['ref']}": 2 + i for i, x in enumerate(made["leaves"])} | {
        "title": 0, "about": 1}
    n = 2 + len(made["leaves"])
    for group in made["back"]:
        for part in group["parts"]:
            at[part["id"]] = n
            n += 2
    held = {h.name: h for h in book.held(_doc(), made, LEAVES, SHOWN, at, n)}
    assert (held["1-044"].first, held["1-044"].last) == (3, 4)
    assert held["1-044"].words == ["I. — NAMES.", "See Pavlutsky’s aˊñqᴀ.¹"]
    assert held["1-046"].words == ["Fig. 1. A camp."]
    assert "Waldemar Bogoras" in held["title"].words
    souls = held["notice.souls"]
    assert (souls.last - souls.first, souls.over) == (2, "Notices and supplements")
    assert "Souls" in souls.words and any("At length." in w for w in souls.words)
    assert (held["misprints"].last, held["sources"].last) == (n - 2, n)


def test_opposite_a_contents_stands_the_contents_in_english():
    rows = dict.fromkeys(("chI", "chI.1", "chI.2"), Row("1-001", "2 (5)")) | {
        "chI.1": Row("1-001", "I: 201. II: 207", "201", "Тоже.", "Likewise.")}
    english = _doc()
    for picture in list(english.iter(f"{back.T}figure")):
        picture.getparent().remove(picture)
    made = _made(_doc(), english=english, rows=rows)
    assert [(n["ref"], n["title"], len(n["body"])) for n in made["leaves"] if n["kind"] == "list"
            ] == [("1-001", "CONTENTS.", 4), ("en-1-001", "CONTENTS.", 4)]
    ours, theirs = ([[said(c[1]) for c in row["cells"]] for row in _leaf(made, ref)["body"][1:3]]
                    for ref in ("1-001", "en-1-001"))
    assert [row[2] for row in ours] == ["I: 201. II: 207", ""] and ours[1][1] == "Тоже."
    assert theirs[0][2] == "201" and theirs[1][1] == "Likewise."


def test_an_english_heading_is_told_where_its_own_stands():
    english = _doc()
    for picture in list(english.iter(f"{back.T}figure")):
        picture.getparent().remove(picture)
    ours, theirs = _doc(), english
    for doc in (ours, theirs):
        section = doc.find(f".//{back.T}div[@type='section']")
        section.insert(0, etree.fromstring(f'<head xmlns="{back.TEI_NS}">Of the people.</head>'))
    leaves = LEAVES | {"1-044": [*LEAVES["1-044"][:1], _rec(5, "Of the people."),
                                 LEAVES["1-044"][1] | {"baseline": "366 900 2146 900"}]}
    made = _made(ours, leaves, english=theirs)
    line, = [ln for ln in _leaf(made, "1-044")["lines"] if said(ln["runs"]) == "Of the people."]
    head, = [k for k in _leaf(made, "en-1-044")["node"]["k"] if k["t"].startswith("h")]
    assert head["y"] == line["y"]


def _english():
    doc = _doc()
    for picture in list(doc.iter(f"{back.T}figure")):
        picture.getparent().remove(picture)
    return doc


TITLES = Shape(face="Charis SIL", title="The Book", titles={"1-001": [
    [100, 20, "КНИГА", "THE BOOK"], [120], [140, 7, [["а", "б"], ["a", "b"]], "Sold by A and B."]]})


def test_a_title_leaf_is_set_anew_in_both_languages():
    made = _made(_doc(), english=_english(), shape=TITLES)
    ours, theirs = _leaf(made, "1-001"), _leaf(made, "en-1-001")
    assert (ours["kind"], theirs["kind"]) == ("title", "title")
    assert ours["rows"] == [{"y": 100, "size": 20, "words": "КНИГА"}, {"y": 120},
                            {"y": 140, "size": 7, "columns": [["а", "б"], ["a", "b"]]}]
    assert [r.get("words") for r in theirs["rows"]] == ["THE BOOK", None, "Sold by A and B."]
    held = {h.name: h.words for h in book.held(
        _doc(), made, LEAVES, SHOWN, {f"leaf-{n['ref']}": i for i, n in enumerate(made["leaves"])} | {
            p["id"]: 900 + i for i, p in enumerate(
                q for g in [*made["front"], *made["back"]] for q in g["parts"])}, 999)}
    assert held["1-001"] == ["КНИГА", "а", "б", "a", "b"]
    assert held["en-1-001"] == ["THE BOOK", "Sold by A and B."]


def test_a_blank_leaf_has_no_pair():
    refs = [n["ref"] for n in _made(_doc(), english=_english())["leaves"]]
    assert "1-047" not in refs and "en-1-047" not in refs
    assert not [i for i, _ in book.labels(_doc(), _english()) if i.endswith("1-047")]
    assert "1-047" in [n["ref"] for n in _made()["leaves"]]


def test_a_book_with_its_english_says_so_in_front():
    title, about = (_all(g["parts"][0]["node"]) for g in _made(
        _doc(), english=_english(), shape=TITLES)["front"])
    assert "The Book" in title
    assert "On the left" in about and "made by a language model" in about
    assert "Charis SIL" in about and "Brill" not in about and "sold" not in about
    assert "not transcribed" not in about


def test_an_untitled_tale_is_named_by_its_number_over_the_english():
    assert book._running_name("131. [untitled]") == "No. 131"
    assert book._running_name("58. The same") == "58. The same"


def _front(rest: str):
    return etree.fromstring(
        f'<TEI xmlns="{back.T[1:-1]}"><text><front>{rest}</front><body><div type="chapter" '
        'xml:id="one"><head>One</head><p>Words.</p></div></body></text></TEI>')


def test_what_the_print_gives_no_name_opens_on_its_own_leaf_and_has_a_bookmark():
    doc = _front('<div type="contents" xml:id="contents"><head>CONTENTS.</head><list><item>'
                 '<ref target="#one">One</ref></item></list></div>'
                 '<pb type="cover" xml:id="leaf-1-014"/><div type="introduction" xml:id="foreword">'
                 '<head type="supplied">The foreword</head><pb xml:id="leaf-1-015"/><p>So.</p>'
                 '<pb type="apparatus" xml:id="leaf-1-017"/></div><pb n="1" xml:id="leaf-1-018"/>')
    leaves = book._Leaves(doc)
    assert leaves.starts["foreword"] == "1-015" and leaves.starts["contents"] == "1-017"
    doc.insert(0, copy.deepcopy(_doc()[0]))
    assert [r[1] for r in book.contents(doc)][2:5] == ["CONTENTS.", "The foreword", "One"]


def test_an_entrys_picture_is_no_wider_than_its_column():
    """The Materials' page is narrower than The Chukchee's, and its two columns with it."""
    for shape, column in ((Shape(), 206), (Shape(page=(574, 835)), 187)):
        doc = _doc()
        doc.xpath("//*[@xml:id='place.markovo']")[0].append(etree.fromstring(
            f'<note xmlns="{back.TEI_NS}" type="map" resp="#mz"><figure><graphic url="m.png"/>'
            "<p>Markovo</p></figure></note>"))
        made = book.document(doc, LEAVES, SHOWN, scans=lambda ref: f"scan/{ref}.png",
                             picture=lambda url: (url, 1000, 200), address=ADDRESS, modified=WHEN,
                             measure=lambda words, size: 427 * size / 15, shape=shape)
        wide = {n["w"] for group in made["back"] if group["kind"] == "entities"
                for part in group["parts"] for n in _nodes(part["node"])
                if isinstance(n, dict) and n.get("t") == "img"}
        assert max(wide) == column
