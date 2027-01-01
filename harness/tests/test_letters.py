"""The letters a book's key explains: nothing is in force until the editor has ruled each."""
from __future__ import annotations

import json

import pytest

from harness import alphabet, keying
from harness import apparatus_read as A
from harness import letters as L
from harness.cli import main
from harness.dispatch import Unready, queue_refs
from harness.tests.test_apparatus_read import draft, letter, put
from harness.tests.test_apparatus_read import root as root  # noqa: F401

ASPIRATE = letter("‘", "U+2018", gloss="aspiration")
SOFT = letter("·", "U+00B7", gloss="palatalization")
VELAR = letter("ṛ", "U+0072", "U+0323")
LONG = letter("ï", "U+0069", "U+0308", gloss="long glide ie")
PLAIN = letter("f", "U+0066", gloss="bilabial")
SAYS = [{"ref": "1-011", "text": "Sounds are rendered as in my Texts."}]


def read(root, *es, second=None):
    """The key as both readers have it."""
    for f in A.STORES:
        (root / "edition" / f).unlink(missing_ok=True)
    A.draft_path("works", root).unlink(missing_ok=True)
    put(root, draft(es, "alphabet", ["1-011"], says=SAYS))
    put(root, draft(second or es, "alphabet", ["1-011"], says=SAYS), second=True)


def rule(root, item, *more):
    return main(["apparatus", "answer", "alphabet", item, *more, "--commit", "--root", str(root)])


def accept(root):
    return main(["apparatus", "accept", "alphabet", "--commit", "--root", str(root)])


def test_a_letter_the_workspace_calls_a_slip_is_a_letter_here(root):  # noqa: F811
    ws = keying.workspace_rules(root)
    assert "‘" in ws.tier1_traps and "·" in ws.lookalikes          # what it is there
    got = L.notation([ASPIRATE, SOFT], root)
    assert got["inventory"] == {"‘": "LEFT SINGLE QUOTATION MARK", "·": "MIDDLE DOT"}
    held = {t: {c for c, v in got.get(t, {}).items() if "_delete" in v}
            for t in ("lookalikes", "tier1_traps", "lookalike_chars", "lookalike_greps")}
    assert held == {"lookalikes": {"·"}, "tier1_traps": {"‘", "·"}, "lookalike_chars": {"·"},
                    "lookalike_greps": {"‘", "·"}}


def test_a_marked_letter(root):  # noqa: F811
    assert L.notation([VELAR], root) == {}
    got = L.notation([LONG], root)
    assert set(got) == {"orthographic_bases", "_why"}
    assert set(got["orthographic_bases"]["\u0308"]) == {"i"}
    breve = letter("ă", "U+0061", "U+0306", gloss="short a")
    assert set(L.notation([breve], root)["mark_license"]["\u0306"]) == {"a"}


def test_a_plain_letter_changes_nothing(root):  # noqa: F811
    assert L.notation([PLAIN], root) == {}


def test_every_change_says_why_and_loads(root):  # noqa: F811
    read(root, ASPIRATE, SOFT, VELAR, LONG, PLAIN)
    for i in "12345":
        assert rule(root, i) == 0
    assert accept(root) == 0
    doc = json.loads((root / "config/keying.json").read_text(encoding="utf-8"))
    assert all("1-011" in w for w in doc["_why"].values())
    assert "aspiration" in doc["_why"]["tier1_traps.‘"]
    r = keying.rules(root)
    assert {"‘", "·"} <= r.inventory and not {"‘", "·"} & (set(r.tier1_traps) | r.lookalikes)
    assert "i" not in r.orthographic_bases["\u0308"]
    assert keying.workspace_rules(root).tier1_traps["‘"] == "ˊ"     # the others keep theirs


def test_nothing_is_in_force_until_every_letter_is_ruled(root, capsys):  # noqa: F811
    read(root, ASPIRATE, SOFT, VELAR)
    assert L.waiting(root) == ["‘", "·", "ṛ"]
    rule(root, "1")
    rule(root, "3")
    assert L.waiting(root) == ["·"]
    capsys.readouterr()
    assert accept(root) == 1 and "·" in capsys.readouterr().err
    assert not (root / "config/keying.json").exists()
    assert not (root / "edition/alphabet.json").exists()


def test_the_editor_gives_another_character(root):  # noqa: F811
    read(root, ASPIRATE, letter("?", gloss="like Eng. u in hut"))
    assert rule(root, "1", "--as", "U+02BB") == 0
    assert rule(root, "2") != 0                              # nothing was proposed to say yes to
    assert rule(root, "2", "--as", "U+1D1C") == 0
    assert [(e["printed"], e["codepoints"]) for e in A.entries("alphabet", root)] == [
        ("ʻ", ["U+02BB"]), ("ᴜ", ["U+1D1C"])]
    assert rule(root, "1", "--as", "ʻ") != 0                 # a codepoint, never a glyph


def test_a_letter_two_readers_make_differently_is_one_question(root):  # noqa: F811
    other = letter("‘", "U+02BB", gloss="aspiration") | {"printed": "ʻ"}
    read(root, ASPIRATE, PLAIN, second=[other, PLAIN])
    rows = [r for r in A.asked("alphabet", root) if r["item"] == "1"]
    assert [(r["field"], r["first"], r["second"]) for r in rows] == [
        ("codepoints", "U+2018", "U+02BB")]
    rule(root, "1", "--field", "codepoints", "--second")
    assert A.entries("alphabet", root)[0]["printed"] == "ʻ" and L.waiting(root) == ["f"]


def test_no_page_is_queued_meanwhile(root):  # noqa: F811
    read(root, PLAIN)
    with pytest.raises(Unready, match="harness apparatus letters"):
        queue_refs(["1-011"], root)
    rule(root, "1")
    with pytest.raises(Unready, match="harness apparatus accept alphabet"):
        queue_refs(["1-011"], root)
    assert accept(root) == 0
    with pytest.raises(Unready) as e:                        # now for want of its zones
        queue_refs(["1-011"], root)
    assert "apparatus" not in str(e.value) and "zone" in str(e.value)


def test_a_book_with_no_key_read_waits_for_none(root):  # noqa: F811
    assert L.waiting(root) == [] and L.unready(root) == ""


def test_the_sheet(root):  # noqa: F811
    read(root, ASPIRATE, VELAR, LONG, PLAIN)
    page = L.sheet(root).read_text(encoding="utf-8")
    assert page.count("data:image/png;base64,") == 4
    for want in ("U+2018", "LEFT SINGLE QUOTATION MARK", "aspiration", "U+0323",
                 "COMBINING DOT BELOW", "Sounds are rendered as in my Texts."):
        assert want in page
    said = [L.now(e["codepoints"], root) for e in (ASPIRATE, VELAR, LONG, PLAIN)]
    assert "slip" in said[0] and "ˊ" in said[0]
    assert "already" in said[1] and "European names" in said[2] and "plain" in said[3]


def test_the_alphabet_store(root):  # noqa: F811
    read(root, ASPIRATE, VELAR)
    rule(root, "1")
    rule(root, "2")
    assert accept(root) == 0
    doc = json.loads((root / "edition/alphabet.json").read_text(encoding="utf-8"))
    assert [(s["sort"], s["codepoint"], s["ipa"], s["glosses"]) for s in doc["sorts"]] == [
        ("‘", "U+2018", False, [{"key": "key", "text": "aspiration"}]),
        ("ṛ", "U+0072 U+0323", False, [{"key": "key", "text": "velar r"}])]
    assert doc["rules"] == [{"key": "key", "text": SAYS[0]["text"]}]
    assert not (root / "edition/runs.json").exists()         # its leaf is a page of the text
    # Another book's sound values are not this one's.
    assert [s["ipa"] for s in alphabet.chart(root)["sorts"]] == ["", ""]


def test_a_sort_the_store_gives_no_value_has_none_in_the_chart(root):  # noqa: F811
    (root / "edition/alphabet.json").write_text(json.dumps({"sorts": [
        {"sort": "q", "codepoint": "U+0071", "ipa": False, "glosses": []},
        {"sort": "q", "codepoint": "U+0071", "ipa": True, "glosses": []}]}))
    got = [s["ipa"] for s in alphabet.chart(root)["sorts"]]
    assert got[0] == "" and got[1] != ""


def test_a_notation_that_says_otherwise_is_not_written_over(root, capsys):  # noqa: F811
    read(root, ASPIRATE)
    rule(root, "1")
    mine = '{"tier1_traps": {"‘": "ʻ"}, "_why": {"tier1_traps.‘": "1-011"}}'
    (root / "config/keying.json").write_text(mine, encoding="utf-8")
    assert accept(root) == 1 and "tier1_traps" in capsys.readouterr().err
    assert (root / "config/keying.json").read_text(encoding="utf-8") == mine


def test_a_character_turned_down_is_a_slip_for_the_one_chosen(root):  # noqa: F811
    other = letter("ʻ", "U+02BB", gloss="aspiration")
    read(root, ASPIRATE, PLAIN, second=[other, PLAIN])
    rule(root, "1", "--field", "codepoints", "--second")
    rule(root, "2")
    assert accept(root) == 0
    r = keying.rules(root)
    assert r.tier1_traps["‘"] == "ʻ" and "ʻ" not in r.tier1_traps
    assert r.lookalike_greps["‘"] == "U+2018 traps U+02BB"
    assert keying.workspace_rules(root).tier1_traps["‘"] == "ˊ"


def test_a_mark_ruled_plain_ascii_leaves_what_the_workspace_makes_of_the_others(root):  # noqa: F811
    """*The Koryak* rules its pause mark `'`, which both readers proposed as `’`. A `’` in a
    native word is still the stress mark, as in every book of the notation."""
    pause = letter("’", "U+2019", gloss="a full pause between two vowels")
    read(root, pause)
    assert rule(root, "1", "--as", "U+0027") == 0
    assert accept(root) == 0
    assert keying.rules(root).tier1_traps["’"] == "ˊ"


def test_a_mark_turned_down_after_its_letter_is_a_slip_too(root):  # noqa: F811
    """*The Koryak* explains its aspiration on the letters that take it, `b‘ p‘`, where *The
    Eskimo of Siberia* prints the mark alone."""
    read(root, letter("b‘", "U+0062", "U+2018", gloss="have a spirant added"))
    assert rule(root, "1", "--as", "U+0062+U+02BB") == 0
    assert L.turned_down(root) == {"‘": "ʻ"}
    assert accept(root) == 0
    rules = keying.rules(root)
    assert rules.tier1_traps["‘"] == "ʻ" and "ʻ" not in rules.tier1_traps


def test_accept_counts_the_letters(root, capsys):  # noqa: F811
    read(root, ASPIRATE, PLAIN)
    rule(root, "1")
    rule(root, "2")
    assert A.accept("alphabet", root)["entries"] == 2


def test_a_new_letter_gets_a_key_with_it(root):  # noqa: F811
    from harness import marks
    small = letter("ᴜ", "U+1D1C", gloss="like Eng. u in hut")
    other = letter("ʻ", "U+02BB", gloss="aspiration")
    read(root, small, other, VELAR)
    for i in "123":
        rule(root, i)
    assert accept(root) == 0
    t = marks.handle_table(root)
    assert (t.tokens["ᴜ"], t.tokens["ʻ"]) == ("u_", "a_1")
    ws = json.loads((root.parent / "config/handle.json").read_text(encoding="utf-8"))
    assert ws["tokens"].items() <= t.tokens.items() and "ᴜ" not in ws["tokens"]


def test_letters_that_all_have_keys_leave_the_table_alone(root):  # noqa: F811
    read(root, VELAR, PLAIN)
    rule(root, "1")
    rule(root, "2")
    assert accept(root) == 0 and not (root / "config/handle.json").exists()


def test_accepting_letters_leaves_the_other_books_loading(root):  # noqa: F811
    from conftest import write_project

    from harness import marks
    sister = write_project(root.parent / "sister")
    for f in ("keying.json", "keyboard.json", "handle.json"):
        (sister / "config" / f).unlink()
    read(root, letter("ᴜ", "U+1D1C", gloss="like Eng. u in hut"))
    rule(root, "1")
    assert accept(root) == 0
    for book in (root, sister):
        assert keying.rules(book) and marks.handle_table(book)


def sister_of(root):
    from conftest import write_project
    sister = write_project(root.parent / "sister")
    for f in ("keying.json", "keyboard.json", "handle.json"):
        (sister / "config" / f).unlink()
    return sister


def test_a_mark_no_key_can_name_is_refused_before_anything_is_written(
        root, capsys, monkeypatch):  # noqa: F811
    from harness import marks
    monkeypatch.setattr(marks, "MARK_TOKENS", "'.:~)=^*+")      # each of them some mark's
    sister = sister_of(root)
    read(root, letter("å", "U+0061", "U+030A", gloss="open o"))
    rule(root, "1")
    capsys.readouterr()
    assert accept(root) == 1 and "U+030A" in capsys.readouterr().err
    assert not (root / "config/keying.json").exists() and not (root / "config/handle.json").exists()
    assert not (root / "edition/alphabet.json").exists()
    assert marks.handle_table(root) and marks.handle_table(sister)


def test_a_letter_of_the_notation_never_becomes_a_slip(root):  # noqa: F811
    read(root, SOFT, second=[letter("˙", "U+02D9", gloss="palatalization")])
    rule(root, "1")                                          # the first's, U+00B7
    assert accept(root) == 0
    r = keying.rules(root)
    assert "·" in r.inventory and "˙" in r.inventory and "˙" not in r.tier1_traps


def test_a_letter_and_its_mark_can_be_given_by_codepoint(root):  # noqa: F811
    read(root, letter("r", "U+0072"))
    assert rule(root, "1", "--as", "U+0072+U+0323") == 0
    assert A.entries("alphabet", root)[0]["codepoints"] == ["U+0072", "U+0323"]


def test_ruling_a_letter_does_not_settle_what_the_key_says_of_it(root):  # noqa: F811
    read(root, VELAR, second=[VELAR | {"gloss": "velar R"}])
    rule(root, "1")
    assert [(r["item"], r["field"]) for r in A.asked("alphabet", root)] == [("1", "gloss")]


def test_a_letter_ruled_again_is_not_in_force_until_accepted(root):  # noqa: F811
    read(root, ASPIRATE, PLAIN)
    rule(root, "1")
    rule(root, "2")
    assert accept(root) == 0 and L.unready(root) == ""
    rule(root, "1", "--as", "U+02BB")
    assert "accept alphabet" in L.unready(root)
    assert accept(root) == 0 and L.unready(root) == ""
    r = keying.rules(root)                                   # and the first ruling leaves nothing
    assert "ʻ" in r.inventory and "‘" not in r.inventory and r.tier1_traps["‘"] == "ʻ"


def test_a_key_read_again_stops_the_book_again(root):  # noqa: F811
    read(root, PLAIN)
    rule(root, "1")
    assert accept(root) == 0
    for s in (False, True):
        put(root, draft([PLAIN, VELAR], "alphabet", ["1-011"], says=SAYS), second=s)
    A.answers_path("alphabet", root).unlink()
    assert L.unready(root) != ""
    with pytest.raises(Unready):
        queue_refs(["1-011"], root)


def test_a_notation_with_rulings_of_its_own_takes_the_letters_in(root):  # noqa: F811
    read(root, ASPIRATE)
    rule(root, "1")
    mine = {"inventory": {"ᵘ": "x"}, "_why": {"inventory.ᵘ": "1-011"}}
    (root / "config/keying.json").write_text(json.dumps(mine), encoding="utf-8")
    table = json.loads((root.parent / "config/handle.json").read_text(encoding="utf-8"))
    table["tokens"]["ᵘ"] = "u_1"
    (root / "config/handle.json").write_text(json.dumps(table), encoding="utf-8")
    assert accept(root) == 0
    assert {"ᵘ", "‘"} <= keying.rules(root).inventory and L.unready(root) == ""


def test_what_the_key_says_can_be_put_right(root):  # noqa: F811
    read(root, PLAIN)
    rule(root, "1")
    assert rule(root, "says", "--field", "text", "--value", "As in my Texts.") == 0
    assert accept(root) == 0
    doc = json.loads((root / "edition/alphabet.json").read_text(encoding="utf-8"))
    assert [r["text"] for r in doc["rules"]] == ["As in my Texts."]


def test_a_dozen_new_letters_all_find_a_key(root):  # noqa: F811
    from harness import marks
    new = [letter(c, f"U+{ord(c):04X}", gloss="like it") for c in "ɓɗɠɦɬɮɱɲɳɸɹɻ"]
    read(root, *new)
    for i in range(1, 13):
        rule(root, str(i))
    assert accept(root) == 0
    t = marks.handle_table(root).tokens
    assert len({t[e["printed"]] for e in new}) == 12


def test_accepting_the_letters_twice_changes_nothing(root):  # noqa: F811
    read(root, ASPIRATE, VELAR)
    rule(root, "1")
    rule(root, "2")
    files = [root / "edition/alphabet.json", root / "config/keying.json", root / "config/handle.json"]
    accept(root)
    was = [f.read_bytes() for f in files]
    accept(root)
    assert [f.read_bytes() for f in files] == was
