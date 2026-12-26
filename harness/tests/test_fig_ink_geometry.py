"""`figures._outside`, the grid sampler behind `fig_ink`'s `unaccounted` share.

It marks the grid by slice assignment, for speed. `reference` walks the same grid point
by point, and is the witness that the answers agree.
"""
from __future__ import annotations

import random

import pytest

from harness.figures import _outside


def reference(rect, boxes, pad, step=4):
    """The nested-range sampler. Do not tidy it towards the code it checks."""
    x0, y0, x1, y1 = rect
    grown = [(b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad) for b in boxes]
    tot = miss = 0
    for y in range(y0, max(y0 + 1, y1), step):
        for x in range(x0, max(x0 + 1, x1), step):
            tot += 1
            if not any(g[0] <= x <= g[2] and g[1] <= y <= g[3] for g in grown):
                miss += 1
    return (miss / tot) if tot else 0.0


class TestItAgreesWithTheOldSampler:
    @pytest.mark.parametrize("seed", range(40))
    def test_randomised_geometry(self, seed):
        """Boxes that overlap, sit proud, miss entirely or nest, as the corpus has."""
        rnd = random.Random(seed)
        x0, y0 = rnd.randint(0, 400), rnd.randint(0, 400)
        rect = [x0, y0, x0 + rnd.randint(1, 300), y0 + rnd.randint(1, 300)]
        boxes = []
        for _ in range(rnd.randint(0, 6)):
            bx, by = rnd.randint(0, 500), rnd.randint(0, 500)
            boxes.append((bx, by, bx + rnd.randint(1, 200), by + rnd.randint(1, 200)))
        pad = rnd.choice([0, 1, 5, 20])
        assert _outside(rect, boxes, pad) == pytest.approx(
            reference(rect, boxes, pad)), (rect, boxes, pad)

    @pytest.mark.parametrize("step", [1, 2, 3, 4, 7, 16])
    def test_every_step_agrees(self, step):
        rect = [10, 20, 137, 211]
        boxes = [(0, 0, 60, 60), (100, 100, 300, 300), (55, 90, 70, 105)]
        assert _outside(rect, boxes, 3, step) == pytest.approx(
            reference(rect, boxes, 3, step))


class TestTheEdgesTheBoundsMadeEasyToGetWrong:
    def test_no_boxes_is_entirely_outside(self):
        assert _outside([0, 0, 40, 40], [], 0) == 1.0
        assert _outside([0, 0, 40, 40], [], 0) == reference([0, 0, 40, 40], [], 0)

    def test_one_box_covering_everything_is_zero(self):
        rect, boxes = [10, 10, 50, 50], [(0, 0, 100, 100)]
        assert _outside(rect, boxes, 0) == 0.0

    def test_a_degenerate_rect_still_samples_one_point(self):
        """`max(x0 + 1, x1)` guarantees a sample even when the rect has no width."""
        for rect in ([5, 5, 5, 5], [5, 5, 4, 4], [5, 5, 5, 40], [5, 5, 40, 5]):
            assert _outside(rect, [], 0) == reference(rect, [], 0) == 1.0
            assert _outside(rect, [(0, 0, 100, 100)], 0) == 0.0

    def test_the_bounds_are_closed_on_both_edges(self):
        """`g0 <= x <= g1`: the wrong `searchsorted` side would shift this by a pixel."""
        rect = [0, 0, 1, 1]           # samples exactly (0, 0)
        assert _outside(rect, [(0, 0, 0, 0)], 0) == 0.0
        assert _outside(rect, [(1, 1, 2, 2)], 0) == 1.0
        # The pad closes a one-pixel gap.
        assert _outside(rect, [(1, 1, 2, 2)], 1) == 0.0

    def test_a_box_entirely_left_of_the_grid_covers_nothing(self):
        rect = [100, 100, 200, 200]
        assert _outside(rect, [(0, 0, 50, 50)], 0) == 1.0
        assert _outside(rect, [(0, 0, 50, 50)], 0) == \
            reference(rect, [(0, 0, 50, 50)], 0)


class TestItIsActuallyFasterOnCorpusScaleGeometry:
    def test_a_realistic_rect_does_not_walk_its_area(self):
        """The two agree at corpus scale. Speed is not asserted."""
        rect = [0, 0, 2400, 3200]
        boxes = [(100, 100, 900, 1200), (1200, 1500, 2300, 3100)]
        got = _outside(rect, boxes, 8)
        assert 0.0 < got < 1.0
        assert got == pytest.approx(reference(rect, boxes, 8))
