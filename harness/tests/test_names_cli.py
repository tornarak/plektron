"""Every command that takes a form or prose takes the form by its key."""
from __future__ import annotations

import shutil

import pytest

from harness import annotations, editorial, entities, lexicon, rulings
from harness.cli import main
from harness.tests.test_entities import entry
from harness.tests.test_names import MATERIALS, REF, nfd, small

LINES = ("They came to Uweˊlen, where keˊlet and keˊlɪt", "met the reinder.")


@pytest.fixture
def root(tmp_path):
    small(tmp_path, *LINES)
    return tmp_path


def run(root, *argv) -> int:
    try:
        return main([*argv, "--root", str(root)]) or 0
    except SystemExit as e:
        return e.code or 0


needs_dolt = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")


def forms(root, ident):
    return [t["form"] for t in entities.load(root)[ident]["aliases"]]


def test_an_entity_is_named_by_key(root, capsys):
    assert run(root, "entity", "new", "place:uelen", "--canonical", "{Uwe'len} village",
               "--alias", "{Uwe'len}", "--commit") == 0
    rec = entities.load(root)["place:uelen"]
    assert rec["canonical"] == nfd("Uweˊlen village") and forms(root, "place:uelen") == [
        nfd("Uweˊlen")]
    assert run(root, "entity", "new", "place:x", "--canonical", "Uweˊlen", "--commit") == 2
    assert "{Uwe'len}" in capsys.readouterr().err


def test_an_alias_takes_each_spelling_the_book_has(root, capsys):
    entry(root, "being:kele", aliases=[("X", False)])
    for key in ("{ke'let}", "{ke'li_t}"):
        assert run(root, "entity", "alias", "being:kele", key, "--auto", "no",
                   "--note", "beside {Uwe'len}", "--shared", "--commit") == 0
    assert forms(root, "being:kele") == ["X", nfd("keˊlet"), nfd("keˊlɪt")]
    assert "beside {Uwe'len}" in (root / "edition/entities/being/kele.md").read_text()
    assert run(root, "entity", "alias", "being:kele", "keˊlet", "--auto", "no") == 2


def test_a_name_no_book_prints_is_let_through_and_said(root, capsys):
    entry(root, "being:kele", aliases=[("X", False)])
    assert run(root, "entity", "alias", "being:kele", "{=Łódź}", "--auto", "no",
               "--shared", "--commit") == 0
    assert forms(root, "being:kele")[-1] == nfd("Łódź")
    assert nfd("no book prints Łódź") in nfd(capsys.readouterr().err)


def test_an_entity_is_renamed_by_key(root):
    entry(root, "place:x", canonical="X", aliases=[("X", False)])
    assert run(root, "entity", "rename", "place:x", "place:uelen",
               "--canonical", "{Uwe'len}", "--commit") == 0
    assert entities.load(root)["place:uelen"]["canonical"] == nfd("Uweˊlen")


def test_a_lexicon_note_is_named_by_key(root, capsys):
    from harness import lexicon
    assert run(root, "lexicon", "new", "ke'let", "--see", "Uwe'len", "--commit") == 0
    rec = lexicon.load(root)[nfd("keˊlet")]
    assert rec["see"] in (nfd("Uweˊlen"), [nfd("Uweˊlen")])
    assert run(root, "lexicon", "show", "ke'let") == 0
    assert run(root, "lexicon", "ratify", "{ke'let}", "--commit") == 0
    capsys.readouterr()
    assert run(root, "lexicon", "new", "keˊlet") == 2
    assert "{ke'let}" in capsys.readouterr().err


def test_a_lexicon_link_names_the_other_books_form_by_its_key(capsys):
    argv = ["lexicon", "link", "Ta'n.n_1en"]
    assert run(MATERIALS, *argv, "Ta'n*n~i_n") == 0
    assert nfd("Taˊn˙ñɪn") in nfd(capsys.readouterr().out)
    assert run(MATERIALS, *argv, nfd("Taˊn˙ñɪn")) == 2


@needs_dolt
def test_an_erratum_is_named_by_key(root, capsys):
    from harness.text import book
    a, b = [r["line_id"] for r in book(root).lines(REF)]
    assert run(root, "ruling", "create", "--commit") == 0
    assert run(root, "tei", "erratum", REF, "--printed", "reinder", "--line", b,
               "--corrected", "reindeer", "--note", "as {Uwe'len} has", "--commit") == 0
    assert run(root, "tei", "erratum", REF, "--printed", "{ke'let}", "--line", a,
               "--corrected", "{ke'li_t}", "--commit") == 0
    rows = rulings.errata(root)
    assert rows[(REF, a, nfd("keˊlet"))].corrected == nfd("keˊlɪt")
    # ruled again, the misprint is still named, as the print has it
    assert run(root, "tei", "erratum", REF, "--printed", "{ke'let}", "--line", a,
               "--corrected", "{=keˊlêt}") == 0
    capsys.readouterr()
    assert run(root, "tei", "erratum", REF, "--printed", "keˊlɪt", "--line", a,
               "--corrected", "x") == 2
    assert "{ke'li_t}" in capsys.readouterr().err


@needs_dolt
def test_a_seams_and_a_transpositions_note_take_names(root):
    from harness.text import book
    a, b = [r["line_id"] for r in book(root).lines(REF)]
    assert run(root, "ruling", "create", "--commit") == 0
    assert run(root, "tei", "transpose", REF, "--first", a, "--second", b,
               "--note", "of {Uwe'len}", "--commit") == 0
    from harness import rulings_db
    assert rulings_db.read(root, "line_swap")[0]["note"] == nfd("of Uweˊlen")
    assert run(root, "tei", "transpose", REF, "--first", a, "--second", b,
               "--note", "of Uweˊlen") == 2
    assert run(root, "tei", "seam", REF, "--fresh", "--note", "Uweˊlen") == 2


def test_an_annotations_title_takes_a_name(root):
    assert run(root, "annotation", "new", "notice:x", "--title", "On {Uwe'len}",
               "--commit") == 0
    assert run(root, "annotation", "new", "notice:y", "--title", "On Uweˊlen") == 2


@needs_dolt
def test_an_editors_note_takes_names_and_quotes_its_english(root, monkeypatch):
    from harness import translation
    monkeypatch.setattr(translation, "lookup",
                        lambda *_: {"u1": nfd("He went to Zoˊñɪk by sled.")})
    assert run(root, "ruling", "create", "--commit") == 0
    rep = editorial.add(root, REF, "u1", "to Zoˊñɪk", "not {Uwe'len}", "ed", commit=True)
    assert rep["after"] == nfd("to Zoˊñɪk")
    assert editorial.load(root, REF)[0].text == nfd("not Uweˊlen")
    with pytest.raises(ValueError, match="Uwe'len"):
        editorial.add(root, REF, "u1", "", "not Uweˊlen", "ed")


# ------------------------------------------------------------ files edited by hand

def test_what_a_command_writes_is_the_key(root):
    """And every key already there stays one, whoever rewrites the file."""
    assert run(root, "entity", "new", "place:uelen", "--canonical", "{Uwe'len} village",
               "--alias", "{Uwe'len}", "--alias", "{=Łódź}", "--commit") == 0
    p = root / "edition/entities/place/uelen.md"
    keys = "# place:uelen — {Uwe'len} village", "| {Uwe'len} | | no | |", nfd("| {=Łódź} |")
    assert run(root, "entity", "ratify", "place:uelen", "--commit") == 0
    assert run(root, "entity", "alias", "place:uelen", "{ke'let}", "--auto", "no",
               "--note", "beside {Uwe'len}", "--commit") == 0
    assert run(root, "entity", "locate", "place:uelen", "--geo", "66.1 -169.8", "--commit") == 0
    text = p.read_text()
    assert all(k in text for k in (*keys, "| {ke'let} | | no | beside {Uwe'len} |"))
    assert run(root, "entity", "rename", "place:uelen", "place:uwelen", "--canonical",
               "{ke'li_t}", "--commit") == 0
    text = (p.parent / "uwelen.md").read_text()
    assert "# place:uwelen — {ke'li_t}\n" in text and "| {Uwe'len} village | | no |" in text
    assert "ˊ" not in text


def test_a_rename_that_keeps_the_name_keeps_its_key(root):
    entry(root, "place:uelen", canonical="{Uwe'len}")
    assert run(root, "entity", "rename", "place:uelen", "place:uwelen", "--commit") == 0
    assert "# place:uwelen — {Uwe'len}\n" in (
        root / "edition/entities/place/uwelen.md").read_text()


def test_an_annotation_and_a_note_are_written_by_key(root):
    entry(root, "being:kele", aliases=[("X", False)])
    assert run(root, "annotation", "new", "notice:x", "--title", "Of {ke'let}", "--attach",
               "entity:being:kele", "--commit") == 0
    p = root / "edition/annotations/notice/x.md"
    for args in (("attach", "notice:x", "page:1-048"), ("ratify", "notice:x")):
        assert run(root, "annotation", *args, "--commit") == 0
        assert "# notice:x — Of {ke'let}\n" in p.read_text()
    assert annotations.load(root)["notice:x"]["title"] == nfd("Of keˊlet")

    assert run(root, "lexicon", "new", "{ke'let}", "--see", "{Uwe'len}", "--commit") == 0
    p = lexicon.path_for("keˊlet", root)
    assert p.read_text().startswith("# {ke'let}\n") and "- see: {Uwe'len}\n" in p.read_text()
    assert run(root, "lexicon", "ratify", "{ke'let}", "--commit") == 0
    assert p.read_text().startswith("# {ke'let}\n")
    assert lexicon.load(root)[nfd("keˊlet")]["see"] == nfd("Uweˊlen")


def test_the_web_view_writes_keys(root):
    from harness import edition_ui
    assert edition_ui._new({"id": "place:uelen", "canonical": "Uweˊlen",
                            "aliases": ["Uweˊlen"]}, root) == {"ok": True}
    p = root / "edition/entities/place/uelen.md"
    assert "— {Uwe'len}\n" in p.read_text() and "| {Uwe'len} | | no | |" in p.read_text()
    assert edition_ui._ratify("place:uelen", root)["ok"]
    assert "— {Uwe'len}\n" in p.read_text() and "proposed" not in p.read_text()


@pytest.mark.parametrize("group", ["entity", "annotation", "lexicon"])
@pytest.mark.parametrize("said, why", [
    ("{Uwe'lon}", "{Uwe'lon} names no word"),
    ("Uweˊlen", "{Uwe'len}"),
    ("Uwéˊlen", "Uwéˊlen is typed"),
    ("Uwe'len", "without its braces")])
def test_a_check_names_the_line_of_what_is_wrong(root, capsys, group, said, why):
    entry(root, "being:kele", aliases=[("X", False)])
    if group == "entity":
        p = root / "edition/entities/being/kele.md"
    elif group == "annotation":
        p = root / "edition/annotations/notice/x.md"
        p.parent.mkdir(parents=True)
        p.write_text("# notice:x — T\n\n- status: proposed\n- attaches: page:1-048\n\n"
                     "## summary\n\nA.\n")
    else:
        p = lexicon.path_for("keˊlet", root)
        p.parent.mkdir(parents=True)
        p.write_text("# {ke'let}\n\n- status: proposed\n\n## editor's note\n\nA.\n")
    n = len(p.read_text().split("\n"))
    p.write_text(p.read_text() + f"Of {nfd(said)}.\n", encoding="utf-8")
    run(root, group, "check", "--json")
    got = capsys.readouterr().out
    assert f"{p}:{n}: " in got and nfd(why) in nfd(got.encode().decode())
