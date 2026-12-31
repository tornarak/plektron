"""Footnote markers, checked by counting.

A marker is printed in the body and again at its note, and numbering restarts on every
page, so the values run from 1 without a gap and each occurs at least twice. Nothing
else sees a marker keyed as a plain digit: it is the right number.
"""
import json

from harness.detectors import footnote_report
from harness.proposal_check import DEFECT, check


def test_clean_page_passes():
    rep = footnote_report([
        "also accurate.¹",
        "the Anadyr River.² The Russians subsequently founded",
        "narrow island Mɪˊs˙qᴀn, ³ in Holy Cross Bay; and",
        "¹ In his statistics, Krause gives for the large village",
        "² On the Middle Anadyr live about ten Chukchee families",
        "³ Long, narrow islands or spits, consisting of sand",
    ])
    assert rep["counts"] == {1: 2, 2: 2, 3: 2}
    assert rep["gaps"] == []
    assert rep["singletons"] == []
    assert rep["ascii_openers"] == []


def test_page_with_no_footnotes_is_not_an_issue():
    rep = footnote_report(["ordinary prose", "more prose"])
    assert rep == {"counts": {}, "gaps": [], "singletons": [],
                   "ascii_openers": [], "figure_locants": []}


def test_gap_in_the_run_is_reported():
    rep = footnote_report(["a.¹", "¹ note", "b.³", "³ note"])
    assert rep["gaps"] == [2]


def test_singleton_marker_is_reported():
    """From `2-034`: body reference keyed ¹, note opener keyed ASCII 1."""
    rep = footnote_report(["ceremonial dances.¹ The woman", "1 See Chapter XIV."])
    assert rep["singletons"] == [1]
    assert [o["digit"] for o in rep["ascii_openers"]] == [1]


def test_more_than_two_occurrences_is_fine():
    """`3-005` prints ⁶ three times."""
    rep = footnote_report(["a.⁶", "⁶ note", "and again ⁶ here"])
    assert rep["singletons"] == []
    assert rep["gaps"] == list(range(1, 6))  # 1..5 genuinely missing here


def test_an_all_ascii_page_is_a_known_limit_not_a_catch():
    """With no superscript there is no convention to check against. Do not drop the
    prior-superscript condition to catch this: it would fire on ordinary prose
    (`test_wrapped_body_line_beginning_with_a_numeral_is_not_flagged`)."""
    rep = footnote_report(["also accurate.1", "1 Compare Melikoff, p. 136."])
    assert rep["gaps"] == [] and rep["singletons"] == []
    assert rep["ascii_openers"] == []


def test_numbered_list_items_do_not_collide():
    """The book sets list items as digit + period."""
    rep = footnote_report([
        "1. ɪnp-luˊwleñ-yiˊᵋlhɪn (“old-buck month”), from about the 20th",
        "2. Čačanloˊrg̣ɪn (“cold udder [month]”).",
        "5. Imlɪˊrɪlɪn (“water [month]”).",
    ])
    assert rep["ascii_openers"] == []


def test_wrapped_body_line_beginning_with_a_numeral_is_not_flagged():
    """`1-053` wraps "...Nordquist, / 2 houses)." and prints no footnote 2. This is
    why a bare digit needs a prior superscript."""
    assert footnote_report(["2 houses)."])["ascii_openers"] == []


def test_a_song_s_number_is_not_a_footnote_opener():
    """*The Eskimo of Siberia* numbers its songs `1 (a).` and credits them `2 (a-c) Sung
    by …`, on pages with footnotes. A note that opens with a bare digit is still caught."""
    rep = footnote_report(["II. — SONGS.¹", "1 (a).", "2 (a-c) Sung by Čeˊlhat, an Asiatic",
                           "6 (a, b) Sung by Apˊs˙iˊñak, an Asiatic", "1 (For explanation, see p. 456.)"])
    assert [o["line"] for o in rep["ascii_openers"]] == [4]


def test_a_bare_digit_before_the_first_superscript_is_not_flagged():
    """The test is reading order, not position on the page: some pages are half
    footnotes."""
    rep = footnote_report(["2 houses).", "¹ Besides these, there are about 400"])
    assert rep["ascii_openers"] == []


# --- the figure sub-part locant ---------------------------------------------
#
# `(Fig. 17, f¹)`: a raised numeral picking out one labelled detail of a plate. It
# anchors no note and is printed once, so counting it would push a reader to key `a1`.

ATTESTED_LOCANTS = [           # whole lines from gt/ocr/
    "is used (see Fig. 17, f¹), that is loosely tied to the right runner, and, when",
    "155, a¹), and are bought from traders.",
    "and the Kamchadal (Fig. 155, b, d¹). Leather thimbles in similar shapes are",
    "also used (Fig. 155, c¹).",
]

ATTESTED_MARKERS = [           # real markers from the same store, near the shape
    "Nepeˊkuten (Eskimo, Napaˊkutak), on the island called Ipeˊkut (Eskimo, Ciˊṛluk⁶),",
    "Kihiˊni (Eskimo, Kiˊhi ¹), on an island of the same name: 3 houses",
    "Nelson ¹) misspell it “Circassian” (Cherkessky, Черкесскій). It is sold either",
    "14. Ilhɪ-lileˊ (“white-eyed” [albino] ¹).",
]


def test_a_figure_locant_does_not_count_as_a_marker():
    for line in ATTESTED_LOCANTS:
        rep = footnote_report([line])
        assert rep["counts"] == {}, line
        assert rep["singletons"] == [] and rep["gaps"] == [], line


def test_a_real_marker_near_the_locant_shape_still_counts():
    """A locant is raised on a lone letter: `Ciˊṛluk⁶)` has a whole word there, and
    the other three have a space."""
    for line in ATTESTED_MARKERS:
        rep = footnote_report([line])
        assert rep["singletons"], line


def test_a_locant_does_not_establish_the_page_convention():
    """A bare digit after a locant is still just a digit."""
    rep = footnote_report(["also used (Fig. 155, c¹).", "2 houses)."])
    assert rep["ascii_openers"] == []


def test_a_locant_is_reported_rather_than_silently_dropped():
    rep = footnote_report(ATTESTED_LOCANTS)
    assert [lo["digit"] for lo in rep["figure_locants"]] == [1, 1, 1, 1]
    assert rep["figure_locants"][0]["line"] == 0
    # The excerpt is the line as printed, not the line with the locant cut out.
    assert "f¹" in rep["figure_locants"][0]["text"]


def test_a_page_of_locants_and_one_real_note_keeps_the_note(tmp_path):
    """The shape of `1-148`."""
    rep = footnote_report(["a brake (Fig. 21, a¹) checks the motion",
                           "described by Nelson.¹", "¹ Nelson, p. 136."])
    assert rep["counts"] == {1: 2}
    assert rep["singletons"] == [] and rep["gaps"] == []


def _proposal(tmp_path, lines, footnotes=None):
    doc = {"lines": {str(i): {"text": t} for i, t in enumerate(lines)}}
    if footnotes is not None:
        doc["footnotes"] = footnotes
    p = tmp_path / "proposal.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return p


def test_check_reports_a_page_level_issue(tmp_path):
    issues = check(_proposal(tmp_path, ["dances.¹ The woman", "1 See Chapter XIV."]))
    fn = [i for i in issues if i["issue"] == "footnote markers"]
    assert len(fn) == 1
    assert fn[0]["line"] == "-"          # page-level, not pinned to a line
    assert "occur once" in fn[0]["detail"]
    assert "explained:" not in fn[0]["detail"]


def test_an_explanation_downgrades_but_does_not_delete(tmp_path):
    """A page seam legitimately breaks the pairing. The reason goes in `detail`,
    because every detector's record shares one key set
    (`proposal_check.ISSUE_FIELDS`)."""
    path = _proposal(tmp_path, ["dances.¹ The woman"],
                     footnotes={"note": "note text runs onto 2-035; opener is there"})
    fn = [i for i in check(path) if i["issue"] == "footnote markers"]
    assert len(fn) == 1
    assert "explained: " in fn[0]["detail"]
    assert "2-035" in fn[0]["detail"]
    assert "occur once" in fn[0]["detail"]
    # It stops gating: the explanation is all a reader can do about it.
    from harness.proposal_check import ADVISORY
    assert fn[0]["severity"] == ADVISORY


def test_an_unexplained_pairing_still_gates(tmp_path):
    fn = [i for i in check(_proposal(tmp_path, ["dances.¹ The woman"]))
          if i["issue"] == "footnote markers"]
    assert fn[0]["severity"] == DEFECT


def test_an_explanation_does_not_discharge_a_bare_ascii_opener(tmp_path):
    """The digit is the keying, not the print; the remedy is the superscript."""
    path = _proposal(tmp_path, ["dances.¹ The woman", "1 See Chapter XIV."],
                     footnotes="the opener is printed as a full-size digit")
    fn = [i for i in check(path) if i["issue"] == "footnote markers"]
    assert len(fn) == 1 and fn[0]["severity"] == DEFECT
    assert "bare ASCII" in fn[0]["detail"]


def test_explanation_accepts_a_bare_string_too(tmp_path):
    path = _proposal(tmp_path, ["dances.¹"], footnotes="seam case")
    fn = [i for i in check(path) if i["issue"] == "footnote markers"]
    assert fn[0]["detail"].endswith("explained: seam case")


def test_clean_page_emits_no_footnote_issue(tmp_path):
    path = _proposal(tmp_path, ["a.¹", "¹ note"])
    assert [i for i in check(path) if i["issue"] == "footnote markers"] == []


def test_a_locant_never_gates_but_always_prints(tmp_path):
    from harness.proposal_check import ADVISORY
    issues = check(_proposal(tmp_path, ["is used (see Fig. 21, a¹), that is tied"]))
    assert [i for i in issues if i["issue"] == "footnote markers"] == []
    lo = [i for i in issues if i["issue"] == "figure locant, not a footnote"]
    assert len(lo) == 1 and lo[0]["severity"] == ADVISORY
    assert not [i for i in issues if i["severity"] == DEFECT]


# --- the normalize bucket: scoping, and the report-only tier -----------------

def test_normalize_scopes_the_check_to_stores_holding_running_text(tmp_path):
    """`gt/fig/` and `gt/seg/` hold geometry; in the JSON stores a leading digit is a
    volume or a page."""
    from harness.normalize import _footnote_hits
    for rel in ("gt/fig/chukchi-1-123.xml", "gt/seg/chukchi-1-123.xml",
                "edition/authorities.json", "edition/loi.json"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("1 See Chapter XIV.", encoding="utf-8")
        assert _footnote_hits(p, tmp_path) == [], rel


def test_normalize_reads_ocr_alto_in_document_order(tmp_path):
    """The real shape: one String per TextLine, CONTENT carrying the text."""
    from harness.normalize import _footnote_hits
    p = tmp_path / "gt" / "ocr" / "chukchi-2-034.xml"
    p.parent.mkdir(parents=True)
    p.write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page>'
        '<TextLine ID="l0"><String CONTENT="ceremonial dances.¹ The woman"/></TextLine>'
        '<TextLine ID="l1"><String CONTENT="1 See Chapter XIV."/></TextLine>'
        "</Page></Layout></alto>", encoding="utf-8")
    hits = _footnote_hits(p, tmp_path)
    traps = {h["trap"] for h in hits}
    assert "marker printed twice, keyed once" in traps
    assert "bare ASCII digit where a superscript was meant" in traps


def test_footnote_markers_do_not_gate_the_exit_code(tmp_path):
    """At a page seam a note's reference and its text are on different pages."""
    from harness import normalize as N
    p = tmp_path / "gt" / "ocr" / "chukchi-2-034.xml"
    p.parent.mkdir(parents=True)
    p.write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout><Page>'
        '<TextLine ID="l0"><String CONTENT="ceremonial dances.¹ The woman"/></TextLine>'
        '<TextLine ID="l1"><String CONTENT="1 See Chapter XIV."/></TextLine>'
        "</Page></Layout></alto>", encoding="utf-8")
    rep = N.scan(tmp_path)
    assert rep["footnote_markers"], "the defect must be reported"
    assert not rep["nfd_offenders"]
    assert not rep["unlicensed_marks"]
    assert not rep["spacing_offenders"]


# --- the editors must not reformat a file they do not own -------------------

def test_replace_preserves_the_files_own_indentation(tmp_path):
    """decision.json is written at indent=1, proposal.json at indent=2, and `--path`
    lets the editors target either."""
    import json as _j

    from harness.proposal_check import replace_in_field

    for indent in (1, 2, 4):
        p = tmp_path / f"decision-{indent}.json"
        p.write_text(_j.dumps({"lines": {"43": {"text": "1 See Chapter XIV."}}},
                              ensure_ascii=False, indent=indent), encoding="utf-8")
        replace_in_field(p, "43", "text", "1 ", "¹ ", which="first")
        after = p.read_text(encoding="utf-8")
        assert _j.loads(after)["lines"]["43"]["text"] == "¹ See Chapter XIV."
        body = [ln for ln in after.splitlines()[1:] if ln.strip()]
        assert body[0].startswith(" " * indent), f"indent={indent} not preserved"
        assert not body[0].startswith(" " * (indent + 1)), f"indent={indent} widened"


def test_a_full_size_paren_opener_pairs_with_a_raised_reference():
    """The 1900 *Materials*: `языка¹).` in the text, `1) Извѣстія…` at the foot
    (the editor, 2026-11-16). Counted only for a text whose rules say so."""
    page = ["о строѣ языка¹).", "prose", "1) Извѣстія Императорской Академіи"]
    assert footnote_report(page, paren_opener=True)["singletons"] == []
    assert footnote_report(page)["singletons"] == [1]


def test_a_numbered_list_at_a_line_head_is_not_an_opener():
    """The book sets lists as `1) 48 текстовъ…`; with no raised reference before
    it on the page, such a line is prose."""
    rep = footnote_report(["отдѣловъ:", "1) 48 текстовъ", "2) 96 пересказовъ"],
                          paren_opener=True)
    assert rep["counts"] == {}
