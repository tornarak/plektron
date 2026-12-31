"""Agents' zones and lines into the text: what may go in, at what rank, what is held, what is
asked of the editor, and what their answer does (`zones_accept`, `zones_twice`)."""
from __future__ import annotations

import json

import pytest
from conftest import (
    chukchi_zone_config,
    write_png,
    write_project,
    write_zone_config,
    write_zones,
)
from lxml import etree
from test_accept import _mz_page
from test_line_fixes import BOXES, SIZE, machine
from test_line_fixes import REF as LREF
from test_zones_review import REF, _page, _verdict, root  # noqa: F401

from harness import corrections as corr
from harness import dispatch, fixes, zones
from harness import readings as R
from harness import zones_accept as P
from harness import zones_review as Z
from harness import zones_twice as T
from harness.cli import main
from harness.layout import ProjectError, _project, project
from harness.lines import page_lines
from harness.paths import verdict_path
from harness.validate import Report, _rule_provenance

A = "model:a"


@pytest.fixture(autouse=True)
def _leaf_accepted(root):  # noqa: F811
    """A reader has been over the leaf and found no picture on it."""
    from harness.figures import set_none
    set_none(REF, root, R.LLM_FIGS)


ABSORB = {"op": "absorb", "line": 6, "into": "above", "why": "fused"}


def _bands(root, store=R.LLM_ZONES, ref=REF):  # noqa: F811
    return [(z["label"], z["y0"], z["y1"]) for z in zones.read_zones(ref, root, store=store)]


def _asked(root):  # noqa: F811
    """Less the ink the fixture's drawing leaves beside its boxes."""
    return [(q["ask"], q["said"]) for q in P.asked(REF, root) if q["ask"] != "print in no line"]


def test_an_accepted_page_is_llm_and_gt_zones_never_sees_it(root):  # noqa: F811
    _verdict(root, [ABSORB])
    assert R.zone_source(REF, root) == (R.GT_ZONES, R.GT_RANK)
    with pytest.raises(ValueError, match="whose review"):
        P.accept(REF, root, commit=True)
    P.accept(REF, root, A, commit=True)
    assert R.zone_source(REF, root) == (R.LLM_ZONES, R.LLM_RANK)
    assert R.zone_refs(root) == [REF] and P.accepted(REF, root)
    assert not zones.has_zones(REF, root)
    # The recognizer's lines take their zone from the accepted bands.
    recs = page_lines(root / "mz/ocr" / f"chukchi-{REF}.xml", root, ref=REF)
    assert next(r["zone"] for r in recs if r["index"] == 6) == "MainZone-Continued"


def test_a_page_with_a_line_in_no_band_is_held_and_asked_about(root):  # noqa: F811
    _verdict(root, [])
    assert Z.issues(REF, root)["errors"] == []          # the gate passes it
    with pytest.raises(ValueError, match="outside every zone: line 6"):
        P.accept(REF, root, A, commit=True)
    assert [a for a, _ in _asked(root)] == ["held"]


def test_a_note_holds_nothing_and_is_asked_until_it_is_dealt_with(root):  # noqa: F811
    _verdict(root, [ABSORB], notes=[{"line": 6, "text": "a table?"}])
    P.accept(REF, root, A, commit=True)
    assert _asked(root) == [("note", "line 6: a table?")]
    P.answer(REF, root, notes=True, commit=True)
    assert _asked(root) == []


def test_an_answer_about_a_zone_settles_the_note_on_its_line(root):  # noqa: F811
    _verdict(root, [ABSORB], notes=[{"line": 1, "text": "a table?"}])
    P.answer(REF, root, zone=1, commit=True)
    assert _asked(root) == [("note", "line 1: a table?")]
    P.answer(REF, root, zone=2, commit=True)
    assert _asked(root) == []


def test_a_page_unreviewed_or_the_editors_or_ruled_is_refused(root):  # noqa: F811
    with pytest.raises(ValueError, match="missing"):
        P.accept(REF, root)
    _verdict(root, [ABSORB])
    P.accept(REF, root, A, commit=True)
    zones.save_zones(REF, zones.read_zones(REF, root, store=R.LLM_ZONES), root)
    assert R.zone_source(REF, root) == (R.GT_ZONES, R.GT_RANK)
    assert P.candidates(root) == [] and P.asked(REF, root) == []
    with pytest.raises(ValueError, match="editor has saved"):
        P.accept(REF, root)


def test_ruling_a_leaf_takes_its_accepted_zones_with_it(root):  # noqa: F811
    _verdict(root, [ABSORB])
    P.accept(REF, root, A, commit=True)
    zones.clear_leaf(REF, root, "plate")
    assert not zones.alto_for(REF, root, R.LLM_ZONES).exists()
    assert R.zone_refs(root) == []


def test_the_setting_is_gone_and_says_what_took_its_place(tmp_path):
    (tmp_path / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}], "zones_publish": {}}),
        encoding="utf-8")
    _project.cache_clear()
    with pytest.raises(ProjectError, match="zones accept"):
        project(tmp_path)


# ---------------------------------------------------------------- the editor's answers

def test_an_answer_makes_one_zone_theirs_and_the_page_stays_an_agents(root):  # noqa: F811
    _verdict(root, [ABSORB])
    P.accept(REF, root, A, commit=True)
    was = P.items(REF, root)
    P.answer(REF, root, zone=2, label="MainZone-Other", commit=True)
    now = P.items(REF, root)
    assert [z["by"] for z in now] == ["agent", "editor", "agent", "agent"]
    assert now[1]["label"] == "MainZone-Other" and now[1]["y0"] == was[1]["y0"]
    assert not zones.has_zones(REF, root) and _bands(root)[1][0] == "MainZone-Other"
    # Another review of the page does not undo it.
    _verdict(root, [ABSORB, {"op": "relabel", "band": 2, "label": "MainZone-Quote", "why": "w"}])
    assert not P.accepted(REF, root)
    P.accept(REF, root, A, commit=True)
    assert _bands(root)[1][0] == "MainZone-Other"


def test_a_zone_part_of_the_one_above_and_one_nobody_drew(root):  # noqa: F811
    _verdict(root, [])
    P.answer(REF, root, zone=4, gone=True, commit=True)
    rec = Z.issues(REF, root)
    assert [z["label"] for z in rec["zones"]][2:] == ["MainZone-Continued"]
    assert rec["open"] == []                    # the loose line lay between the two
    P.answer(REF, root, zone=0, label="MainZone-Other", y0=482, y1=540, commit=True)
    assert [(z["label"], z["lines"]) for z in P.items(REF, root)][1:4] == [
        ("MainZone-P", "1"), ("MainZone-Other", "2"), ("MainZone-Continued", "3")]
    with pytest.raises(ValueError, match="none above"):
        P.answer(REF, root, zone=1, gone=True)
    with pytest.raises(ValueError, match="a new zone wants"):
        P.answer(REF, root, zone=0, label="MainZone-P")


def test_an_answer_on_a_saved_page_is_a_save(root):  # noqa: F811
    zones.save_zones(REF, zones.read_zones(REF, root, store=zones.MZDIR), root)
    P.answer(REF, root, zone=2, label="MainZone-Other", commit=True)
    assert _bands(root, zones.ZONEDIR)[1][0] == "MainZone-Other"
    assert not (root / "review" / REF / "zones_answers.json").exists()


# ---------------------------------------------------------------- lines

@pytest.fixture
def lined(tmp_path):
    """Three lines, the second across a gutter, and print at y 510 in no line."""
    tmp_path = write_project(tmp_path / "lined")    # beside the page every test here has
    cfg = chukchi_zone_config()
    cfg["columns"]["parts"]["1"]["measure"] = 1100
    write_zone_config(tmp_path, cfg)
    ink = [(110, 210, 1090, 230), (110, 310, 490, 330), (710, 310, 1090, 330),
           (110, 410, 1090, 430), (110, 510, 1090, 530)]
    write_png(tmp_path / "scans" / f"chukchi-{LREF}.png", SIZE, "L", ink)
    write_zones(tmp_path, LREF, [("MainZone-P", 100, 1000)], x0=50, x1=1150)
    gt = tmp_path / "gt/zones" / f"chukchi-{LREF}.xml"
    (tmp_path / "mz/zones").mkdir(parents=True)
    gt.rename(tmp_path / "mz/zones" / gt.name)
    machine(tmp_path, BOXES)
    from harness.figures import set_none
    set_none(LREF, tmp_path, R.LLM_FIGS)
    return tmp_path


SPLIT = {"op": "split-line", "line": 1, "at": 600}
MISSED = {"x0": 100, "y0": 505, "x1": 1100, "y1": 535}


def said_of(root, *edits, ref=LREF):  # noqa: F811
    b = Z.baseline(ref, root)
    p = verdict_path(ref, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "ref": ref, "bands": len(b["bands"]), "notes": [],
        "reviewed": {k: b[k] for k in ("file", "bands_sha256", "lines_sha256")},
        "edits": [{"why": "w", **e} for e in edits]}), encoding="utf-8")


def there(root):  # noqa: F811
    return [(r["hpos"], r["vpos"]) for r in page_lines(
        root / "mz/ocr" / f"chukchi-{LREF}.xml", root, ref=LREF)]


def test_the_line_edits_go_in_under_the_agents_name_and_once(lined):
    said_of(lined, SPLIT, {"op": "omit", **MISSED})
    assert P.accept(LREF, lined)["line_edits"] == 2 and len(there(lined)) == 3
    P.accept(LREF, lined, A, commit=True)
    P.accept(LREF, lined, A, commit=True)
    assert there(lined) == [(100, 200), (100, 300), (600, 300), (100, 400)]
    assert [(r["op"], r["by"]) for r in fixes.load(LREF, lined)] == [("split", A)]
    assert [r["by"] for r in corr.load_ink_exempt(lined)[LREF]] == [A]
    assert P.asked(LREF, lined) == []


def test_print_in_no_line_is_asked_about_until_it_has_one(lined):
    said_of(lined)
    P.accept(LREF, lined, A, commit=True)
    assert [q["ask"] for q in P.asked(LREF, lined)] == ["print in no line"]
    corr.add_line(LREF, MISSED, lined, commit=True)
    assert P.asked(LREF, lined) == []


def test_a_page_being_read_takes_no_new_line(lined):
    said_of(lined, SPLIT)
    fixes.freeze(LREF, lined)
    with pytest.raises(ValueError, match="started to read"):
        P.accept(LREF, lined, A, commit=True)


def test_a_line_the_editor_says_is_right_is_not_parted_after(lined):
    P.answer(LREF, lined, line=1, commit=True)
    fixes.write(LREF, [{"op": "split", "line": [100, 300, 1100, 340], "at": 600, "id": "corr_x",
                        "by": A}], lined, A)
    assert len(there(lined)) == 3 and len(fixes.unfit(LREF, lined)) == 1


def test_the_report_draws_what_the_review_would_make_of_the_page(lined, capsys):
    said_of(lined, SPLIT)
    argv = ["zones", "accept", "--all", "--root", str(lined)]
    assert main(argv) == 0
    assert "reviewed.png" in capsys.readouterr().out
    assert (lined / "review" / LREF / "reviewed.png").exists()
    assert main([*argv, "--commit"]) == 2                 # whose?
    assert main([*argv, "--commit", "--by", A]) == 0
    assert len(there(lined)) == 4
    assert main(["zones", "doubts", "--all", "--root", str(lined)]) == 0
    assert "print in no line" in capsys.readouterr().out


# ---------------------------------------------------------------- twice

def two(lined, first, second):
    """A page reviewed twice, by these edits."""
    said_of(lined, *first)
    P.accept(LREF, lined, A, commit=True)
    copy = T.lay([LREF], lined)
    assert not verdict_path(LREF, copy).exists() and len(there(copy)) == 3
    assert not (copy / R.LLM_ZONES / f"chukchi-{LREF}.xml").exists()
    assert T.take(lined)[0]["state"] == "being reviewed"
    said_of(copy, *second)
    assert T.take(lined)[0]["state"] == "reviewed twice" and not copy.exists()


OMIT = {"op": "omit", **MISSED}


def test_two_reviews_that_agree_ask_nothing(lined):
    two(lined, [SPLIT, OMIT], [OMIT, SPLIT])
    assert P.asked(LREF, lined) == []


def test_the_copy_keeps_the_ink_excused_on_the_other_pages(lined):
    said_of(lined, OMIT)
    P.accept(LREF, lined, A, commit=True)
    other = [{"hpos": 1, "vpos": 2, "width": 3, "height": 4, "note": "a speck"}]
    corr.write_exemptions(lined / fixes.LLM_LINES, {
        "2-009": other, **corr.load_exemptions(lined / fixes.LLM_LINES)}, corr.LINE_EXEMPT_ABOUT)
    copy = T.lay([LREF], lined)
    held = corr.load_exemptions(copy / fixes.LLM_LINES)
    assert "2-009" in held and LREF not in held


def test_the_second_reviewer_is_not_shown_the_editors_zones(lined):
    said_of(lined, OMIT)
    P.accept(LREF, lined, A, commit=True)
    zones.save_zones(LREF, zones.read_zones(LREF, lined, store=zones.MZDIR), lined)
    copy = T.lay([LREF], lined)
    assert not zones.has_zones(LREF, copy) and zones.has_zones(LREF, lined)
    assert zones.load_splits(copy) == zones.load_splits(lined)
    assert dispatch.queue_refs([LREF], copy, track=dispatch.ZONING)["queued"] == [LREF]


def test_where_two_reviews_part_is_asked_and_the_answer_counts(lined, monkeypatch):
    monkeypatch.setattr(T, "drawn", T.reviewed)
    two(lined, [OMIT], [OMIT, SPLIT, {"op": "split", "line": 2, "label": "MainZone-P"}])
    assert [(q["said"], q["other"]) for q in P.asked(LREF, lined)] == [
        ("line: 1 line", "2 lines"), ("zone: MainZone-P", "MainZone-P, opening it")]
    got = T.measure(lined)
    assert (got["reviewed_twice"], got["differ"], got["open"], got["wrong"]) == (1, 1, 1, 0)
    corr.split_line(LREF, 1, 600, root=lined, commit=True)
    P.answer(LREF, lined, zone=1, commit=True)
    assert P.asked(LREF, lined) == []
    assert T.measure(lined)["wrong"] == 1


def test_a_recut_that_makes_the_same_paragraphs_is_no_difference(root):  # noqa: F811
    lines = Z.baseline(REF, root)["lines"]
    bands = zones.read_zones(REF, root, store=zones.MZDIR)
    a = {"zones": bands, "lines": lines}
    z = next(z for z in bands if z["label"] == "MainZone-Continued")
    recut = [x for x in bands if x is not z] + [dict(z, y1=755), dict(z, y0=755)]
    assert P.compare(a, {"zones": recut, "lines": lines}) == []
    recut[-1]["label"] = "MainZone-P"
    assert [d["what"] for d in P.compare(a, {"zones": recut, "lines": lines})] == ["zone"]


def test_lines_read_in_another_order_are_a_difference(lined):
    said_of(lined)
    lines = Z.baseline(LREF, lined)["lines"]
    bands = zones.read_zones(LREF, lined, store=zones.MZDIR)
    got = P.compare({"zones": bands, "lines": lines},
                    {"zones": bands, "lines": [lines[1], lines[0], lines[2]]})
    assert [(d["what"], d["y0"], d["y1"]) for d in got] == [("order", 200, 340)]


def test_the_page_says_its_zones_are_a_models_and_validate_holds_it_to(tmp_path):
    from lxml import etree

    from harness.generate import build
    ref = "1-060"
    _mz_page(tmp_path, ref, texts=("one line", "two line"))
    gt = tmp_path / "gt" / "ocr" / f"chukchi-{ref}.xml"
    gt.parent.mkdir(parents=True, exist_ok=True)
    gt.write_bytes((tmp_path / "mz/ocr" / gt.name).read_bytes())
    from conftest import write_zones
    write_zones(tmp_path, ref, [("MainZone-P", 150, 450)])
    human, _ = build(ref, tmp_path)
    assert "<text xml:lang=\"en\">" in human
    src = zones.alto_for(ref, tmp_path)
    dest = zones.alto_for(ref, tmp_path, R.LLM_ZONES)
    dest.parent.mkdir(parents=True)
    src.rename(dest)
    tei, _ = build(ref, tmp_path)
    assert '<text xml:lang="en" resp="#llm">' in tei and "<body>" in tei

    def provenance(doc):
        r = Report()
        _rule_provenance(etree.fromstring(doc.encode()), lambda t: t,
                         {"page_ref": ref, "root": tmp_path}, r)
        return [e for e in r.errors if "<text>" in e]
    assert provenance(tei) == []
    assert provenance(human)            # a page older than its store
    dest.rename(src)
    assert provenance(tei) and provenance(human) == []


# ---------------------------------------------------------------- `add`


def test_add_bands_what_no_band_holds(root):  # noqa: F811
    b = Z.baseline(REF, root)
    loose = b["unbanded"][0]
    e = {"op": "add", "y0": loose["y0"], "y1": loose["y1"],
         "label": "MainZone-Other", "why": "a table row"}
    _verdict(root, [e])
    rec = Z.issues(REF, root)
    assert rec["errors"] == [] and rec["open"] == []
    got = [z["label"] for z in rec["zones"]]
    assert got == ["RunningTitleZone", "MainZone-P", "MainZone-Continued",
                   "MainZone-Other", "MainZone-Continued"]


@pytest.mark.parametrize("over,rule", [
    ({"y0": 300, "y1": 900}, "conflict"),        # over lines other bands hold
    ({"y0": 900, "y1": 800}, "field"),
    ({"label": "Nonsense"}, "label")])
def test_a_bad_add_is_refused(root, over, rule):  # noqa: F811
    loose = Z.baseline(REF, root)["unbanded"][0]
    _verdict(root, [{"op": "add", "y0": loose["y0"], "y1": loose["y1"],
                     "label": "MainZone-Other", "why": "x", **over}])
    assert rule in [e["rule"] for e in Z.issues(REF, root)["errors"]]


# ---------------------------------------------------------------- the prompt


def test_the_prompt_carries_the_workspaces_conventions_then_the_texts(tmp_path):
    ws, text = tmp_path / "ws", tmp_path / "ws" / "book"
    for d, say in ((ws, "SHARED"), (text, "OWN")):
        (d / "config").mkdir(parents=True)
        (d / "config" / "zoning.md").write_text(say, encoding="utf-8")
    (text / "project.json").write_text("{}", encoding="utf-8")
    (ws / "workspace.json").write_text("{}", encoding="utf-8")
    p = dispatch.zoning_prompt(text)
    assert str(text) in p and "{" not in p
    assert p.index("SHARED") < p.index("OWN")


def test_a_segmenters_page_queues_without_the_rules_flags(root):  # noqa: F811
    p = zones.alto_for(REF, root, zones.MZDIR)
    s = p.read_text(encoding="utf-8")
    assert "harness zones propose" in s
    s = s.replace("harness zones propose", "harness zones predict --decode dp")
    import re
    p.write_text(re.sub(r"in\.flags: [^;<]*;? ?", "", s), encoding="utf-8")
    assert dispatch.zoning_build(REF, root)["flags"] == ""


def _opens(book):
    got = Z.zmod.load_opens(book).get("pages", {}).get(LREF)
    return got and (got["opens"], got["zones"] == Z.zmod.zones_digest(LREF, book))


def test_how_a_page_opens_is_measured_as_it_goes_in_and_again_as_it_changes(lined, monkeypatch):
    """Its record is what `tei generate` reads, and one taken against other zones is no
    witness: nobody has to remember to measure."""
    monkeypatch.setattr(Z.zmod, "_para_ink", _ink_of_scan)
    said_of(lined, SPLIT)
    P.accept(LREF, lined)
    assert _opens(lined) is None
    P.accept(LREF, lined, A, commit=True)
    assert _opens(lined) == ("flush to the measure", True)
    P.answer(LREF, lined, zone=1, label="MainZone-Other", commit=True)
    assert _opens(lined) == ("no witness", True)


def test_what_runs_on_below_the_line_naming_a_tales_teller_is_measured(lined, monkeypatch):
    """1-067: the tale's source stands at the head of the page and its Russian goes on under
    it. A new paragraph under a heading says nothing of the page before."""
    monkeypatch.setattr(Z.zmod, "_para_ink", _ink_of_scan)
    for below, opens in (("MainZone-Continued", "flush to the measure"),
                         ("MainZone-P", "no witness")):
        write_zones(lined, LREF, [("MainZone-Other", 100, 280), (below, 280, 1000)],
                    x0=50, x1=1150)
        assert Z.zmod.page_opens(LREF, lined)["opens"] == opens


def test_saving_a_page_measures_how_it_opens(lined, monkeypatch):
    from harness import zones_ui
    from harness.zones_config import load_config
    monkeypatch.setattr(Z.zmod, "_para_ink", _ink_of_scan)
    zones_ui.save_payload({"ref": LREF, "split": "train", "zones": [
        {"label": "MainZone-P", "y0": 100, "y1": 1000, "column": 0}]}, lined, load_config(lined))
    assert _opens(lined)[1]


def _ink_of_scan(ref, book):
    from harness.lines import ink_mask
    from harness.paths import scan_for
    return ink_mask(scan_for(ref, book))


def test_pages_taken_in_at_once_all_keep_their_record(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    refs = [f"1-{n:03d}" for n in range(1, 41)]
    for r in refs:
        p = Z.zmod.alto_for(r, tmp_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(r)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda r: Z.zmod.write_opens([{"ref": r, "opens": "indented", "indent": 90,
                    "welded": False}], tmp_path, {}, replace=False), refs))
    assert sorted(Z.zmod.load_opens(tmp_path)["pages"]) == refs


def test_a_review_stands_when_its_book_is_cut_again_twice_as_fine(root):  # noqa: F811
    """Its numbers and its digests move with the page, and the zones taken from it name it."""
    from harness import migrate
    _verdict(root, [ABSORB])
    P.accept(REF, root, A, commit=True)
    w, h = migrate.page_box(etree.parse(str(root / "mz/zones" / f"chukchi-{REF}.xml")))
    old = {REF: {"master": {"w": w, "h": h}, "offset": [0, 0]}}
    new = {REF: {"master": {"w": 2 * w, "h": 2 * h}, "offset": [0, 0]}}
    was, stood = _bands(root), Z.over(root)
    assert stood == {REF: 0}
    migrate.run(root, commit=True, old=old, new=new, factor=2)
    assert not Z.fresh(REF, root)
    assert Z.carry(migrate.plan(old, new, 2), stood, root) == [REF]
    assert Z.fresh(REF, root) and P.accepted(REF, root)
    assert _bands(root) == [(n, 2 * a, 2 * b) for n, a, b in was]
    assert Z.over(root) == stood

