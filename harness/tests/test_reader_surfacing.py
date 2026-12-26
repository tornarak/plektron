"""Two ways a reader's page reaches the adjudicator's eye: the note, and the diff.

The review UI dims a line whose text matches the draft (`.agree`), and a reader's note
lifts the dimming. The note and not a detector, because no table need know the
character: `Kuvár` on 1-099 carries U+0301, which is in none.
"""
from __future__ import annotations

import json
from pathlib import Path

from harness.proposal_check import ADVISORY, DEFECT, NOTE_CLASSES, check


def _proposal(tmp_path: Path, ref: str, lines: dict) -> Path:
    d = tmp_path / "review" / ref
    d.mkdir(parents=True, exist_ok=True)
    p = d / "proposal.json"
    p.write_text(json.dumps({"lines": lines}), encoding="utf-8")
    return p


def _issues(tmp_path: Path, lines: dict) -> list[dict]:
    # No `ref`, so the corpus arms stay out of it.
    return check(_proposal(tmp_path, "1-048", lines))


def test_the_vocabulary_is_closed():
    """The review UI colours by it and `check` refuses by it: a new class needs both."""
    assert NOTE_CLASSES == ("doubt", "semantic", "print", "draft", "layout",
                            "artifact")


def test_an_unknown_class_is_a_defect(tmp_path):
    out = _issues(tmp_path, {"1": {"text": "the herd", "note": "speck",
                                   "class": "uncertain"}})
    hit = [i for i in out if "unknown note class" in i["issue"]]
    assert len(hit) == 1
    assert hit[0]["severity"] == DEFECT
    # The reader cannot open the reference, so the message carries the vocabulary.
    assert all(c in hit[0]["detail"] for c in NOTE_CLASSES)


def test_a_class_with_no_note_is_a_defect(tmp_path):
    out = _issues(tmp_path, {"1": {"text": "the herd", "class": "doubt"}})
    hit = [i for i in out if "no note" in i["issue"]]
    assert len(hit) == 1
    assert hit[0]["severity"] == DEFECT


def test_a_note_with_no_class_is_only_an_advisory(tmp_path):
    """A gate would push a reader that cannot classify its note to leave it out."""
    out = _issues(tmp_path, {"1": {"text": "the herd", "note": "ink speck"}})
    hit = [i for i in out if "no class" in i["issue"]]
    assert len(hit) == 1
    assert hit[0]["severity"] == ADVISORY
    assert not [i for i in out if i["severity"] == DEFECT]


def test_a_classed_note_raises_nothing(tmp_path):
    for cls in NOTE_CLASSES:
        out = _issues(tmp_path, {"1": {"text": "the herd", "note": "x",
                                       "class": cls}})
        assert not [i for i in out if "class" in i["issue"]], cls


# --- the invented line-final comma -----------------------------------------
#
# Readers add one that is neither on the page nor in the draft (1-038 L19, 1-058 L25).

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _rendered(root: Path, lines: dict, draft: dict | None = None) -> str:
    """One page, rendered. Every proposal line agrees with the ALTO, except where
    `draft` overrides what the ALTO says."""
    draft = draft or {}
    from harness.review import page_context
    from harness.web import templates

    def render_queue_html(ref, store, root, **kw):
        # The same two steps the server takes.
        ctx = page_context(ref, root, store, **kw)
        return templates.get_template("review/page.html").render(
            **ctx, base="/review", static="/static", request=None)

    from harness.tests.conftest import write_scan
    write_scan(root, "1-048")
    body = "".join(
        f'<TextLine ID="mz_1-048_l{i + 1}" HPOS="700" VPOS="{600 + i * 80}" '
        f'WIDTH="1400" HEIGHT="60" '
        f'BASELINE="700 {655 + i * 80} 2100 {655 + i * 80}">'
        f'<Shape><Polygon POINTS="700 {600 + i * 80} 2100 {660 + i * 80}"/>'
        f'</Shape><String CONTENT="{draft.get(str(i), v["text"])}" HPOS="700" '
        f'VPOS="{600 + i * 80}" WIDTH="1400" HEIGHT="60"/></TextLine>'
        for i, v in sorted(((int(k), v) for k, v in lines.items())))
    p = root / "mz" / "ocr" / "chukchi-1-048.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        '<PrintSpace HPOS="400" VPOS="400" WIDTH="2000" HEIGHT="3000">'
        f'<TextBlock ID="mz_1-048_r1" TAGREFS="T1">{body}</TextBlock>'
        "</PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags></alto>',
        encoding="utf-8")
    _proposal(root, "1-048", lines)
    return render_queue_html("1-048", "mz/ocr", root)


def test_an_agreeing_line_dims_and_a_noted_one_does_not(tmp_path):
    """Both lines match the draft exactly."""
    html = _rendered(tmp_path, {
        "0": {"text": "the herd was large"},
        "1": {"text": "the herd was large", "note": "acute on this vowel",
              "class": "doubt"},
    })
    quiet = html.split('id="l0"')[0].rsplit('<div class="', 1)[1]
    loud = html.split('id="l1"')[0].rsplit('<div class="', 1)[1]
    assert "agree" in quiet and "noted" not in quiet
    assert "agree" in loud and "noted" in loud


def test_the_badge_names_the_class(tmp_path):
    html = _rendered(tmp_path, {"0": {"text": "a", "note": "reads oddly",
                                      "class": "semantic"}})
    assert "nb-semantic" in html and ">SEMANTIC<" in html


def test_an_unclassed_note_still_lifts_the_dimming(tmp_path):
    html = _rendered(tmp_path, {"0": {"text": "a", "note": "ink speck"}})
    assert "noted" in html.split("id='l0'")[0].rsplit("<div class='", 1)[1]
    assert "nb-note" in html


def test_an_unknown_class_renders_neutral_rather_than_vanishing(tmp_path):
    """`check` refuses it; the UI must not also swallow the note."""
    html = _rendered(tmp_path, {"0": {"text": "a", "note": "something",
                                      "class": "uncertain"}})
    assert "nb-note" in html and "something" in html
    assert "nb-uncertain" not in html


def _check_with(root: Path, lines: dict, draft: dict | None = None) -> list[dict]:
    """Rendered fixture, checked with a `ref` so the draft arms run at all."""
    _rendered(root, lines, draft=draft)
    view = root / "ocr"
    view.mkdir(exist_ok=True)
    link = view / "chukchi-1-048.xml"
    if not link.exists():
        link.symlink_to(root / "mz" / "ocr" / "chukchi-1-048.xml")
    return check(root / "review" / "1-048" / "proposal.json", "1-048", root)


def _checked(root: Path, lines: dict) -> list[dict]:
    """The draft is the reader's lines without their final punctuation."""
    return _check_with(root, lines,
                       {k: v["text"].rstrip(",.;:") for k, v in lines.items()})


def _terminal(out: list[dict]) -> list[dict]:
    return [i for i in out if "line ends" in i["issue"]]


def _head_issues(root: Path, lines: dict) -> list[dict]:
    """Line 0 in a running-title band, the rest in the body, then checked."""
    from harness.tests.conftest import write_zones
    write_zones(root, "1-048", [("RunningTitleZone", 580, 670),
                                ("MainZone-P", 670, 1400)], x0=600, x1=2200)
    out = _check_with(root, lines)
    return [i for i in out if i["issue"] == "spaced reference in a running head"]


def test_a_spaced_reference_in_a_running_head_is_a_defect(tmp_path):
    """The 1900 Materials prints `II,134.` tight; the copies space it, and the reader
    cannot zoom the head to see otherwise."""
    hit = _head_issues(tmp_path, {"0": {"text": "352 Г. БОГОРАЗЪ, II, 134."},
                                  "1": {"text": "Говоритъ."}})
    assert len(hit) == 1 and hit[0]["severity"] == DEFECT
    assert hit[0]["line"] == "0"


def test_a_head_number_read_as_a_roman_numeral_is_a_defect(tmp_path):
    """1-345: the copies took the digits 111 for III."""
    hit = _head_issues(tmp_path, {"0": {"text": "II, III. МАТЕРІАЛЫ … 289"},
                                  "1": {"text": "Говоритъ."}})
    assert len(hit) == 1
    assert "roman" in hit[0]["detail"]


def test_a_spaced_head_is_not_told_to_convert_the_section_numeral(tmp_path):
    """The two faults need two messages: in «III, 156» (1-451) the III is the section's."""
    hit = _head_issues(tmp_path, {"0": {"text": "400 В. Г. БОГОРАЗЪ, III, 156."},
                                  "1": {"text": "Говоритъ."}})
    assert len(hit) == 1
    assert "close up the space" in hit[0]["detail"]
    assert "read as a roman" not in hit[0]["detail"]


def test_a_tight_head_and_a_spaced_numeral_in_the_body_raise_nothing(tmp_path):
    assert not _head_issues(tmp_path, {"0": {"text": "352 Г. БОГОРАЗЪ, II,134."},
                                       "1": {"text": "см. главу II, 3 и далѣе"}})


def test_a_comma_the_draft_does_not_have_is_a_defect(tmp_path):
    hit = _terminal(_checked(tmp_path, {"0": {"text": "afraid of anything unusual,"}}))
    assert len(hit) == 1
    assert hit[0]["severity"] == DEFECT
    assert hit[0]["token"] == ","


def test_a_line_matching_its_draft_raises_nothing(tmp_path):
    assert not _terminal(_checked(tmp_path, {"0": {"text": "afraid of anything unusual"}}))


def test_punctuation_the_draft_also_has_raises_nothing(tmp_path):
    assert not _terminal(_check_with(tmp_path, {"0": {"text": "the herd was large."}}))


def test_a_rekeyed_line_is_not_this_finding(tmp_path):
    """Only a line identical to the draft but for the mark qualifies."""
    assert not _terminal(_check_with(
        tmp_path, {"0": {"text": "afraid of nothing at all,"}},
        {"0": "afraid of anything unusual"}))


def test_a_noted_line_drops_to_advisory(tmp_path):
    """The note is how a reader says it looked and the comma is printed."""
    hit = _terminal(_checked(tmp_path, {
        "0": {"text": "afraid of anything unusual,",
              "note": "comma confirmed at 4x, @100"}}))
    assert len(hit) == 1
    assert hit[0]["severity"] == ADVISORY


def test_a_closing_bracket_is_not_sentence_punctuation(tmp_path):
    """Questioning one would fire on every wrapped gloss on a vocabulary page."""
    assert not _terminal(_check_with(tmp_path, {"0": {"text": "the herd was large)"}},
                                     {"0": "the herd was large"}))
