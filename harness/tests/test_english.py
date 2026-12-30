"""Changing a book's English block by block, and what is left to do on it."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness import english as E
from harness import layout, translation
from harness.tests.test_lexicon_tokens import nfd
from harness.tests.test_translation import FORM, LINKED, MADE, PAGE, store, text
from harness.tests.test_translation import english as made

REPO = Path(__file__).resolve().parents[2]
REF = "1-061"
BY = "model:translator"
TAN = nfd("Таньги")


@pytest.fixture
def workspace(tmp_path):
    """A page of the *Materials*' notation, beside a book printing `Taˊn˙ñɪn`."""
    from harness.tests.test_names import small
    root, other = tmp_path / "jesup" / "one", tmp_path / "jesup" / "two"
    for r in (root, other):
        r.mkdir(parents=True)
        (r / "config").mkdir()
        conf = "bogoras-materials" if r == root else "bogoras-chukchee"
        for name in ("handle.json", "keying.json", "marks.json"):
            if (src := REPO / "jesup" / conf / "config" / name).exists():
                (r / "config" / name).write_text(src.read_text())
        rec = json.loads((REPO / "jesup" / conf / "project.json").read_text())
        (r / "project.json").write_text(json.dumps(rec | {"stem": "chukchi"}))
    (tmp_path / "jesup" / "config").mkdir()
    (tmp_path / "jesup" / "workspace.json").write_text(
        (REPO / "jesup" / "workspace.json").read_text())
    for p in (REPO / "jesup" / "config").glob("*.json"):
        (tmp_path / "jesup" / "config" / p.name).write_text(p.read_text())
    small(root, f"Слово {FORM} и Таньги.")
    small(other, "Taˊn˙ñɪn came.")
    for p in list(other.rglob("chukchi-*")):
        p.rename(p.with_name(p.name.replace("chukchi-", "chukchee-")))
    manifest = other / "project.json"
    manifest.write_text(manifest.read_text().replace('"stem": "chukchi"',
                                                     '"stem": "chukchee"'))
    layout._project.cache_clear()            # one process reads a manifest once
    text(root)
    return root


def key(root) -> str:
    from harness.names import key_of
    return "{" + key_of(FORM, root) + "}"


def srcs(root) -> list[str]:
    return [u["src"] for u in translation.units(root, REF)]


def put(root, *changes, role="translate", by=BY, commit=True):
    return E.put(root, REF, list(changes), by, role, commit)


def stored(root) -> dict[str, dict]:
    return {u["src"]: u for u in translation.load(root, REF).get("units", [])}


@pytest.fixture
def done(workspace):
    """The page with all of its English in."""
    a, b, c = srcs(workspace)
    got = put(workspace, E.Change(a, "What a wonder¹!"), E.Change(b, f"{key(workspace)} — force."),
              E.Change(c, "News of the Academy."))
    assert got["errors"] == {} and got["committed"]
    return workspace


# --- one block at a time ----------------------------------------------------------------

def test_english_in_keys_is_filed_as_the_forms_and_says_who_made_it(workspace):
    b = srcs(workspace)[1]
    said = f"{key(workspace)} — of the {{chukchee:Ta'n*n~i_n}} lad."
    assert put(workspace, E.Change(b, said), commit=False)["filed"] == [b]
    assert stored(workspace) == {}
    assert put(workspace, E.Change(b, said))["errors"] == {}
    assert stored(workspace)[b] == {
        "src": b, "kind": "commentary", "en": nfd(f"{FORM} — of the Taˊn˙ñɪn lad."),
        "by": BY, "edited": "", "review": "mz"}
    assert translation.check(workspace, REF)["errors"] == []


def test_a_form_typed_outright_is_refused_with_its_key(workspace):
    b = srcs(workspace)[1]
    got = put(workspace, E.Change(b, f"{FORM} — vital force."))
    assert "write {" in got["errors"][b][0] and stored(workspace) == {}


def test_a_block_with_a_fault_holds_up_no_other(workspace):
    a, b, _ = srcs(workspace)
    got = put(workspace, E.Change(a, "What a wonder¹!"), E.Change(b, "Vital force."))
    assert got["filed"] == [a] and "verbatim" in got["errors"][b][0]
    assert list(stored(workspace)) == [a]


def test_a_fault_elsewhere_on_the_page_holds_up_no_correction(done):
    a, b, _ = srcs(done)
    doc = translation.load(done, REF)
    doc["units"][1]["en"] = "Vital force."
    translation.path_for(done, REF).write_text(translation.text_of(doc))
    assert put(done, E.Change(a, "Wonder¹!"), role="edit")["errors"] == {}
    assert b in put(done, E.Change(b, "Force."), role="edit")["errors"]


def test_blocks_are_kept_in_the_pages_order(workspace):
    a, b, c = srcs(workspace)
    put(workspace, E.Change(c, "News."))
    put(workspace, E.Change(a, "What a wonder¹!"))
    assert list(stored(workspace)) == [a, c]


# --- who did it -------------------------------------------------------------------------

def who(root, src):
    return tuple(stored(root)[src][k] for k in translation.WHO)


def test_each_hand_is_recorded(done):
    a, b, c = srcs(done)
    ed, co = "model:editor", "model:coordinator"
    assert put(done, E.Change(a, "A wonder¹!"), E.Change(b), role="edit", by=ed)["errors"] == {}
    assert who(done, a) == who(done, b) == (BY, ed, "mz")
    assert put(done, E.Change(a), E.Change(b, f"{FORM} — a force."), role="read", by=co
               )["errors"] == {}
    assert who(done, a) == (BY, ed, co) and who(done, b) == (BY, co, co)
    put(done, E.Change(c), role="hand", by="ed")
    assert who(done, c) == (BY, "", "ed")
    put(done, E.Change(c, "Academy news."), role="hand", by="ed")
    assert who(done, c) == (BY, "ed", "ed")


def test_a_translator_never_writes_over_english_there_is(done):
    a = srcs(done)[0]
    assert "already" in put(done, E.Change(a, "Hm¹."), by="model:other")["errors"][a][0]
    # Its own it may set right, until an English editor has had it.
    assert put(done, E.Change(a, "Hm¹."))["errors"] == {}
    put(done, E.Change(a), role="edit")
    assert "already" in put(done, E.Change(a, "Hm, hm¹."))["errors"][a][0]


def test_no_agent_rewords_a_block_the_editor_worded(done):
    a = srcs(done)[0]
    put(done, E.Change(a, "Wonder of wonders¹!"), role="hand", by="ed")
    for role in ("edit", "read"):
        assert "the editor worded" in put(done, E.Change(a, "Hm¹."), role=role)["errors"][a][0]
    # Read through and left, it is theirs still.
    assert put(done, E.Change(a), role="edit")["errors"] == {}
    assert who(done, a) == (BY, "ed", "ed")


def test_a_corrected_source_brings_the_editors_block_back_to_them(done):
    a = srcs(done)[0]
    put(done, E.Change(a, "Wonder of wonders¹!"), role="hand", by="ed")
    page = done / "tei" / "chukchi-1-061.xml"
    page.write_text(page.read_text().replace(nfd("диво!"), nfd("дивы!")))
    new = srcs(done)[0]
    assert new != a
    want = translation.units(done, REF)
    assert E.before(translation.load(done, REF)["units"], want, new)["src"] == a
    assert put(done, E.Change(new, "Wonders¹!"))["errors"] == {}
    assert a not in stored(done)
    assert stored(done)[new]["was"] == "Wonder of wonders¹!" and who(done, new) == (BY, "", "mz")
    put(done, E.Change(new, "Wonders of wonders¹!"), role="hand", by="ed")
    assert "was" not in stored(done)[new]


# --- what an edit may not lose ----------------------------------------------------------

def test_an_edit_keeps_the_footnote_numbers(done):
    a = srcs(done)[0]
    assert "¹" in put(done, E.Change(a, "A wonder!"), role="edit")["errors"][a][0]


def test_an_edit_keeps_the_words_the_editors_note_hangs_on(done):
    from harness.tests.test_rulings import ruled
    a = srcs(done)[0]
    ruled(done, "editorial_note", f"{REF} | {a} | wonder | Said of a miracle.", by="ed")
    assert "hangs on" in put(done, E.Change(a, "A marvel¹!"), role="edit")["errors"][a][0]
    assert put(done, E.Change(a, "Oh wonder¹!"), role="edit")["errors"] == {}


# --- marking a name ---------------------------------------------------------------------

@pytest.mark.parametrize("words, got", [
    ("Tangi", "The {{X|Tangi}} came."), ("the [Tangi] came", None), ("The [Tangi]", "The {{X|Tangi}} came.")])
def test_a_mark_goes_round_the_words_named(words, got):
    if got is None:
        with pytest.raises(ValueError, match="nowhere"):
            E.mark("The Tangi came.", "X", words)
    else:
        assert E.mark("The Tangi came.", "X", words) == got


def test_words_that_stand_twice_must_say_which():
    en = "A lad saw a lad ⟦Tr. ‘lad’ is odd⟧ and {{Y|the lad}} left."
    with pytest.raises(ValueError, match="2 places"):
        E.mark(en, "X", "lad")
    assert E.mark(en, "X", "saw a [lad]") == en.replace("saw a lad", "saw a {{X|lad}}")
    # What a mark holds is read as the reader reads it, and is not marked again.
    assert E.mark(en, "X", "and the lad [left]").endswith("{{X|left}}.")
    with pytest.raises(ValueError, match="nowhere"):
        E.mark(en, "X", "and the [lad]")


@pytest.fixture
def named(tmp_path):
    """English made before either of its block's two names had an entry."""
    text(tmp_path, LINKED)
    units = made(translation.units(tmp_path, REF))
    units[0]["en"] = nfd(f"The Tangi came¹; {FORM} wondered.")
    store(tmp_path, units)
    return tmp_path


def test_names_are_marked_one_at_a_time_and_change_nobodys_work(named):
    a = srcs(named)[0]
    assert E.unmarked(translation.units(named, REF)[0], stored(named)[a]["en"]) == [TAN, FORM]
    got = put(named, E.Change(a, marks=((TAN, "Tangi"),)), role="mark", by="model:x")
    assert got["errors"] == {}
    assert stored(named)[a]["en"].startswith(nfd("The {{Таньги|Tangi}} came"))
    assert who(named, a) == tuple(MADE.values())
    assert "wants a mark" in put(named, E.Change(a, marks=((TAN, "came"),)), role="mark"
                                 )["errors"][a][0]


def test_an_edit_marks_what_is_unmarked_in_its_block(named):
    a = srcs(named)[0]
    assert len(put(named, E.Change(a, nfd("Tangi came¹.")), role="edit")["errors"][a]) == 3
    k = "{te'tke'jun`}"
    got = put(named, E.Change(a, marks=((TAN, "Tangi"), (FORM, FORM))), role="edit")
    assert got["errors"] == {}, k
    assert translation.check(named, REF)["errors"] == []


# --- a doubt ----------------------------------------------------------------------------

def test_a_doubt_is_kept_settled_or_put_down_to_the_source(done):
    a = srcs(done)[0]

    def note(n, keep=False):
        got = put(done, E.Change(a, note=n, keep_note=keep), role="edit")
        assert got["errors"] == {}
        return stored(done)[a].get("note")
    said = {"class": "doubt", "text": "‘wonder’ may be ‘marvel’."}
    assert note(said) == said and note(None, keep=True) == said
    assert note(said | {"class": "source"})["class"] == "source"
    assert note(None) is None
    bad = put(done, E.Change(a, note=said | {"class": "aside"}, keep_note=False), role="edit")
    assert "note" in bad["errors"][a][0]
    assert PAGE
