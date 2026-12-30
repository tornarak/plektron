"""The three lookalike tables differ by scope on purpose, and must not be merged.

  * `lookalikes`       triage over OCR lines: a flag, never a gate.
  * `lookalike_chars`  corpus-wide, whole file, English prose included.
  * `lookalike_greps`  only inside Tier-1 spans.

English prose reproduces the print's curly quotes (keying_spec §1), so the corpus-wide
table must leave them alone. Inside a Tier-1 span they are traps: a curly quote is what
gets typed for stress U+02CA. A merged table would get one of the two wrong.
"""
import unicodedata

from conftest import JESUP_KEYING, jesup_rules

from harness.validate import FORBIDDEN_PROSE

R = jesup_rules()


def nfd(s):
    return unicodedata.normalize("NFD", s)

CURLY = "‘’“”"
# No legitimate use in English prose or in the notation. The en dash U+2013 traps the
# hyphen, not the em dash: it gets typed in numeric ranges, and the book sets none (§2.11).
UNIVERSAL = "´ʼʻ‐–"


def test_normalize_excludes_curly_quotes():
    for ch in CURLY:
        assert ch not in R.lookalike_chars, (
            f"{ch!r} (U+{ord(ch):04X}) must stay out of the corpus-wide gate: the "
            "book sets curly quotes and English prose reproduces them")


def test_validate_traps_the_turned_and_raised_comma_in_tier1():
    """Inside Tier-1, U+2018/U+2019 trap stress U+02CA (keying_spec §3)."""
    for ch in "‘’":
        assert ch in R.lookalike_greps


def test_forbidden_prose_excludes_curly_quotes_too():
    """A narrower set: an outright error in prose, not a worklist line."""
    for ch in CURLY:
        assert ch not in FORBIDDEN_PROSE


def test_the_universally_illegitimate_marks_are_trapped_everywhere():
    for ch in UNIVERSAL:
        assert ch in R.lookalike_chars
        assert ch in R.lookalike_greps
        assert ch in FORBIDDEN_PROSE


def test_tables_are_not_the_same_object():
    assert R.lookalike_chars is not R.lookalike_greps
    assert set(R.lookalike_chars) != set(R.lookalike_greps)


def test_triage_table_is_a_bare_set_of_characters():
    """No messages, because it flags and does not rule."""
    assert isinstance(R.lookalikes, frozenset)
    assert all(isinstance(c, str) and len(c) == 1 for c in R.lookalikes)


def test_dotless_i_is_a_corpus_wide_trap():
    """U+0131; the only licensed dotless sort is U+026A (§2.3)."""
    assert "ı" in R.lookalike_chars
    assert "ɪ" not in R.lookalike_chars


def test_nbsp_is_trapped_corpus_wide_only():
    """A tokenization hazard in a file, not a glyph confusion inside a span."""
    assert " " in R.lookalike_chars


def test_sequence_traps_agree_on_the_message():
    """The two tables spell one key two ways: `ġ` precomposed, and `g` + U+0307."""
    assert list(R.lookalike_seqs.values()) == list(R.lookalike_seq_greps.values())


def test_dot_above_g_is_the_trap_not_the_glyph():
    """The inventory glyph is `g` + U+0323, dot below."""
    assert all("U+0323" in m for m in R.lookalike_seqs.values())


# --- MEDIAL_CAPS: the small-cap slip, without the English --------------------

def test_medial_caps_does_not_fire_on_all_caps_english():
    """`medial_caps` looks for an ASCII A/E/I/L where a small-cap ᴀ/ᴇ/ɪ/ʟ was meant
    (keying_spec §5.4). Without a condition on the neighbour it would fire on every
    running title."""
    M = R.medial_caps
    for s in ("BOGORAS, THE CHUKCHEE.", "THE SENSES.", "AFFINITY.",
              "VI. — HUNTING AND FISHING; WAR."):
        assert not M.search(s), f"fires on all-caps English: {s!r}"


def test_medial_caps_still_catches_a_capital_after_a_stress_mark():
    """`2-034`'s `Lo`, for small-cap ʟ, stands straight after U+02CA. A character that
    occurs only in Tier-1 forms counts as a lowercase neighbour."""
    M = R.medial_caps
    assert M.search("kaˊLo"), "capital after a stress mark must still fire"
    assert M.search("vaˊgLɪñɪn")
    assert M.search("ᴇʟɪAn"), "capital after a small-cap must still fire"
    assert M.search("ñeEr"), "capital after a lowercase letter must still fire"


def test_medial_caps_leaves_ordinary_english_alone():
    """Word-initial, or after a hyphen or an opening paren. A Tier-1 compound is
    `medial_cap_positions`' to reach, in the tests below."""
    M = R.medial_caps
    for s in ("English Iron Later Above", "(In fact", "Reindeer-Eater",
              "Qɪˊmɪqäi"):
        assert not M.search(s), f"fires on ordinary text: {s!r}"


def test_a_hyphen_inside_a_tier1_token_is_word_internal():
    """`medial_caps` wants a letter or a Tier-1 glyph before the capital, and the
    hyphen in 2-040's `Hɪtoˊ-Lap` is neither."""
    from harness.detectors import medial_cap_positions
    assert medial_cap_positions(nfd("Hɪtoˊ-Lap"), R) == [6]
    assert medial_cap_positions(nfd("keˊlᴇ-Ap"), R) == [6]
    # The corrected form must not fire: ʟ is U+029F, outside [AEIL].
    assert medial_cap_positions(nfd("Hɪtoˊ-ʟap"), R) == []


def test_the_hyphen_rule_spares_english_compounds():
    """All printed in the book. The rule applies only to a token that holds an
    inventory glyph."""
    from harness.detectors import medial_cap_positions
    for s in ("Baffin-Land Eskimo", "Chukchee-Eskimo trade", "Large-Anui River",
              "Amur-Lande", "Young-Lamut-Reindeer", "room-Eater"):
        assert medial_cap_positions(nfd(s), R) == [], f"fires on English: {s!r}"


def test_the_hyphen_rule_keeps_its_one_known_false_positive_visible():
    """`Êˊnnɪčhɪ-Latuˊᵋwg̣ê` (1-071) is a Tier-1 compound whose second element
    is a proper name, so its capital `L` is correct. No rule separates it from
    `-Lap`, and it is accepted without a special case."""
    from harness.detectors import medial_cap_positions
    assert medial_cap_positions(nfd("Êˊnnɪčhɪ-Latuˊᵋwg̣ê"), R) != []


def test_the_trap_map_agrees_with_the_tier1_worklist():
    """`tier1_traps` is `lookalike_greps`' prose in a form a fold can use, so each entry
    must have the same target. U+02E2 traps two glyphs and cannot be folded."""
    import re
    for ch, msg in R.lookalike_greps.items():
        targets = re.findall(r"traps ((?:U\+[0-9A-F]{4})(?:/U\+[0-9A-F]{4})*)", msg)
        assert targets, f"{msg!r} does not state what {ch!r} traps"
        if "/" in targets[0]:
            assert ch not in R.tier1_traps, (
                f"{ch!r} traps two glyphs; a fold needs one target")
            continue
        assert ch in R.tier1_traps, f"{ch!r} is a Tier-1 trap with no fold target"
        assert ord(R.tier1_traps[ch]) == int(targets[0][2:], 16), (
            f"{ch!r}: map says U+{ord(R.tier1_traps[ch]):04X}, worklist says {targets[0]}")


def test_the_trap_map_is_not_a_lookalike_table():
    """It says what was meant, not what is suspicious, and holds entries the triage
    table does not, U+0027 among them."""
    assert set(R.tier1_traps) != R.lookalikes
    assert "'" in R.tier1_traps and "'" not in R.lookalikes


def test_a_spelling_ruled_as_printed_is_not_asked_about_there(tmp_path):
    """Nelson's `kin-ĭ-g’un` (3-070); the same mark in a word nobody ruled still is, and so
    is a second one beyond the ruling."""
    from test_generate import ruled

    from harness.validate import validate
    odd = unicodedata.normalize("NFD", "kin-ĭ-g’un")
    page = tmp_path / "p.xml"
    page.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><p>' + "".join(
        f'<foreign xml:lang="ipk" resp="#ed">{w}</foreign>, ' for w in (odd, "g’un", odd))
        + "</p></body></text></TEI>", encoding="utf-8")
    ctx = {"page_ref": "3-070", "root": str(tmp_path), "ocr_lines": [], "toc_window": [],
           "figures_on_page": []}

    def asked():
        return [w for w in validate(page, ctx).worklist if "U+2019" in w]
    assert len(asked()) == 3
    ruled(tmp_path, "as_printed", f"mz_3-070_l1 | {odd}", note="Nelson")
    assert len(asked()) == 2
    ruled(tmp_path, "as_printed", f"mz_3-071_l1 | {odd}", note="Nelson")
    assert len(asked()) == 3


def test_a_letter_out_of_its_place_is_asked_about_once_it_is_not_the_prints(tmp_path):
    """ъ inside a word of the *Materials* (1-098): a corrected misprint has been answered."""
    import json

    from harness.validate import validate
    cfg = tmp_path / "config" / "keying.json"
    rules = json.loads(JESUP_KEYING.read_text(encoding="utf-8"))
    cfg.parent.mkdir(exist_ok=True)
    cfg.write_text(json.dumps(rules | {"part_initial": {"x": "x inside"}}), encoding="utf-8")
    native = '<foreign xml:lang="ckt" resp="#ed">{}</foreign>'.format
    page = tmp_path / "p.xml"
    page.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><p>'
                    f'{native("xona")} <choice><sic>{native("lenx")}</sic><corr resp="#ed">'
                    f'{native("lenki")}</corr></choice> {native("menx")}</p></body></text></TEI>',
                    encoding="utf-8")
    ctx = {"page_ref": "3-070", "root": str(tmp_path), "ocr_lines": [], "toc_window": [],
           "figures_on_page": []}
    assert [w for w in validate(page, ctx).worklist if "x inside" in w] == [
        "[ckt] x inside in 'menx'"]
