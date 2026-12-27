"""The leaf pass: what a model may publish about a leaf, and what it may only propose.

Its boxes and captions reach a page at `#llm`, under the ruling. Its *kind* reaches
nothing until a human answers, since a leaf dropped from the text leaves no trace.
"""
from __future__ import annotations

import json

import pytest
from conftest import write_zone_config, write_zones
from lxml import etree
from PIL import Image
from test_accept import _mz_page

from harness import figures as F
from harness import leaves as L
from harness import readings as R
from harness import zones, zones_publish
from harness.generate import build
from harness.layout import _project
from harness.paths import leaf_path, scan_for
from harness.validate import Report, _rule_provenance

REF = "1-060"
PIC, CAP = [100, 200, 500, 600], [150, 620, 450, 660]


def _rule(root, sample=0.000001, on=True):
    rec = {"stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}]}
    if on:
        rec["figures_publish"] = {"ruling": "in words", "sample": sample,
                                  "max_error": 0.1}
    (root / "project.json").write_text(json.dumps(rec), encoding="utf-8")
    _project.cache_clear()


def _photos(root, *rects):
    (root / "data").mkdir(exist_ok=True)
    (root / "data/pdf_images.json").write_text(json.dumps({REF: {
        "master": {"w": 800, "h": 1000},
        "images": [{"rect": r} for r in rects]}}), encoding="utf-8")


@pytest.fixture
def root(tmp_path):
    (tmp_path / "scans").mkdir()
    im = Image.new("L", (800, 1000), 250)
    im.paste(60, (100, 200, 500, 600))
    im.paste(60, (100, 700, 700, 720))
    _rule(tmp_path)
    im.save(scan_for(REF, tmp_path))
    return tmp_path


def _verdict(root, **kw):
    v = {"ref": REF, "kind": "text", "boxes_sha256": L.boxes_sha(REF, root),
         "pictures": [{"box": PIC}],
         "captions": [{"of": [1], "box": CAP, "lines": ["Fig. 12. Snow-", "Shovel."]}],
         "notes": []} | kw
    p = leaf_path(REF, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v), encoding="utf-8")


def _human(root, *boxes):
    F.save_figs(REF, [dict(zip(("x0", "y0", "x1", "y1"), b, strict=True), label=lab)
                      for lab, b in boxes], root)


def test_a_published_leaf_is_llm_and_gt_fig_never_sees_it(root):
    _verdict(root)
    L.publish(REF, root, commit=True)
    assert R.fig_source(REF, root) == (R.LLM_FIGS, "#llm")
    assert F.zones(REF, root) == [] and F.fig_refs(root) == []
    assert len(F.page_zones(REF, root)) == 2 and F.page_refs(root) == [REF]
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["resp"]) == ("12", "#llm")
    assert f["caption"].startswith("Fig. 12. Snow")


def test_nothing_publishes_or_is_read_without_the_ruling(root):
    _verdict(root)
    L.publish(REF, root, commit=True)
    _rule(root, on=False)
    assert R.fig_source(REF, root) == (R.GT_FIGS, "#gt")
    assert F.page_zones(REF, root) == [] and F.page_refs(root) == []
    with pytest.raises(ValueError, match="figures_publish"):
        L.publish(REF, root)


def test_a_kind_waits_for_a_human_whatever_the_ruling(root):
    _verdict(root, kind="plate")
    assert L.unsettled(REF, root) == "plate"
    assert not zones.is_exempt(REF, root)
    with pytest.raises(ValueError, match="a human settles that"):
        L.publish(REF, root)
    L.mark([REF], root)                                   # a report writes nothing
    assert not zones.is_exempt(REF, root)
    L.mark([REF], root, commit=True)
    assert zones.load_splits(root)[REF] == "plate"
    L.publish(REF, root, commit=True)
    assert R.fig_source(REF, root)[0] == R.LLM_FIGS       # a plate keeps its pictures


def test_a_human_can_answer_that_it_is_text(root):
    _verdict(root, kind="blank", pictures=[], captions=[])
    L.mark([REF], root, text=[REF], commit=True)
    assert L.unsettled(REF, root) == "" and not zones.is_exempt(REF, root)
    assert L.check(REF, root)["held"] == []
    with pytest.raises(ValueError, match="waiting"):
        L.mark([REF], root)


@pytest.mark.parametrize("over,say", [
    ({"kind": "poem"}, "kind must"), ({"boxes_sha256": "old"}, "stale"),
    ({"pictures": [{"keep": "P3"}]}, "picture 1"),
    ({"pictures": [{"box": [10, 10, 900, 50]}]}, "picture 1"),
    ({"captions": [{"of": [2], "box": CAP, "lines": ["x"]}]}, "`of`"),
    ({"captions": [{"of": [1], "box": CAP, "lines": []}]}, "`lines`"),
    ({"kind": "blank"}, "holds no picture"), ({"extra": 1}, "unknown field")])
def test_a_malformed_verdict_fails_the_gate(root, over, say):
    _verdict(root, **over)
    assert any(say in e for e in L.issues(REF, root)["errors"])


def test_a_second_witness_holds_the_leaf(root):
    _photos(root, [600, 800, 750, 950])
    _verdict(root)
    assert any("photograph" in o for o in L.issues(REF, root)["open"])
    _photos(root)
    # A caption above its picture hangs on nothing by geometry.
    _verdict(root, captions=[{"of": [1], "box": [150, 100, 450, 140], "lines": ["x"]}])
    assert any("its place on the page none" in o for o in L.issues(REF, root)["open"])


def test_a_caption_on_its_side_turns_its_picture(root):
    _verdict(root, captions=[{"of": [1], "box": [520, 250, 550, 550],
                              "lines": ["Fig. 3. Sledge."]}])
    L.publish(REF, root, commit=True)
    assert list(F.turns(REF, root, R.LLM_FIGS).values()) == [90]


def test_a_humans_boxes_outrank_and_keep_the_models_caption_at_its_rank(root):
    _verdict(root)
    L.publish(REF, root, commit=True)
    _human(root, (F.GRAPHIC, PIC), (F.FIGDESC, [148, 612, 460, 668]))
    assert R.fig_source(REF, root) == (R.GT_FIGS, "#gt")
    f, = F.figure_boxes(REF, root)
    assert f["n"] == "12" and f["resp"] == "#llm"         # nobody has read the caption
    F.save_caption_text(REF, root, texts={F.zone_suffix(f["caption_zone"]):
                                          ["Fig. 13. Snow-Shovel."]})
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["resp"]) == ("13", "#gt")
    with pytest.raises(ValueError, match="a human keyed it"):
        L.publish(REF, root)


def test_triage_and_the_estimate(root):
    _verdict(root)
    assert L.triage([REF], root)[0]["class"] == "plain"
    _verdict(root, notes=["a smudge"])
    assert L.triage([REF], root)[0]["class"] == "noted"
    _verdict(root, captions=[{"of": [1], "box": CAP, "lines": ["Fig. 1. Uñiˊsak."]}])
    assert L.triage([REF], root)[0]["class"] == "native"
    _rule(root, sample=0.999999)
    _verdict(root)
    assert L.triage([REF], root)[0]["class"] == "sample"
    L.publish(REF, root, commit=True)
    _human(root, (F.GRAPHIC, PIC), (F.FIGDESC, CAP))
    assert (L.estimate(root)["ruled"], L.estimate(root)["wrong"]) == (1, 0)
    F.alto_for(REF, root).unlink()
    _human(root, (F.GRAPHIC, PIC), (F.GRAPHIC, [600, 800, 700, 900]), (F.FIGDESC, CAP))
    assert L.estimate(root)["wrong"] == 1


def test_a_leaf_with_no_picture_leaves_no_file(root):
    _verdict(root)
    L.publish(REF, root, commit=True)
    _verdict(root, pictures=[], captions=[])
    L.publish(REF, root, commit=True)
    assert not F.alto_for(REF, root, R.LLM_FIGS).exists()
    assert L.unready(REF, root) == ""


def test_zones_wait_for_the_figures(root):
    assert "no review/" in L.unready(REF, root)
    _verdict(root)
    assert "not published" in L.unready(REF, root)
    _mz_page(root, REF)
    write_zone_config(root)
    assert any(h.startswith("its figure") for h in zones_publish.check(REF, root)["held"])


def test_the_blot_is_painted_from_the_published_boxes(root):
    _verdict(root)
    L.publish(REF, root, commit=True)
    im = Image.open(zones.blot_one(REF, root)["path"]).convert("L")
    assert im.getpixel((300, 400)) == 255 and im.getpixel((300, 710)) < 128


def test_a_leaf_the_scanner_stored_whole_keeps_its_type(root):
    # `1-191`: the PDF's one image is the printed page. Painting it left 15 dark pixels.
    _photos(root, [50, 100, 780, 980])
    _human(root, (F.GRAPHIC, PIC))
    im = Image.open(zones.blot_one(REF, root)["path"])
    assert im.mode == "1"
    im = im.convert("L")
    assert im.getpixel((300, 400)) == 255 and im.getpixel((300, 710)) == 0


def test_a_figure_says_its_rank_and_validate_holds_it_to(root):
    _mz_page(root, REF, texts=("one line", "two line"))
    gt = root / "gt/ocr" / f"chukchi-{REF}.xml"
    gt.parent.mkdir(parents=True, exist_ok=True)
    gt.write_bytes((root / "mz/ocr" / gt.name).read_bytes())
    write_zones(root, REF, [("MainZone-P", 150, 450)])
    _verdict(root)
    L.publish(REF, root, commit=True)
    tei, _ = build(REF, root)
    assert '<figure n="12" resp="#llm">' in tei

    def said(doc):
        r = Report()
        _rule_provenance(etree.fromstring(doc.encode()), lambda t: t,
                         {"page_ref": REF, "root": root}, r)
        return [e for e in r.errors if "figures say" in e]
    assert said(tei) == [] and said(tei.replace(' n="12" resp="#llm"', ' n="12"'))


def test_the_queue_refuses_what_a_human_did_and_what_is_read(root):
    from harness.dispatch import Unready, leaf_build, leaf_prompt
    assert "0 picture boxes" in leaf_build(REF, root)["page_block"]
    assert "{" not in leaf_prompt(root)
    _verdict(root)
    with pytest.raises(Unready, match="already holds"):
        leaf_build(REF, root)
    leaf_path(REF, root).unlink()
    _human(root, (F.GRAPHIC, PIC))
    with pytest.raises(Unready, match="a human has boxed"):
        leaf_build(REF, root)


def test_the_grid_and_a_look_at_it(root):
    assert Image.open(L.write_grid(REF, root)).size == (800, 1000)
    assert Image.open(L.look(REF, [100, 100, 300, 250], root)).size == (200, 150)
    with pytest.raises(ValueError, match="not on the"):
        L.look(REF, [900, 100, 950, 250], root)


@pytest.mark.parametrize("said,keyed", [
    ("Fig. 55, a (70/5637 b), b (60/790)", "Fig. 55, a (??/???? b), b (??/???)"),
    ("1/7 nat. size", "⅐ nat. size"), ("70\u20445637", "??/????"),
    ("3/11 nat. size", "3/11 nat. size"), ("Kere\u2032tkun", "Kere\u02catkun"),
    ("124 cm.; 1903", "124 cm.; 1903"), ("(??/????)", "(??/????)")])
def test_a_models_catalogue_digits_never_publish(said, keyed):
    assert L.as_keyed(said) == keyed


def _cli(root, capsys, *argv):
    from harness.cli import main
    code = main(["leaf", *argv, "--root", str(root), "--json"])
    return code, capsys.readouterr().out


def test_check_holds_the_editors_boxes_else_the_readers_verdict(root, capsys):
    write_zone_config(root)
    assert _cli(root, capsys, "check", REF)[0] == 1          # neither
    _verdict(root)
    code, said = _cli(root, capsys, "check", REF)
    assert code == 0 and '"reader"' in said
    _verdict(root, kind="nonsense")
    assert _cli(root, capsys, "check", REF)[0] == 1
    _human(root, (F.GRAPHIC, PIC))
    code, said = _cli(root, capsys, "check", REF)
    assert code == 0 and '"editor"' in said


def test_check_all_fails_on_a_caption_with_no_text(root, capsys):
    write_zone_config(root)
    _human(root, (F.GRAPHIC, PIC), (F.FIGDESC, CAP))
    assert _cli(root, capsys, "check", REF)[0] == 0
    code, said = _cli(root, capsys, "check", "--all")
    assert code == 1 and "has no text" in said


def test_the_queue_gives_an_unread_leaf_its_pdfs_pictures_and_a_read_one_nothing(root):
    _photos(root, PIC)
    L.propose([REF], root)
    assert len(F.read_blocks(F.alto_for(REF, root, F.MZFIGDIR))) == 1
    F.alto_for(REF, root, F.MZFIGDIR).unlink()
    _verdict(root)
    L.propose([REF], root)
    assert not F.alto_for(REF, root, F.MZFIGDIR).exists()


def test_the_sheet_marks_a_models_kind_with_a_question(root, capsys, monkeypatch):
    from harness import scans
    seen = []
    monkeypatch.setattr(scans, "leaf_sheets",
                        lambda refs, *a, kinds: seen.append((refs, kinds)) or [])
    _verdict(root, kind="plate", pictures=[], captions=[])
    _cli(root, capsys, "sheet", "--unanswered")
    zones.set_splits({REF: "cover"}, root)
    _cli(root, capsys, "sheet", REF)
    assert seen == [([REF], {REF: "plate?"}), ([REF], {REF: "cover"})]
    assert _cli(root, capsys, "sheet", REF, "--unanswered")[0] == 2
