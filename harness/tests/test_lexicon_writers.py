"""`lexicon new` and `lexicon ratify`, the two verbs that write `edition/lexicon/`.
`test_lexicon_store.py` covers the parser and the gate."""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from harness import lexicon as lex
from harness.cli import _lexicon as L
from harness.names import keyed
from harness.tests.test_lexicon_store import FORM, entry
from harness.tests.test_names import small


@pytest.fixture(autouse=True)
def _book(tmp_path):
    """The page every form below is named off."""
    small(tmp_path, "The Kuluˊči said Aiˊwan and aiˊwan;", "Nordenskiöld: Nobody.")


class _NewArgs:
    """`run_new`'s argument object."""

    def __init__(self, root, form, see="", commit=True):
        self.root, self.form = root, form
        self.see, self.commit = see, commit
        self.json = self.toon = self.pager = False


class _RatifyArgs:
    """`run_ratify`'s argument object."""

    def __init__(self, root, forms, commit=True):
        self.root, self.forms, self.commit = root, list(forms), commit
        self.json = self.toon = self.pager = False


def _new(tmp_path: Path, form: str, **kw) -> int:
    """`form` and `see` as printed, passed by their keys."""
    if kw.get("see"):
        kw["see"] = keyed(kw["see"], tmp_path)
    return L.run_new(_NewArgs(tmp_path, keyed(form, tmp_path), **kw))


def _ratify(tmp_path: Path, forms, **kw) -> int:
    return L.run_ratify(_RatifyArgs(tmp_path, [keyed(f, tmp_path) for f in forms], **kw))


# --- report by default --------------------------------------------------------

def test_a_reported_new_writes_nothing(tmp_path):
    _new(tmp_path, FORM, commit=False)
    assert not lex.path_for(FORM, tmp_path).exists()
    assert not lex.lex_dir(tmp_path).exists(), "not even the directory"
    assert lex.load(tmp_path) == {}


def test_a_reported_ratify_writes_nothing(tmp_path):
    p = entry(tmp_path, FORM)
    before = p.read_text(encoding="utf-8")
    assert _ratify(tmp_path, [FORM], commit=False) == 0
    assert p.read_text(encoding="utf-8") == before
    assert lex.load(tmp_path)[lex.norm_form(FORM)]["status"] == "proposed"


# --- the form reaching the file ----------------------------------------------

def test_the_form_is_nfd_in_the_file_and_not_only_in_the_report(tmp_path):
    """The heading is the identity, so a precomposed one keys an entry nothing can
    address."""
    composed = unicodedata.normalize("NFC", "Nordenskiöld")
    decomposed = unicodedata.normalize("NFD", "Nordenskiöld")
    assert composed != decomposed, "the fixture must actually differ"

    _new(tmp_path, composed)
    # One name whichever spelling arrives: the address is over NFD.
    assert lex.path_for(composed, tmp_path) == lex.path_for(decomposed, tmp_path)
    text = lex.path_for(decomposed, tmp_path).read_text(encoding="utf-8")
    assert decomposed in text
    assert composed not in text
    assert decomposed in lex.load(tmp_path)


def test_new_names_the_file_by_its_address_and_nobody_chooses_it(tmp_path):
    """An address cannot collide for two forms differing only in case."""
    for form in (FORM, "Aiˊwan", "aiˊwan"):
        assert _new(tmp_path, form) == 0
        assert lex.path_for(form, tmp_path).exists()
    assert len(list(lex.lex_dir(tmp_path).glob("*.md"))) == 3
    assert lex.check(tmp_path)["ok"]


def test_an_empty_form_is_refused(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        _new(tmp_path, "   ")
    assert lex.load(tmp_path) == {}


# --- `--see`, and what the pre-flight parse can and cannot catch --------------

def test_a_see_cannot_forge_a_second_field(tmp_path):
    """`--see` is interpolated into the template, and only a form the book prints is."""
    with pytest.raises(ValueError, match="no word"):
        _new(tmp_path, FORM, see="Aiˊwan\n- status: ratified")
    assert not lex.path_for(FORM, tmp_path).exists()


def test_a_dangling_see_is_written_and_left_to_the_gate(tmp_path):
    """`new` does not resolve the pointer, since the entry it names may be minted next;
    `check` does."""
    _new(tmp_path, FORM, see="Nobody")
    assert lex.path_for(FORM, tmp_path).exists()
    got = lex.check(tmp_path)
    assert not got["ok"]
    assert any("resolves to no entry" in e for e in got["errors"])


def test_nothing_is_written_when_the_scaffold_would_not_parse(tmp_path, monkeypatch):
    """The parse comes before the write. No real `--see` can fail it (see
    `test_a_see_cannot_forge_a_second_field`), so the failure is injected."""
    def refuse(text, where="", root=None):
        raise lex.Malformed(f"{where}: injected")

    monkeypatch.setattr(lex, "parse", refuse)
    p = lex.path_for(FORM, tmp_path)
    with pytest.raises(lex.Malformed, match="injected"):
        _new(tmp_path, FORM)
    assert not p.exists()


# --- round trip ---------------------------------------------------------------

def test_a_committed_scaffold_passes_the_store_gate(tmp_path):
    assert _new(tmp_path, FORM) == 0
    got = lex.check(tmp_path)
    assert got["ok"], got["errors"]
    assert got["entries"] == 1 and got["proposed"] == 1

    rec = lex.load(tmp_path)[lex.norm_form(FORM)]
    assert rec["status"] == "proposed"
    assert rec["note"] == "(unwritten)"
    assert rec["see"] == ""


def test_scaffold_then_ratify_round_trips(tmp_path):
    _new(tmp_path, FORM, see="")
    assert _ratify(tmp_path, [FORM]) == 0
    assert lex.load(tmp_path)[lex.norm_form(FORM)]["status"] == "ratified"
    assert lex.check(tmp_path)["ok"]
    assert lex.check(tmp_path)["proposed"] == 0


def test_ratify_resolves_a_composed_form_on_the_command_line(tmp_path):
    """A terminal may compose what is pasted into it."""
    entry(tmp_path, unicodedata.normalize("NFD", "Nordenskiöld"))
    _ratify(tmp_path, [unicodedata.normalize("NFC", "Nordenskiöld")])
    assert lex.load(tmp_path)[unicodedata.normalize("NFD", "Nordenskiöld")][
        "status"] == "ratified"


def test_an_unknown_form_is_refused_before_any_of_the_batch_is_written(tmp_path):
    entry(tmp_path, FORM)
    before = lex.path_for(FORM, tmp_path).read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="no such lexicon entry"):
        _ratify(tmp_path, [FORM, "Nobody"])
    assert lex.path_for(FORM, tmp_path).read_text(encoding="utf-8") == before


# --- not minting over something that exists -----------------------------------

def test_an_existing_file_is_never_overwritten(tmp_path):
    p = entry(tmp_path, FORM, note="a note nobody can regenerate")
    before = p.read_text(encoding="utf-8")
    assert _new(tmp_path, FORM) == 1
    assert p.read_text(encoding="utf-8") == before


# --- ratify, and the field it replaces ----------------------------------------

def test_ratifying_a_ratified_entry_is_a_no_op_row_and_not_a_rewrite(tmp_path):
    p = entry(tmp_path, FORM, status="ratified")
    before = p.read_text(encoding="utf-8")
    mtime = p.stat().st_mtime_ns
    assert _ratify(tmp_path, [FORM]) == 0
    assert p.read_text(encoding="utf-8") == before
    assert p.stat().st_mtime_ns == mtime


def test_ratify_changes_the_field_and_not_a_note_that_quotes_it(tmp_path):
    quoted = "the card read `- status: proposed` until 1904"
    p = entry(tmp_path, FORM, note=quoted)
    _ratify(tmp_path, [FORM])
    text = p.read_text(encoding="utf-8")
    assert "- status: ratified\n" in text
    assert quoted in text, "the note is prose and is not the field"
    assert lex.load(tmp_path)[lex.norm_form(FORM)]["status"] == "ratified"


def test_ratify_is_not_fooled_by_a_field_the_parser_accepts_but_the_literal_misses(
        tmp_path):
    """`- status:proposed`, with no space, parses. `lexicon.set_status` finds the field
    with the parser's own `_FIELD`; a literal search would edit the note instead."""
    p = lex.lex_dir(tmp_path) / "k.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    quoted = "keyed as `- status: proposed` in the first pass"
    p.write_text(f"# {FORM}\n\n- status:proposed\n\n## editor's note\n\n"
                 f"{quoted}\n", encoding="utf-8")
    assert lex.load(tmp_path)[lex.norm_form(FORM)]["status"] == "proposed"

    _ratify(tmp_path, [FORM])
    assert lex.load(tmp_path)[lex.norm_form(FORM)]["status"] == "ratified"
    assert quoted in p.read_text(encoding="utf-8")
