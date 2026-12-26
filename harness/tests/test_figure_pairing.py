"""Pairing a picture with its caption, and the figure's printed number.

The pairing is not in the data. The geometry here is the store's, from real pages.
"""
from __future__ import annotations

from pathlib import Path

from conftest import write_captions

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
TEI_NS = "http://www.tei-c.org/ns/1.0"


def _fig_alto(tmp_path: Path, ref: str, blocks) -> Path:
    """A figure-track ALTO. `blocks` is (id, label, x, y, w, h)."""
    p = tmp_path / "gt" / "fig" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextBlock ID="{i}" TAGREFS="{"BT77" if lab.endswith("FigDesc") else "BT78"}"'
        f' HPOS="{x}.0" VPOS="{y}.0" WIDTH="{w}.0" HEIGHT="{h}.0"/>'
        for i, lab, x, y, w, h in blocks)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>{body}'
        "</PrintSpace></Page></Layout><Tags>"
        '<OtherTag ID="BT77" TYPE="type" LABEL="GraphicZone-FigDesc"/>'
        '<OtherTag ID="BT78" TYPE="type" LABEL="GraphicZone"/>'
        "</Tags></alto>", encoding="utf-8")
    return p


def _tei(tmp_path: Path, ref: str, body: str) -> Path:
    p = tmp_path / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader/><text><body><p>{body}</p>'
        "</body></text></TEI>", encoding="utf-8")
    return p


def _readings(tmp_path: Path, blocks: dict[str, str]) -> None:
    write_captions(tmp_path, blocks)


def test_text_figure_caption_is_below_its_picture(tmp_path):
    """`1-151`: one picture, one landscape caption 12 px under it."""
    from harness.figures import paired
    _fig_alto(tmp_path, "1-151", [
        ("eSc_textblock_d2082379", "GraphicZone-FigDesc", 1556, 2859, 610, 96),
        ("eSc_textblock_78034cff", "GraphicZone", 1550, 2167, 570, 680)])
    _readings(tmp_path, {"1-151|d2082379": "Fig. 30, a. Iron Harpoon-Heads."})

    got = paired("1-151", tmp_path)
    assert got["unpaired_captions"] == []
    assert [(f["index"], f["zone_id"], f["caption"]) for f in got["figures"]] == [
        (1, "eSc_textblock_78034cff", "Fig. 30, a. Iron Harpoon-Heads.")]


def test_a_rotated_plate_caption_is_beside_its_picture(tmp_path):
    """`1-049`: three plate captions, each rotated and set to the picture's right.
    The caption box's own shape tells them from a text figure's."""
    from harness.figures import paired
    _fig_alto(tmp_path, "1-049", [
        ("eSc_textblock_4b921bb2", "GraphicZone-FigDesc", 1296, 1790, 86, 457),
        ("eSc_textblock_286e499a", "GraphicZone-FigDesc", 2452, 2511, 92, 506),
        ("eSc_textblock_fb5fac70", "GraphicZone-FigDesc", 2452, 930, 82, 636),
        ("eSc_textblock_fabb8525", "GraphicZone", 154, 874, 1130, 2279),
        ("eSc_textblock_fa556653", "GraphicZone", 1480, 544, 962, 1372),
        ("eSc_textblock_a2f47a6a", "GraphicZone", 1470, 2049, 980, 1374)])
    _readings(tmp_path, {"1-049|4b921bb2": "left", "1-049|286e499a": "lower right",
                         "1-049|fb5fac70": "upper right"})

    got = paired("1-049", tmp_path)
    assert got["unpaired_captions"] == []
    assert {f["zone_id"]: f["caption"] for f in got["figures"]} == {
        "eSc_textblock_fabb8525": "left",
        "eSc_textblock_fa556653": "upper right",
        "eSc_textblock_a2f47a6a": "lower right"}


def test_a_rotated_caption_belongs_to_the_picture_on_its_left(tmp_path):
    """`1-273`: two plates tie at 30 px, and only direction breaks the tie.

    The right-hand picture is equidistant from its own caption and from the one that
    belongs to the picture on its left. A caption comes after its picture, in the
    caption's own reading direction.
    """
    from harness.figures import paired
    _fig_alto(tmp_path, "1-273", [
        ("eSc_textblock_eef207cb", "GraphicZone-FigDesc", 1350, 846, 98, 736),
        ("eSc_textblock_f353918d", "GraphicZone-FigDesc", 2514, 942, 70, 562),
        ("eSc_textblock_9d015eb7", "GraphicZone", 376, 518, 974, 1390),
        ("eSc_textblock_e8bbfd0c", "GraphicZone", 1478, 502, 1006, 1410)])
    _readings(tmp_path, {"1-273|eef207cb": "left", "1-273|f353918d": "right"})

    got = paired("1-273", tmp_path)
    assert got["unpaired_captions"] == []
    assert {f["zone_id"]: f["caption"] for f in got["figures"]} == {
        "eSc_textblock_9d015eb7": "left", "eSc_textblock_e8bbfd0c": "right"}


def test_several_pictures_may_share_one_caption(tmp_path):
    """`2-085`: fig. 253 *a, b*, two pictures and one printed caption."""
    from harness.figures import paired
    _fig_alto(tmp_path, "2-085", [
        ("eSc_textblock_caf7f738", "GraphicZone-FigDesc", 1036, 2491, 1046, 102),
        ("eSc_textblock_1d4dcdbc", "GraphicZone", 1864, 908, 304, 1581),
        ("eSc_textblock_38899688", "GraphicZone", 966, 1322, 886, 1163)])
    _readings(tmp_path, {"2-085|caf7f738": "Fig. 253, a, b."})

    got = paired("2-085", tmp_path)
    assert got["unpaired_captions"] == []
    assert [f["caption"] for f in got["figures"]] == ["Fig. 253, a, b."] * 2


def test_a_speck_of_a_zone_does_not_claim_a_caption(tmp_path):
    """The same page's 14x38 `GraphicZone` is not a figure. Overlap on the
    perpendicular axis is required, so it stays captionless and visible."""
    from harness.figures import paired
    _fig_alto(tmp_path, "2-085", [
        ("eSc_textblock_caf7f738", "GraphicZone-FigDesc", 1036, 2491, 1046, 102),
        ("eSc_textblock_b90f8626", "GraphicZone", 414, 500, 14, 38),
        ("eSc_textblock_38899688", "GraphicZone", 966, 1322, 886, 1163)])
    _readings(tmp_path, {"2-085|caf7f738": "Fig. 253, a, b."})

    got = {f["zone_id"]: f["caption"] for f in paired("2-085", tmp_path)["figures"]}
    assert got["eSc_textblock_b90f8626"] == ""
    assert got["eSc_textblock_38899688"] == "Fig. 253, a, b."


def test_artwork_with_no_caption_is_a_figure_with_an_empty_one(tmp_path):
    """`3-006`: a `GraphicZone` the book captions nowhere."""
    from harness.figures import paired
    _fig_alto(tmp_path, "3-006", [
        ("eSc_textblock_4fe42976", "GraphicZone", 376, 2146, 1701, 1008)])
    _readings(tmp_path, {})

    got = paired("3-006", tmp_path)
    assert [f["caption"] for f in got["figures"]] == [""]
    assert got["unpaired_captions"] == []


def test_a_caption_no_picture_claims_is_reported(tmp_path):
    """`2-068`: figs. 239 and 240 stacked below two side-by-side pictures. Both
    captions span both pictures, so geometry cannot say which is whose."""
    from harness.figures import paired
    _fig_alto(tmp_path, "2-068", [
        ("eSc_textblock_580750c2", "GraphicZone-FigDesc", 382, 2738, 763, 77),
        ("eSc_textblock_44f33841", "GraphicZone-FigDesc", 383, 2803, 767, 96),
        ("eSc_textblock_1f4d5553", "GraphicZone", 884, 1238, 218, 1425),
        ("eSc_textblock_f126f10d", "GraphicZone", 496, 1680, 294, 959)])
    _readings(tmp_path, {"2-068|580750c2": "Fig. 239.", "2-068|44f33841": "Fig. 240."})

    assert paired("2-068", tmp_path)["unpaired_captions"] == [
        "eSc_textblock_44f33841"]


def test_the_model_sees_the_printed_number_and_the_caption(tmp_path):
    """`n` is the book's number: not a zone id, which a model cannot check, nor an
    ordinal, since a page's zone count is not its figure count."""
    from harness.context import _figures_on_page
    _fig_alto(tmp_path, "1-151", [
        ("eSc_textblock_d2082379", "GraphicZone-FigDesc", 1556, 2859, 610, 96),
        ("eSc_textblock_78034cff", "GraphicZone", 1550, 2167, 570, 680)])
    _readings(tmp_path, {"1-151|d2082379": "Fig. 30, a."})

    assert _figures_on_page("1-151", tmp_path) == [
        {"n": "30", "caption": "Fig. 30, a."}]


def test_pictures_sharing_a_caption_are_one_printed_figure(tmp_path):
    """`2-085`: two boxes, one caption, one `Fig. 253`, so one row."""
    from harness.context import _figures_on_page
    _fig_alto(tmp_path, "2-085", [
        ("eSc_textblock_caf7f738", "GraphicZone-FigDesc", 1036, 2491, 1046, 102),
        ("eSc_textblock_1d4dcdbc", "GraphicZone", 1864, 908, 304, 1581),
        ("eSc_textblock_38899688", "GraphicZone", 966, 1322, 886, 1163)])
    _readings(tmp_path, {"2-085|caf7f738": "Fig. 253, a, b. Combs."})

    assert _figures_on_page("2-085", tmp_path) == [
        {"n": "253", "caption": "Fig. 253, a, b. Combs."}]


def test_the_number_stops_at_the_figure_number(tmp_path):
    """`1-207` opens `Fig. 87, a (??/????), b …`: letters and catalogue numbers
    follow."""
    from harness.refs import figure_number
    assert figure_number("Fig. 87, a (??/????), b (??/????). Designs. 1/9 nat.") == "87"
    assert figure_number("Figs. 2, 3. Drums.") == "2"
    assert figure_number("") is None
    assert figure_number("Plate XI.") is None


def test_a_figure_must_name_a_number_this_page_prints(tmp_path):
    """This catches a figure anchored on the wrong page: `1-151`'s prose says
    `(Fig. 31)`, and that page prints only Fig. 30."""
    from harness.validate import validate
    p = _tei(tmp_path, "1-151", '<figure n="31"/>')
    ctx = {"page_ref": "1-151", "root": str(tmp_path), "ocr_lines": [],
           "toc_window": [], "figures_on_page": [{"n": "30", "caption": "Fig. 30."}]}

    assert any("no caption on this page prints" in e for e in validate(p, ctx).errors)


def test_a_figure_may_not_carry_a_zone_id(tmp_path):
    """The zones are the build's join, through `gt/fig/`."""
    from harness.validate import validate
    p = _tei(tmp_path, "1-151", '<figure n="30" facs="#eSc_textblock_78034cff"/>')
    ctx = {"page_ref": "1-151", "root": str(tmp_path), "ocr_lines": [],
           "toc_window": [], "figures_on_page": [{"n": "30", "caption": "Fig. 30."}]}

    assert any("the build resolves the zones" in e for e in validate(p, ctx).errors)




# ------------------------------------- the numbers no derivation can supply


def _patches(tmp_path: Path, *figs) -> None:
    import json
    p = tmp_path / "edition" / "figure_numbers.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"figures": list(figs)}), encoding="utf-8")


def _two_o_six_eight(tmp_path: Path) -> None:
    """`2-068` whole: 238 and its caption, then two pictures side by side above two
    stacked captions."""
    _fig_alto(tmp_path, "2-068", [
        ("fig_2-068_001", "GraphicZone", 422, 776, 442, 758),
        ("fig_2-068_002", "GraphicZone", 884, 1238, 225, 1426),
        ("fig_2-068_003", "GraphicZone-FigDesc", 380, 1534, 494, 126),
        ("fig_2-068_004", "GraphicZone", 496, 1680, 294, 959),
        ("fig_2-068_005", "GraphicZone-FigDesc", 382, 2738, 763, 77),
        ("fig_2-068_006", "GraphicZone-FigDesc", 383, 2803, 767, 96)])
    _readings(tmp_path, {"2-068|003": "Fig. 238. Amulet.",
                         "2-068|005": "Fig. 239. Wooden Figure.",
                         "2-068|006": "Fig. 240. Leather Ornament."})


def test_the_layout_that_needs_patching_is_really_this_bad(tmp_path):
    """The premise of the tests below: the pairing puts both pictures under the upper
    caption, so 239 holds 240's too and 240 has none."""
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    got = {f["n"]: F.crop_keys(f) for f in F.figure_boxes("2-068", tmp_path)}
    assert got == {"238": ["001"], "239": ["002", "004"]}


def test_a_patch_replaces_its_numbers_derived_answer(tmp_path):
    """An entry added alongside the derived one would make the number ambiguous, and
    an ambiguous number is not linked."""
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    _patches(tmp_path,
             {"n": "239", "ref": "2-068", "keys": ["004"], "why": "the lump"},
             {"n": "240", "ref": "2-068", "keys": ["002"], "why": "the lump"})
    idx = F.by_number(tmp_path)
    assert [(h["ref"], h["keys"]) for h in idx["239"]] == [("2-068", ["004"])]
    assert [(h["ref"], h["keys"]) for h in idx["240"]] == [("2-068", ["002"])]
    assert [(h["ref"], h["keys"]) for h in idx["238"]] == [("2-068", ["001"])]


def test_a_patch_naming_a_zone_the_store_lost_fails_rather_than_goes_stale(
        tmp_path):
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    _patches(tmp_path,
             {"n": "240", "ref": "2-068", "keys": ["009"], "why": "the lump"})
    assert [b["rule"] for b in F.check_number_patches(tmp_path)] == \
        ["no such picture zone: 009"]


def test_a_patch_has_to_say_what_the_rule_saw(tmp_path):
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    _patches(tmp_path, {"n": "240", "ref": "2-068", "keys": ["002"]})
    assert any("no `why`" in b["rule"] for b in F.check_number_patches(tmp_path))


def test_two_patches_for_one_number_is_an_error(tmp_path):
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    _patches(tmp_path,
             {"n": "240", "ref": "2-068", "keys": ["002"], "why": "x"},
             {"n": "240", "ref": "2-068", "keys": ["004"], "why": "y"})
    assert any("2 entries patch" in b["rule"]
               for b in F.check_number_patches(tmp_path))


def test_no_patch_table_is_not_an_error(tmp_path):
    from harness import figures as F
    _two_o_six_eight(tmp_path)
    assert F.number_patches(tmp_path) == []
    assert F.check_number_patches(tmp_path) == []


def test_a_patch_numbers_the_figure_on_its_own_page(tmp_path):
    """`1-037`: the caption ends "… Fig. 1." and parses no number. The patch must
    reach the figure record the page is built from, not only `by_number`."""
    from harness import figures as F
    _fig_alto(tmp_path, "1-037", [
        ("fig_1-037_001", "GraphicZone", 400, 600, 1700, 2400),
        ("fig_1-037_002", "GraphicZone-FigDesc", 400, 3020, 1700, 60)])
    _readings(tmp_path, {"1-037|002": "Map showing Ancient Distribution of Tribes. Fig. 1."})
    assert [f["n"] for f in F.figure_boxes("1-037", tmp_path)] == [None]
    _patches(tmp_path, {"n": "1", "ref": "1-037", "keys": ["001"], "why": "after the title"})
    assert [f["n"] for f in F.figure_boxes("1-037", tmp_path)] == ["1"]


def _unnumbered(tmp_path: Path, *entries) -> None:
    import json
    p = tmp_path / "edition" / "figure_numbers.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"figures": [], "unnumbered": list(entries)}),
                 encoding="utf-8")


def _chart(tmp_path: Path) -> None:
    """`3-006`: one picture, no caption anywhere — a kinship chart set in type."""
    _fig_alto(tmp_path, "3-006", [
        ("fig_3-006_001", "GraphicZone", 400, 2155, 1700, 1008)])


def test_an_unnumbered_figure_is_an_answer_the_generator_stops_asking(tmp_path):
    """"No number parsed" is a question; "none printed", as listed, is settled."""
    from harness.generate import _figures_with_geometry
    _chart(tmp_path)
    assert [f["unnumbered"] for f in _figures_with_geometry("3-006", tmp_path)] == [False]
    _unnumbered(tmp_path, {"ref": "3-006", "keys": ["001"], "why": "a chart"})
    assert [f["unnumbered"] for f in _figures_with_geometry("3-006", tmp_path)] == [True]


def test_an_unnumbered_entry_is_held_to_a_patchs_terms(tmp_path):
    from harness import figures as F
    _chart(tmp_path)
    _unnumbered(tmp_path, {"ref": "3-006", "keys": ["001"]},
                {"ref": "3-006", "keys": ["009"], "why": "a chart"})
    assert [b["rule"] for b in F.check_number_patches(tmp_path)] == [
        "an unnumbered entry needs ref, keys and why", "no such picture zone: 009"]


def test_the_repositorys_own_patches_hold():
    """Over the real store."""
    from harness import figures as F
    root = Path(__file__).resolve().parent.parent.parent / "jesup" / "bogoras-chukchi"
    assert {p["n"] for p in F.number_patches(root)} == {"1", "117", "239", "240", "292"}
    assert {u["ref"] for u in F.unnumbered(root)} == {"3-006", "3-007"}
    assert F.check_number_patches(root) == []
