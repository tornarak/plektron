"""Publishing unreviewed zones: what may, at what rank, what is held, what stops it.

`test_readings`' claim one stage earlier. The ways it could quietly stop being true:
a model's band in `gt/zones/`, a page with a line outside every band, a mark missing
from the page, a trivial recut counted as an error or a lost paragraph not counted.
"""
from __future__ import annotations

import json

import pytest
from test_accept import _mz_page
from test_zones_review import REF, _page, _verdict, root  # noqa: F401

from harness import dispatch, zones
from harness import readings as R
from harness import zones_publish as P
from harness import zones_review as Z
from harness.layout import ProjectError, _project, project
from harness.lines import page_lines
from harness.validate import Report, _rule_provenance


@pytest.fixture(autouse=True)
def _leaf_accepted(root):  # noqa: F811
    """A reader has been over the leaf and found no picture on it."""
    from harness.figures import set_none
    set_none(REF, root, R.LLM_FIGS)


ABSORB = {"op": "absorb", "line": 6, "into": "above", "why": "fused"}


def _rule(root, sample=0.5, max_error=0.1, **kw):  # noqa: F811
    p = root / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {
        "stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}]}
    rec["zones_publish"] = {"ruling": "in words", "sample": sample,
                            "max_error": max_error, **kw}
    p.write_text(json.dumps(rec), encoding="utf-8")
    _project.cache_clear()


def _human(root, edits=()):  # noqa: F811
    """The editor's save: the published bands, with `edits` made to them first."""
    zs = zones.read_zones(REF, root, store=R.LLM_ZONES)
    for f in edits:
        f(zs)
    zones.save_zones(REF, zs, root)


def test_a_published_page_is_llm_and_gt_zones_never_sees_it(root):  # noqa: F811
    _rule(root)
    _verdict(root, [ABSORB])
    before = R.zone_source(REF, root)
    assert before == (R.GT_ZONES, R.GT_RANK)
    P.publish(REF, root, commit=True)
    assert R.zone_source(REF, root) == (R.LLM_ZONES, R.LLM_RANK)
    assert R.zone_refs(root) == [REF]
    assert not zones.has_zones(REF, root)
    # The recognizer's lines take their zone from the published bands.
    recs = page_lines(root / "mz/ocr" / f"chukchi-{REF}.xml", root, ref=REF)
    assert next(r["zone"] for r in recs if r["index"] == 6) == "MainZone-Continued"


def test_nothing_publishes_without_the_ruling_and_the_store_is_not_read(root):  # noqa: F811
    _verdict(root, [ABSORB])
    with pytest.raises(ValueError, match="zones_publish"):
        P.publish(REF, root, commit=True)
    _rule(root)
    P.publish(REF, root, commit=True)
    rec = json.loads((root / "project.json").read_text(encoding="utf-8"))
    del rec["zones_publish"]
    (root / "project.json").write_text(json.dumps(rec), encoding="utf-8")
    _project.cache_clear()
    assert R.zone_source(REF, root) == (R.GT_ZONES, R.GT_RANK)
    assert R.zone_refs(root) == []


def test_a_page_with_a_line_in_no_band_is_held(root):  # noqa: F811
    _rule(root)
    _verdict(root, [])
    assert Z.issues(REF, root)["errors"] == []          # the gate passes it
    assert any("line 6" in o for o in Z.issues(REF, root)["open"])
    with pytest.raises(ValueError, match="outside every band"):
        P.publish(REF, root, commit=True)
    assert P.triage([REF], root)[0]["class"] == "held"


def test_a_page_with_no_verdict_or_a_human_or_a_ruling_is_held(root):  # noqa: F811
    _rule(root)
    with pytest.raises(ValueError, match="missing"):
        P.publish(REF, root)
    _verdict(root, [ABSORB])
    P.publish(REF, root, commit=True)
    _human(root)
    assert R.zone_source(REF, root) == (R.GT_ZONES, R.GT_RANK)
    assert P.candidates(root) == []
    with pytest.raises(ValueError, match="a human keyed it"):
        P.publish(REF, root)


def test_ruling_a_leaf_takes_its_published_zones_with_it(root):  # noqa: F811
    _rule(root)
    _verdict(root, [ABSORB])
    P.publish(REF, root, commit=True)
    zones.clear_leaf(REF, root, "plate")
    assert not zones.alto_for(REF, root, R.LLM_ZONES).exists()
    assert R.zone_refs(root) == []


def test_a_note_or_the_draw_sends_a_page_to_a_human(root):  # noqa: F811
    _rule(root, sample=0.999999)
    _verdict(root, [ABSORB])
    assert P.triage([REF], root)[0]["class"] == "sample"
    _rule(root, sample=0.000001)
    assert P.triage([REF], root)[0]["class"] == "plain"
    _verdict(root, [ABSORB], notes=[{"text": "a table?"}])
    assert P.triage([REF], root)[0] == {"ref": REF, "class": "noted", "why": "a table?"}


def test_the_estimate_counts_paragraphs_and_not_rectangles(root):  # noqa: F811
    _rule(root, sample=0.999999)
    _verdict(root, [ABSORB])
    P.publish(REF, root, commit=True)
    assert P.estimate(root)["drawn"] == 1 and P.estimate(root)["ruled"] == 0

    def recut(zs):                       # one Continued band cut in two: the same text
        z = next(z for z in zs if z["label"] == "MainZone-Continued")
        low = dict(z, y0=755)
        z["y1"] = 755
        zs.append(low)
    _human(root, [recut])
    assert P.differs(REF, root) == []
    assert (P.estimate(root)["ruled"], P.estimate(root)["wrong"]) == (1, 0)

    def opens(zs):                       # the same cut, opening a paragraph
        recut(zs)
        zs[-1]["label"] = "MainZone-P"
    zones.alto_for(REF, root).unlink()
    _human(root, [opens])
    assert P.differs(REF, root) == [5]
    assert P.estimate(root)["wrong"] == 1


def test_a_bad_sample_stops_and_a_small_one_is_undecided():
    assert R.judge(0, 10, 10, 0.05)["state"] == "undecided"
    assert R.judge(0, 200, 200, 0.05)["state"] == "pass"
    assert R.judge(10, 20, 20, 0.05)["state"] == "stop"


def test_a_malformed_ruling_is_refused(tmp_path):
    (tmp_path / "project.json").write_text(json.dumps(
        {"stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}],
         "zones_publish": {"ruling": "yes", "sample": 2, "max_error": 0.1}}),
        encoding="utf-8")
    _project.cache_clear()
    with pytest.raises(ProjectError, match="zones_publish"):
        project(tmp_path)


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
    _rule(tmp_path)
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
