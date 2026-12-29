"""How a token is cut out of a line before either `lexicon` arm classifies it: words
broken across a printed line are joined, and the printer's punctuation is stripped.

Two things the cut must leave alone: a word-internal hyphen, which is notation, and
U+0027, which inside a form is a mistyped stress mark (keying_spec §2.1) the
apostrophe check has to see.
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

from conftest import jesup_rules

from harness.detectors import (
    EDGE_PUNCT,
    _lexicon,
    detect_all,
    english_genitive,
    joined_words,
    lexicon_miss,
    native_corpus_lines,
    resolve_break_hyphens,
    suggest_lexicon,
)
from harness.tests.test_entities import entry

R = jesup_rules()


def join_broken_words(recs, **kw):
    """The texts of `joined_words`, without the cuts."""
    return joined_words(recs, **kw)[0]

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def rec(text: str, hpos: int = 400, width: int = 1774) -> dict:
    """A line record. `join_broken_words` reads `text` and the order alone."""
    return {"text": text, "hpos": str(hpos), "width": str(width)}


def _gt_page(root: Path, ref: str, lines: list[tuple[str, int, int]]) -> Path:
    """A ground-truth ALTO, one `String` per line. `lines` is `(text, hpos, width)`,
    in document order."""
    p = root / "gt" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextLine ID="l{i}" HPOS="{h}" VPOS="{300 + i * 60}" WIDTH="{w}" '
        f'HEIGHT="50"><String CONTENT="{nfd(t)}"/></TextLine>'
        for i, (t, h, w) in enumerate(lines))
    p.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>'
        f'<TextBlock ID="b1">{body}</TextBlock>'
        "</PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return p


# --- the compositor's line-break hyphen ---------------------------------------

def test_a_word_broken_across_lines_is_rejoined():
    out = join_broken_words([rec("of the Chuk-"), rec("chee people")])
    assert out == ["of the Chuk-chee", "people"]


def test_the_join_is_positional_so_no_line_moves():
    """`native_corpus_lines` zips the result against the records it came from."""
    recs = [rec("Chuk-"), rec("chee"), rec("elsewhere")]
    assert len(join_broken_words(recs)) == len(recs)


def test_a_line_whose_only_token_continues_is_left_empty():
    assert join_broken_words([rec("Penin-"), rec("sula")]) == ["Penin-sula", ""]


def test_a_word_broken_twice_resolves_in_one_pass():
    """A continuation that itself ends in a hyphen must be complete before the line
    above takes its first token, so the walk is backwards."""
    out = join_broken_words([rec("trans-"), rec("for-"), rec("mations here")])
    assert out == ["trans-for-mations", "", "here"]


def test_nothing_joins_past_the_last_line():
    """The continuation is on the next page, which this function cannot see."""
    assert join_broken_words([rec("body text"), rec("stock-")]) == \
        ["body text", "stock-"]


def test_only_a_letter_licenses_the_join():
    """A dash used as punctuation is no break. A range of numbers cut at its own hyphen is
    one, and keeps the hyphen: no cut is recorded for a later step to close."""
    assert joined_words([rec("1900-"), rec("1901 was")]) == (["1900-1901", "was"], [[], []])
    assert join_broken_words([rec("1900-"), rec("and was")])[0] == "1900-"
    assert join_broken_words([rec("aside --"), rec("then")])[0] == "aside --"


def test_geometry_never_decides_which_line_continues_a_word():
    """The continuation is the next non-empty line, whatever the boxes say. On `1-314`
    text set narrow beside a figure resumes the full measure far to the left, which a
    geometric guard reads as a column break (`joined_words` has the measurement)."""
    out = join_broken_words([
        rec("with legs spread apart. The Chuk-", 1536, 833),
        rec("chee retaliate by saying that the Lamut girls are chained", 596, 1776),
        rec("their aprons are decorated with iron chains", 1159, 1213),
    ])
    assert out[0].endswith("The Chuk-chee")
    assert out[2].startswith("their aprons")


def test_missing_geometry_still_joins():
    out = join_broken_words([{"text": "Chuk-"}, {"text": "chee"}])
    assert out == ["Chuk-chee", ""]


# --- an internal hyphen is Americanist notation -------------------------------

def test_a_word_internal_tier1_hyphen_is_untouched():
    """`3-004`'s `ᴇʟaˊnaw-mêˊrg̣a` is one printed word and stays one token."""
    form = nfd("ᴇʟaˊnaw-mêˊrg̣a")
    out = join_broken_words([rec(f"{form} follows"), rec("the next line")])
    assert out == [f"{form} follows", "the next line"]


def test_a_broken_native_word_keeps_its_hyphen():
    """U+002D is the licensed Tier-1 hyphen, so the join never drops one."""
    out = join_broken_words([rec(nfd("notaˊs˙qa-vaˊ-")), rec(nfd("ɪrg̣ɪn"))])
    assert out[0] == nfd("notaˊs˙qa-vaˊ-ɪrg̣ɪn")


def test_a_dot_above_before_the_hyphen_still_breaks_the_word():
    """`3-038`'s `viˊn˙-` / `vɪtkurkɪn`: U+02D9 is a spacing modifier, neither a letter
    nor a combining mark."""
    out = join_broken_words([rec(nfd("illegal love, viˊn˙-")),
                             rec(nfd("vɪtkurkɪn (“Thou keepest”)"))])
    assert out == [nfd("illegal love, viˊn˙-vɪtkurkɪn"), "(“Thou keepest”)"]


# --- curly quotes, and the apostrophe that is not punctuation -----------------

def test_curly_quotes_are_edge_punctuation():
    for q in "“”‘’":
        assert q in EDGE_PUNCT
    assert nfd("“G̣ɪk”").strip(EDGE_PUNCT) == nfd("G̣ɪk")


def test_the_straight_apostrophe_is_never_stripped():
    """U+0027 inside a form is a keying error that must stay visible (§2.1)."""
    assert "'" not in EDGE_PUNCT
    assert "va'ɪrg̣ɪn'".strip(EDGE_PUNCT) == "va'ɪrg̣ɪn'"
    assert "“'ɪrkɪn”".strip(EDGE_PUNCT) == "'ɪrkɪn"


def test_the_stress_mark_is_never_stripped():
    assert "ˊ" not in EDGE_PUNCT
    assert nfd("“qeˊñuˊ”").strip(EDGE_PUNCT) == nfd("qeˊñuˊ")


# --- the two readings of a hyphenated token ----------------------------------

def test_a_rejoined_word_is_not_a_lexicon_miss():
    lex = {"chukchee", "peninsula"}
    assert not lexicon_miss("Chuk-chee", lex)
    assert not lexicon_miss("Penin-sula", lex)


def test_a_real_compound_is_not_a_lexicon_miss():
    """Both components are known; the concatenation need not be."""
    assert not lexicon_miss("sea-mammals", {"sea", "mammals"})


def test_a_compound_unknown_both_ways_is_reported():
    assert lexicon_miss("fore-goer", {"sea", "mammals"})


# --- both arms, over a store --------------------------------------------------

def test_native_forms_are_joined_dequoted_and_keep_their_line(tmp_path):
    """The token cites the line it began on."""
    _gt_page(tmp_path, "1-001", [
        (nfd("he said “reˊkkeñ-"), 400, 1774),
        (nfd("spirits” and va'ɪrg̣ɪn"), 400, 1774),
    ])
    got = {tok: idx for _, idx, tok in native_corpus_lines(tmp_path)}
    assert nfd("reˊkkeñ-spirits") in got
    assert got[nfd("reˊkkeñ-spirits")] == "0"
    assert nfd("va'ɪrg̣ɪn") in got
    assert not any(t.startswith("“") or t.endswith("”") for t in got)


def test_broken_english_words_leave_the_miss_list(tmp_path):
    """Words ruled the book's own supply the lexicon, so the assertion does not
    depend on the machine's dictionary."""
    _extra(tmp_path, "Chukchee", "reindeer", "herds")
    _gt_page(tmp_path, "1-002", [
        ("the Chuk-", 400, 1774),
        ("chee reindeer-herds", 400, 1774),
    ])
    tokens = {r["token"] for r in suggest_lexicon(tmp_path)["tokens"]}
    assert "Chuk" not in tokens and "chee" not in tokens
    assert "Chuk-chee" not in tokens
    assert "reindeer-herds" not in tokens


# --- the cut reaches the flags too -------------------------------------------
#
# A flag's token has to compare equal to the same form in `tier1_terms`, which cuts.

def test_a_flag_publishes_the_token_without_the_printers_punctuation():
    flags = detect_all([nfd("Chukchee, mêˊmêl), Phoca")])["tokens"]
    assert nfd("mêˊmêl") in {f["token"] for f in flags}
    assert not any(f["token"].endswith(("),", ")", ",")) for f in flags)


def test_the_cut_does_not_reach_a_tier1_character():
    flags = detect_all([nfd("(va'ɪrg̣ɪn), “qeˊñu”")])["tokens"]
    tokens = {f["token"] for f in flags}
    assert nfd("va'ɪrg̣ɪn") in tokens
    assert nfd("qeˊñu") in tokens


def test_a_token_that_is_only_punctuation_raises_nothing():
    assert detect_all(["— ( ) ,"])["tokens"] == []


# --- the English possessive, which is not a mis-keyed stress mark -------------
#
# `apostrophe_adjacency` fires on U+2019, which may be standing in for U+02CA; an
# ordinary English possessive is the innocent case.

LEX = {"reindeer", "wife", "raven", "beak", "daughter", "in", "law", "let"}


def test_a_possessive_on_a_word_english_knows_is_not_a_hit():
    assert english_genitive("wife’s", LEX)
    assert english_genitive("Raven’s-Beak", LEX)
    assert english_genitive("daughter-in-law’s", LEX)


def test_a_curly_apostrophe_where_the_stress_mark_belongs_still_is():
    """`keˊlet` mis-keyed as `ke’let` puts U+2019 where a possessive has it, so the
    stem decides. It must be positively known: `ke` is under the four-character floor
    `_unknown_word` reports on."""
    assert not english_genitive("ke’let", LEX)
    assert any(f["type"] == "apostrophe_adjacency"
               for f in detect_all(["called ke’let here"])["tokens"])


def test_a_genitive_on_a_native_stem_is_still_a_hit():
    """`2-045` prints `Kereˊtkun’s`, broken so the token reads `kun’s`."""
    assert not english_genitive("kun’s", LEX)


def test_a_second_lookalike_in_the_token_defeats_the_explanation():
    """U+00B4 beside the U+2019: not ordinary English."""
    assert any(f["type"] == "apostrophe_adjacency"
               for f in detect_all([nfd("the raven´s’ beak")])["tokens"])


def test_without_a_lexicon_nothing_is_suppressed():
    assert not english_genitive("reindeer’s", set())


# --- the entity store as the corpus's proper-noun dictionary ------------------
#
# A name filed in `edition/entities/` is no miss, by `detectors.entity_forms`.


def _extra(root: Path, *terms: str) -> None:
    """Words ruled the book's own, whole book (`rulings/as_printed`)."""
    from harness.tests.test_generate import ruled
    ruled(root, "as_printed", *(f" | {t}" for t in terms), note="known")


def test_an_alias_form_is_not_a_miss(tmp_path):
    _extra(tmp_path, "placeholder")
    entry(tmp_path, "person:gondatti", canonical="Nikolai Gondatti",
          aliases=[("Gondatti", False)])
    assert not lexicon_miss("Gondatti", _lexicon(tmp_path))


def test_a_canonical_is_split_into_its_components(tmp_path):
    """`_unknown_word` sees components, so a canonical splits at a space or a hyphen,
    as `lexicon_miss` splits it."""
    _extra(tmp_path, "placeholder")
    entry(tmp_path, "water:bering-strait", canonical="Bering Strait")
    entry(tmp_path, "place:sredne-kolymsk", canonical="Sredne-Kolymsk")
    lex = _lexicon(tmp_path)
    assert not lexicon_miss("Bering", lex)
    assert not lexicon_miss("Strait", lex)
    assert not lexicon_miss("Sredne", lex)
    assert not lexicon_miss("Kolymsk", lex)


def test_a_native_alias_reaches_the_dictionary_and_changes_nothing(tmp_path):
    """`place:anadyr` carries the alias `Veᵋñ`, which lands in the dictionary and is
    inert there, since `_unknown_word` reports only on ASCII components. The alias
    table must not blind `lexicon_miss`, the only detector that could catch an
    unmarked romanized form."""
    _extra(tmp_path, "placeholder")
    entry(tmp_path, "place:anadyr", canonical="Anadyr")
    before = _lexicon(tmp_path)
    verdicts = {t: lexicon_miss(t, before)
                for t in ("Anadyr", nfd("Veᵋñ"), "Ulakhpen", "reindeer")}
    entry(tmp_path, "place:anadyr", canonical="Anadyr",
          aliases=[(nfd("Veᵋñ"), True)])
    after = _lexicon(tmp_path)
    assert {t: lexicon_miss(t, after) for t in verdicts} == verdicts


def test_an_entity_filed_after_the_first_call_is_seen(tmp_path):
    """The dictionary is cached per root and the server writes `edition/entities/`
    inside one process, so the cache is keyed on the store's stamp."""
    _extra(tmp_path, "placeholder")
    assert lexicon_miss("Gondatti", _lexicon(tmp_path))
    entry(tmp_path, "person:gondatti", canonical="Nikolai Gondatti")
    assert not lexicon_miss("Gondatti", _lexicon(tmp_path))


def test_what_the_entity_store_suppressed_is_reported(tmp_path):
    _extra(tmp_path, "placeholder")
    entry(tmp_path, "person:gondatti", canonical="Nikolai Gondatti",
          aliases=[("Gondatti", False)])
    _gt_page(tmp_path, "1-002", [
        ("Gondatti reports the Ulakhpen", 400, 1774),
    ])
    got = suggest_lexicon(tmp_path)
    assert "Gondatti" in {r["token"] for r in got["suppressed"]}
    assert "Gondatti" not in {r["token"] for r in got["tokens"]}
    assert "Ulakhpen" in {r["token"] for r in got["tokens"]}


# --- one selection of "what is Tier-1", not two -------------------------------

def test_the_two_tier1_selections_agree_on_russian():
    """`Чукотскій` carries an inventory glyph, `й` being и + U+0306 under NFD, and is
    Tier-2 all the same. `native_corpus` and `tier1_terms` both ask `tier2`."""
    from harness.detectors import tier2
    assert tier2(nfd("Чукотскій"), R) and not tier2(nfd("kełiˊlın"), R)


def test_a_compound_whose_hyphen_opens_the_next_line_gets_one_handle(tmp_path):
    """Under `hyphen_leads` (`1-091`'s `тен` / `-ко́јӈын`) the compound is offered
    whole on the line it starts on, and neither piece is; so is a compound broken at
    a line-end hyphen nobody has ruled, as it is printed."""
    import json

    from harness.context import tier1_terms
    from harness.layout import _project
    p = tmp_path / "project.json"
    doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"stem": "chukchi"}
    p.write_text(json.dumps(doc | {"hyphen_leads": True}), encoding="utf-8")
    _project.cache_clear()
    _gt_page(tmp_path, "1-091", [
        ("the glass, qaˊa", 400, 1774),
        ("-raˊmkɪn (ice cup); Tor-", 400, 1774),
        ("waˊwaq) and raˊmkɪn", 400, 1774),
    ])
    got = [(t["line"], t["text"]) for t in tier1_terms("1-091", tmp_path, keys=False)]
    assert got == [(0, nfd("qaˊa-raˊmkɪn")), (1, nfd("Tor-waˊwaq")),
                   (2, nfd("raˊmkɪn"))]


def test_a_russian_word_gets_no_tier1_handle(tmp_path):
    from harness.context import tier1_terms
    _gt_page(tmp_path, "1-031", [
        ("instead of Tchukotski (Чукотскій),", 400, 1774),
        ("and the čauˊču beside it", 400, 1774),
    ])
    got = [t["text"] for t in tier1_terms("1-031", tmp_path)]
    assert nfd("čauˊču") in got
    assert not any("Ѐ" <= c <= "ӿ" for t in got for c in t)


# --- the other question: every token, less the commonest ----------------------
#
# `--common N` accounts for a token by the corpus's N commonest words in place of the
# dictionary, so a name English spells as a word (`Wolf`, `Frost`) is reported.

def _common(root: Path, n: int) -> dict:
    return suggest_lexicon(root, common=n)


def test_a_name_the_dictionary_spells_is_invisible_until_the_common_arm(tmp_path):
    _extra(tmp_path, "wolf", "shaman", "answered")
    _gt_page(tmp_path, "1-001", [
        ("shaman answered shaman answered", 400, 1774),
        ("shaman answered Wolf", 400, 1774),
    ])
    assert "Wolf" not in {r["token"] for r in suggest_lexicon(tmp_path)["tokens"]}
    assert "Wolf" in {r["token"] for r in _common(tmp_path, 2)["tokens"]}


def test_the_common_arm_reports_only_the_shape_the_dictionary_arm_would(tmp_path):
    """`of` and `sun` are under the length floor and `1904` is not alphabetic: the flag
    changes what is accounted for, never what counts as a word."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("of the sun 1904 Ulakhpen", 400, 1774)])
    got = _common(tmp_path, 0)
    assert {r["token"] for r in got["tokens"]} == {"Ulakhpen"}


def test_the_cut_lands_on_a_frequency_boundary_and_says_so(tmp_path):
    """`sable` and `walrus` tie at three, so asking for one cuts both; `cut` reports
    the real number against the request."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("sable walrus sable walrus", 400, 1774),
        ("sable walrus Ulakhpen", 400, 1774),
    ])
    got = _common(tmp_path, 1)
    assert got["scope"][0]["asked"] == 1
    assert got["scope"][0]["cut"] == 2
    assert got["scope"][0]["floor"] == 3
    assert {r["token"] for r in got["tokens"]} == {"Ulakhpen"}


def test_the_stoplist_folds_case_where_the_rows_do_not(tmp_path):
    """Folded, `frost` totals four and is commonest, so both spellings leave; unfolded
    it would tie with `sable` at three and `Frost` would be reported."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("frost sable frost sable", 400, 1774),
        ("frost sable Frost", 400, 1774),
    ])
    got = _common(tmp_path, 1)
    reported = {r["token"] for r in got["tokens"]}
    assert "Frost" not in reported and "frost" not in reported
    assert "sable" in reported


def test_ranking_ignores_what_the_shape_floor_already_hides(tmp_path):
    """`the` is commonest but never reportable, so N is not spent on it."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("the the the the the", 400, 1774),
        ("walrus walrus walrus sable sable", 400, 1774),
    ])
    got = _common(tmp_path, 1)
    assert got["scope"][0]["cut"] == 1
    assert {r["token"] for r in got["tokens"]} == {"sable"}


def test_the_entity_store_is_the_only_suppressor_under_the_common_arm(tmp_path):
    """A word ruled the book's own accounts for nothing here."""
    _extra(tmp_path, "Ulakhpen")
    entry(tmp_path, "person:gondatti", canonical="Nikolai Gondatti",
          aliases=[("Gondatti", False)])
    _gt_page(tmp_path, "1-001", [
        ("shaman shaman shaman shaman", 400, 1774),
        ("Gondatti reports the Ulakhpen", 400, 1774),
    ])
    got = _common(tmp_path, 1)
    assert "Ulakhpen" in {r["token"] for r in got["tokens"]}
    assert "Gondatti" in {r["token"] for r in got["suppressed"]}
    assert "Gondatti" not in {r["token"] for r in got["tokens"]}


def test_the_boundary_window_is_the_tail_of_the_cut(tmp_path):
    """The least frequent forms N swallowed are printed: they say whether N was well
    chosen."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("sable sable sable walrus walrus", 400, 1774),
        ("marten Ulakhpen", 400, 1774),
    ])
    got = _common(tmp_path, 2)
    assert [b["form"] for b in got["boundary"]] == ["sable", "walrus"]
    assert got["boundary"][-1]["count"] == got["scope"][0]["floor"]
    assert "marten" in {r["token"] for r in got["tokens"]}


def test_asking_for_more_words_than_the_corpus_has_reports_nothing(tmp_path):
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("sable walrus marten", 400, 1774)])
    got = _common(tmp_path, 1000)
    assert got["scope"][0]["cut"] == got["scope"][0]["forms"] == 3
    assert got["tokens"] == [] and got["suppressed"] == []


def test_the_default_arm_keeps_its_shape(tmp_path):
    """No `scope` and no `boundary` without the flag."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("the Ulakhpen", 400, 1774)])
    assert set(suggest_lexicon(tmp_path)) == {"tokens", "suppressed"}


# --- possessives and sentence heads, which the dictionary otherwise filters ---

def test_a_possessive_counts_as_the_name_it_is_made_from(tmp_path):
    """`EDGE_PUNCT` cannot reach the apostrophe, the token ending in `s`."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("Ulakhpen went and Ulakhpen’s sledge and Ulakhpen's dog", 400, 1774)])
    rows = {r["token"]: r["count"] for r in _common(tmp_path, 0)["tokens"]}
    assert rows == {"Ulakhpen": 3, "sledge": 1, "went": 1}


def test_an_apostrophe_inside_a_compound_survives(tmp_path):
    """Only a trailing possessive folds."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("the Raven’s-Beak constellation", 400, 1774)])
    assert "Raven’s-Beak" in {r["token"] for r in _common(tmp_path, 0)["tokens"]}


def test_the_possessive_fold_does_not_reach_a_tier1_apostrophe(tmp_path):
    """`detect_all` keeps U+0027 so the apostrophe check can see it inside a form; the
    fold belongs to the `--common` branch alone."""
    from harness.detectors import detect_all
    got = detect_all(["the form kelet's here"], tmp_path)
    assert any(t["token"] == "kelet's" for t in got["tokens"])


def test_a_capital_the_printer_put_there_is_named_and_not_reported(tmp_path):
    """Every occurrence opens a sentence and the dictionary carries the word, so the
    row moves to `sentence_heads`."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [
        ("He went. Nevertheless he stayed. Nevertheless she left.", 400, 1774)])
    got = _common(tmp_path, 0)
    assert "Nevertheless" not in {r["token"] for r in got["tokens"]}
    row, = [r for r in got["sentence_heads"] if r["token"] == "Nevertheless"]
    assert row["count"] == row["initial"] == 2


def test_one_occurrence_is_not_evidence_of_anything(tmp_path):
    """A dictionary word seen once, at a sentence head, may still be a name."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("The man spoke. Birch stood there.", 400, 1774)])
    got = _common(tmp_path, 0)
    row, = [r for r in got["tokens"] if r["token"] == "Birch"]
    assert row["count"] == row["initial"] == 1
    assert got["sentence_heads"] == []


def test_a_name_that_never_falls_mid_sentence_is_still_reported(tmp_path):
    """No dictionary carries it, so position alone does not move the row."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("Ulakhpen is cold. Ulakhpen is far.", 400, 1774)])
    got = _common(tmp_path, 0)
    row, = [r for r in got["tokens"] if r["token"] == "Ulakhpen"]
    assert row["count"] == row["initial"] == 2


def test_a_dictionary_word_off_the_sentence_head_is_still_reported(tmp_path):
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("Frost came. The man Frost spoke.", 400, 1774)])
    row, = [r for r in _common(tmp_path, 0)["tokens"] if r["token"] == "Frost"]
    assert row["count"] == 2 and row["initial"] == 1


def test_a_line_break_is_not_a_sentence_break(tmp_path):
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("the man saw", 400, 1774),
                                 ("Ulakhpen there", 400, 1830)])
    row, = [r for r in _common(tmp_path, 0)["tokens"] if r["token"] == "Ulakhpen"]
    assert row["initial"] == 0


def test_a_closing_quote_does_not_hide_the_full_stop(tmp_path):
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [('he said so.” Ulakhpen went', 400, 1774)])
    row, = [r for r in _common(tmp_path, 0)["tokens"] if r["token"] == "Ulakhpen"]
    assert row["initial"] == 1


# --- the two shape floors, held apart -----------------------------------------
#
# `lexicon_miss` is a detector, where a non-ASCII token is the inventory branch's
# business, and `--common`'s shape floor (`admit_foreign`), where `Œstrus` is a word.

def test_the_detector_still_declines_a_ligature(tmp_path):
    assert not lexicon_miss("Œstrus", frozenset())
    assert not lexicon_miss("Salmonidæ", frozenset())


def test_the_worklist_floor_admits_a_ligature(tmp_path):
    assert lexicon_miss("Œstrus", frozenset(), admit_foreign=True, rules=R)
    assert lexicon_miss("Coregonidæ", frozenset(), admit_foreign=True, rules=R)
    assert lexicon_miss("Grønland", frozenset(), admit_foreign=True, rules=R)


def test_the_worklist_floor_still_refuses_a_romanization(tmp_path):
    """What is admitted is a word with no inventory mark, not any non-ASCII one."""
    for form in ("Pehiˊttin", "Uñiˊin", "Kavraˊlɪn", "mêˊmêl"):
        assert not lexicon_miss(form, frozenset(), admit_foreign=True, rules=R), form


def test_the_worklist_floor_admits_russian(tmp_path):
    """The list feeds the entity and lexicon stores, and both hold Russian."""
    assert lexicon_miss("нерпа", frozenset(), admit_foreign=True, rules=R)
    assert lexicon_miss("Вахня", frozenset(), admit_foreign=True, rules=R)


def test_a_ligature_row_is_not_reported_as_suppressed(tmp_path):
    """The `tokens`/`suppressed` split asks under the floor the rows were gathered
    under; the default one would call every ligature accounted for."""
    _extra(tmp_path, "placeholder")
    _gt_page(tmp_path, "1-001", [("shoals of Salmonidæ resort here", 400, 1774)])
    got = _common(tmp_path, 0)
    assert "Salmonidæ" in {r["token"] for r in got["tokens"]}
    assert "Salmonidæ" not in {r["token"] for r in got["suppressed"]}


# --- the compositor's hyphen, closed against the corpus's own witness ---------

def test_the_join_reports_where_it_cut():
    """Only the offset tells `Chuk-chee` from `so-called`."""
    texts, cuts = joined_words([rec("of the Chuk-"), rec("chee people")])
    assert texts == ["of the Chuk-chee", "people"]
    assert cuts == [[11], []]
    assert texts[0][cuts[0][0]] == "-"


def test_a_word_broken_twice_carries_both_cuts():
    texts, cuts = joined_words([rec("trans-"), rec("for-"), rec("mations here")])
    assert texts[0] == "trans-for-mations"
    assert [texts[0][c] for c in cuts[0]] == ["-", "-"]
    assert cuts[0] == [5, 9]


def test_a_donor_line_keeps_its_own_cuts_when_it_loses_its_head():
    """`bbb-ccc` is joined on line 1, then line 0 takes `aaa` off its head, so line 1's
    cut moves back by what the line lost."""
    texts, cuts = joined_words([rec("trans-"), rec("aaa bbb-"), rec("ccc")])
    assert texts == ["trans-aaa", "bbb-ccc", ""]
    assert [texts[i][c] for i, cs in enumerate(cuts) for c in cs] == ["-", "-"]


def test_a_hyphen_set_at_the_continuations_head_joins_where_the_text_says_so():
    """The *Materials* sets `тен` / `-ко́јӈын` (`1-091`): the compound's own hyphen,
    moved to the head of the next line. Joined with no cut, so nothing closes it;
    off by default, because The Chukchee prints `the word` / `-ret`, a suffix."""
    lines = [rec("стаканъ — тен"), rec("-ко́јӈын (ледяная чаша)")]
    texts, cuts = joined_words(lines, lead=True)
    assert texts == ["стаканъ — тен-ко́јӈын", "(ледяная чаша)"] and cuts == [[], []]
    assert joined_words(lines)[0] == ["стаканъ — тен", "-ко́јӈын (ледяная чаша)"]
    # A line ending in punctuation, or a dash opening one, is no compound.
    assert joined_words([rec("strong”),"), rec("-wg̣i (origin)")], lead=True)[0][0] \
        == "strong”),"
    # A break hyphen beside it still records its cut, the join's ordinary case.
    texts, cuts = joined_words([rec("ӄор-емте́"), rec("-ӄа́а-ра́м-"), rec("кын «x»")],
                               lead=True)
    assert texts[0] == "ӄор-емте́-ӄа́а-ра́м-кын" and [texts[0][c] for c in cuts[0]] == ["-"]
    # A hyphen at both ends is one printed twice (`1-379`): the repeat goes, and
    # the break's cut is left for the ordinary rule to close.
    texts, cuts = joined_words([rec("дѣти. Чело-"), rec("-вѣкъ сказалъ")], lead=True)
    assert texts == ["дѣти. Чело-вѣкъ", "сказалъ"] and cuts == [[10], []]
    assert joined_words([rec("Чело-"), rec("-вѣкъ")])[0][0] == "Чело--вѣкъ"


def test_a_ruled_join_mends_a_break_no_hyphen_marks():
    """`1-370` ends a line on `ђоон` and opens the next on `каlе́,`: the refrain
    ђоон-каlе́ with its hyphen dropped. Only the editor's `join` row joins it, as
    the row spells it, with no cut recorded; unruled, two words stay two."""
    lines = [rec(nfd("«Ђоон-каlе́, ђоон")), rec(nfd("каlе́, чіў, чіў!»"))]
    joins = frozenset({nfd("ђоон-каlе́")})
    texts, cuts = joined_words(lines, joins=joins)
    assert texts == [nfd("«Ђоон-каlе́, ђоон-каlе́,"), nfd("чіў, чіў!»")]
    assert cuts == [[], []]
    assert joined_words(lines)[0] == [nfd("«Ђоон-каlе́, ђоон"), nfd("каlе́, чіў, чіў!»")]
    # A closed word is joined closed; a pair the row does not spell is left.
    assert joined_words([rec("some"), rec("times over")],
                        joins=frozenset({"sometimes"}))[0] == ["sometimes", "over"]
    assert joined_words([rec("some"), rec("thing")],
                        joins=frozenset({"sometimes"}))[0] == ["some", "thing"]


def test_the_corpus_closes_a_hyphen_it_accounts_for(tmp_path):
    idx = {"chukchee": (2931, frozenset({"1-002", "1-003"}))}
    text, verdicts = resolve_break_hyphens("of the Chuk-chee", [11], "1-001", idx, rules=R)
    assert text == "of the Chukchee"
    assert verdicts == [{"token": "Chuk-chee", "resolved": "Chukchee",
                         "verdict": "joined", "joined": 2931, "hyphenated": 0}]


def test_the_corpus_keeps_a_hyphen_the_book_sets(tmp_path):
    """`newborn` is modern English; the book sets `new-born` away from a line end."""
    idx = {"new-born": (10, frozenset({"1-002", "1-003"}))}
    text, verdicts = resolve_break_hyphens("a new-born calf", [5], "1-001", idx, rules=R)
    assert text == "a new-born calf"
    assert verdicts[0]["verdict"] == "kept"
    assert (verdicts[0]["hyphenated"], verdicts[0]["joined"]) == (10, 0)


def test_a_tie_and_a_silence_are_both_left_open(tmp_path):
    tie = {"spring-time": (6, frozenset({"1-002", "1-003"})),
           "springtime": (6, frozenset({"1-004", "1-005"}))}
    text, vs = resolve_break_hyphens("in spring-time here", [9], "1-001", tie, rules=R)
    assert text == "in spring-time here" and vs[0]["verdict"] == "open"
    text, vs = resolve_break_hyphens("a nose-plumage", [6], "1-001", {}, rules=R)
    assert text == "a nose-plumage" and vs[0]["verdict"] == "open"


def test_the_page_being_resolved_is_not_its_own_witness(tmp_path):
    """The census keeps two refs per form because two answer "some other page"."""
    only_here = {"chukchee": (40, frozenset({"1-001"}))}
    text, vs = resolve_break_hyphens("the Chuk-chee", [8], "1-001", only_here, rules=R)
    assert text == "the Chuk-chee", "40 hits, all of them this page, decide nothing"
    assert vs[0]["verdict"] == "open"
    elsewhere = {"chukchee": (40, frozenset({"1-001", "1-002"}))}
    text, _ = resolve_break_hyphens("the Chuk-chee", [8], "1-001", elsewhere, rules=R)
    assert text == "the Chukchee"


def test_a_tier1_form_is_refused_before_any_count_is_consulted(tmp_path):
    """The firewall: inside the notation U+002D is an inventory character, and no
    count licenses a rule to edit one."""
    idx = {"torwaˊwaq": (90, frozenset({"1-002", "1-003"}))}
    form = nfd("(Tor-waˊwaq)")
    text, vs = resolve_break_hyphens(form, [4], "1-001", idx, rules=R)
    assert text == form
    assert vs[0]["verdict"] == "tier1"
    assert (vs[0]["joined"], vs[0]["hyphenated"]) == (0, 0), \
        "refused, not outvoted — no count was read"


def test_a_ruling_answers_what_the_counts_left_open(tmp_path):
    """A ruling matches without regard to case or edge punctuation."""
    tie = {"spring-time": (6, frozenset({"1-002", "1-003"})),
           "springtime": (6, frozenset({"1-004", "1-005"}))}
    text, vs = resolve_break_hyphens("in Spring-time, here", [9], "1-001", tie,
                                     rules=R, ruled={"spring-time": False})
    assert text == "in Spring-time, here" and vs[0]["verdict"] == "ruled-kept"
    text, vs = resolve_break_hyphens("a fore-stays", [6], "1-001", {},
                                     rules=R, ruled={"fore-stays": True})
    assert text == "a forestays" and vs[0]["verdict"] == "ruled-closed"


def test_the_editor_rules_a_tier1_hyphen_where_no_count_may(tmp_path):
    """The refusal is of a rule's say over the notation, not a human's. `2-117`'s
    `Karaˊtko-` / `vaˊɪrg̣ɪn` keeps its hyphen, vaˊɪrg̣ɪn being a word; `2-159`'s
    `êwg̣anvaˊ-` / `tɪrg̣ɪn` loses it, vaˊtɪrg̣ɪn being one."""
    kept = nfd("Kereˊtkun, Karaˊtko-vaˊɪrg̣ɪn.")
    cut = kept.index("-")
    text, vs = resolve_break_hyphens(kept, [cut], "2-117", {}, rules=R,
                                     ruled={nfd("karaˊtko-vaˊɪrg̣ɪn"): False})
    assert text == kept and vs[0]["verdict"] == "ruled-kept"
    closed = nfd("(êwg̣anvaˊ-tɪrg̣ɪn),")
    text, vs = resolve_break_hyphens(closed, [closed.index("-")], "2-159", {},
                                     rules=R,
                                     ruled={nfd("êwg̣anvaˊ-tɪrg̣ɪn"): True})
    assert text == nfd("(êwg̣anvaˊtɪrg̣ɪn),")
    assert vs[0]["verdict"] == "ruled-closed"
    text, vs = resolve_break_hyphens(closed, [closed.index("-")], "2-159", {},
                                     rules=R)
    assert text == closed and vs[0]["verdict"] == "tier1"


def test_a_ruled_tier1_break_is_offered_as_the_generator_sets_it(tmp_path, monkeypatch):
    """Whole under `keep`, closed under `close`, on the line it starts on; an
    unruled break stands as printed, and no half is offered."""
    from harness import rulings
    from harness.context import tier1_terms
    monkeypatch.setattr(rulings, "hyphens", lambda root: {
        nfd("karaˊtko-vaˊɪrg̣ɪn"): False, nfd("êwg̣anvaˊ-tɪrg̣ɪn"): True})
    _gt_page(tmp_path, "2-117", [
        ("the ceremony of Karaˊtko-", 400, 1774),
        ("vaˊɪrg̣ɪn. Then (êwg̣anvaˊ-", 400, 1774),
        ("tɪrg̣ɪn), and Tor-", 400, 1774),
        ("waˊwaq here", 400, 1774),
    ])
    got = [(t["line"], t["text"]) for t in tier1_terms("2-117", tmp_path, keys=False)]
    assert got == [(0, nfd("Karaˊtko-vaˊɪrg̣ɪn")), (1, nfd("êwg̣anvaˊtɪrg̣ɪn")),
                   (2, nfd("Tor-waˊwaq"))]


def test_a_suffix_keeps_the_hyphen_that_says_it_is_one(tmp_path):
    """2-245's account of names: `-teg̣ɪn -taˊg̣ɪn` are endings, and the form is
    the ending. A hyphen opening a token is never a break's in a text that sets
    the break's hyphen at the line end."""
    from harness.context import tier1_terms
    _gt_page(tmp_path, "2-245", [
        ("In names of males we find -teg̣ɪn -taˊg̣ɪn (in other compounds,", 400, 1774),
    ])
    got = [t["text"] for t in tier1_terms("2-245", tmp_path, keys=False)]
    assert got == [nfd("-teg̣ɪn"), nfd("-taˊg̣ɪn")]


def test_a_line_opening_hyphen_is_the_breaks_where_the_text_sets_it_there(tmp_path):
    """The Materials set the break's hyphen at the head of the next line, so a
    token opening a line with one is no suffix."""
    import json

    from harness.context import tier1_terms
    from harness.layout import _project
    (tmp_path / "project.json").write_text(
        json.dumps({"stem": "chukchi", "hyphen_leads": True}), encoding="utf-8")
    _project.cache_clear()
    _gt_page(tmp_path, "2-245", [("-taˊg̣ɪn is one", 400, 1774)])
    got = [t["text"] for t in tier1_terms("2-245", tmp_path, keys=False)]
    assert nfd("-taˊg̣ɪn") not in got
