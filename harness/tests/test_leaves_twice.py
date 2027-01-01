"""Leaves a second reader sees: which, off a copy with nothing of the first, and what the
random ones of them say about the rest."""
from __future__ import annotations

import json

import pytest

from harness import leaves as L
from harness import leaves_twice as T
from harness import zones
from harness.cli import main
from harness.layout import _project
from harness.paths import leaf_path
from harness.tests.test_leaves import CAP, PIC, REF, _verdict
from harness.tests.test_leaves import root as root  # noqa: F401


def _share(root, x):
    p = root / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"read_twice": x}))
    _project.cache_clear()


def _again(root, **kw):
    """The second reader's verdict, written where they work."""
    _verdict(T.copy_of(root), **kw)


@pytest.mark.parametrize("kw,share,why", [
    ({}, 0, ""), ({}, 1, "random"), ({"kind": "plate"}, 0, "called plate"),
    ({"captions": [{"of": [1], "box": CAP, "lines": ["Fig. 1. Uñiˊsak."]}]}, 0,
     "a native word in a caption")])
def test_who_is_sent_to_a_second_reader(root, kw, share, why):  # noqa: F811
    _share(root, share)
    _verdict(root, **kw)
    assert T.wanted(root) == {}                           # nothing before it is accepted
    L.accept(REF, root, commit=True)
    assert T.wanted(root) == ({REF: why} if why else {})


def test_the_copy_holds_nothing_of_the_first_and_a_plate_leaves_on_its_return(
        root, capsys):  # noqa: F811
    _share(root, 0)
    _verdict(root, kind="plate")
    L.accept(REF, root, commit=True)
    assert main(["leaf", "twice", "--commit", "--root", str(root)]) == 0
    copy = T.copy_of(root)
    assert str(copy) in capsys.readouterr().out
    assert not leaf_path(REF, copy).exists() and not (copy / "llm" / "fig").exists()
    assert T.laid(root) == [REF]
    main(["leaf", "twice", "--commit", "--root", str(root)])     # nobody has come back
    assert "being read" in capsys.readouterr().out and copy.exists()
    _again(root, kind="plate")
    main(["leaf", "twice", "--commit", "--root", str(root)])
    assert not copy.exists() and zones.agents_kinds(root) == {REF: "plate"}
    assert L.asked(REF, root) == []


def test_a_first_reading_that_changed_meanwhile_is_no_second(root):  # noqa: F811
    _share(root, 1)
    _verdict(root)
    L.accept(REF, root, commit=True)
    T.lay([REF], root)
    _verdict(root, notes=["written here by mistake"])
    with pytest.raises(ValueError, match="has changed since"):
        T.take(root)


def test_the_random_ones_give_the_rate(root):  # noqa: F811
    _share(root, 1)
    _verdict(root)
    L.accept(REF, root, commit=True)
    T.lay([REF], root)
    _again(root, captions=[{"of": [1], "box": CAP, "lines": ["Fig. 12. Snow-", "Shovels."]}])
    assert [r["state"] for r in T.take(root)] == ["read twice"]
    m = T.measure(root)
    assert (m["drawn"], m["read_twice"], m["differ"], m["open"], m["wrong"]) == (1, 1, 1, 1, 0)
    L.answer(REF, "002", root, commit=True)               # the first was right
    assert (T.measure(root)["open"], T.measure(root)["wrong"]) == (0, 0)
    L.answer(REF, "002", root, lines=["Fig. 12. Snow-", "Shovels."], commit=True)
    assert T.measure(root)["wrong"] == 1
    _share(root, 0)
    assert T.measure(root)["drawn"] == 0


def test_a_box_only_the_second_reader_drew_is_a_difference(root):  # noqa: F811
    _share(root, 1)
    _verdict(root, captions=[])
    L.accept(REF, root, commit=True)
    T.lay([REF], root)
    _again(root)
    T.take(root)
    assert T.measure(root)["differ"] == 1


def test_a_box_nudged_by_the_editor_is_no_mistake(root):  # noqa: F811
    _share(root, 1)
    _verdict(root)
    L.accept(REF, root, commit=True)
    L.answer(REF, "001", root, box=[PIC[0] - 9, *PIC[1:]], commit=True)
    assert not T.wrong(REF, root)
    L.answer(REF, "001", root, gone=True, commit=True)
    assert T.wrong(REF, root)
