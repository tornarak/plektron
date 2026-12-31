"""The leaf pass: a reader's boxes and captions stand at `#llm`, what it calls the leaf only
once a second reader agrees, and one answer of the editor's is theirs alone."""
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
from harness import zones, zones_accept
from harness.generate import build
from harness.layout import _project
from harness.paths import leaf_path, review_dir, scan_for
from harness.validate import Report, _rule_provenance

REF = "1-060"
PIC, CAP = [100, 200, 500, 600], [150, 620, 450, 660]


def _rule(root):
    rec = {"stem": "chukchi", "parts": [{"n": 1, "pdf": "a"}]}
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


def _second(root, **kw):
    """What a second reader made of the leaf, home from its copy."""
    keep = leaf_path(REF, root).read_bytes()
    _verdict(root, **kw)
    (review_dir(REF, root) / L.SECOND).write_bytes(leaf_path(REF, root).read_bytes())
    leaf_path(REF, root).write_bytes(keep)


def _asks(root):
    return [(q["ask"], q["item"]) for q in L.asked(REF, root)]


def test_an_accepted_leaf_is_llm_and_gt_fig_never_sees_it(root):
    _verdict(root)
    L.accept(REF, root)                                   # a report writes nothing
    assert R.fig_source(REF, root) == (R.GT_FIGS, "#gt")
    L.accept(REF, root, commit=True)
    assert R.fig_source(REF, root) == (R.LLM_FIGS, "#llm")
    assert F.zones(REF, root) == [] and F.fig_refs(root) == []
    assert len(F.page_zones(REF, root)) == 2 and F.page_refs(root) == [REF]
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["resp"]) == ("12", "#llm")
    assert f["caption"].startswith("Fig. 12. Snow")


def test_a_picture_added_after_one_is_gone_has_a_number_of_its_own(root):
    _human(root, (F.GRAPHIC, PIC), (F.GRAPHIC, CAP))
    L.answer(REF, "002", root, gone=True, commit=True)
    assert L.answer(REF, "+picture", root, box=CAP, commit=True)["item"] == "003"
    assert [F.zone_suffix(b["id"]) for b in F.zones(REF, root)] == ["001", "003"]


def test_a_number_given_up_on_a_models_page_is_not_the_editors_to_give(root):
    _verdict(root)                                        # the picture 001, its caption 002
    L.accept(REF, root, commit=True)
    L.answer(REF, "002", root, gone=True, commit=True)
    assert json.loads((root / "llm/fig/_spent.json").read_text()) == {REF: 2}
    _human(root, (F.GRAPHIC, PIC))
    assert [F.zone_suffix(b["id"]) for b in F.zones(REF, root)] == ["003"]


def test_a_leaf_leaves_the_text_only_once_a_second_reader_agrees(root):
    _verdict(root, kind="plate")
    row = L.accept(REF, root, commit=True)
    assert row["kind"] == "text" and "waits for a second" in row["why"]
    assert not zones.is_exempt(REF, root) and L.asked(REF, root) == []
    assert R.fig_source(REF, root)[0] == R.LLM_FIGS       # its boxes are in meanwhile
    _second(root, kind="plate")
    assert L.accept(REF, root, commit=True)["kind"] == "plate"
    assert zones.agents_kinds(root) == {REF: "plate"} and zones.own_splits(root) == {}
    assert R.fig_source(REF, root)[0] == R.LLM_FIGS       # a plate keeps its pictures


@pytest.mark.parametrize("second,stands", [("text", "text"), ("map", "plate")])
def test_two_readers_who_differ_ask_the_editor(root, second, stands):
    _verdict(root, kind="plate")
    _second(root, kind=second)
    assert L.accept(REF, root, commit=True)["kind"] == stands
    assert _asks(root) == [("kind", "")]
    L.answer_kind([REF], "cover", root, commit=True)
    assert _asks(root) == [] and zones.own_splits(root) == {REF: "cover"}


def test_the_editor_can_answer_that_it_is_text(root):
    _verdict(root, kind="plate")
    _second(root, kind="plate")
    L.accept(REF, root, commit=True)
    L.answer_kind([REF], "text", root)                    # a report writes nothing
    assert zones.is_exempt(REF, root)
    L.answer_kind([REF], "text", root, commit=True)
    assert not zones.is_exempt(REF, root) and L.unsettled(REF, root) == ""
    L.accept(REF, root, commit=True)                      # and a later sweep keeps it so
    assert not zones.is_exempt(REF, root)


def test_a_blank_with_no_ink_needs_no_second_reader(root):
    _verdict(root, kind="blank", pictures=[], captions=[])
    assert L.accept(REF, root)["kind"] == "text"          # a grey scan is never empty
    im = Image.new("1", (800, 1000), 1)
    im.paste(0, (2, 100, 12, 900))                        # the scanner's edge
    im.save(scan_for(REF, root))
    assert L.no_ink(REF, root) and L.accept(REF, root)["kind"] == "blank"
    im.paste(0, (400, 500, 408, 508))
    im.save(scan_for(REF, root))
    assert not L.no_ink(REF, root) and L.accept(REF, root)["kind"] == "text"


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


def test_a_second_witness_is_asked_about_and_holds_nothing(root):
    _photos(root, [600, 800, 750, 950])
    _verdict(root)
    assert any("photograph" in o for o in L.issues(REF, root)["open"])
    assert _asks(root) == [("photograph", "+picture")]
    L.accept(REF, root, commit=True)
    L.answer(REF, "+picture", root, box=[600, 800, 750, 950], gone=True, commit=True)
    assert _asks(root) == [] and len(F.page_zones(REF, root)) == 2
    _photos(root)
    # A caption above its picture hangs on nothing by geometry.
    _verdict(root, captions=[{"of": [1], "box": [150, 100, 450, 140], "lines": ["x"]}])
    assert any("its place on the page none" in o for o in L.issues(REF, root)["open"])
    assert _asks(root) == [("whose caption", "002")]


def test_a_caption_on_its_side_turns_its_picture(root):
    _verdict(root, captions=[{"of": [1], "box": [520, 250, 550, 550],
                              "lines": ["Fig. 3. Sledge."]}])
    L.accept(REF, root, commit=True)
    assert list(F.turns(REF, root, R.LLM_FIGS).values()) == [90]


def test_a_humans_boxes_outrank_and_keep_the_models_caption_at_its_rank(root):
    _verdict(root)
    L.accept(REF, root, commit=True)
    _human(root, (F.GRAPHIC, PIC), (F.FIGDESC, [148, 612, 460, 668]))
    assert R.fig_source(REF, root) == (R.GT_FIGS, "#gt")
    f, = F.figure_boxes(REF, root)
    assert f["n"] == "12" and f["resp"] == "#llm"         # nobody has read the caption
    F.save_caption_text(REF, root, texts={F.zone_suffix(f["caption_zone"]):
                                          ["Fig. 13. Snow-Shovel."]})
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["resp"]) == ("13", "#gt")
    with pytest.raises(ValueError, match="the editor has saved it"):
        L.accept(REF, root)


def test_one_answer_is_the_editors_and_leaves_the_rest_a_models(root):
    two = [600, 200, 750, 600]
    _verdict(root, pictures=[{"box": PIC}, {"box": two}], captions=[
        {"of": [1], "box": CAP, "lines": ["Fig. 1. Knife."]},
        {"of": [2], "box": [610, 620, 740, 660], "lines": ["Fig. 2. Spoon."]}])
    L.accept(REF, root, commit=True)
    ids = {b["lines"][0] if b["lines"] else tuple(L.xy(b))[0]: b["id"]
           for b in L.items(REF, root)}
    L.answer(REF, ids["Fig. 1. Knife."], root, lines=["Fig. 1. Snow-Knife."], commit=True)
    L.answer(REF, ids[100], root, commit=True)            # right as it stands
    got = {f["n"]: (f["caption"], f["resp"]) for f in F.figure_boxes(REF, root)}
    assert got == {"1": ("Fig. 1. Snow-Knife.", "#gt"), "2": ("Fig. 2. Spoon.", "#llm")}
    assert F.fig_refs(root) == []
    # Read again and accepted again, the editor's stands and keeps its number.
    _verdict(root, captions=[{"of": [1], "box": CAP, "lines": ["Fig. 1. Knite."]}])
    L.accept(REF, root, commit=True)
    f, = F.figure_boxes(REF, root)
    assert (f["caption"], f["resp"], F.zone_suffix(f["caption_zone"])) == (
        "Fig. 1. Snow-Knife.", "#gt", ids["Fig. 1. Knife."])


def test_an_answer_draws_turns_and_withdraws(root):
    _verdict(root)
    L.accept(REF, root, commit=True)
    L.answer(REF, "+picture", root, box=[600, 800, 700, 900], turn=90, commit=True)
    assert sorted(b["id"] for b in L.items(REF, root)) == ["001", "002", "003"]
    assert F.turns(REF, root, R.LLM_FIGS) == {f"fig_{REF}_003": 90}
    crop = root / F.CROPDIR / F.crop_name(REF, "003", root)
    assert crop.exists()
    L.answer(REF, "003", root, gone=True, commit=True)
    assert len(L.items(REF, root)) == 2 and not crop.exists()
    with pytest.raises(ValueError, match="has no 003"):
        L.answer(REF, "003", root)
    with pytest.raises(ValueError, match="only a caption"):
        L.answer(REF, "001", root, lines=["x"])


def test_an_answer_on_a_saved_leaf_changes_the_editors_own_file(root):
    _human(root, (F.GRAPHIC, PIC), (F.FIGDESC, CAP))
    pic, cap = (b["id"] for b in L.items(REF, root))
    L.answer(REF, cap, root, lines=["Fig. 9. Adze."], commit=True)
    L.answer(REF, pic, root, turn=180, commit=True)
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["resp"]) == ("9", "#gt") and list(F.turns(REF, root).values()) == [180]
    L.answer(REF, cap, root, gone=True, commit=True)
    L.answer(REF, pic, root, gone=True, commit=True)
    assert not F.alto_for(REF, root).exists() and F.none_refs(root) == {REF}


def test_two_readings_of_a_leaf_are_set_side_by_side(root):
    _verdict(root)
    _second(root, pictures=[{"box": [102, 201, 498, 604]}, {"box": [600, 800, 700, 900]}],
            captions=[{"of": [1], "box": CAP, "lines": ["Fig. 12. Snow-", "Shove."]}])
    assert _asks(root) == [("read twice", "002"), ("read twice", "+picture")]
    L.answer(REF, "002", root, commit=True)
    L.answer(REF, "+picture", root, box=[600, 800, 700, 900], gone=True, commit=True)
    assert _asks(root) == []


def test_a_note_is_asked_until_it_is_dealt_with(root):
    _verdict(root, notes=["a smudge"])
    L.accept(REF, root, commit=True)                      # and it holds nothing
    assert _asks(root) == [("note", "notes")]
    L.answer(REF, "notes", root, commit=True)
    assert _asks(root) == []


def test_a_leaf_with_no_picture_leaves_no_file_and_is_known(root):
    _verdict(root)
    L.accept(REF, root, commit=True)
    _verdict(root, pictures=[], captions=[])
    L.accept(REF, root, commit=True)
    assert not F.alto_for(REF, root, R.LLM_FIGS).exists()
    assert F.none_refs(root, R.LLM_FIGS) == {REF} and L.unready(REF, root) == ""


def test_the_editor_can_say_there_is_no_picture(root):
    _verdict(root)
    L.accept(REF, root, commit=True)
    L.save(REF, [], root)
    assert R.fig_source(REF, root)[0] == R.GT_FIGS and F.page_zones(REF, root) == []
    assert F.page_refs(root) == [] and L.unready(REF, root) == ""
    with pytest.raises(ValueError, match="the editor has saved it"):
        L.accept(REF, root)
    _human(root, (F.GRAPHIC, PIC))                        # and take it back
    assert F.none_refs(root) == set()


def test_zones_wait_for_the_leaf_and_for_no_question(root):
    assert "nobody has looked" in L.unready(REF, root)
    _verdict(root, notes=["a smudge"])
    assert "not accepted" in L.unready(REF, root)
    _mz_page(root, REF)
    write_zone_config(root)
    assert any("leaf accept" in h for h in zones_accept.check(REF, root)["held"])
    L.accept(REF, root, commit=True)
    assert L.unready(REF, root) == ""


def _type(root, *marks, size=(800, 1000)):
    """A bitonal leaf with these marks on it."""
    im = Image.new("1", size, 1)
    for m in marks:
        im.paste(0, m)
    im.save(scan_for(REF, root))


LETTERS = [(100 + 30 * i, 300, 118 + 30 * i, 330) for i in range(15)]


def test_a_leaf_with_no_picture_waits_for_nobody(root):
    """The PDF sets no picture and no mark is taller than type."""
    _photos(root)
    _type(root, *LETTERS)
    assert L.find_plain([REF], root) == [REF] and L.unready(REF, root) == ""


def test_a_leaf_that_may_hold_a_picture_waits_for_a_reader(root):
    _photos(root)
    _type(root, *LETTERS, (300, 500, 420, 700))             # a drawing in the type layer
    assert L.find_plain([REF], root) == []
    _type(root, *LETTERS, (0, 500, 420, 700))               # and one run off the paper
    assert L.find_plain([REF], root) == []
    _type(root, *LETTERS)
    _photos(root, PIC)                                      # the PDF places one
    assert L.find_plain([REF], root) == []
    (root / "data/pdf_images.json").write_text("{}")        # nothing says what the PDF holds
    assert L.find_plain([REF], root) == []
    assert "nobody has looked" in L.unready(REF, root)


def test_a_leaf_that_was_read_waits_for_its_reading_all_the_same(root):
    _photos(root)
    _type(root, *LETTERS)
    L.find_plain([REF], root)
    _verdict(root)
    assert "not accepted" in L.unready(REF, root)


def test_accepting_says_which_lines_were_read_off_the_old_picture(root):
    _mz_page(root, REF)
    _verdict(root)
    assert L.accept(REF, root, commit=True)["read off the old picture"] == "mz/ocr"
    assert L.accept(REF, root, commit=True)["read off the old picture"] == ""
    assert "mz/ocr" in L.answer(REF, "001", root, box=[100, 200, 520, 600],
                                commit=True)["read off the old picture"]


def test_the_blot_is_painted_from_the_accepted_boxes(root):
    _verdict(root)
    L.accept(REF, root, commit=True)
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
    L.accept(REF, root, commit=True)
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
    with pytest.raises(Unready, match="the editor has been through"):
        leaf_build(REF, root)


def test_the_grid_and_a_look_at_it(root):
    assert Image.open(L.write_grid(REF, root)).size == (800, 1000)
    assert Image.open(L.look(REF, [100, 100, 300, 250], root)).size == (200, 150)
    with pytest.raises(ValueError, match="not on the"):
        L.look(REF, [900, 100, 950, 250], root)


def test_the_ruler_is_drawn_under_the_ink(root):
    """A line across a digit hid whether it was a 3 or an 8."""
    src = scan_for(REF, root)
    Image.new("1", Image.open(src).size, 0).save(src)
    with Image.open(L.write_grid(REF, root)) as im:
        assert im.getpixel((200, 500)) == (0, 0, 0)


def test_the_rulers_numbers_grow_with_the_resolution(root, monkeypatch):
    """The reader sees the leaf scaled to one size, so a number drawn the same height on a
    600-dpi leaf comes out half as high."""
    from PIL import ImageFont
    real, sizes = ImageFont.truetype, []
    monkeypatch.setattr(ImageFont, "truetype", lambda f, n: sizes.append(n) or real(f, n))
    for dpi in (300, 600):
        monkeypatch.setattr("harness.layout.dpi", lambda _, d=dpi: d)
        L.write_grid(REF, root)
    assert sizes == [34, 68]


@pytest.mark.parametrize("said,keyed", [
    ("Fig. 55, a (70/5637 b), b (60/790)", "Fig. 55, a (??/???? b), b (??/???)"),
    ("1/7 nat. size", "⅐ nat. size"), ("70\u20445637", "??/????"),
    ("3/11 nat. size", "3/11 nat. size"), ("Kere\u2032tkun", "Kere\u02catkun"),
    ("124 cm.; 1903", "124 cm.; 1903"), ("(??/????)", "(??/????)"),
    ("(70/?028), (70/???? a)", "(??/????), (??/???? a)")])
def test_a_models_catalogue_digits_never_publish(said, keyed):
    assert L.as_keyed(said) == keyed


def test_a_caption_goes_in_with_the_books_lookalikes_folded(root):
    """A dot printed above a `g` is the dot below, whoever writes the caption."""
    from harness import keying
    assert keying.rules(root).on("dot_above_g")
    assert L.caption_line("tn\u0303a\u02ca\u026ar\u0121\u026an", root) == (
        "tn\u0303a\u02ca\u026arg\u0323\u026an", [])
    assert L.typed("r\u0121\u026an", root) == "rg\u0323\u026an"


def test_a_caption_goes_in_with_the_texts_own_folds(root, monkeypatch):
    import dataclasses

    from harness import keying
    rules = dataclasses.replace(keying.rules(root), folds={"\u049b": "\u04c4"})
    monkeypatch.setattr(keying, "rules", lambda _root: rules)
    assert L.caption_line("а\u049bа", root)[0] == "а\u04c4а"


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
    assert seen == [([REF], {REF: "called plate"}), ([REF], {REF: "cover"})]
    assert _cli(root, capsys, "sheet", REF, "--unanswered")[0] == 2


def test_the_commands_take_a_leaf_in_and_the_editors_word_on_it(root, capsys):
    _verdict(root, kind="plate", notes=["a smudge"])
    assert _cli(root, capsys, "accept", "--all")[0] == 0
    assert not F.accepted(REF, root)
    assert _cli(root, capsys, "accept", "--all", "--commit")[0] == 0
    assert F.accepted(REF, root)
    assert "a smudge" in _cli(root, capsys, "doubts", REF)[1]
    # A second reader may run `check` and not `answer`: what others made of a leaf is not there.
    assert "001" not in _cli(root, capsys, "check", REF)[1]
    assert '"001"' in _cli(root, capsys, "answer", REF)[1]
    code, said = _cli(root, capsys, "answer", REF, "--item", "002", "--text", "Fig. 12.",
                      "--text", "Knife.", "--commit")
    assert code == 0 and "Fig. 12. / Knife." in said
    assert _cli(root, capsys, "answer", REF, "--kind", "map", "--commit")[0] == 0
    assert zones.own_splits(root) == {REF: "map"}
    assert _cli(root, capsys, "answer", REF, "--no-pictures", "--commit")[0] == 0
    assert F.none_refs(root) == {REF}
    assert _cli(root, capsys, "answer", REF, "--kind", "map", "--item", "001")[0] == 2
    assert _cli(root, capsys, "answer", REF, "--kind", "map", "--gone")[0] == 2


def test_a_page_already_keyed_is_text_and_not_its_training_list(root):
    zones.save_zones(REF, [{"label": "MainZone-P", "y0": 150, "y1": 450, "x0": 100,
                            "x1": 600}], root, split="eval")
    _verdict(root)
    assert L.accept(REF, root)["kind"] == "text"
