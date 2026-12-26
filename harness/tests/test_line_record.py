"""Every line record carries every key, `None` where it does not apply.

The TOON encoder makes a table only of flat records that share one key set, so one ragged
record silently turns the whole table into the verbose nested form.

`LINE_FIELDS` is the tuple tested here and `LineRec` the shape a type checker reads. The
record is assembled in three places (`page_lines`, `mark_figure_overlap`,
`reading_order`), so no single site shows its shape.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from harness.lines import LINE_FIELDS, LineRec, page_lines

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"
ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


@pytest.fixture(scope="module")
def real_page() -> list[dict]:
    """A page out of `gt/ocr/`: the invariant is about what the harness produces."""
    src = sorted((PROJECT / "gt" / "ocr").glob("chukchi-*.xml"))
    if not src:
        pytest.skip("gt/ocr/ is empty in this checkout")
    p = src[0]
    return page_lines(p, REPO, ref=p.stem.replace("chukchi-", ""))


def test_the_tuple_and_the_typed_dict_agree():
    assert sorted(LineRec.__annotations__) == sorted(LINE_FIELDS)


def test_every_record_carries_every_key(real_page):
    assert real_page, "the page produced no lines — this test proves nothing"
    for i, rec in enumerate(real_page):
        assert tuple(rec) == LINE_FIELDS, (
            f"line {i} has keys {tuple(rec)}, not LINE_FIELDS. A record that "
            "differs — even by key *order*, since TOON emits a header — turns "
            "the whole table into the nested form silently."
        )


def test_the_key_order_is_the_declared_order(real_page):
    """The encoder writes one header, so key order matters and not just membership."""
    assert list(real_page[0]) == list(LINE_FIELDS)


def test_the_figure_keys_are_present_on_an_ordinary_line(real_page):
    """Stamped `None` on every line outside a figure, which looks redundant and is what
    keeps the key set closed."""
    plain = [r for r in real_page if r["in_figdesc"] is None]
    assert plain, "no ordinary lines on this page"
    for rec in plain:
        for k in ("in_figdesc", "in_graphic", "figdesc_straddle"):
            assert k in rec, f"{k} absent on a line outside any figure zone"


def test_every_value_is_a_scalar(real_page):
    """A nested value breaks the table as a ragged key set does, so geometry is four ints
    and `baseline`/`points` stay ALTO's space-separated strings."""
    for i, rec in enumerate(real_page):
        for k, v in rec.items():
            assert not isinstance(v, (dict, list, tuple, set)), (
                f"line {i} field {k!r} holds {type(v).__name__}; TOON needs "
                "scalars to keep the table flat"
            )


class TestAbsentGeometryLicensesNoInference:
    """`_baseline_y` returns `None` where a record has neither a `BASELINE` nor a `vpos`.
    No line in `gt/ocr` is like that, but ALTO from another tool may be."""

    def _recs(self):
        return [
            {"index": 0, "hpos": 100, "vpos": 100, "width": 400, "height": 40,
             "baseline": "100 140 500 140"},
            {"index": 1, "hpos": 100, "vpos": None, "width": None,
             "height": None, "baseline": None},
            {"index": 2, "hpos": 100, "vpos": 200, "width": 400, "height": 40,
             "baseline": "100 240 500 240"},
        ]

    def test_line_pitch_survives_a_line_with_no_vertical_position(self):
        from harness.lines import _line_pitch
        assert _line_pitch(self._recs()) >= 0

    def test_reading_order_survives_it_too(self):
        from harness.lines import reading_order
        out = reading_order(self._recs())
        assert len(out) == 3, "a line was dropped rather than ordered"
        assert all("y_rank" in r for r in out)

    def test_the_positionless_line_is_not_silently_reordered(self):
        """With no evidence that it starts a new band, it does not close the open one."""
        from harness.lines import reading_order
        out = reading_order(self._recs())
        assert {r["index"] for r in out} == {0, 1, 2}


def test_the_geometry_is_typed_as_optional():
    """ALTO omits `HPOS` on a line the segmenter gave no box. Declared optional, a type
    checker finds the unguarded arithmetic."""
    def spelled(k: str) -> str:
        # `from __future__ import annotations` makes these ForwardRef objects.
        a = LineRec.__annotations__[k]
        return getattr(a, "__forward_arg__", a) if not isinstance(a, str) else a

    for k in ("hpos", "vpos", "width", "height"):
        assert spelled(k) == "int | None", (
            f"{k} is no longer optional in LineRec — if ALTO now guarantees it, "
            "the arithmetic sites can drop their guards and this test should say "
            "so; if not, the annotation is wrong."
        )
