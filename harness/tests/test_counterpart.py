"""A Materials native form's counterpart in *The Chukchee*, by the text's table.

Against the real `config/counterpart.json` and hand-made *Chukchee* forms. The rule is
`docs/multitext.md`'s, "Counterparts in *The Chukchee*": exact where a derived spelling
is ratified there, near where only a mark, an obscure vowel, an ending or a compound's
part separates them.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest

from harness import counterpart as cp

MATERIALS = Path(__file__).resolve().parents[2] / "jesup" / "bogoras-materials"
CHUKCHEE = ["Kuˊrkɪl", "vaˊɪrg̣ɪn", "Kaˊmak", "Aiñanwaˊt", "Taˊn˙ñɪn",
            "Taˊn˙ñɪn-wêˊthaw", "qor-êmtêˊ-qaˊa-raˊmkɪt", "Meeˊmhɪn", "Kaitakaˊlhɪn",
            "Emeˊmqut"]


def nfd(s):
    return unicodedata.normalize("NFD", s)


@pytest.fixture(scope="module")
def t():
    return cp.table(MATERIALS)


@pytest.fixture(scope="module")
def oidx(t):
    return cp.index_forms({nfd(f): {"form": nfd(f), "refs": {"1-001"},
                                    "lines": [{"ref": "1-001", "line": "3",
                                               "text": f"the {f} line"}]}
                           for f in CHUKCHEE}, t)


@pytest.mark.parametrize("form, status, other", [
    ("Ку́ркыl", "exact", "Kuˊrkɪl"),
    ("ва́ырђын", "exact", "vaˊɪrg̣ɪn"),             # ђ is g̣
    ("кајтака́lђын", "exact", "Kaitakaˊlhɪn"),      # and h, ј is i
    ("кама́к", "near", "Kaˊmak"),                   # the stress on another vowel
    ("Ајӈан̀ва́т", "near", "Aiñanwaˊt"),              # a grave The Chukchee lacks
    ("та́н̀ӈен", "near", "Taˊn˙ñɪn"),                 # е for the obscure ɪ
    ("Мээ́мђына", "near", "Meeˊmhɪn"),               # a Russian ending
    ("wе́т̀һаw", "near", "Taˊn˙ñɪn-wêˊthaw"),         # a part of their compound
    ("ӄор-емте́", "near", "qor-êmtêˊ-qaˊa-raˊmkɪt"),  # our compound, part of theirs
    ("Эмэмку́т", "near", "Emeˊmqut"),               # к for q (allophones); stress elsewhere
    ("терк-арм", "none", None),
])
def test_match(t, oidx, form, status, other):
    m = cp.match(nfd(form), MATERIALS, t, oidx)
    assert m["status"] == status
    if other:
        assert nfd(other) in [r["form"] for r in m["matches"]]
        assert m["matches"][0]["line"].startswith("1-001 l3: ")


def test_the_obscure_vowel_is_never_exact(t, oidx):
    """`е` against *ɪ* may be one vowel written two ways or a different ending, which is
    the editor's to judge."""
    assert cp.match(nfd("та́н̀ӈен"), MATERIALS, t, oidx)["status"] == "near"


def _of(t, **pages):
    return cp.index_forms({nfd(f): {"form": nfd(f), "refs": {f"1-{i:03}" for i in range(n)},
                                    "lines": []} for f, n in pages.items()}, t)


def test_between_equals_the_word_itself_goes_before_a_compound_it_is_in(t):
    """`е́wђанте`, incantations, is *êˊwg̣an* and not *oiwaˊčirg̣-êˊwg̣an*, on as many pages;
    a part of our own compound the same."""
    idx = _of(t, **{"oiwaˊčirg̣-êˊwg̣an": 1, "êˊwg̣an": 1})
    for form in ("е́wђанте", "е́wђан", "кынта̀-е́wђан"):
        m = cp.match(nfd(form), MATERIALS, t, idx)["matches"]
        assert [r["form"] for r in m] == [nfd("êˊwg̣an"), nfd("oiwaˊčirg̣-êˊwg̣an")], form
    more = _of(t, **{"oiwaˊčirg̣-êˊwg̣an": 2, "êˊwg̣an": 1})
    assert cp.match(nfd("е́wђанте"), MATERIALS, t, more)["matches"][0]["pages"] == 2


def test_between_equals_the_whole_compound_goes_before_a_part_of_it(t):
    idx = _of(t, **{"ñew": 1, "vinreˊt-tuˊmg̣ɪn": 1, "ñew-tuˊmg̣ɪt": 1})
    m = cp.match(nfd("ӈэw-ту́мђын"), MATERIALS, t, idx)["matches"]
    assert m[0]["form"] == nfd("ñew-tuˊmg̣ɪt")
    # However many others hold only the one part.
    idx = _of(t, **{f"{x}-qor": 1 for x in ("krɪˊm", "waˊwa", "tɪmñêˊ", "vañqaˊs˙",
                                                 "ñêraˊn-ɪg̣rɪˊm", "g̣aˊlha")},
              **{"qor-êmtêˊ-qaˊa-raˊmkɪt": 1})
    m = cp.match(nfd("ӄор-емте́lын"), MATERIALS, t, idx)["matches"]
    assert m[0]["form"] == nfd("qor-êmtêˊ-qaˊa-raˊmkɪt")


def test_between_equals_the_tables_first_spelling_goes_first_every_time(t):
    """`мӈік` is near both *mñiˊkin* and *mñiˊqin*: `к` is *k* first. The order was a set's,
    so a build now and then gave the other."""
    for c in "mtvprlgn":
        idx = _of(t, **{f"{c}ñiˊqin": 1, f"{c}ñiˊkin": 1})
        form = {"m": "м", "t": "т", "v": "в", "p": "п", "r": "р", "l": "l", "g": "ђ",
                "n": "н"}[c] + "ӈік"
        m = cp.match(nfd(form), MATERIALS, t, idx)["matches"]
        assert [r["form"] for r in m][:1] == [nfd(f"{c}ñiˊkin")], (form, m)


def test_every_pair_carries_its_attestation(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config/counterpart.json").write_text(
        '{"text": "x", "lang": "ckt", "pairs": {"а": "a"}, "_why": {}}', encoding="utf-8")
    with pytest.raises(cp.CounterpartError, match="_why"):
        cp.table(tmp_path)


def test_a_text_without_a_table_has_no_counterparts():
    assert cp.table(MATERIALS.parent / "bogoras-chukchee") is None


def test_what_a_reader_was_shown_is_the_verbs_record(tmp_path):
    """The verb appends the record; it is never the reader's own statement."""
    from conftest import write_project
    root = write_project(tmp_path / "t")
    cp.record_shown("1-031", root, [{"form": "кама́к", "matches": [{"form": "Kaˊmak"}]}])
    cp.record_shown("1-031", root, [{"form": "ва́ырђын", "matches": []}])
    assert cp.shown("1-031", root) == {"Kaˊmak"}
    assert cp.shown("1-032", root) == set()


def test_an_editors_short_element_is_matched_and_glossed(t):
    """`ӄор` and `lые` are under MIN_LETTERS, but the editor lists them: a listed
    element is matched marks aside, near only, and carries its gloss."""
    oidx = cp.index_forms({nfd(f): {"form": nfd(f), "refs": {"1-001"}, "lines": []}
                           for f in ["Lɪˊê-taˊn˙ñɪt", "waˊwa-qor", "pɪˊñɪl"]}, t)
    m = cp.match(nfd("lые-кука́төlӄај"), MATERIALS, t, oidx)
    assert m["status"] == "near"
    assert [r["form"] for r in m["matches"]] == [nfd("Lɪˊê-taˊn˙ñɪt")]
    assert m["glosses"] == [{"element": nfd("lые"), "gloss": "true, genuine"}]
    assert nfd("waˊwa-qor") in [r["form"] for r in
                                cp.match(nfd("ӄор-емте́"), MATERIALS, t, oidx)["matches"]]
    # An unlisted three-letter part is skipped.
    assert cp.match(nfd("пыӈ-кука́"), MATERIALS, t, oidx)["status"] == "none"


def test_an_element_carries_its_gloss_and_why(tmp_path):
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config/counterpart.json").write_text(
        '{"text": "x", "lang": "ckt", "pairs": {"а": "a"}, "_why": {"а": "w"},'
        ' "elements": {"ӄор": {"gloss": "reindeer"}}}', encoding="utf-8")
    with pytest.raises(cp.CounterpartError, match="carries a `gloss` and a `why`"):
        cp.table(tmp_path)


# -- what the edition sets beside a form --------------------------------------

def test_an_attested_counterpart_is_shown_as_the_other_text_prints_it(t, oidx):
    r = cp.reading(nfd("Ку́ркыl"), MATERIALS, t, oidx)
    assert r["status"] == "exact" and r["spelling"] == nfd("Kuˊrkɪl")


def test_a_capitalised_form_prefers_a_capitalised_counterpart(t):
    """`Кэ́lє` is a name, *Keˊlᴇ*, though *keˊlᴇ* is on more pages."""
    forms = {nfd("keˊlᴇ"): 9, nfd("Keˊlᴇ"): 2}
    idx = cp.index_forms({f: {"form": f, "refs": {f"1-{i:03d}" for i in range(n)},
                              "lines": []} for f, n in forms.items()}, t)
    assert cp.reading(nfd("Кэ́lє"), MATERIALS, t, idx)["spelling"] == nfd("Keˊlᴇ")
    assert cp.reading(nfd("кэ́lє"), MATERIALS, t, idx)["spelling"] == nfd("keˊlᴇ")


def test_with_no_counterpart_the_spelling_is_imputed_and_says_where_it_chose(t, oidx):
    r = cp.reading(nfd("Тот-төмwа́ткен"), MATERIALS, t, oidx)
    assert r["status"] == "imputed"
    assert r["spelling"] == nfd("Tot-tɵmwaˊtken")
    # ө is ɵ or o, к is k or q, е is e or ê: the first of each was taken.
    assert set(r["hedged"]) >= {nfd("ө"), "к", "е"}


def test_the_editors_link_wins_over_the_rule(t, oidx):
    """`та́ньга` is *Taˊn˙ñɪt*, which no pair derives: the rule imputes *taˊnga*. A link
    is confirmed whatever the rule says, and keyed by the stem."""
    assert cp.reading(nfd("та́ньга"), MATERIALS, t, oidx)["status"] == "imputed"
    links = {nfd("та́ньга"): nfd("Taˊn˙ñɪt")}
    idx = cp.index_forms({nfd("Taˊn˙ñɪt"): {"form": nfd("Taˊn˙ñɪt"),
                                            "refs": {"1-039", "1-040"}, "lines": []}}, t)
    r = cp.reading(nfd("та́ньга"), MATERIALS, t, idx, links)
    assert (r["status"], r["spelling"], r["pages"]) == ("confirmed", nfd("Taˊn˙ñɪt"), 2)
    assert cp.reading(nfd("та́ньга’ми"), MATERIALS, t, idx, links)["status"] == "confirmed"


def test_an_imputed_spelling_that_leaves_a_glyph_unmapped_is_not_shown(t, oidx):
    """`с̧` is in no pair."""
    assert cp.impute(nfd("ӈаўс̧ӄађо́мкын"), t)["complete"] is False
    assert cp.reading(nfd("ӈаўс̧ӄађо́мкын"), MATERIALS, t, oidx) is None
