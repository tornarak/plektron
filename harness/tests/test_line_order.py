"""A `gt/ocr/` page's order is its file's; every key that names a line moves with it.

The page: a running title set after its folio in the file (`t`, `f`), and two braced
lines whose second (`b`) the file sets before the first (`a`). Geometry reads
`f t a b`; the checked page reads `t f b a`, and `page_lines` must not re-sort it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness import corrections as corr
from harness.line_order import move_line, rekey
from harness.lines import page_lines

NS = "http://www.loc.gov/standards/alto/ns-v4#"
REF = "1-045"
#: id → (hpos, vpos, text): `f` sits left of `t` on one row, `a` above `b`.
GEOM = {"t": (1100, 500, "BOGORAS"), "f": (500, 505, "25"),
        "a": (500, 1000, "January"), "b": (500, 1100, "—24.32° C.")}


def _alto(path: Path, order: list[str]) -> Path:
    lines = "".join(
        f'<TextLine ID="{i}" HPOS="{GEOM[i][0]}" VPOS="{GEOM[i][1]}" WIDTH="400" '
        f'HEIGHT="50" BASELINE="{GEOM[i][0]} {GEOM[i][1] + 40} {GEOM[i][0] + 400} '
        f'{GEOM[i][1] + 40}"><String CONTENT="{GEOM[i][2]}"/></TextLine>'
        for i in order)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'<alto xmlns="{NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
                    f'<PrintSpace><TextBlock ID="b1">{lines}</TextBlock></PrintSpace>'
                    "</Page></Layout></alto>", encoding="utf-8")
    return path


@pytest.fixture
def page(tmp_path: Path):
    gt = _alto(tmp_path / "gt" / "ocr" / f"chukchi-{REF}.xml", ["t", "f", "b", "a"])
    mz = _alto(tmp_path / "mz" / "ocr" / f"chukchi-{REF}.xml", ["t", "f", "a", "b"])
    rev = tmp_path / "review" / REF
    rev.mkdir(parents=True)
    texts = [GEOM[i][2] for i in ("t", "f", "b", "a")]
    (rev / "decision.json").write_text(json.dumps(
        {"ref": REF, "lines": {str(n): {"text": t, "edited": False}
                               for n, t in enumerate(texts)}},
        ensure_ascii=False, indent=1), encoding="utf-8")
    # The reader's layout: one line per key, and not the serializer's.
    (rev / "proposal.json").write_text(
        '{\n  "lines": {\n' + ",\n".join(
            f'    "{n}": {{"text": "{t}"}}' for n, t in enumerate(texts))
        + "\n  }\n}\n", encoding="utf-8")
    return tmp_path, gt, mz


def _ids(recs):
    return [r["line_id"] for r in recs]


def test_a_gt_page_reads_in_file_order(page):
    root, gt, _ = page
    recs = page_lines(gt, root, ref=REF)
    assert _ids(recs) == ["t", "f", "b", "a"]
    assert [r["index"] for r in recs] == [0, 1, 2, 3]
    assert [r["y_rank"] for r in recs] == [0, 1, 2, 3]


def test_an_mz_page_is_ordered_by_geometry(page):
    root, _, mz = page
    assert _ids(page_lines(mz, root, ref=REF)) == ["f", "t", "a", "b"]


def test_an_mz_read_of_a_checked_page_takes_its_indices_by_id(page):
    """So `reading review`'s and `reading witness`'s default witness joins the lines the
    review files mean, not the ones at the same place in another file."""
    root, _, mz = page
    got = {r["line_id"]: r["index"] for r in page_lines(mz, root, ref=REF)}
    assert got == {"t": 0, "f": 1, "b": 2, "a": 3}


def test_a_line_the_checked_page_lacks_is_numbered_after_all_it_holds(page):
    root, gt, mz = page
    _alto(gt, ["t", "f", "b"])
    got = {r["line_id"]: r["index"] for r in page_lines(mz, root, ref=REF)}
    assert got["a"] == 3 and sorted(got.values()) == [0, 1, 2, 3]


def test_rekey_moves_both_files_and_keeps_the_proposals_layout(page):
    root, *_ = page
    p = root / "review" / REF / "proposal.json"
    before = p.read_text(encoding="utf-8")
    rep = rekey(REF, root, ["t", "f", "b", "a"], ["t", "f", "a", "b"], commit=True)
    assert rep["decision"] == 2 and rep["proposal"] == 2
    after = p.read_text(encoding="utf-8")
    assert len(after.splitlines()) == len(before.splitlines())
    assert json.loads(after)["lines"]["2"]["text"] == "January"
    dec = json.loads((root / "review" / REF / "decision.json").read_text())
    assert dec["lines"]["3"]["text"] == "—24.32° C."


def test_rekey_drops_a_key_whose_line_is_gone_and_reports_it(page):
    root, *_ = page
    rep = rekey(REF, root, ["t", "f", "b", "a"], ["t", "f", "a"], commit=True)
    assert rep["dropped"] == ["decision 2", "proposal 2"]
    dec = json.loads((root / "review" / REF / "decision.json").read_text())
    assert sorted(dec["lines"], key=int) == ["0", "1", "2"]


def test_rekey_refuses_a_key_outside_the_order_it_was_keyed_in(page):
    root, *_ = page
    with pytest.raises(ValueError, match="name no line"):
        rekey(REF, root, ["t", "f"], ["f", "t"])


def test_rekey_moves_a_covered_by_ruling(page):
    root, *_ = page
    corr.write_exemptions(corr.lines_dir(root), {REF: [
        {"y0": 1, "y1": 2, "note": "clipped", "covered_by": 3}]}, corr.LINE_EXEMPT_ABOUT)
    rep = rekey(REF, root, ["t", "f", "b", "a"], ["a", "t", "f", "b"], commit=True)
    assert rep["covered_by"] == 1
    assert corr.load_ink_exempt(root)[REF][0]["covered_by"] == 0


def test_move_sets_the_line_and_its_keys_and_keeps_the_note(page):
    root, gt, _ = page
    rep = move_line(REF, 3, "before", 2, "a brace: January reads first", root,
                    commit=True)
    assert rep["to"] == 2
    assert _ids(page_lines(gt, root, ref=REF)) == ["t", "f", "a", "b"]
    dec = json.loads((root / "review" / REF / "decision.json").read_text())
    assert dec["lines"]["2"] == {"text": "January", "edited": False,
                                 "note": "a brace: January reads first"}
    assert dec["lines"]["3"]["text"] == "—24.32° C."


def test_a_dry_run_moves_nothing(page):
    root, gt, _ = page
    before = gt.read_bytes()
    rep = move_line(REF, 3, "before", 2, "why", root)
    assert rep["moved"] and gt.read_bytes() == before


@pytest.mark.parametrize("kw,match", [
    ({"note": ""}, "needs a note"),
    ({"anchor": 3}, "itself"),
    ({"anchor": 9}, "no anchor 9"),
    ({"side": "under"}, "side is one of"),
])
def test_move_refuses(page, kw, match):
    root, *_ = page
    args = {"side": "before", "anchor": 2, "note": "why"} | kw
    with pytest.raises(ValueError, match=match):
        move_line(REF, 3, args["side"], args["anchor"], args["note"], root)


def test_move_refuses_a_page_with_corrections_still_staged(page):
    from conftest import write_scan
    root, *_ = page
    write_scan(root, REF)
    corr.save_lines(REF, [{"x0": 900, "y0": 300, "x1": 990, "y1": 340}], root)
    with pytest.raises(ValueError, match="not yet laid into"):
        move_line(REF, 3, "before", 2, "why", root)
