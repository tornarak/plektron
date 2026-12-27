"""`edition/lexicon/`: what an editor wrote about one Tier-1 form, and nothing derived.

A file is named by its form's address, lowercase and hashed. The typeable key will not
do: two forms differing only in case are one file on a case-insensitive filesystem.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness import lexicon as lex

FORM = "Kuluˊči"


def entry(root: Path, form: str, *, name: str = "", status: str = "proposed",
          see: str = "", note: str = "a note") -> Path:
    """One entry, at the name `lexicon new` gives it, or at a `name` the gate must
    refuse. No book here prints a word, so each stands as `{=…}`."""
    p = lex.lex_dir(root) / f"{name}.md" if name else lex.path_for(form, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"# {{={form}}}\n\n- status: {status}\n"
                 + (f"- see: {{={see}}}\n" if see else "")
                 + f"\n## editor's note\n\n{note}\n", encoding="utf-8")
    return p


# --- the identity -------------------------------------------------------------

def test_the_identity_is_the_form_and_carries_no_language(tmp_path):
    """A form whose language nobody has ruled on needs an identity too."""
    entry(tmp_path, FORM)
    store = lex.load(tmp_path)
    assert set(store) == {lex.norm_form(FORM)}
    assert ":" not in next(iter(store))


def test_an_absent_store_is_empty_and_not_an_error(tmp_path):
    assert lex.load(tmp_path) == {}
    assert lex.check(tmp_path)["ok"]


def test_a_form_that_is_not_nfd_is_normalized_rather_than_refused(tmp_path):
    """The file is edited by hand, and the fold loses nothing."""
    import unicodedata
    entry(tmp_path, unicodedata.normalize("NFC", "Nordenskiöld"))
    assert unicodedata.normalize("NFD", "Nordenskiöld") in lex.load(tmp_path)


# --- the filesystem -----------------------------------------------------------

def test_forms_differing_only_in_case_are_two_lowercase_files(tmp_path):
    """`Aiˊwan` and `aiˊwan` are both attested. Their addresses share a lowercase
    stem and differ in the hash."""
    a, b = entry(tmp_path, "Aiˊwan"), entry(tmp_path, "aiˊwan")
    assert a != b and a.name == a.name.lower() and b.name == b.name.lower()
    assert lex.check(tmp_path)["ok"]


def test_a_file_not_named_by_its_address_is_refused(tmp_path):
    entry(tmp_path, FORM, name="kulu-c-i")
    got = lex.check(tmp_path)
    assert not got["ok"]
    assert any("its heading's address is" in e for e in got["errors"])


def test_two_files_claiming_one_form_are_refused(tmp_path):
    entry(tmp_path, FORM)
    entry(tmp_path, FORM, name="two")
    got = lex.check(tmp_path)
    assert not got["ok"]
    assert any("already the identity" in e for e in got["errors"])


def test_an_unkeyable_form_is_reported_and_never_fatal(tmp_path):
    """`Kereˊt-kun’s` carries U+2019, which is outside the inventory."""
    entry(tmp_path, "Kereˊt-kun’s")
    got = lex.check(tmp_path)
    assert got["ok"]
    assert [u["form"] for u in got["unkeyable"]] == [
        lex.norm_form("Kereˊt-kun’s")]


def test_the_file_name_is_the_address_and_not_the_key(tmp_path):
    """`handle_key` keeps case and emits `:`, neither safe in a filename."""
    from harness import addresses
    assert lex.path_for(FORM, tmp_path).stem == addresses.lexicon_name(lex.norm_form(FORM))
    assert lex.path_for(FORM, tmp_path).stem.startswith("kuluci-")
    assert ":" not in lex.path_for("Telqäˊp", tmp_path).name


# --- the fields ---------------------------------------------------------------

def test_there_is_no_since_field(tmp_path):
    """Where a form occurs is derived from `gt/ocr/`, never typed."""
    p = lex.lex_dir(tmp_path) / "x.md"
    p.parent.mkdir(parents=True)
    p.write_text(f"# {FORM}\n\n- status: proposed\n- since: 1-042\n"
                 "\n## editor's note\n\nx\n", encoding="utf-8")
    assert "since" not in lex.load(tmp_path)[lex.norm_form(FORM)]


def test_a_dangling_see_is_an_error(tmp_path):
    entry(tmp_path, FORM, see="Čeˊwin")
    got = lex.check(tmp_path)
    assert not got["ok"]
    assert any("resolves to no entry" in e for e in got["errors"])


def test_a_resolving_see_is_not(tmp_path):
    """A `see` is a pointer, not a claim that the two are one word:
    `rulings/as_printed` rules this pair's difference real."""
    entry(tmp_path, "Čeˊwɪn", see="Čeˊwin")
    entry(tmp_path, "Čeˊwin")
    assert lex.check(tmp_path)["ok"]


def test_a_link_is_written_on_its_own_line_above_the_note():
    """`_FIELD`'s trailing whitespace runs on through the blank lines, so a field set
    at the match's end would be glued onto `## editor's note`."""
    text = "# та́ньга\n\n- status: proposed\n\n## editor's note\n\n(unwritten)\n"
    new = lex.set_field(text, "counterpart", "Taˊn˙ñɪt")
    rec = lex.parse(new)
    assert rec["counterpart"] == lex.norm_form("Taˊn˙ñɪt")
    assert rec["note"] == "(unwritten)" and rec["status"] == "proposed"
    again = lex.set_field(new, "counterpart", "taˊn˙ñɪt")      # replaced, not added
    assert again.count("- counterpart:") == 1
    assert lex.parse(again)["counterpart"] == lex.norm_form("taˊn˙ñɪt")


def test_a_link_must_name_a_form_the_other_text_prints(tmp_path, monkeypatch):
    p = entry(tmp_path, "та́ньга")
    p.write_text(lex.set_field(p.read_text(encoding="utf-8"), "counterpart",
                               "Tangit"), encoding="utf-8")
    monkeypatch.setattr(lex, "attested_elsewhere",
                        lambda root: {lex.norm_form("Taˊn˙ñɪt")})
    got = lex.check(tmp_path)
    assert any("no ratified form of the other text" in e for e in got["errors"])
    p.write_text(lex.set_field(p.read_text(encoding="utf-8"), "counterpart",
                               "{=Taˊn˙ñɪt}"), encoding="utf-8")
    assert lex.check(tmp_path)["ok"]


def test_nothing_derived_may_be_written_into_a_file(tmp_path):
    """A `## glosses` section would be a second copy of what the card derives, and
    would go stale."""
    p = lex.lex_dir(tmp_path) / "x.md"
    p.parent.mkdir(parents=True)
    p.write_text(f"# {FORM}\n\n- status: proposed\n- since: 1-042\n"
                 "\n## glosses\n\n\"a bay\"\n", encoding="utf-8")
    with pytest.raises(lex.Malformed, match="derived"):
        lex.load(tmp_path)


def test_the_committed_store_checks_out():
    rep = lex.check(Path(__file__).resolve().parents[2] / "jesup" / "bogoras-chukchi")
    assert rep["entries"], "read an empty store"
    assert rep["ok"], rep["errors"]
