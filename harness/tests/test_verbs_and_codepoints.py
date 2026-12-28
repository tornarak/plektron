"""`harness/verbs.py`, which serves one entry of `harness/VERBS.md` at a time, and
`harness/codepoints.py`, which names the non-ASCII characters in a line."""
from __future__ import annotations

import pytest

from harness import verbs
from harness.codepoints import non_ascii
from harness.tests.test_cli_surface import _documented

# --- verbs.py, held against the other parser ---------------------------------


def test_the_index_and_the_surface_gate_see_the_same_actions():
    """`verbs.HEAD` and `test_cli_surface._HEADING` are two regexes over the same
    headings. One the first misses is an entry `verbs show` denies exists; one the
    second misses is not gated against the CLI."""
    indexed = set(verbs.lookup("")["actions"])
    gated = {f"{group} {action}" for group, action in _documented()}
    assert indexed == gated, (
        f"the index sees {sorted(indexed - gated)} that the surface gate does not, "
        f"and misses {sorted(gated - indexed)} that it does")


def test_the_empty_query_is_the_whole_list_and_nothing_else():
    """Names and no body text, which would put the whole file in the caller's context."""
    out = verbs.lookup("")
    assert out["query"] == ""
    assert out["text"] == ""
    assert out["actions"] == sorted(out["actions"])
    assert out["actions"], "no actions parsed out of VERBS.md — the heading form moved"


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_whitespace_is_the_empty_query(blank):
    assert verbs.lookup(blank)["text"] == ""


def test_a_group_lookup_carries_the_conventions_block():
    """No entry restates the conventions. `--commit` is looked for besides the heading,
    so an empty stub fails."""
    out = verbs.lookup("lines")
    assert out["query"] == "lines"
    assert len(out["actions"]) > 1
    assert all(a.startswith("lines ") for a in out["actions"])
    assert "## Conventions" in out["text"]
    assert "--commit" in out["text"]
    assert out["actions"] == sorted(out["actions"])
    # Every entry in the group is actually present, not just named.
    for action in out["actions"]:
        assert f"### {action}" in out["text"]


def test_a_single_action_lookup_is_one_entry():
    out = verbs.lookup("reading zoom")
    assert out["actions"] == ["reading zoom"]
    assert out["text"].startswith("### reading zoom")
    assert out["text"].count("\n### ") == 0


def test_an_extra_space_in_the_query_still_resolves():
    assert verbs.lookup("  reading   zoom ")["text"] == verbs.lookup("reading zoom")["text"]


def test_an_unknown_verb_raises_and_names_the_near_misses():
    """An empty result would read as "no such command" when the truth is a typo."""
    with pytest.raises(ValueError) as exc:
        verbs.lookup("zone")
    msg = str(exc.value)
    assert "zone" in msg
    assert "Did you mean" in msg
    assert "zones check" in msg


def test_an_unrecognizable_verb_points_at_the_list():
    with pytest.raises(ValueError) as exc:
        verbs.lookup("xyzzy")
    msg = str(exc.value)
    assert "no argument" in msg
    assert "VERBS.md" in msg


def test_a_missing_reference_fails_loudly(tmp_path):
    """A `--root` pointed somewhere wrong must not read as "no actions"."""
    with pytest.raises(FileNotFoundError) as exc:
        verbs.lookup("", root=tmp_path)
    assert "VERBS.md" in str(exc.value)


def test_entries_slice_at_the_headings(tmp_path):
    """The prose before the first heading belongs to no entry."""
    doc = tmp_path / "harness" / "VERBS.md"
    doc.parent.mkdir(parents=True)
    doc.write_text(
        "# preamble nobody's entry owns\n\n"
        "## Conventions\n\nreport by default, `--commit` writes\n\n"
        "## Groups\n\n"
        "### alpha one\n\nbody of one\n\n"
        "### alpha two\n\nbody of two\n\n"
        "### beta one\n\nbody of three\n",
        encoding="utf-8")
    out = verbs.entries(root=tmp_path)
    assert sorted(out) == ["alpha one", "alpha two", "beta one"]
    assert out["alpha one"] == "### alpha one\n\nbody of one"
    assert "preamble" not in "".join(out.values())
    # Conventions is a `## ` block and stops at the next one, not at the file end.
    conv = verbs.conventions(root=tmp_path)
    assert conv.startswith("## Conventions")
    assert "--commit" in conv
    assert "### alpha one" not in conv


def test_conventions_is_empty_rather_than_wrong_when_absent(tmp_path):
    doc = tmp_path / "harness" / "VERBS.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("### alpha one\n\nbody\n", encoding="utf-8")
    assert verbs.conventions(root=tmp_path) == ""
    assert verbs.lookup("alpha", root=tmp_path)["text"].strip() == "### alpha one\n\nbody"


def test_a_bare_group_heading_does_not_shadow_its_own_group(tmp_path):
    """`HEAD` requires both words: `lookup` tries an action before a group, so an action
    named `reading` would answer for the whole group."""
    doc = tmp_path / "harness" / "VERBS.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("### reading\n\nthe group blurb\n\n### reading zoom\n\nbody\n",
                   encoding="utf-8")
    out = verbs.lookup("reading", root=tmp_path)
    assert out["actions"] == ["reading zoom"]
    assert "reading zoom" in out["text"]


def test_a_digit_in_an_action_name_does_not_overwrite_its_sibling(tmp_path):
    """`HEAD`'s class is `[\\w-]`: with `[a-z-]`, `validate2` would be cut to `validate`
    and replace the real entry."""
    doc = tmp_path / "harness" / "VERBS.md"
    doc.parent.mkdir(parents=True)
    doc.write_text("### tei validate\n\nreal body\n\n### tei validate2\n\nother\n",
                   encoding="utf-8")
    assert verbs.lookup("", root=tmp_path)["actions"] == \
        ["tei validate", "tei validate2"]
    assert "real body" in verbs.lookup("tei validate", root=tmp_path)["text"]


# --- codepoints.py -----------------------------------------------------------


def test_the_small_cap_lookalikes_are_told_apart():
    """`ı` U+0131 against `ɪ` U+026A (`keying_spec.md` §2.3): the letterform does not
    tell them apart."""
    dotless = non_ascii("ı")
    smallcap = non_ascii("ɪ")
    assert dotless == [{"char": "ı", "codepoint": "U+0131",
                        "name": "LATIN SMALL LETTER DOTLESS I"}]
    assert smallcap[0]["codepoint"] == "U+026A"
    assert smallcap[0]["name"] != dotless[0]["name"]


def test_the_apostrophe_and_the_stress_mark_are_told_apart():
    """U+0027 is ASCII and so not listed; the stress mark U+02CA is."""
    assert non_ascii("ke'ti") == []
    marked = non_ascii("keˊti")
    assert [r["codepoint"] for r in marked] == ["U+02CA"]


def test_a_combining_mark_is_its_own_record():
    """Codepoints, not graphemes: `g̣` is `g` + U+0323, and the question is what the mark
    is. The base `g` is ASCII and drops out."""
    out = non_ascii("g̣")
    assert out == [{"char": "̣", "codepoint": "U+0323",
                    "name": "COMBINING DOT BELOW"}]
    assert non_ascii("g̥")[0]["name"] == "COMBINING RING BELOW"


def test_a_multi_mark_form_reports_every_mark_in_order():
    """String order says which mark sits on which base."""
    out = non_ascii("ʟ̣ă")
    assert [r["codepoint"] for r in out] == ["U+029F", "U+0323", "U+0306"]


def test_ascii_is_dropped_whole():
    assert non_ascii("") == []
    assert non_ascii("the well-known 'sacrifice', 1904") == []
    assert non_ascii("\x7f") == []          # DEL, the last ASCII codepoint
    assert non_ascii("\x80")[0]["codepoint"] == "U+0080"


def test_an_unnamed_character_reports_instead_of_raising():
    """`unicodedata.name` raises on a private-use or unassigned codepoint, which is what
    a font-mangled paste contains."""
    out = non_ascii("")
    assert out == [{"char": "", "codepoint": "U+E000", "name": "<unnamed>"}]


def test_an_astral_codepoint_is_one_record():
    out = non_ascii("\U0001D50A")
    assert len(out) == 1
    assert out[0]["codepoint"] == "U+1D50A"


def test_spot_check_names_a_latin_letter_inside_a_cyrillic_word():
    """The tall l and w are keyed Latin inside Cyrillic words, and a Latin lookalike
    slips into Russian; dropping ASCII would hide both."""
    from harness.codepoints import spot_check
    chars = [r["char"] for r in spot_check("пыӈыlте Tоже")]
    assert "l" in chars and "T" in chars
    # A word wholly in Latin script lists its non-ASCII alone.
    assert spot_check("the keˊti line") == non_ascii("the keˊti line")
