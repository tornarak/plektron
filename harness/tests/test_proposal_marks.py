"""`proposal marks`, the character-distribution check. Four traps in it:

- `g̣` is `g` + U+0323, so every dotted `g` also contains a bare one, which has to be
  subtracted or the `rare` arm switches itself off.
- Folding case must suppress `äˊmmê`/`Äˊmmê` and must not suppress `I`/`ɪ`.
- The prior always leaves out the page under test: after `restore` its ground truth
  descends from its own proposal.
- Shares count types, not tokens, so one word repeated is not a distribution.
"""
from __future__ import annotations

import json
import unicodedata

import pytest
from conftest import jesup_rules
from test_figure_pairing import _fig_alto, _readings
from test_generate import ruled

from harness.marks import (
    MarksConfigError,
    fold,
    is_medial,
    load_config,
    marks,
    sites,
)
from harness.rulings import Malformed

R = jesup_rules()

DOT = "̣"          # U+0323 combining dot below
G_DOT = "g" + DOT
CFG = {
    "contrasts": [
        {"name": "g-dot", "expected": G_DOT, "confusable": "g",
         "position": "any", "spec": "5.1"},
        {"name": "smallcap-i", "expected": "ɪ", "confusable": "i",
         "position": "any", "spec": "5.2"},
        {"name": "smallcap-I", "expected": "ɪ", "confusable": "I",
         "position": "initial", "spec": "5.2"},
    ],
    "rare_max_pct": 10.0,
    "min_types": 5,
}


def nfd(s):
    return unicodedata.normalize("NFD", s)


def _config(root, cfg=None):
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "marks.json").write_text(
        json.dumps(cfg or CFG, ensure_ascii=False), encoding="utf-8")


def _proposal(root, ref, lines, name="proposal"):
    d = root / "review" / ref
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(
        json.dumps({"lines": {str(i): {"text": nfd(t)} for i, t in enumerate(lines)}},
                   ensure_ascii=False), encoding="utf-8")


def _gt(root, ref, lines):
    """A ground-truth ALTO, one String per line; it feeds the prior."""
    d = root / "gt" / "ocr"
    d.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextLine ID="mz_{ref}_l{i}"><String CONTENT="{nfd(t)}"/></TextLine>'
        for i, t in enumerate(lines))
    (d / f"chukchi-{ref}.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page>'
        f"<PrintSpace><TextBlock ID=\"b1\">{body}</TextBlock></PrintSpace>"
        "</Page></Layout></alto>", encoding="utf-8")


# --- the bare-site subtraction ------------------------------------------------

def test_a_dotted_g_is_not_also_a_bare_g():
    c = CFG["contrasts"][0]
    exp, bare = sites(nfd("vaˊɪrg̣ɪt"), c, R)
    assert len(exp) == 1
    assert bare == []


def test_a_bare_g_is_counted_bare():
    exp, bare = sites(nfd("vaˊɪrgɪt"), CFG["contrasts"][0], R)
    assert exp == []
    assert len(bare) == 1


def test_disjoint_contrasts_are_unaffected_by_the_subtraction():
    """`ɪ` does not contain `i`, so both sides count."""
    exp, bare = sites(nfd("miluteˊmkɪn"), CFG["contrasts"][1], R)
    assert len(exp) == 1 and len(bare) == 1


# --- position -----------------------------------------------------------------

def test_the_position_predicate_agrees_with_medial_caps():
    """`is_medial` generalises `detectors.medial_cap_positions` to the small caps. In
    `Hɪtoˊ-Lap` an element-initial capital in a compound is medial."""
    from harness.detectors import medial_cap_positions

    for tok in ("Iluˊkälin", "ᵉIᵋñɪt-qeˊñu", "Eleˊ-yiˊᵋlhɪn", "ČêˊLo-maˊᵋqɪm",
                "Hɪtoˊ-Lap", "Baffin-Land"):
        t = nfd(tok)
        mine = {i for i, ch in enumerate(t) if ch in "AEIL" and is_medial(t, i, R)}
        assert mine == set(medial_cap_positions(t, R)), tok


def test_an_initial_scoped_contrast_ignores_a_medial_confusable():
    c = CFG["contrasts"][2]          # smallcap-I, position: initial
    assert sites(nfd("ČêˊLo"), {**c, "confusable": "L"}, R)[1] == []


def test_an_initial_scoped_contrast_counts_a_word_initial_confusable(tmp_path):
    """Word-medial uppercase belongs to MEDIAL_CAPS, which cannot see this position."""
    assert len(sites(nfd("Iᵋplɪˊlɪ"), CFG["contrasts"][2], R)[1]) == 1


# --- ending ---------------------------------------------------------------------
# The 1900 *Materials*' `ђ`/`ӄ` (its config/marks.json): no mark separates the two,
# only the ending, so a contrast can be scoped to one.

DJE_YN = {"name": "dje-yn", "expected": "ђ", "confusable": "ӄ", "position": "any",
          "ending": ["ын"]}
QA_ADJ = {"name": "qa-adj", "expected": "ӄ", "confusable": "ђ", "position": "any",
          "ending": ["ін", "ен"], "prefix": ["ны", "ні", "не"]}


@pytest.mark.parametrize("tok, exp, conf", [
    ("мі́рђын", 1, 0), ("мі́рӄын", 0, 1),       # 1-175, the editor's correction
    ("ӈэ̀w-мі́рӄын", 0, 1),                     # a compound's last element
    ("Ӄаја́ӄан", 0, 0),                         # no -ын: out of scope
    ("ђытһа̀-е̂́lђын", 1, 0),                    # the initial ђ is not in it
    ("мі́рђын’омъ", 1, 0),                      # the stem boundary ends the word
])
def test_an_ending_scopes_the_letter_before_it(tok, exp, conf):
    e, c = sites(nfd(tok), DJE_YN, R)
    assert (len(e), len(c)) == (exp, conf)


@pytest.mark.parametrize("tok, exp, conf", [
    ("ныкіlвэ́јӄін", 1, 0), ("нена́реӄен", 1, 0), ("ныкіlвэ́јђін", 0, 1),
    ("му́рђін", 0, 0),       # no prefix: no prior, so no site
    ("а̂ӄӓlыlэ́тӄін", 0, 0),
])
def test_a_prefix_scopes_an_ending_to_its_words(tok, exp, conf):
    e, c = sites(nfd(tok), QA_ADJ, R)
    assert (len(e), len(c)) == (exp, conf)


def test_an_ending_scoped_contrast_does_not_fold_the_letter_elsewhere():
    """`fold` collapses an axis everywhere; for an ending that would bucket
    `Мырђ-` with `Мырӄ-` on a contrast whose count says nothing about them."""
    assert fold(nfd("Мырђ"), [DJE_YN]) != fold(nfd("Мырӄ"), [DJE_YN])


def test_an_ending_is_a_list_and_a_prefix_needs_one(tmp_path):
    _config(tmp_path, {**CFG, "contrasts": [{**DJE_YN, "ending": "ын"}]})
    with pytest.raises(MarksConfigError, match="ending"):
        load_config(tmp_path)
    _config(tmp_path, {**CFG, "contrasts": [{**QA_ADJ, "ending": None}]})
    with pytest.raises(MarksConfigError, match="prefix"):
        load_config(tmp_path)


def test_the_materials_config_loads():
    from conftest import JESUP_KEYING
    assert {c["name"] for c in load_config(JESUP_KEYING.parents[1] / "bogoras-materials")["contrasts"]} \
        >= {"dje-ending-yn", "qa-diminutive", "qa-adjective"}


# --- the fold -----------------------------------------------------------------

def test_smallcap_i_has_no_case_mapping():
    """The Unicode property the whole suppression rests on."""
    assert "I".casefold() == "i"
    assert "ɪ".casefold() == "ɪ"
    assert "Ä".casefold() == "ä".casefold()


def test_the_fold_buckets_the_two_spellings_together():
    cs = CFG["contrasts"]
    assert fold(nfd("neˊlyiᵋ"), cs) == fold(nfd("neˊlyɪᵋ"), cs)
    assert fold(nfd("Iᵋplɪˊlɪ"), cs) == fold(nfd("ɪᵋplɪˊlɪ"), cs)


def _conflict_folds(tmp_path, batch_lines, gt_lines=()):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", batch_lines)
    if gt_lines:
        _gt(tmp_path, "1-002", gt_lines)
    return {c["fold"] for c in marks(["1-001"], tmp_path)["conflict"]}


def test_conflict_fires_on_two_spellings_of_one_word(tmp_path):
    assert _conflict_folds(tmp_path, ["neˊlyiᵋ neˊlyɪᵋ"])


def test_conflict_fires_on_uppercase_against_smallcap(tmp_path):
    assert _conflict_folds(tmp_path, ["Iᵋplɪˊlɪ ɪᵋplɪˊlɪ"])


def test_conflict_is_silent_on_a_capitalization_only_pair(tmp_path):
    assert _conflict_folds(tmp_path, ["äˊmmê Äˊmmê"]) == set()


def test_conflict_sees_the_store_as_a_second_witness(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"])
    hits = marks(["1-001"], tmp_path)["conflict"]
    # One row per (fold, form, ref).
    assert len(hits) == 2
    assert {h["source"] for h in hits} == {"batch", "store"}
    assert all(h["in_batch"] is False for h in hits)
    store = next(h for h in hits if h["source"] == "store")
    assert store["form"] == unicodedata.normalize("NFC", nfd("vaˊɪrg̣ɪt"))
    assert store["ref"] == "1-002"
    # The prior is (ref, token), with no line attached.
    assert store["lines"] == ""
    batch = next(h for h in hits if h["source"] == "batch")
    assert batch["ref"] == "1-001" and batch["lines"]


def test_conflict_ignores_a_store_only_disagreement(tmp_path):
    """The store's own inconsistencies would bury the batch's."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["qeˊñu"])
    _gt(tmp_path, "1-002", ["neˊlyiᵋ neˊlyɪᵋ"])
    assert marks(["1-001"], tmp_path)["conflict"] == []


# --- the prior ----------------------------------------------------------------

def test_the_prior_excludes_the_page_under_test(tmp_path):
    """A revision re-reads a page whose ground truth descends from this proposal."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    _gt(tmp_path, "1-001", ["vaˊɪrgɪt"] * 20)     # the page's own gt
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    rows = [r for r in marks(["1-001"], tmp_path)["ratio"] if r["contrast"] == "g-dot"]
    # 1-002 alone; counting 1-001's own would make it 50%.
    assert {r["prior_pct"] for r in rows} == {100.0}
    assert marks(["1-001"], tmp_path)["prior_pages"] == 1


def test_an_empty_store_leaves_every_arm_silent_rather_than_confident(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    rep = marks(["1-001"], tmp_path)
    assert rep["rare"] == [] and rep["conflict"] == []
    assert {r["outside"] for r in rep["ratio"]} == {"?"}


# --- rare ---------------------------------------------------------------------

def test_rare_groups_a_repeated_slip_into_one_weighted_row(tmp_path):
    """A keyer repeats a mistake along the page; four rows would read as four signals."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt", "vaˊɪrgɪt", "x", "vaˊɪrgɪt vaˊɪrgɪt"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    rare = marks(["1-001"], tmp_path)["rare"]
    assert len(rare) == 1
    assert rare[0]["count"] == 4
    assert rare[0]["lines"] == "0 1 3 3"


def test_rare_is_silent_when_the_confusable_is_not_corpus_rare(tmp_path):
    """Which contrasts this arm reaches comes from the prior. Plain `i` is common, so
    `ratio` and `conflict` carry `smallcap-i`."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["miluteˊmkin"])
    _gt(tmp_path, "1-002", ["miluteˊmkɪn", "tiˊntin"] * 10)
    assert marks(["1-001"], tmp_path)["rare"] == []


def test_rare_max_is_overridable(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["miluteˊmkin"])
    _gt(tmp_path, "1-002", ["miluteˊmkɪn", "tiˊntin"] * 10)
    assert marks(["1-001"], tmp_path, rare_max=99.0)["rare"]


# --- ratio --------------------------------------------------------------------

def _ratio(rep, scope, contrast):
    return next(r for r in rep["ratio"]
                if r["scope"] == scope and r["contrast"] == contrast)


def test_ratio_counts_types_not_tokens(tmp_path):
    """Repeating the one plain-`i` form four times does not move the share; per token it
    would drop from 75% to 43%."""
    _gt(tmp_path, "1-002", ["ɪnpɪ"] * 20)
    _config(tmp_path)
    shares = []
    for n in (1, 4):
        _proposal(tmp_path, "1-001", ["Pehiˊttin"] * n + ["ɪˊčve tuˊmg̣ɪt ᴇnmɪ"])
        row = _ratio(marks(["1-001"], tmp_path, min_types=1), "1-001", "smallcap-i")
        shares.append(row["expected_pct"])
        assert row["types"] == 4
    assert shares[0] == shares[1] == 75.0


def test_a_single_ref_gets_no_pooled_row(tmp_path):
    """`ALL` over one ref would restate that ref's own row."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["qeˊñu"])
    assert not [r for r in marks(["1-001"], tmp_path)["ratio"]
                if r["scope"] == "ALL"]


def test_a_single_ref_reports_its_rows_however_thin(tmp_path):
    """There is no pooled row to fall back on, and an empty table reads as a clean one."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["ɪˊčve"])
    _gt(tmp_path, "1-002", ["ɪnpɪ"] * 20)
    row = _ratio(marks(["1-001"], tmp_path), "1-001", "smallcap-i")
    assert row["types"] < CFG["min_types"]
    assert row["outside"] == "?"


def test_several_refs_pool_and_drop_the_thin_ones(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["ɪˊčve"])                       # thin
    _proposal(tmp_path, "1-003", ["ɪnpɪ ɪˊlhɪn tiˊntin miluˊti Leˊutti"])
    _gt(tmp_path, "1-002", ["ɪnpɪ", "tiˊntin"] * 10)
    _gt(tmp_path, "1-004", ["ɪˊlhɪn", "miluˊti"] * 10)
    rep = marks(["1-001", "1-003"], tmp_path)
    scopes = {r["scope"] for r in rep["ratio"] if r["contrast"] == "smallcap-i"}
    assert scopes == {"1-003", "ALL"}
    assert _ratio(rep, "ALL", "smallcap-i")["types"] == 6


def test_min_types_is_overridable(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["ɪˊčve"])
    _gt(tmp_path, "1-002", ["ɪnpɪ", "tiˊntin"] * 10)
    _gt(tmp_path, "1-003", ["ɪnpɪ", "ɪˊlhɪn"] * 10)
    rep = marks(["1-001"], tmp_path, min_types=1)
    assert _ratio(rep, "1-001", "smallcap-i")["outside"] != "?"


def test_a_band_of_one_sample_is_no_band(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["miluteˊmkin"])
    _gt(tmp_path, "1-002", ["ɪnpɪ", "tiˊntin"] * 10)
    row = _ratio(marks(["1-001"], tmp_path, min_types=1), "1-001", "smallcap-i")
    assert row["band_n"] == 1
    assert row["outside"] == "?"


def test_the_band_does_not_move_with_how_many_refs_were_passed(tmp_path):
    """A page's verdict must not depend on what it is run alongside."""
    _config(tmp_path)
    for ref in ("1-001", "1-003"):
        _proposal(tmp_path, ref, ["ɪnpɪ ɪˊlhɪn tiˊntin miluˊti Leˊutti"])
    for i, forms in enumerate(("ɪnpɪ ɪˊlhɪn ɪˊčve ɪrgɪn ɪˊttɪ",
                               "tiˊntin miluˊti Leˊutti ruˊltin Pehiˊtti") * 3):
        _gt(tmp_path, f"2-{i:03d}", [forms])
    one = _ratio(marks(["1-001"], tmp_path), "1-001", "smallcap-i")
    two = _ratio(marks(["1-001", "1-003"], tmp_path), "1-001", "smallcap-i")
    assert (one["gt_min_pct"], one["gt_max_pct"], one["band_n"]) == \
           (two["gt_min_pct"], two["gt_max_pct"], two["band_n"])


def test_a_shared_lean_shows_up_in_the_pooled_row(tmp_path):
    """Every job leaning one way is the prompt or the keying spec, not a reader, and each
    page alone may sit inside the per-page band."""
    _config(tmp_path)
    for ref in ("1-001", "1-003", "1-005"):
        _proposal(tmp_path, ref, ["tiˊntin miluˊti Leˊutti ruˊltin Pehiˊtti"])
    for i in range(6):
        _gt(tmp_path, f"2-{i:03d}", ["ɪnpɪ ɪˊlhɪn ɪˊčve ɪrgɪn ɪˊttɪ"])
    row = _ratio(marks(["1-001", "1-003", "1-005"], tmp_path), "ALL", "smallcap-i")
    assert row["expected_pct"] == 0.0
    assert row["prior_pct"] == 100.0
    assert row["outside"] == "low"


# --- pages, and the ASCII-degraded reading ------------------------------------

def test_a_page_with_no_tier1_tokens_reports_a_row_of_zero(tmp_path):
    """A reading degraded all the way to ASCII leaves every other table empty, so the
    sample size is always reported."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["the wife's sister is on the same lake shore"])
    rep = marks(["1-001"], tmp_path)
    assert rep["pages"] == [{"ref": "1-001", "source": "review/1-001/proposal.json",
                             "tokens": 0, "types": 0}]
    assert rep["rare"] == [] and rep["conflict"] == []


def test_decisions_reads_the_other_file(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    _proposal(tmp_path, "1-001", ["vaˊɪrg̣ɪt"], name="decision")
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    assert marks(["1-001"], tmp_path)["rare"]
    assert marks(["1-001"], tmp_path, decisions=True)["rare"] == []


def test_a_missing_source_refuses_naming_the_path(tmp_path):
    """A page may be adjudicated and have no proposal (`2-030`)."""
    _config(tmp_path)
    with pytest.raises(FileNotFoundError, match="review/1-001/proposal.json"):
        marks(["1-001"], tmp_path)


# --- the config ---------------------------------------------------------------

def test_a_missing_config_raises(tmp_path):
    with pytest.raises(MarksConfigError, match="no marks config"):
        load_config(tmp_path)


@pytest.mark.parametrize("mutate,match", [
    (lambda c: c.__setitem__("contrasts", []), "non-empty list"),
    (lambda c: c["contrasts"][0].pop("position"), "missing 'position'"),
    (lambda c: c["contrasts"][0].__setitem__("position", "final"), "'any' or 'initial'"),
    (lambda c: c["contrasts"][0].__setitem__("expected", "ġ"), "not NFD"),
    (lambda c: c["contrasts"][0].__setitem__("confusable", "gh"), "one character"),
    (lambda c: c.__setitem__("min_types", 0), "positive int"),
    (lambda c: c.__setitem__("rare_max_pct", -1.0), "positive float"),
])
def test_a_malformed_config_raises_rather_than_defaulting(tmp_path, mutate, match):
    """A contrast dropped for a bad field would look like a clean batch."""
    cfg = json.loads(json.dumps(CFG))
    mutate(cfg)
    _config(tmp_path, cfg)
    with pytest.raises(MarksConfigError, match=match):
        load_config(tmp_path)


def test_the_shipped_config_loads_and_is_nfd():
    """A precomposed entry would match nothing."""
    from pathlib import Path

    cfg = load_config(Path("."))
    assert [c["name"] for c in cfg["contrasts"]][:2] == ["g-dot", "caron-c"]
    assert cfg["contrasts"][0]["expected"] == G_DOT


# --- folded into `proposal check` ---------------------------------------------

def test_check_gates_on_a_rare_form(tmp_path):
    from harness.proposal_check import check

    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    issues = check(tmp_path / "review/1-001/proposal.json", "1-001", tmp_path)
    assert [i for i in issues if i["issue"].startswith("rare form")]


def test_check_without_a_ref_skips_the_corpus_arms(tmp_path):
    """Without a ref there is no page to leave out of the prior."""
    from harness.proposal_check import check

    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    assert not [i for i in check(tmp_path / "review/1-001/proposal.json")
                if i["issue"].startswith("rare form")]


def test_check_leaves_the_suffix_witness_alone(tmp_path):
    """A bare `-gɪn` is reported twice on purpose: `suffix_mark_flags` judges the shape,
    the rare-form arm the corpus share, and they are two witnesses."""
    from harness.proposal_check import check

    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪn"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪn"] * 20)
    issues = check(tmp_path / "review/1-001/proposal.json", "1-001", tmp_path)
    on_line_0 = [i["issue"] for i in issues if i["line"] == "0"]
    assert any(i.startswith("rare form") for i in on_line_0)
    assert any(i.startswith("bare suffix") for i in on_line_0)


def test_check_reports_a_repeated_form_once_naming_the_other_lines(tmp_path):
    from harness.proposal_check import check

    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt", "x", "vaˊɪrgɪt"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    rare = [i for i in check(tmp_path / "review/1-001/proposal.json", "1-001",
                             tmp_path) if i["issue"].startswith("rare form")]
    assert len(rare) == 1
    assert rare[0]["line"] == "0"
    assert "lines 2" in rare[0]["detail"]


def test_check_survives_a_clone_with_no_marks_config(tmp_path):
    """The checks that need no corpus still run."""
    from harness.proposal_check import check

    _proposal(tmp_path, "1-001", ["a'b"])
    assert check(tmp_path / "review/1-001/proposal.json", "1-001", tmp_path)


def test_every_cell_is_scalar_so_the_toon_tables_stay_tabular(tmp_path):
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["vaˊɪrgɪt neˊlyiᵋ neˊlyɪᵋ"])
    _gt(tmp_path, "1-002", ["vaˊɪrg̣ɪt"] * 20)
    rep = marks(["1-001"], tmp_path)
    for table in ("pages", "rare", "conflict", "ratio"):
        assert rep[table], table
        for rec in rep[table]:
            for v in rec.values():
                assert isinstance(v, (str, int, float, bool)), (table, rec)


# --- the ground-truth arm, and the ruling it can consult ----------------------

def _printed_so(root, *rows):
    """`line | form` rows of `rulings/as_printed.md`."""
    ruled(root, "as_printed", *rows, note="the book's own (139135f)")


def test_gt_conflicts_finds_a_word_the_store_spells_two_ways(tmp_path):
    from harness.marks import gt_conflicts

    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ here", "and neˊlyɪᵋ", "plain english"])
    rep = gt_conflicts(tmp_path)
    assert rep["folds"] == 1
    assert {r["form"] for r in rep["conflict"]} == {
        unicodedata.normalize("NFC", nfd(f)) for f in ("neˊlyiᵋ", "neˊlyɪᵋ")}
    assert all(r["ref"] == "2-030" for r in rep["conflict"])
    assert all(r["lines"] for r in rep["conflict"]), "every row says where to look"


def test_a_ruling_flags_the_row_and_never_hides_it(tmp_path):
    from harness.marks import gt_conflicts

    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ", "neˊlyɪᵋ"])
    _printed_so(tmp_path, "mz_2-030_l0 | neˊlyiᵋ", "mz_2-030_l1 | neˊlyɪᵋ")
    rep = gt_conflicts(tmp_path)
    assert len(rep["conflict"]) == 2, "still reported"
    assert rep["exempt_rows"] == 2
    assert all(r["exempt"] and "139135f" in r["note"] for r in rep["conflict"])


def test_a_ruling_does_not_reach_a_line_it_was_not_made_on(tmp_path):
    """The same word mis-keyed on a page, or a line, nobody examined is still asked about."""
    from harness.marks import gt_conflicts

    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ", "neˊlyɪᵋ", "neˊlyɪᵋ"])
    _gt(tmp_path, "3-119", ["neˊlyiᵋ", "neˊlyɪᵋ"])
    _printed_so(tmp_path, "mz_2-030_l0 | neˊlyiᵋ", "mz_2-030_l1 | neˊlyɪᵋ")
    rows = gt_conflicts(tmp_path)["conflict"]
    assert [(r["ref"], unicodedata.normalize("NFD", r["form"])) for r in rows
            if r["exempt"]] == [("2-030", nfd("neˊlyiᵋ"))]


def test_a_word_in_a_caption_is_compared_and_ruled_on_too(tmp_path):
    """2-030's two spellings both stand in one caption, which has no line number."""
    from harness.marks import gt_conflicts

    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ"])
    _fig_alto(tmp_path, "2-030", [
        ("fig_2-030_001", "GraphicZone", 400, 600, 1700, 1000),
        ("fig_2-030_002", "GraphicZone-FigDesc", 400, 1620, 1700, 60)])
    _readings(tmp_path, {"2-030|002": nfd("Fig. 9. neˊlyɪᵋ, neˊlyɪᵋ.")})
    rows = gt_conflicts(tmp_path)["conflict"]
    assert sorted(r["lines"] for r in rows) == ["0", "fig:002"]
    _printed_so(tmp_path, "fig:2-030/002 | neˊlyɪᵋ")
    assert {r["lines"] for r in gt_conflicts(tmp_path)["conflict"] if r["exempt"]} == {
        "fig:002"}


def test_a_ruling_without_a_reason_is_refused(tmp_path):
    from harness.marks import gt_conflicts

    _config(tmp_path)
    _gt(tmp_path, "2-030", ["neˊlyiᵋ", "neˊlyɪᵋ"])
    ruled(tmp_path, "as_printed", "mz_2-030_l0 | neˊlyiᵋ")
    with pytest.raises(Malformed, match="a note is required"):
        gt_conflicts(tmp_path)


def test_proposal_marks_never_consults_the_rulings(tmp_path):
    """In a proposal the conflict is the measurement."""
    _config(tmp_path)
    _proposal(tmp_path, "1-001", ["neˊlyiᵋ", "neˊlyɪᵋ"])
    _printed_so(tmp_path, "mz_1-001_l0 | neˊlyiᵋ")
    rows = marks(["1-001"], tmp_path)["conflict"]
    assert rows, "reported regardless of any ruling"
    assert all("exempt" not in r for r in rows), "and not even marked"


def test_a_page_check_refuses_a_broken_config_and_not_an_absent_one(tmp_path):
    """A broken one skipped would read as a page with no such marks."""
    from harness.marks import page_issues
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": {"0": {"text": "x"}}}), encoding="utf-8")
    assert page_issues(p, "1-001", tmp_path, corpus=[]) == []
    _config(tmp_path)
    (tmp_path / "config" / "marks.json").write_text("{broken", encoding="utf-8")
    with pytest.raises(MarksConfigError):
        page_issues(p, "1-001", tmp_path, corpus=[])
