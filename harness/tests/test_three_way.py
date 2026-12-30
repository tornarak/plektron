"""What a command made, what a person did to it, and what the command makes of it now."""
import pytest

from harness.three_way import merge


@pytest.mark.parametrize("made,now,new,want", [
    ({"a": 1}, {"a": 1}, {"a": 2}, {"a": 2}),                    # nobody touched it
    ({"a": 1}, {"a": 9}, {"a": 1}, {"a": 9}),                    # the person did
    ({"a": 1}, {"a": 2}, {"a": 2}, {"a": 2}),                    # both, alike
    ({"a": None}, {"a": "mine"}, {"a": None}, {"a": "mine"}),
    ({}, {"b": 1}, {"a": 1}, {"a": 1, "b": 1}),
    ({"a": 1}, {"a": 1}, {}, {}),                                # the command takes its own back
    ({"a": 1}, {}, {"a": 1}, {}),                                # and the person theirs
    ({"t": {"x": 1}}, {"t": {"x": 1, "y": 2}}, {"t": {"x": 3}}, {"t": {"x": 3, "y": 2}}),
    ({"t": {"x": 1}}, {"t": {"x": 1, "y": 2}}, {}, {"t": {"y": 2}}),   # theirs of one table
])
def test_both_keep_their_own(made, now, new, want):
    assert merge(made, now, new) == (want, [])


def test_a_contradiction_is_named_and_the_persons_kept():
    assert merge({"t": {"x": 1}}, {"t": {"x": 2}}, {"t": {"x": 3}}) == ({"t": {"x": 2}}, ["t.x"])


def test_a_remark_is_never_a_contradiction():
    assert merge({}, {"_why": {"a": "mine"}}, {"_why": {"a": "theirs"}})[1] == []
