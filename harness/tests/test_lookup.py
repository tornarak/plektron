"""The corpus lookup and the handle; `harness/lookup.py` has the reasons.

The live fixture throughout is `Čeˊwɪn` (1-042 L34) / `Čeˊwin` (1-052 L7), one word
the book sets two ways. No refusal here may pick a side.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

import pytest
from conftest import jesup_rules, write_project

import harness.lookup as L
from harness import marks
from harness.detectors import native_corpus
from harness.lookup import (
    _case_rank,
    _raise_case,
    bare,
    expand,
    resolve,
    search,
)
from harness.proposal_check import check, fix, set_field, set_fields

R = jesup_rules()
def handle_key(token: str) -> str:
    """By *The Chukchee*'s own key table."""
    return marks.handle_key(token, marks.handle_table(PROJECT))

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"


def index(*a, **k):
    """`lookup.index` as the module holds it *at call time*, so the conftest's
    session memo is reached. Importing the name would bind the unpatched one."""
    return L.index(*a, **k)


def test_every_corpus_caller_reaches_the_memo():
    """A call that misses the conftest memo rebuilds the index, ~5 s, and nothing fails."""
    from conftest import CORPUS_INDEX
    L.index(PROJECT)
    before = CORPUS_INDEX["builds"]
    search(["kulu"], PROJECT)
    resolve("Kulu'c^i", PROJECT)
    expand("{Kulu'c^i}", PROJECT)
    assert CORPUS_INDEX["builds"] == before


def nfd(s: str) -> str:
    """Every literal here goes through this: an editor may save `č` composed, and the
    corpus is NFD."""
    return unicodedata.normalize("NFD", s)

# Every one attested in `gt/ocr/`.
WORKED = {
    "Aiˊwan": "Ai'wan",
    "Kuluˊči": "Kulu'c^i",
    "Kavraˊlɪt": "Kavra'li_t",
    "Nɵˊɵkalɪt": "No_'o_kali_t",
    "taˊɪrg̣ɪn": "ta'i_rg.i_n",
    "Ilh-ɪᵋplɪˊlᴇ": "Ilh-i_e_1pli_'le_",
    "Veᵋñ": "Vee_1n~",
    "Telqäˊp": "Telqa:'p",
    "Notaˊs˙qa-vaˊɪrg̣ɪn": "Nota's*qa-va'i_rg.i_n",
    "Buks˙unda": "Buks*unda",
    "Čêpaˊt": "C^e+pa't",
}


@pytest.mark.parametrize("form,key", sorted(WORKED.items()))
def test_the_key_marks_every_non_ascii_character(form, key):
    assert handle_key(nfd(form)) == key


def test_the_key_reads_back_as_no_word():
    """A form with a mark has a marker in its key: `kavralit` for `Kavraˊlɪt` would
    teach a reader an `i` that is not there."""
    marked = [nfd(f) for f in WORKED if any(not c.isascii() for c in nfd(f))]
    assert marked
    for f in marked:
        assert any(c in "'_^.~:)=*+" for c in handle_key(f)), f


def test_case_survives_because_lowercasing_collided():
    """`Aiˊwan` and `aiˊwan` are both attested, and 11 pairs like them."""
    assert handle_key(nfd("Aiˊwan")) != handle_key(nfd("aiˊwan"))


def test_an_unmapped_character_raises_rather_than_being_dropped():
    with pytest.raises(ValueError, match="U\\+0301"):
        handle_key(nfd("réduites"))


def test_the_marker_table_reaches_every_inventory_member():
    missing = sorted(c for c in R.inventory
                     if c not in marks.handle_table(PROJECT).tokens)
    assert not missing, f"inventory members with no marker: {missing!r}"


def test_no_two_attested_forms_share_a_key():
    """A collision is fixed by splitting the marker, never by picking a side."""
    keys: dict[str, set[str]] = {}
    for _, tok in native_corpus(PROJECT):
        try:
            keys.setdefault(handle_key(tok), set()).add(tok)
        except ValueError:
            continue
    assert not {k: sorted(v) for k, v in keys.items() if len(v) > 1}


def test_the_conflict_is_ambiguous_and_survives_the_floor():
    """The floor counts pages per fold, not per form, so it cannot hide a conflict."""
    rows = search(["cewin"], PROJECT)["matches"]
    forms = sorted(r["form"] for r in rows)
    assert forms == [nfd("Čeˊwin"), nfd("Čeˊwɪn")]
    assert all(r["ambiguous"] and not r["key"] for r in rows)


def test_the_precise_key_is_refused_too():
    """The two spellings have different keys, so the refusal is on the fold: spelling
    one exactly does not name it."""
    assert handle_key(nfd("Čeˊwɪn")) != handle_key(nfd("Čeˊwin"))
    for form in (nfd("Čeˊwɪn"), nfd("Čeˊwin")):
        got, why = resolve(handle_key(form), PROJECT)
        assert got is None
        assert "more than one way" in why


class TestCaseLadder:
    """A handle may be written lowercase, capitalized or uppercase, and an
    attestation in one case enables that case and every case above it
    (`lookup._resolve_cased`)."""

    def test_a_lowercase_attestation_enables_all_three(self):
        for handle, want in (("{ke'let}", "keˊlet"),
                             ("{Ke'let}", "Keˊlet"),
                             ("{KE'LET}", "KEˊLET")):
            out, refusals = expand(handle, PROJECT)
            assert refusals == [] and out == nfd(want)

    def test_the_ladder_never_descends(self):
        """`Kuluˊči` is a place, attested only capitalized."""
        out, refusals = expand("{kulu'c^i}", PROJECT)
        assert out == "{kulu'c^i}"
        assert "never lower it" in refusals[0]

    def test_a_capitalized_attestation_still_climbs(self):
        out, refusals = expand("{KULU'C^I}", PROJECT)
        assert refusals == [] and out == nfd("KULUˊČI")

    def test_raising_case_never_mints_a_glyph(self):
        """`str.upper()` maps `ɪ` U+026A to a glyph the keying spec does not contain,
        so the uppercase of such a form is refused."""
        got, why = _raise_case(nfd("vaˊɪrg̣ɪn"), 2)
        assert got is None and "not an ASCII letter" in why
        # ...while the capital, which touches only the ASCII `v`, is fine.
        assert _raise_case(nfd("vaˊɪrg̣ɪn"), 1)[0] == nfd("Vaˊɪrg̣ɪn")

    def test_a_combining_mark_survives_its_base_being_raised(self):
        assert _raise_case(nfd("g̣enɪˊmlinet"), 1)[0] == nfd("G̣enɪˊmlinet")

    def test_the_rank_reader_ignores_caseless_letters(self):
        """`ˊ` U+02CA is a modifier letter and passes `isalpha`, so an `isalpha`
        filter would decide `keˊlet` is not lowercase at all."""
        assert [_case_rank(nfd(s)) for s in ("keˊlet", "Keˊlet", "KEˊLET")] == [0, 1, 2]

    def test_the_lookup_offers_the_keys_the_expander_accepts(self):
        """`search` and `resolve` agree on what is ambiguous, over three cases of one
        word."""
        rows = [r for r in search(["Ke'let"], PROJECT)["matches"]
                if r["form"].casefold() == nfd("keˊlet").casefold()]
        assert len(rows) == 3
        assert not any(r["ambiguous"] for r in rows)
        for r in rows:
            assert r["key"], f"{r['form']!r} offered no key"
            assert expand(f"{{{r['key']}}}", PROJECT) == (r["form"], [])

    def test_case_variants_are_one_spelling_but_marks_still_conflict(self):
        assert resolve("ke'let", PROJECT)[0] == nfd("keˊlet")
        assert resolve(handle_key(nfd("Čeˊwɪn")), PROJECT)[0] is None


class TestQueryReduction:
    """A reader may type the form as the book prints it or as the key spells it, so
    query and corpus are both reduced."""

    @pytest.mark.parametrize("query", ["telqa'p", "telqap", "Telqäˊp", "Telqa:'p",
                                       "TELQAP", "telqä'p"])
    def test_every_spelling_of_one_form_reaches_it(self, query):
        forms = [r["form"] for r in search([query], PROJECT)["matches"]]
        assert nfd("Telqäˊp") in forms, f"{query!r} did not reach it"

    def test_the_query_is_decomposed_before_reduction(self):
        """A terminal hands over NFC, where `ä` would be dropped whole."""
        assert bare(unicodedata.normalize("NFC", "Telqäˊp")) == "telqap"
        assert bare(nfd("Telqäˊp")) == "telqap"

    def test_the_reduction_drops_modifier_letters_not_only_marks(self):
        """`ˊ` U+02CA and `ɪ` U+026A pass `isalnum()`."""
        assert bare(nfd("vaˊɪrg̣ɪn")) == "vargn"
        assert bare("va'i_rg.i_n") == "vairgin"

    @pytest.mark.parametrize("query", ["Taˊn˙ñɪn", "Ta'n*n~i_n", "tannin", "Tanñin"])
    def test_a_printed_form_carrying_a_small_cap_reaches_its_key(self, query):
        """`bare` drops `ɪ` where the key keeps an `i`; `_terms` searches both."""
        forms = [r["form"] for r in search([query], PROJECT)["matches"]]
        assert nfd("Taˊn˙ñɪn") in forms, f"{query!r} did not reach it"

    def test_the_reduction_alone_would_still_miss_it(self):
        assert bare(nfd("Taˊn˙ñɪn")) != bare("Ta'n*n~i_n")
        assert handle_key(nfd("Taˊn˙ñɪn")) == "Ta'n*n~i_n"

    def test_a_reduced_query_cannot_match_across_unrelated_forms(self):
        """A query that reduces to nothing matches nothing, not everything."""
        assert bare("'''") == ""
        assert search(["'''"], PROJECT)["matches"] == []


def test_a_form_the_corpus_barely_attests_gets_no_handle():
    got, why = resolve("Kulu'c^i", PROJECT, min_pages=99)
    assert got is None and "below the floor" in why
    assert resolve("Kulu'c^i", PROJECT, min_pages=2)[0] == nfd("Kuluˊči")


def test_context_lines_carry_the_form_in_use():
    r = search(["kulu"], PROJECT)
    assert any(nfd("Kuluˊči Bay") in ln["text"] for ln in r["context"])


def test_an_empty_result_is_not_a_corpus_wide_negative():
    """The index cannot see an unmarked native word, and the answer says so."""
    r = search(["zzzznotaword"], PROJECT)
    assert r["matches"] == []
    assert "not evidence the corpus lacks the word" in r["floor"]


def test_unkeyable_forms_are_counted_and_not_silently_dropped():
    assert index(PROJECT)["unkeyable"]
    assert search(["kulu"], PROJECT)["unkeyable"] > 0


# --- the write path -------------------------------------------------------

def _proposal(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": {"1": {"text": text}}}, ensure_ascii=False,
                            indent=2), encoding="utf-8")
    return p


def test_a_handle_expands_inline_inside_english_prose(tmp_path):
    p = _proposal(tmp_path, "x")
    set_field(p, "1", "text", "The bay of {Kulu'c^i}, they say.", PROJECT)
    rec = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    assert rec["text"] == nfd("The bay of Kuluˊči, they say.")
    assert rec["as_typed"] == "The bay of {Kulu'c^i}, they say."


# --- the path a reader actually takes -------------------------------------
#
# Readers write proposal.json whole and seldom call `reading set`, so `fix`, which
# runs on every page, expands handles too.


def test_fix_expands_a_handle_written_straight_into_the_file(tmp_path):
    p = _proposal(tmp_path, "The bay of {Kulu'c^i}, they say.")
    fix(p, PROJECT)
    rec = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    assert rec["text"] == nfd("The bay of Kuluˊči, they say.")
    assert rec["as_typed"] == "The bay of {Kulu'c^i}, they say."


def test_fix_leaves_an_unhandled_line_alone(tmp_path):
    """The review badge reads the field's presence, so not even an empty `as_typed`."""
    p = _proposal(tmp_path, nfd("Kuluˊči read off the page"))
    fix(p, PROJECT)
    assert "as_typed" not in json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]


def test_fix_refuses_the_whole_page_on_a_bad_handle(tmp_path):
    p = _proposal(tmp_path, "{C^e'win} is spelled two ways")
    with pytest.raises(ValueError, match="more than one way"):
        fix(p, PROJECT)
    text = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]["text"]
    assert text == "{C^e'win} is spelled two ways"


def test_fix_refuses_a_handle_the_floor_declined(tmp_path):
    """The brace is not a way round `--min-pages`: a form on one page resolves at the
    default of 1, and is refused once the caller raises the floor."""
    # Built, so it cannot drift as `gt/ocr/` grows.
    root = write_project(tmp_path / "one-page")
    (root / "gt" / "ocr").mkdir(parents=True)
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "marks.json").write_text(
        (PROJECT / "config" / "marks.json").read_text(encoding="utf-8"),
        encoding="utf-8")
    src = next((PROJECT / "gt" / "ocr").glob("chukchi-1-051.xml"))
    (root / "gt" / "ocr" / src.name).write_text(src.read_text(encoding="utf-8"),
                                                encoding="utf-8")
    assert resolve("Nu'nlig.ren", root)[0] == nfd("Nuˊnlig̣ren")
    assert resolve("Nu'nlig.ren", root, min_pages=2)[0] is None

    p = _proposal(root, "The village of {Nu'nlig.ren} stands there.")
    fix(p, root)
    rec = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    assert rec["text"] == f"The village of {nfd('Nuˊnlig̣ren')} stands there."
    assert rec["as_typed"] == "The village of {Nu'nlig.ren} stands there."

    # `fix` takes no floor of its own; the one in force is `expand`'s.
    out, refusals = expand("The village of {Nu'nlig.ren} stands there.",
                           root, min_pages=2)
    assert out == "The village of {Nu'nlig.ren} stands there."
    assert refusals and "below the floor" in refusals[0]


def test_nothing_half_expands(tmp_path):
    """One bad handle aborts the write."""
    p = _proposal(tmp_path, "original")
    with pytest.raises(ValueError, match="more than one way"):
        set_field(p, "1", "text", "{Kulu'c^i} and {C^e'win}", PROJECT)
    assert json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]["text"] == "original"


def test_a_bulk_write_refuses_whole(tmp_path):
    p = _proposal(tmp_path, "original")
    with pytest.raises(ValueError, match="line 2"):
        set_fields(p, {"1": "{Kulu'c^i}", "2": "{C^e'win}"}, "text", PROJECT)
    assert json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]["text"] == "original"


def test_hand_keying_the_line_withdraws_the_corpus_claim(tmp_path):
    p = _proposal(tmp_path, "x")
    set_field(p, "1", "text", "{Kulu'c^i}", PROJECT)
    assert "as_typed" in json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    set_field(p, "1", "text", nfd("Kuluˊči"), PROJECT)
    assert "as_typed" not in json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]


def test_a_note_is_not_expanded(tmp_path):
    """A note may mention a handle without meaning it."""
    p = _proposal(tmp_path, "x")
    set_field(p, "1", "note", "looks like {Kulu'c^i}", PROJECT)
    rec = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    assert rec["note"] == "looks like {Kulu'c^i}"
    assert "as_typed" not in rec


def test_a_stray_brace_is_refused(tmp_path):
    """No page keys a brace; the one 1-359 prints is described in a note."""
    p = _proposal(tmp_path, "x")
    with pytest.raises(ValueError, match="brace"):
        set_field(p, "1", "text", "a {stray brace", PROJECT)


def test_expand_is_a_round_trip(tmp_path):
    p = _proposal(tmp_path, "x")
    set_field(p, "1", "text", "{Kulu'c^i} and {Kulu'sik}", PROJECT)
    rec = json.loads(p.read_text(encoding="utf-8"))["lines"]["1"]
    assert expand(rec["as_typed"], PROJECT)[0] == rec["text"]


# --- the check arms -------------------------------------------------------

def _issues(tmp_path: Path, rec: dict) -> list[str]:
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps({"lines": {"1": rec}}, ensure_ascii=False, indent=2),
                 encoding="utf-8")
    return [i["issue"] for i in check(p, root=PROJECT)]


def test_check_catches_a_record_that_disagrees_with_its_reading(tmp_path):
    got = _issues(tmp_path, {"text": "Something else entirely",
                             "as_typed": "{Kulu'c^i}"})
    assert any("does not expand to text" in i for i in got)


def test_check_catches_a_record_with_no_handle_in_it(tmp_path):
    got = _issues(tmp_path, {"text": "plain", "as_typed": "plain"})
    assert any("carries no handle" in i for i in got)


def test_check_catches_an_unexpanded_brace(tmp_path):
    got = _issues(tmp_path, {"text": "left {Kulu'c^i} in"})
    assert any("brace in the reading" in i for i in got)


def test_a_handled_line_is_not_asked_to_narrate_a_reading_it_did_not_make(tmp_path):
    """`resolved` accounts for marks settled at the raster. A handle settled none, and
    asking would get an invented account; a hand-keyed remainder still answers."""
    pure = _issues(tmp_path, {"text": nfd("Kuluˊči"), "as_typed": "{Kulu'c^i}"})
    assert not any("no resolved field" in i for i in pure)
    mixed = _issues(tmp_path, {"text": nfd("Kuluˊči and Egaˊč"),
                               "as_typed": nfd("{Kulu'c^i} and Egaˊč")})
    assert any("no resolved field" in i for i in mixed)


def test_cyrillic_short_i_is_not_notation_to_account_for(tmp_path):
    """й is `и` + U+0306 under NFD: a letter, not a mark a reader settled."""
    russian = _issues(tmp_path, {"text": nfd("Якутскіе Казаки, Москва, 1883.")})
    assert not any("no resolved field" in i for i in russian)


def test_the_breve_exception_does_not_reach_the_tier1_sorts(tmp_path):
    """`ŭ` and `ĭ` are §2.2/§2.6 sorts and still answer for themselves."""
    latin = _issues(tmp_path, {"text": nfd("kŭmɪˊñɪn")})
    assert any("no resolved field" in i for i in latin)


def test_a_diaeresis_in_a_european_name_is_not_notation(tmp_path):
    """ö, ü and ï are ordinary spelling in cited names; the key on `1-030` has no row
    for any of them."""
    german = _issues(tmp_path, {"text": nfd("13. Müller, G. F. Description of")})
    assert not any("no resolved field" in i for i in german)
    swedish = _issues(tmp_path, {"text": nfd("Nordenskiöld reports that")})
    assert not any("no resolved field" in i for i in swedish)


def test_the_diaeresis_exception_does_not_reach_a_or_e(tmp_path):
    """`ä` and `ë` are §2.3 sorts and still answer for themselves."""
    for word in ("Geëk Land", "vaˊlwɪjŋ-ä"):
        got = _issues(tmp_path, {"text": nfd(word)})
        assert any("no resolved field" in i for i in got), word


def test_a_diaeresis_on_an_unnamed_base_is_still_asked_about(tmp_path):
    """The table lists exclusions, so a base nobody has ruled on is asked about."""
    got = _issues(tmp_path, {"text": nfd("ÿ")})
    assert any("no resolved field" in i for i in got)


def test_an_expansion_is_not_a_correction(tmp_path):
    """Why handles expand on write and not when the page is served: the proposal and
    the decision then hold the same text, and `reading corrections` counts no edit that
    nobody made."""
    from harness.review import corrections

    d = tmp_path / "review" / "1-001"
    d.mkdir(parents=True)
    line = {"text": nfd("Kuluˊči"), "as_typed": "{Kulu'c^i}"}
    (d / "proposal.json").write_text(
        json.dumps({"lines": {"1": line}}, ensure_ascii=False), encoding="utf-8")
    (d / "decision.json").write_text(
        json.dumps({"saved_at": "2026-08-06T00:00:00-0400",
                    "lines": {"1": {"text": nfd("Kuluˊči"), "edited": False}}},
                   ensure_ascii=False), encoding="utf-8")
    assert corrections(tmp_path)["changes"] == []


def test_the_corpus_badge_is_derived_and_the_line_never_dims(tmp_path):
    """The badge comes from `as_typed`, not from anything the reader opts into, and it
    keeps a handled line from dimming for agreeing with the draft."""
    from harness.tests.test_reader_surfacing import _rendered

    html = _rendered(tmp_path, {
        "0": {"text": nfd("Kuluˊči"), "as_typed": "{Kulu'c^i}"},
        "1": {"text": "plain english line"},
    })
    import re
    cls = {m.group(2): m.group(1) for m in
           re.finditer(r'<div class="(ln[^"]*)" id="l(\d+)"', html)}
    assert "noted" in cls["0"], "the handled line would dim for agreeing"
    assert "noted" not in cls["1"]
    assert "nb-corpus" in html.split('id="l0"')[1].split('id="l1"')[0]
    assert "as typed:" in html


def test_a_clean_handled_line_gates_nothing(tmp_path):
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps(
        {"lines": {"1": {"text": nfd("Kuluˊči"), "as_typed": "{Kulu'c^i}"}}},
        ensure_ascii=False, indent=2), encoding="utf-8")
    assert not [i for i in check(p, root=PROJECT) if i["severity"] == "defect"]


# ---------------------------------- the neighbourhood a reader is shown up front

def _store(tmp_path: Path, *refs: str) -> Path:
    """A root holding only the named ground-truth pages, and no `scans/`: the window
    is arithmetic on the ref, and a fresh clone must render a prompt."""
    root = write_project(tmp_path / "store")
    (root / "gt" / "ocr").mkdir(parents=True)
    (root / "config").mkdir(exist_ok=True)
    (root / "config" / "marks.json").write_text(
        (PROJECT / "config" / "marks.json").read_text(encoding="utf-8"),
        encoding="utf-8")
    for ref in refs:
        src = PROJECT / "gt" / "ocr" / f"chukchi-{ref}.xml"
        if src.exists():
            (root / "gt" / "ocr" / src.name).write_text(
                src.read_text(encoding="utf-8"), encoding="utf-8")
    return root


def _dispatchable(root: Path, ref: str) -> None:
    """What `build` refuses without: zones, an `mz/ocr/` draft (made up here, since
    `mz/` is not in a clone) and the real `dispatch.md`."""
    doc = root / ".claude" / "skills" / "rebuild-groundtruth" / "dispatch.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(
        (REPO / ".claude" / "skills" / "rebuild-groundtruth" / "dispatch.md")
        .read_text(encoding="utf-8"), encoding="utf-8")
    ns = "http://www.loc.gov/standards/alto/ns-v4#"
    body = ('<TextLine ID="l1" HPOS="100" VPOS="200" WIDTH="1700" HEIGHT="50" '
            'BASELINE="100 245 1800 245"><Shape><Polygon POINTS="100 200 1800 250"/>'
            '</Shape><String CONTENT="x" HPOS="100" VPOS="200" WIDTH="1700" '
            'HEIGHT="50"/></TextLine>')
    for store, block in (("gt/zones", "Paragraph"), ("mz/ocr", "r1")):
        p = root / store / f"chukchi-{ref}.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'<alto xmlns="{ns}"><Layout><Page><PrintSpace>'
                     f'<TextBlock ID="{block}">{body}</TextBlock>'
                     "</PrintSpace></Page></Layout></alto>", encoding="utf-8")


def test_the_span_is_the_pages_before_and_nothing_after(tmp_path):
    from harness.lookup import nearby
    root = _store(tmp_path, "1-051", "1-052", "1-053")
    # `most` past the cap throughout: these tests are about the window.
    forms = {r["form"] for r in nearby("1-053", root, span=5, most=999)}
    assert nfd("Nuˊnlig̣ren") in forms
    assert nfd("Nuˊnlig̣ren") not in {
        r["form"] for r in nearby("1-051", root, span=5, most=999)}


def test_the_span_is_a_window_not_the_corpus(tmp_path):
    from harness.lookup import nearby
    root = _store(tmp_path, "1-051", "1-052", "1-053", "1-054")
    assert nfd("Nuˊnlig̣ren") in {
        r["form"] for r in nearby("1-054", root, span=3, most=999)}
    assert nfd("Nuˊnlig̣ren") not in {
        r["form"] for r in nearby("1-054", root, span=2, most=999)}


def test_a_word_the_book_sets_two_ways_is_shown_as_both_and_keyed_as_neither(tmp_path):
    """Shown nothing, a reader would take the word for settled."""
    from harness.lookup import nearby
    root = _store(tmp_path, "1-042", "1-052", "1-053")
    rows = nearby("1-053", root, span=20, most=999)
    pair = [r for r in rows if r["form"] in (nfd("Čeˊwɪn"), nfd("Čeˊwin"))]
    assert {r["form"] for r in pair} == {nfd("Čeˊwɪn"), nfd("Čeˊwin")}
    assert all(r["ambiguous"] and r["key"] == "" for r in pair)
    at = [i for i, r in enumerate(rows) if r in pair]
    assert at == list(range(at[0], at[0] + 2))


def test_the_cap_cannot_cut_a_contested_word_in_half(tmp_path):
    """Capped by bucket, never by row."""
    from harness.lookup import nearby
    root = _store(tmp_path, "1-042", "1-052", "1-053")
    for most in range(1, 6):
        buckets = {r["bucket"] for r in nearby("1-053", root, span=20, most=most)}
        for b in buckets:
            shown = [r for r in nearby("1-053", root, span=20, most=most)
                     if r["bucket"] == b]
            assert len(shown) == 1 or all(r["ambiguous"] for r in shown)


def test_every_row_offers_a_handle_that_resolves_to_its_form(tmp_path):
    from harness.lookup import nearby
    root = _store(tmp_path, "1-051", "1-052", "1-053")
    rows = [r for r in nearby("1-053", root, span=20) if not r["ambiguous"]]
    assert rows
    for r in rows:
        assert r["key"], r
        assert resolve(r["key"], root)[0] == r["form"]


def test_the_page_block_renders_the_handle_a_reader_would_type(tmp_path):
    """Braces intact: a bare form would be copied, and copying leaves no record. On a
    store of its own, since `build` refuses a page the live one has keyed."""
    from harness.dispatch import build
    root = _store(tmp_path, "2-244", "2-245", "2-246", "2-247", "2-248")
    _dispatchable(root, "2-249")
    rows = build("2-249", root)["page_block"].splitlines()
    line = [ln for ln in rows if "->" in ln and ln.strip().startswith("- {")]
    assert line, rows[-6:]


def test_the_list_is_capped_and_ranked_by_what_the_stretch_actually_uses(tmp_path):
    from harness.lookup import NEARBY_MOST, nearby
    root = _store(tmp_path, *(f"1-0{n}" for n in range(40, 60)))
    rows = nearby("1-059", root, span=20)

    # Buckets, not rows: one may hold several keyable forms (`Aiˊwan` / `aiˊwan`).
    order = list(dict.fromkeys(r["bucket"] for r in rows))
    assert len(order) <= NEARBY_MOST

    totals = [sum(r["count"] for r in rows if r["bucket"] == b) for b in order]
    assert totals == sorted(totals, reverse=True)
    # …and a bucket's rows arrive together rather than interleaved with another's.
    assert [r["bucket"] for r in rows] == sorted(
        (r["bucket"] for r in rows), key=order.index)


def test_an_unconsultable_lexicon_does_not_refuse_the_dispatch(tmp_path):
    """It says *unavailable*: an empty list would read as a statement about the book."""
    from harness.dispatch import build
    from harness.tests.test_dispatch_prompt import make_page
    root = make_page(tmp_path)                     # no config/marks.json in it
    block = build("3-063", root)["page_block"]
    assert "unavailable" in block and "infer nothing from its silence" in block


class TestCompoundFallback:
    """A hyphenated query the corpus holds only as its elements."""

    #: Nonsense, since a real compound may be ratified later and stop missing.
    ABSENT = "zzqx"

    def test_the_whole_misses_and_the_elements_answer(self):
        res = search([nfd(f"{self.ABSENT}-Taˊn˙ñɪn")], PROJECT)
        assert res["matches"], "the elements should have answered"
        assert nfd("Taˊn˙ñɪn") in [r["form"] for r in res["matches"]]

    def test_the_widening_is_named_rather_than_silent(self):
        res = search([nfd(f"{self.ABSENT}-Taˊn˙ñɪn")], PROJECT)
        assert res["split"], "a widened search must say it widened"
        assert nfd("Taˊn˙ñɪn") in res["split"]

    def test_the_absent_element_really_is_absent(self):
        assert search([self.ABSENT], PROJECT)["matches"] == []

    def test_a_compound_the_corpus_holds_whole_is_not_split(self):
        res = search(["Ta'n*n~i_n-we+'thaw"], PROJECT)
        assert res["matches"]
        assert res["split"] == ""

    def test_a_one_character_element_is_not_a_query(self):
        assert L.compound_parts(nfd("a-Taˊn˙ñɪn")) == [nfd("Taˊn˙ñɪn")]


class TestLeaveOneOut:
    """`index(exclude=…)`: the prior must not hold what it judges. A restored page's
    ground truth descends from its own proposal, and a batch's pages are one witness.

    The form is taken from the index, so no later page can overturn a test."""

    def _a_form(self, idx: dict) -> tuple[str, set[str]]:
        """Some keyed form and the refs it is attested on."""
        for b in idx["buckets"].values():
            for key, f in b["forms"].items():
                return key, set(f["refs"])
        raise AssertionError("the corpus index is empty")

    def test_excluding_every_page_a_form_is_on_removes_it(self):
        idx = index(PROJECT)
        key, refs = self._a_form(idx)
        assert key in idx["by_key"]
        assert key not in index(PROJECT, exclude=refs)["by_key"]

    def test_a_string_is_taken_as_one_ref_not_a_set_of_characters(self):
        idx = index(PROJECT)
        key, refs = self._a_form(idx)
        one = sorted(refs)[0]
        got = index(PROJECT, exclude=one)
        assert got["buckets"], "excluding one ref must not empty the corpus"
        assert one not in {r for b in got["buckets"].values() for r in b["refs"]}

    def test_excluding_nothing_is_the_whole_corpus(self):
        assert index(PROJECT, exclude=None)["by_key"] == index(PROJECT)["by_key"]
        assert index(PROJECT, exclude=[])["by_key"] == index(PROJECT)["by_key"]
