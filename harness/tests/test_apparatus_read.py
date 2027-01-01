"""A printed list read twice, by two readers who see neither each other nor the book's answers."""
from __future__ import annotations

import json
import unicodedata

import pytest
from conftest import write_scan

from harness import apparatus_read as A
from harness.cli import main
from harness.dispatch import Unready
from harness.layout import _project

REFS = ["1-011", "1-012"]


def entry(number, title, page, ref="1-011", level=2, **kw):
    return {"ref": ref, "level": level, "number": number, "title": title, "page": page} | kw


TALES = [entry("I", "Folk-Tales", "419", level=1), entry("1", "The Dead Bride", "419"),
         entry("2", "The Carrier of Seaweed", "420"), entry("3", "The One without Arms", "420"),
         entry("4", "The Girl who watched", "422"),
         entry("II", "Songs", "437", "1-012", level=1)]


def draft(entries=None, name="contents", refs=REFS, **kw):
    return {"list": name, "refs": list(refs),
            "entries": [dict(e) for e in (TALES if entries is None else entries)],
            "notes": []} | kw


def put(root, doc, second=False, name=None):
    p = A.draft_path(name or doc["list"], root, second)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc), encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    """A book in a workspace, with every answer a reader must not find."""
    from conftest import write_project
    ws = tmp_path / "ws"
    (ws / "config").mkdir(parents=True)
    (ws / "workspace.json").write_text('{"title": "W", "text": "chukchi"}')
    book = write_project(ws / "book")
    for f in ("keying.json", "keyboard.json", "handle.json"):
        (book / "config" / f).rename(ws / "config" / f)
    _project.cache_clear()
    for r in (*REFS, "1-013"):
        write_scan(book, r, (900, 1200))
    (book / "edition").mkdir()
    for f in A.STORES:
        (book / "edition" / f).write_text("{}")
    (ws / "rulings").mkdir()
    (book / "gt/ocr").mkdir(parents=True)
    (book / "gt/ocr/chukchi-1-011.xml").write_text("<x/>")
    put(book, draft(name="works", entries=[]))
    return book


# --- the two copies ----------------------------------------------------------

def test_neither_copy_holds_an_answer(root):
    copies = A.lay("contents", REFS, root)
    assert len(copies) == 2 and copies[0] != copies[1]
    for c in copies:
        assert not [f for f in A.STORES if (c / "edition" / f).exists()]
        assert not (c / "review/_apparatus/works.json").exists()
        assert not (c / "gt").exists() and not (c / "llm").exists()
        assert not (c.parent / "rulings").exists()
        for r in REFS:
            at = c / "review" / r
            assert at.is_dir() and not at.is_symlink() and (at / "grid.png").exists()
            assert at.resolve() != (root / "review" / r).resolve()
    assert not (root / "review/1-011").exists()               # nothing drawn in the book


def test_both_come_home_and_the_copies_go(root):
    one, two = A.lay("contents", REFS, root)
    assert [r["state"] for r in A.take("contents", root)] == ["being read", "being read"]
    put(one, draft())
    put(two, draft([*TALES[:2], entry("2", "", "420")]))      # does not pass its gate
    got = A.take("contents", root)
    assert [r["state"] for r in got] == ["read", "being read"] and "title" in got[1]["why"]
    assert one.exists()
    put(two, draft(TALES[:-1] + [entry("II", "Song", "437", "1-012", level=1)]))
    assert [r["state"] for r in A.take("contents", root)] == ["read", "read"]
    assert not one.exists() and not two.exists()
    assert A.load("contents", root)["entries"][-1]["title"] == "Songs"
    assert A.load("contents", root, second=True)["entries"][-1]["title"] == "Song"


def test_a_list_read_already_or_being_read_is_refused(root):
    A.lay("contents", REFS, root)
    with pytest.raises(Unready, match="being read"):
        A.lay("contents", REFS, root)
    with pytest.raises(Unready, match="read already"):
        A.lay("works", REFS, root)
    with pytest.raises(Unready, match="no raster"):
        A.lay("illustrations", ["1-099"], root)


def test_a_draft_must_be_of_the_leaves_dealt(root):
    one, _ = A.lay("contents", REFS, root)
    put(one, draft([e for e in TALES if e["ref"] == "1-011"], refs=["1-011"]))
    row = A.take("contents", root)[0]
    assert row["state"] == "being read" and "1-012" in row["why"]


def test_the_two_prompts_differ_by_their_root_alone(root, capsys):
    assert main(["apparatus", "queue", "contents", *REFS, "--root", str(root)]) == 0
    said = capsys.readouterr().out
    a, b = (str(p) for p in A.copies("contents", root))
    one, two = said.split("\n---\n")
    assert a in one and b in two and one.replace(a, "").strip() == two.replace(b, "").strip()
    assert "1-011 1-012" in one and "contents" in one


# --- the gate ----------------------------------------------------------------

def said(root, doc, key="errors"):
    put(root, doc)
    return " | ".join(A.issues(doc["list"], root)[key])


def test_a_sound_list_has_nothing_against_it(root):
    put(root, draft())
    assert A.issues("contents", root) == {"errors": [], "warnings": []}


def test_a_leaf_with_no_entry_is_an_error(root):
    assert "1-012" in said(root, draft(TALES[:-1]))


@pytest.mark.parametrize("change,say", [
    ({"ref": "1-013"}, "1-013"), ({"colour": "red"}, "colour"), ({"title": ""}, "title"),
    ({"level": "1"}, "level"), ({"page": "4I9"}, "page"), ({"number": 1}, "number"),
    ({"misprint": "Brid"}, "misprint")])
def test_an_entry_that_is_not_one_is_an_error(root, change, say):
    es = [dict(e) for e in TALES]
    es[1] |= change
    got = said(root, draft(es))
    assert "entry 2" in got and say in got


def test_a_field_left_out_is_an_error(root):
    es = [dict(e) for e in TALES]
    del es[1]["page"]
    assert "entry 2" in said(root, draft(es))


def test_pages_out_of_order_need_a_misprint(root):
    es = [dict(e) for e in TALES]
    es[2]["page"] = "402"
    assert "entry 3" in said(root, draft(es)) and "402" in said(root, draft(es))
    es[2]["misprint"] = "402 => 420"
    assert said(root, draft(es)) == ""
    front = [entry(None, "Preface", "iii", level=0), *TALES]
    assert said(root, draft(front)) == ""


def test_two_entries_of_one_title_are_a_warning(root):
    es = [*TALES[:3], entry("3", "The Dead Bride", "421"), TALES[-1]]
    assert "The Dead Bride" in said(root, draft(es), "warnings")
    assert said(root, draft(es)) == ""
    # Under another parent it is another section's.
    es = [*TALES[:2], TALES[-1], entry("1", "The Dead Bride", "438", "1-012")]
    assert said(root, draft(es), "warnings") == ""


def picture(number, caption="A Sledge", page="10", kind="figure", ref="1-011", **kw):
    return {"ref": ref, "kind": kind, "number": number, "caption": caption, "page": page} | kw


def test_plates_and_figures_are_each_in_their_own_order(root):
    es = [picture("1", page="17"), picture("2-4", page="60"),
          picture("I", page="29", kind="plate", ref="1-012")]
    assert said(root, draft(es, "illustrations")) == ""


def test_the_list_against_the_book(root, monkeypatch):
    es = [picture("1"), picture("2-3", page="12", ref="1-012")]
    assert said(root, draft(es, "illustrations"), "warnings") == ""      # leaves unread
    monkeypatch.setattr(A, "boxed", lambda root: {1, 2, 9})
    got = said(root, draft(es, "illustrations"), "warnings")
    assert "3" in got and "9" in got and "1," not in got


def letter(printed, *codes, ref="1-011", gloss="velar r", box=(10, 20, 60, 90)):
    return {"ref": ref, "printed": printed, "codepoints": list(codes), "gloss": gloss,
            "box": list(box)}


@pytest.mark.parametrize("e,say", [
    (letter("ṛ", "U+0072", "U+0323"), ""),
    (letter("ṛ", "U+0072"), "codepoints"),
    (letter("ṛ", "r"), "codepoints"),
    (letter("?"), ""),                                        # one the reader cannot name
    (letter("ṛ", "U+0072", "U+0323", box=(10, 20, 5000, 90)), "box"),
    (letter("ṛ", "U+0072", "U+0323", box=(60, 20, 10, 90)), "box")])
def test_a_letter(root, e, say):
    got = said(root, draft([e], "alphabet", ["1-011"], says=[]))
    assert (say in got) if say else got == ""


# --- what two readers make differently ---------------------------------------

def rows(a, b, name="contents"):
    return A.differ(name, draft(a, name), draft(b, name))


def test_one_missing_entry_is_one_question():
    got = rows(TALES, [*TALES[:2], *TALES[3:]])
    assert len(got) == 1 and (got[0]["item"], got[0]["field"]) == ("3", "entry")
    assert got[0]["second"] == "" and "Seaweed" in got[0]["first"]
    extra = [*TALES[:2], *TALES[3:]]
    got = rows(extra, TALES)
    assert [(r["item"], r["field"], r["first"]) for r in got] == [("+3", "entry", "")]


def test_a_slip_beside_a_missing_entry_is_two():
    b = [dict(e) for e in [*TALES[:2], *TALES[3:]]]
    b[2]["title"] = "The One without Arrns"
    assert [(r["item"], r["field"]) for r in rows(TALES, b)] == [("3", "entry"), ("4", "title")]


def test_what_is_no_difference():
    a = [entry("1", "Séance . . . . .", "419"), entry("2", "The  Shaman", "420")]
    b = [entry("1", unicodedata.normalize("NFD", "Séance"), "419"),
         entry("2", "The Shaman", "420")]
    assert rows(a, b) == []
    x = letter("ṛ", "U+0072", "U+0323")
    assert rows([x], [x | {"box": [12, 22, 58, 91]}], "alphabet") == []


def test_every_field_is_compared():
    b = [dict(e) for e in TALES]
    b[1]["page"], b[4]["level"] = "417", 3
    assert [(r["item"], r["field"], r["first"], r["second"]) for r in rows(TALES, b)] == [
        ("2", "page", "419", "417"), ("5", "level", "2", "3")]


# --- a reading against a store the book has already ---------------------------

def test_check_store_sets_a_draft_against_the_store(root, capsys):
    (root / "edition/loi.json").write_text(json.dumps({"source": {}, "figures": [
        {"kind": "figure", "numbers": [1], "caption": "A Sledge", "folio": 10, "ref": "1-011"},
        {"kind": "figure", "numbers": [2, 3], "caption": "Two Bowls", "folio": 12, "ref": "1-011"},
        {"kind": "figure", "numbers": [4], "caption": "Elsewhere", "folio": 14, "ref": "1-013"}],
        "plates": [{"kind": "plate", "number": "I", "caption": "A Village",
                    "opposite_folio": 29, "ref": "1-011"}]}))
    es = [picture("1"), picture("2-3", "Two Bowels", "12"), picture("I", "A Village", "29", "plate")]
    put(root, draft(es, "illustrations", ["1-011"]))
    assert [(r["reader"], r["item"], r["field"], r["second"])
            for r in A.against_store("illustrations", root)] == [
        ("first", "2", "caption", "Two Bowls")]
    assert main(["apparatus", "check", "illustrations", "--known", "--root", str(root)]) == 0
    assert "Two Bowls" in capsys.readouterr().out


def test_a_work_against_its_store(root):
    printed = "MARTIN SAUER. An Account. London, 1802. [Cited, SAUER.]"
    (root / "edition/authorities.json").write_text(json.dumps({"source": {}, "authorities": [
        {"key": "sauer1802", "cited_as": [{"name": "Sauer", "volume": None, "short_title": None}],
         "author": "Martin Sauer", "title": "An Account", "lang": "en", "year": 1802,
         "place": "London", "ref": "1-011",
         "printed": [{"ref": "1-011", "folio": "3", "lang": "en", "kind": "entry",
                      "text": printed}]}]}))
    put(root, draft([{"ref": "1-011", "text": printed, "translation": None, "lang": "en",
                      "author": "Martin Sauer",
                      "title": "An Account", "year": "1802", "place": "London",
                      "cited_as": ["Sauer"]}], "works", ["1-011"]))
    assert A.issues("works", root)["errors"] == []
    assert A.against_store("works", root) == []


def test_check_gates_on_both_readings(root, capsys):
    put(root, draft())
    put(root, draft(TALES[:-1]), second=True)
    A.draft_path("works", root).unlink()
    assert main(["apparatus", "check", "--root", str(root)]) == 1
    assert "1-012" in capsys.readouterr().out


# --- into the book's own store ------------------------------------------------

def two(root, a=None, b=None, name="contents", refs=REFS, **kw):
    for f in A.STORES:
        (root / "edition" / f).unlink(missing_ok=True)
    first = draft(a, name, refs, **kw)
    put(root, first)
    put(root, first if b is None else draft(b, name, refs, **kw), second=True)


def changed(i, **kw):
    es = [dict(e) for e in TALES]
    es[i] |= kw
    return es


def store(root, f="toc.json"):
    return json.loads((root / "edition" / f).read_text(encoding="utf-8"))


def items(root, name="contents"):
    return [(r["item"], r["field"]) for r in A.asked(name, root)]


def test_it_needs_two_readings(root):
    two(root)
    A.draft_path("contents", root, True).unlink()
    argv = ["apparatus", "accept", "contents", "--commit", "--root", str(root)]
    assert main(argv) == 1 and not (root / "edition/toc.json").exists()
    put(root, draft(TALES[:-1]), second=True)                  # a leaf with no entry
    assert main(argv) == 1 and not (root / "edition/toc.json").exists()
    put(root, draft(), second=True)
    assert main(argv[:3] + argv[4:]) == 0 and not (root / "edition/toc.json").exists()
    assert main(argv) == 0 and (root / "edition/toc.json").exists()


def test_a_difference_is_asked_and_holds_nothing(root):
    two(root, b=changed(1, page="420"))
    A.accept("contents", root, commit=True)
    assert store(root)["entries"][1]["page_start"] == 419
    assert items(root) == [("2", "page")]
    A.answer("contents", "2", root, field="page", value="420")          # a report writes nothing
    assert items(root) == [("2", "page")]
    A.answer("contents", "2", root, field="page", value="420", commit=True)
    assert items(root) == [] and A.entries("contents", root)[1]["page"] == "420"
    A.accept("contents", root, commit=True)
    assert store(root)["entries"][1]["page_start"] == 420


def test_the_first_reading_may_be_right_or_the_second(root):
    two(root, b=changed(1, page="420", title="The Dead Brid"))
    A.answer("contents", "2", root, field="title", commit=True)
    A.answer("contents", "2", root, field="page", second=True, commit=True)
    e = A.entries("contents", root)[1]
    assert (e["title"], e["page"]) == ("The Dead Bride", "420") and items(root) == []


def test_an_entry_only_one_reader_has(root):
    two(root, a=[*TALES[:2], *TALES[3:]], b=[*TALES[:4], *TALES[5:]])
    assert items(root) == [("+3", "entry"), ("4", "entry")]
    A.answer("contents", "+3", root, commit=True)               # the second's is right: put it in
    A.answer("contents", "4", root, gone=True, commit=True)     # and there is no such entry
    assert [e["title"] for e in A.entries("contents", root)] == [
        "Folk-Tales", "The Dead Bride", "The Carrier of Seaweed", "The One without Arms", "Songs"]
    assert items(root) == []


def test_a_note_is_asked_until_it_is_dealt_with(root):
    two(root, notes=["entry 3: the 0 of 420 is broken"])
    assert items(root) == [("notes", "")]
    A.answer("contents", "notes", root, commit=True)
    assert items(root) == []


@pytest.mark.parametrize("item,kw,say", [
    ("9", {}, "9"), ("2", {"field": "colour", "value": "x"}, "colour"),
    ("2", {"value": "x"}, "field"), ("2", {"field": "page", "value": "4I9"}, "page"),
    ("+4", {}, r"\+4")])
def test_an_answer_that_cannot_be_is_refused(root, item, kw, say):
    two(root)
    with pytest.raises(ValueError, match=say):
        A.answer("contents", item, root, commit=True, **kw)


def test_answers_are_to_these_two_readings(root):
    two(root, b=changed(1, page="420"))
    A.answer("contents", "2", root, field="page", value="420", commit=True)
    put(root, draft(changed(2, title="Else")))
    with pytest.raises(ValueError, match="another reading"):
        A.entries("contents", root)


def test_the_contents_store(root):
    front = entry(None, "Editor's Preface", "iii", level=0)
    two(root, [front, *TALES])
    A.accept("contents", root, commit=True)
    doc = store(root)
    assert [(e["id"], e["level"], e["chapter"], e["number"], e["page_start"], e["ref"])
            for e in doc["entries"]] == [
        ("front.editors-preface", 0, None, None, "III", "1-011"),
        ("secI", 1, "I", "I", 419, "1-011"), ("secI.1", 2, "I", "1", 419, "1-011"),
        ("secI.2", 2, "I", "2", 420, "1-011"), ("secI.3", 2, "I", "3", 420, "1-011"),
        ("secI.4", 2, "I", "4", 422, "1-011"), ("secII", 1, "II", "II", 437, "1-012")]
    assert doc["source"]["resp"] == {"title": "#llm"} and doc["source"]["refs"] == REFS
    from harness.state import load_toc, toc_title_resp
    assert toc_title_resp(root) == "#llm" and len(load_toc(root)) == 7


def test_a_heading_that_is_a_part_of_the_book_is_no_entry(root):
    """Its chapters are level 1 as in any book, each with its part, and no id moves."""
    from test_chapters import _titled

    from harness.state import load_toc
    es = [entry("I", "Myths", None, level=1), entry("I", "Feasts", "13"),
          entry(None, "Whales", "14", level=3),
          entry("II", "Life", None, "1-012", level=1), entry("I", "Houses", "20", "1-012")]
    _titled(root, "Myths", "Life")
    two(root, es)
    A.accept("contents", root, commit=True)
    assert [(e["id"], e["level"], e["chapter"], e["part"]) for e in store(root)["entries"]] == [
        ("secI.I", 1, "I", 1), ("secI.I.1", 2, "I", 1), ("secII.I", 1, "I", 2)]
    assert [e["counted_in"] for e in load_toc(root)] == [1, 1, 2]
    assert "counted_in" not in store(root)["entries"][0]
    _titled(root, "Myths", "Other Things")          # a heading the header does not know
    assert [e["level"] for e in A._toc(es, root)["entries"]] == [1, 2, 3, 1, 2]


def test_a_parts_own_contents_stands_under_its_heading(root):
    """A volume whose parts are papers: its Contents names the parts, and a part prints its own."""
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei/corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><listBibl type="parts">'
        '<bibl n="1"><title>Faces</title></bibl><bibl n="2"><title>Myths</title></bibl>'
        '</listBibl></teiHeader>')
    es = [entry(None, "Introduction", "3", level=0),
          entry("I", "Faces. By A. Boas", "13", level=1),
          entry("II", "Myths. By A. Boas", "25", level=1),
          entry(None, "Index", "443", level=0),
          entry(None, "Editor’s Note", "26", "2-005", level=0),
          entry("I", "The Tribe", "27", "2-005", level=2),
          entry(None, "The Salmon", "83, 86, 88", "2-005", level=3)]
    got = A._toc(es, root)["entries"]
    assert [(e["id"], e["level"], e["number"], e.get("part")) for e in got] == [
        ("front.introduction", 0, None, None), ("secI", 1, None, 1), ("secII.1", 1, None, 2),
        ("secII.I", 1, "I", 2), ("secII.I.1", 2, None, 2), ("front.index", 0, None, None)]
    assert got[4]["page_start"] == 83 and got[4]["pages"] == [83, 86, 88]
    assert "pages" not in got[3]


def test_the_pages_of_a_parts_own_contents_begin_again(root):
    es = [(1, entry("II", "Myths", "443")), (2, entry("I", "The Tribe", "26", "2-005")),
          (3, entry("II", "Literature", "25", "2-005"))]
    assert [x[:7] for x in A._disordered(es)] == ["entry 3"]


def test_an_entry_may_give_several_pages(root):
    put(root, draft([entry("1", "The Salmon", "83, 86, 88"), entry("2", "The Raven", "90", "1-012")]))
    assert not [e for e in A.issues("contents", root)["errors"] if "page" in str(e)]
    put(root, draft([entry("1", "The Salmon", "83, ?"), entry("2", "The Raven", "90", "1-012")]))
    assert "is no page number" in str(A.issues("contents", root)["errors"])


def test_an_entry_with_no_number_is_counted_among_its_sisters(root):
    two(root, [entry("III", "Text", "453", level=1),
               entry(None, "The-One-who-finds-Nothing", "453", "1-012")])
    A.accept("contents", root, commit=True)
    assert [e["id"] for e in store(root)["entries"]] == ["secIII", "secIII.1"]


def test_a_misprint_goes_in_as_a_remark_and_the_page_as_it_should_be(root):
    for said in ("402 => 420", "Seawed => Seaweed; 402 => 420"):     # several are parted so
        two(root, changed(2, page="402", misprint=said))
        A.accept("contents", root, commit=True)
        e = store(root)["entries"][2]
        assert (e["page_start"], e["misprint"]) == (420, said)


def test_what_the_editor_added_to_an_entry_outlives_another_accept(root):
    two(root)
    A.accept("contents", root, commit=True)
    doc = store(root)
    doc["entries"][1]["title_en"] = "x"
    (root / "edition/toc.json").write_text(json.dumps(doc))
    A.accept("contents", root, commit=True)
    assert store(root)["entries"][1]["title_en"] == "x"


def apparatus_leaves(root, *refs):
    (root / "gt/zones").mkdir(parents=True, exist_ok=True)
    (root / "gt/zones/_apparatus.lst").write_text("".join(f"chukchi-{r}.xml\n" for r in refs))


def test_the_run_is_declared(root):
    two(root)
    apparatus_leaves(root, *REFS)
    A.accept("contents", root, commit=True)
    (run,) = store(root, "runs.json")["runs"]
    assert run == {"id": "contents", "kind": "toc", "title": "Contents", "refs": REFS,
                   "source": "edition/toc.json"}
    A.accept("contents", root, commit=True)
    assert len(store(root, "runs.json")["runs"]) == 1
    from harness import apparatus
    assert {e["rule"] for e in apparatus.check(root)["errors"]} <= {"chapter-no-opener",
                                                                    "chapter-no-end"}


def test_a_list_on_part_of_a_page_of_text_is_stored_and_not_served_apart(root):
    two(root)
    apparatus_leaves(root, REFS[0])
    got = A.accept("contents", root, commit=True)
    assert (root / "edition/toc.json").exists() and not (root / "edition/runs.json").exists()
    assert "1-012" in got["run"]


def test_a_store_the_editor_has_is_not_written_over(root):
    two(root)
    (root / "edition/toc.json").write_text(json.dumps({"source": {}, "entries": [{"id": "x"}]}))
    with pytest.raises(ValueError, match="editor's"):
        A.accept("contents", root, commit=True)
    assert store(root)["entries"] == [{"id": "x"}]


def test_approve(root):
    two(root, b=changed(1, page="420"))
    A.accept("contents", root, commit=True)
    with pytest.raises(ValueError, match="asked"):
        A.approve("contents", root, commit=True)
    A.answer("contents", "2", root, field="page", commit=True)
    A.approve("contents", root)
    assert store(root)["source"]["resp"] == {"title": "#llm"}
    A.approve("contents", root, commit=True)
    assert "resp" not in store(root)["source"]


def test_nothing_is_approved_that_the_answers_have_changed_since(root):
    two(root, b=changed(1, page="420"))
    A.accept("contents", root, commit=True)
    A.answer("contents", "2", root, field="page", value="420", commit=True)
    with pytest.raises(ValueError, match="accept"):
        A.approve("contents", root, commit=True)


def test_the_illustrations_store(root):
    two(root, [picture("2-3", "A Uñiˊsak Bowl", "60"),
               picture("I", "A Village", "29", "plate", "1-012")], name="illustrations")
    A.accept("illustrations", root, commit=True)
    doc = store(root, "loi.json")
    assert doc["figures"] == [{"kind": "figure", "numbers": [2, 3], "caption": "A Uñiˊsak Bowl",
                               "folio": 60, "ref": "1-011", "tier1": True,
                               "tier1_spans": ["Uñiˊsak"]}]
    assert doc["plates"] == [{"kind": "plate", "number": "I", "caption": "A Village",
                              "opposite_folio": 29, "ref": "1-012", "segments": ["A Village"],
                              "tier1": False, "tier1_spans": []}]
    assert doc["source"]["resp"] == {"caption": "#llm"}


def work(author, year, title="A Book", cited=(), text=None):
    return {"ref": "1-011", "text": text or f"{author}. {title}. {year}.", "translation": None,
            "lang": "en", "author": author, "title": title, "year": year, "place": None,
            "cited_as": list(cited)}


def test_the_works_store(root):
    two(root, [work("William H. Dall", "1870", cited=["Dall, I", "Dall"]),
               work("Paul Niemann", "1871", "One"), work("Paul Niemann", "1871", "Two"),
               work("A. E. Nordenskiöld", None)], name="works", refs=["1-011"])
    A.accept("works", root, commit=True)
    ws = store(root, "authorities.json")["authorities"]
    assert [w["key"] for w in ws] == ["dall1870", "niemann1871a", "niemann1871b", "nordenskiold"]
    assert ws[0]["cited_as"] == [{"name": "Dall", "volume": "I", "short_title": None},
                                 {"name": "Dall", "volume": None, "short_title": None}]
    assert ws[0]["year"] == 1870 and ws[0]["printed"] == [
        {"ref": "1-011", "folio": None, "lang": "en", "kind": "entry",
         "text": "William H. Dall. A Book. 1870."}]
    live = {"author", "author_printed", "cited_as", "container", "doi", "folio", "in", "key",
            "lang", "note", "place", "printed", "ref", "title", "title_en", "url", "year"}
    assert set(ws[0]) == live
    from harness import authorities
    assert authorities.search(ws, "Dall")[0]["key"] == "dall1870"


def test_a_work_printed_twice_is_one_and_a_rule_is_the_author_above(root):
    first = work("K. Neumann", "1871", "Обзоръ", ["Neumann, I", "Neumann, II"],
                 "К. Нейманъ. Обзоръ. 1871.") | {
        "lang": "ru", "translation": "[K. Neumann. A Survey. 1871.] [Cited, Neumann, I, II.]"}
    second = work("K. Neumann", "1872", "Еще", text="——— Еще. 1872.") | {
        "lang": "ru", "translation": "[——— More. 1872.]"}
    two(root, [first, second], name="works", refs=["1-011"])
    A.accept("works", root, commit=True)
    one, two_ = store(root, "authorities.json")["authorities"]
    assert [(p["kind"], p["lang"], p["text"]) for p in one["printed"]] == [
        ("entry", "ru", "К. Нейманъ. Обзоръ. 1871."),
        ("translation", "en", "[K. Neumann. A Survey. 1871.] [Cited, Neumann, I, II.]")]
    assert [c["volume"] for c in one["cited_as"]] == ["I", "II"]
    assert (one["author_printed"], two_["author_printed"]) == ("named", "rule")
    assert two_["author"] == "K. Neumann" and [
        p["text"] for p in two_["printed"]] == ["Еще. 1872.", "[More. 1872.]"]
    # And read back out of the store it is the entry it was.
    assert A.against_store("works", root) == []


def test_the_commands(root, capsys):
    two(root, b=changed(1, page="420"))
    at = ["--root", str(root)]
    assert main(["apparatus", "doubts", *at]) == 0
    assert "420" in capsys.readouterr().out
    assert main(["apparatus", "answer", "contents", "2", "--field", "page", "--second",
                 "--commit", *at]) == 0
    assert main(["apparatus", "accept", "contents", "--commit", *at]) == 0
    assert main(["apparatus", "approve", "contents", "--commit", *at]) == 0
    doc = store(root)
    assert doc["entries"][1]["page_start"] == 420 and "resp" not in doc["source"]


# --- nobody's work is written over ---------------------------------------------

def edit(root, f, change):
    doc = store(root, f)
    change(doc)
    (root / "edition" / f).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")


def test_a_store_no_reading_made_is_left_alone(root):
    """A list a model read before this command existed says so itself, and is no less somebody's."""
    two(root)
    mine = {"source": {"resp": {"title": "#llm"}, "caveats": ["one"]}, "entries": [{"id": "x"}]}
    (root / "edition/toc.json").write_text(json.dumps(mine))
    with pytest.raises(ValueError, match="not made by"):
        A.accept("contents", root, commit=True)
    assert store(root) == mine


def test_what_is_added_to_a_work_outlives_another_accept(root):
    two(root, [work("Ann Hall", "1870"), work("Paul Orr", "1871")], name="works", refs=["1-011"])
    A.accept("works", root, commit=True)
    more = {"title_en": "In English", "url": {"url": "https://a"}, "doi": {"url": "https://b"},
            "note": "seen"}
    edit(root, "authorities.json", lambda d: (d["authorities"][1].update(more),
                                              d["source"].update(caveats=["mine"]),
                                              d.update(closing="x")))
    A.accept("works", root, commit=True)
    doc = store(root, "authorities.json")
    assert {k: doc["authorities"][1][k] for k in more} == more
    assert doc["source"]["caveats"] == ["mine"] and doc["closing"] == "x"


def test_what_is_added_to_an_illustration_outlives_another_accept(root):
    two(root, [picture("1"), picture("2", "A Bowl")], name="illustrations", refs=["1-011"])
    A.accept("illustrations", root, commit=True)
    edit(root, "loi.json", lambda d: d["figures"][1].update(remark="mine"))
    A.accept("illustrations", root, commit=True)
    assert [f.get("remark") for f in store(root, "loi.json")["figures"]] == [None, "mine"]


def test_an_addition_stays_with_its_entry_when_one_before_it_goes(root):
    es = [entry("I", "Tales", "1", level=1), entry(None, "Raven", "2"), entry(None, "Whale", "3"),
          entry(None, "Seal", "4", "1-012")]
    two(root, es)
    A.accept("contents", root, commit=True)
    edit(root, "toc.json", lambda d: [e.update(title_en=e["title"] + "!") for e in d["entries"][2:]])
    A.answer("contents", "2", root, gone=True, commit=True)
    A.accept("contents", root, commit=True)
    assert [(e["title"], e.get("title_en")) for e in store(root)["entries"]] == [
        ("Tales", None), ("Whale", "Whale!"), ("Seal", "Seal!")]


@pytest.mark.parametrize("change,say", [
    (lambda d: d["entries"].pop(1), "by hand"),
    (lambda d: d["entries"][1].update(page_start=421), "page_start")])
def test_a_hand_change_the_readings_contradict_is_refused(root, change, say):
    two(root, b=changed(1, page="420"))
    A.accept("contents", root, commit=True)
    edit(root, "toc.json", change)
    was = store(root)
    A.answer("contents", "2", root, field="page", value="420", commit=True)
    with pytest.raises(ValueError, match=say):
        A.accept("contents", root, commit=True)
    assert store(root) == was


def test_a_runs_own_title_and_place_are_kept(root):
    two(root)
    apparatus_leaves(root, *REFS)
    A.accept("contents", root, commit=True)
    edit(root, "runs.json", lambda d: d["runs"][0].update(title="Оглавленіе", under="x"))
    A.accept("contents", root, commit=True)
    (run,) = store(root, "runs.json")["runs"]
    assert (run["title"], run["under"]) == ("Оглавленіе", "x")


# --- an answer is kept, and can be changed --------------------------------------

def test_a_bare_answer_keeps_the_ones_before_it(root):
    two(root, b=changed(1, page="420", title="The Dead Brid"))
    A.answer("contents", "2", root, field="title", second=True, commit=True)
    A.answer("contents", "2", root, commit=True)
    e = A.entries("contents", root)[1]
    assert (e["title"], e["page"]) == ("The Dead Brid", "419")


def test_the_editor_may_think_again(root):
    two(root, b=changed(1, page="420"))
    A.answer("contents", "2", root, commit=True)
    A.answer("contents", "2", root, field="page", value="420", commit=True)
    assert A.entries("contents", root)[1]["page"] == "420"
    A.answer("contents", "2", root, gone=True, commit=True)
    assert len(A.entries("contents", root)) == 5
    A.answer("contents", "2", root, field="page", value="419", commit=True)
    assert A.entries("contents", root)[1]["page"] == "419"


def test_two_front_pages_of_one_title(root):
    two(root, [entry(None, "Preface", "iii", level=0), entry(None, "Preface", "v", "1-012", level=0)])
    A.accept("contents", root, commit=True)
    assert [e["id"] for e in store(root)["entries"]] == ["front.preface", "front.preface-2"]


def test_a_list_nobody_has_read_is_not_sound(root, capsys):
    assert main(["apparatus", "check", "contents", "--root", str(root)]) == 1
    assert "not been read" in capsys.readouterr().out


@pytest.mark.parametrize("name,es,f", [
    ("contents", None, "toc.json"), ("illustrations", [picture("1")], "loi.json"),
    ("works", [work("Ann Hall", "1870")], "authorities.json")])
def test_accepting_twice_changes_nothing(root, name, es, f):
    two(root, es, name=name, refs=REFS if es is None else ["1-011"])
    A.accept(name, root, commit=True)
    was = (root / "edition" / f).read_bytes()
    A.accept(name, root, commit=True)
    assert (root / "edition" / f).read_bytes() == was
