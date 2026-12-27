"""Every command that takes a form or prose takes the form by its key."""
from __future__ import annotations

import shutil
import subprocess

import pytest

from harness import editorial, entities, rulings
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
    assert nfd("beside Uweˊlen") in (root / "edition/entities/being/kele.md").read_text()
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


# ------------------------------------------------------------ text expand

def _article(root, text):
    p = root / "note.md"
    p.write_text(nfd(text), encoding="utf-8")
    return p


def test_a_file_edited_by_hand_has_its_names_expanded(root, capsys):
    p = _article(root, "# Of {ke'let}\n\nBeside {Uwe'len}, [[place:x]].\n")
    before = p.read_text()
    assert run(root, "text", "expand", str(p)) == 0
    assert p.read_text() == before
    assert run(root, "text", "expand", str(p), "--commit") == 0
    want = nfd("# Of keˊlet\n\nBeside Uweˊlen, [[place:x]].\n")
    assert p.read_text() == want
    assert run(root, "text", "expand", str(p), "--commit") == 0
    assert p.read_text() == want


def test_a_line_that_names_nothing_is_not_rewritten(root):
    """Composed as its editor saved it, and not this command's to fold."""
    p = root / "note.md"
    p.write_text("na\u00efve\n{Uwe'len}\n", encoding="utf-8")
    assert run(root, "text", "expand", str(p), "--commit") == 0
    assert p.read_text() == "na\u00efve\n" + nfd("Uweˊlen") + "\n"


def test_a_garbled_form_is_refused_with_its_line_and_the_file_untouched(root, capsys):
    p = _article(root, "Of {ke'let}\n\nand Uwéˊlen.\n")
    before = p.read_text()
    assert run(root, "text", "expand", str(p), "--commit", "--json") == 1
    import json
    row, = json.loads(capsys.readouterr().out)["refused"]
    assert row["line"] == 3 and nfd("Uwéˊlen") in row["why"]
    assert p.read_text() == before


def test_what_the_last_commit_holds_is_left_alone(root):
    p = _article(root, "The Zoˊñɪk people.\n")
    assert run(root, "text", "expand", str(p)) == 1
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "note.md"], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)
    assert run(root, "text", "expand", str(p)) == 0


def test_a_json_file_is_a_usage_error(root):
    p = root / "x.json"
    p.write_text("{}")
    assert run(root, "text", "expand", str(p)) == 2



def test_a_name_from_elsewhere_passes_again_before_any_commit(root):
    """The file holds the name bare after the first run, and git does not know it yet."""
    p = _article(root, "The {=Zoˊñɪk} people.\n")
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    assert run(root, "text", "expand", str(p)) == 0           # a report leaves no record
    q = _article(root, "The Zoˊñɪk people.\n")
    assert run(root, "text", "expand", str(q)) == 1
    p = _article(root, "The {=Zoˊñɪk} people.\n")
    for _ in range(2):
        assert run(root, "text", "expand", str(p), "--commit") == 0
        assert p.read_text() == nfd("The Zoˊñɪk people.\n")
    p.write_text(nfd("The Zoˊñɪk and Zaˊñɪk people.\n"))
    assert run(root, "text", "expand", str(p)) == 1
