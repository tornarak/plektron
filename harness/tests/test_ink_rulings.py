"""What a line-level ink ruling may say."""
from __future__ import annotations

import pytest


def test_a_negative_covered_by_is_refused(tmp_path):
    """`covered_by` is a line index."""
    from harness.corrections import clean_regions

    with pytest.raises(ValueError, match="covered_by"):
        clean_regions("1-048", [{"y0": 10, "y1": 40, "note": "x",
                                 "covered_by": -1}])


def test_a_ruling_without_covered_by_stores_no_such_key(tmp_path):
    """A `covered_by: null` would read as a covered ruling whose line is unknown."""
    from harness.corrections import clean_regions

    out = clean_regions("1-048", [{"y0": 10, "y1": 40, "note": "printed rule"}])
    assert "covered_by" not in out[0]
