"""`zones edit` by hand: lines put right on the page, one thing answered, the page finished
(`zones_hand`), and the pages it opens on."""
from __future__ import annotations

import json

import pytest
from starlette.testclient import TestClient
from test_zone_questions import ASK, CUT, OTHER, RULE, ask, two  # noqa: F401
from test_zones_accept import LREF, MISSED, SPLIT, A, lined, said_of  # noqa: F401

from harness import corrections as corr
from harness import fixes, zones, zones_hand
from harness import zones_accept as P
from harness.paths import verdict_path
from harness.web import Sessions, create_app


@pytest.fixture
def web(lined):  # noqa: F811
    app = create_app(lined, Sessions(root=lined, by_editor={
        "zones": {"start": LREF, "itinerary": [LREF]}}), editor="zones")
    return TestClient(app, raise_server_exceptions=False)


def rows(st):
    return [(r["i"], r["x0"], r["y0"], r["by"]) for r in st["rows"]]


def edit(root, **body):
    st = zones_hand.line_state(LREF, root)
    return zones_hand.line_edit(LREF, {"key": st["key"], **body}, root)


def test_the_page_shows_its_lines_and_the_print_in_none(lined):  # noqa: F811
    st = zones_hand.line_state(LREF, lined)
    assert rows(st) == [(0, 100, 200, ""), (1, 100, 300, ""), (2, 100, 400, "")]
    assert len(st["unlined"]) == 1 and not st["omits"] and not st["locked"]


def test_each_fix_is_saved_as_the_editors_and_can_be_taken_back(lined):  # noqa: F811
    st = edit(lined, op="add", **MISSED)
    assert rows(st)[-1] == (3, 100, 505, "ed") and st["unlined"] == []
    # The cut goes to the nearest bare paper: 480 is on a letter.
    st = edit(lined, op="split", line=1, at=480)
    assert [r[0] for r in rows(st)] == [0, 1, 2, 3, 4] and 490 <= rows(st)[2][1] <= 520
    st = edit(lined, op="move", lines=[2], side="after", anchor=3)
    assert [(r["x0"] > 400) for r in st["rows"]] == [False, False, False, True, False]
    assert {r["by"] for r in fixes.load(LREF, lined)} == {"ed"}
    at = next(r for r in st["rows"] if r["x0"] > 400)
    for _ in range(2):                                  # the move, then the split
        st = edit(lined, op="back", x=at["x0"] + 5, y=at["y0"] + 5)
    assert [r[1] for r in rows(st)] == [100, 100, 100, 100]
    with pytest.raises(ValueError, match="machine's own"):
        edit(lined, op="back", x=200, y=220)


def test_a_column_moves_together_in_its_order(lined):  # noqa: F811
    edit(lined, op="split", line=0, at=500)
    st = edit(lined, op="split", line=2, at=500)
    right = [r["i"] for r in st["rows"] if r["x0"] > 100]
    assert right == [1, 3]
    st = edit(lined, op="move", lines=[3, 1], side="after", anchor=4)
    assert [(r["x0"] > 100, r["y0"]) for r in st["rows"]] == [
        (False, 200), (False, 300), (False, 400), (True, 200), (True, 300)]
    with pytest.raises(ValueError, match="not one of those"):
        edit(lined, op="move", lines=[0, 1], side="after", anchor=1)


def test_a_line_boxed_short_is_given_its_box(lined):  # noqa: F811
    was = zones_hand.line_state(LREF, lined)["rows"][0]
    new = {k: was[k] for k in ("x0", "y0", "x1", "y1")} | {"x0": was["x0"] - 20}
    st = edit(lined, op="box", line=0, **new)
    assert st["rows"][0]["x0"] == was["x0"] - 20 and st["rows"][0]["by"] == "ed"


def test_ink_that_is_no_type_is_ruled_so_and_unruled(lined):  # noqa: F811
    st = edit(lined, op="omit", note="a rule", **MISSED)
    assert st["unlined"] == [] and [o["note"] for o in st["omits"]] == ["a rule"]
    st = edit(lined, op="back", x=300, y=520)
    assert len(st["unlined"]) == 1 and st["omits"] == []


def test_a_fix_made_on_lines_that_have_moved_is_refused(lined):  # noqa: F811
    old = zones_hand.line_state(LREF, lined)["key"]
    corr.add_line(LREF, MISSED, lined, commit=True)
    with pytest.raises(ValueError, match="reload"):
        zones_hand.line_edit(LREF, {"op": "split", "line": 1, "at": 600, "key": old}, lined)


def test_a_read_page_splits_with_its_words(lined):  # noqa: F811
    (lined / "llm/ocr").mkdir(parents=True)
    name = f"chukchi-{LREF}.xml"
    (lined / "llm/ocr" / name).write_bytes((lined / "mz/ocr" / name).read_bytes())
    with pytest.raises(ValueError, match="harness lines split"):
        edit(lined, op="split", line=1, at=600)


def test_finishing_a_page_makes_the_agents_lines_the_editors(lined, web):  # noqa: F811
    said_of(lined, SPLIT, {"op": "omit", **MISSED})
    st = zones_hand.line_state(LREF, lined, "llm")
    assert len(st["rows"]) == 4 and "zones accept" in st["locked"]
    with pytest.raises(ValueError, match="not in yet"):
        zones_hand.line_edit(LREF, {"op": "split", "line": 0, "at": 600, "key": st["key"],
                                    "shown": "llm"}, lined)
    got = web.post("/zones/save", json={
        "ref": LREF, "split": "train", "shown": "llm",
        "zones": [{"label": "MainZone-P", "y0": 100, "y1": 1000, "column": 0}]}).json()
    assert len(got["line_state"]["rows"]) == 4 and got["line_state"]["locked"] == ""
    assert [(r["op"], r["by"]) for r in fixes.load(LREF, lined)] == [("split", "ed")]
    assert [r.get("by") for r in corr.load_ink_exempt(lined)[LREF]] == [None]


def test_finishing_off_the_machines_zones_leaves_the_review_behind(lined, web):  # noqa: F811
    said_of(lined, SPLIT)
    web.post("/zones/save", json={"ref": LREF, "split": "train", "shown": "mz", "zones": [
        {"label": "MainZone-P", "y0": 100, "y1": 1000, "column": 0}]})
    assert fixes.load(LREF, lined) == []


def test_answering_makes_one_zone_theirs_and_not_the_page(lined, web):  # noqa: F811
    said_of(lined, CUT, {"op": "omit", **MISSED})
    P.accept(LREF, lined, A, commit=True)
    zone = P.items(LREF, lined)[1]
    got = web.post("/zones/answer", json={"ref": LREF, "zones": [
        {"label": "MainZone-Other", "y0": zone["y0"], "y1": zone["y1"]}]})
    assert got.status_code == 200, got.text
    assert [(z["label"], z["by"]) for z in P.items(LREF, lined)] == [
        ("MainZone-P", "agent"), ("MainZone-Other", "editor")]
    assert not zones.has_zones(LREF, lined)


def test_the_page_carries_its_questions_and_settles_one(lined, web):  # noqa: F811
    ask(lined, LREF, ASK)
    P.accept(LREF, lined, A, commit=True)
    page = web.get(f"/zones/?ref={LREF}").text
    assert ASK["ask"] in page and "print in no line" in page
    body = {"name": "told-by", "label": "MainZone-Other", "rule": RULE}
    seen = web.post("/zones/settle", json=body).json()
    assert "who told it" in seen["rule"] and len(seen["places"]) == 1
    assert P.items(LREF, lined)[1]["label"] == "MainZone-P"
    web.post("/zones/settle", json={**body, "commit": True})
    assert P.items(LREF, lined)[1]["label"] == "MainZone-Other"
    assert ASK["ask"] not in web.get(f"/zones/?ref={LREF}").text


def test_with_no_page_named_it_opens_on_what_is_asked_then_on_what_is_left(two):  # noqa: F811
    assert zones_hand.to_do(two) == ([OTHER, LREF], "pages left to do")
    said_of(two, ref=OTHER)
    P.accept(OTHER, two, A, commit=True)
    assert zones_hand.to_do(two) == ([OTHER], "open questions")
    for ref in (LREF, OTHER):
        zones.save_zones(ref, zones.read_zones(ref, two, store=zones.MZDIR), two)
    assert zones_hand.to_do(two)[0] == []


def test_every_fix_a_line_can_be_given_has_its_route(web, lined):  # noqa: F811
    key = zones_hand.line_state(LREF, lined)["key"]
    got = web.post("/zones/line", json={"ref": LREF, "op": "add", "key": key, **MISSED})
    assert got.status_code == 200 and got.json()["said"] == "line added"
    bad = web.post("/zones/line", json={"ref": LREF, "op": "add", "key": key, **MISSED})
    assert bad.status_code >= 400 and "reload" in json.dumps(bad.json())


@pytest.mark.parametrize("wrote", ["{not json", "[]", '{"notes": [{"line": 1}]}',
                                   '{"notes": "x", "questions": [3]}'])
def test_a_review_written_wrong_is_said_on_the_page_and_does_not_shut_it(lined, web, wrote):  # noqa: F811
    p = verdict_path(LREF, lined)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(wrote)
    got = web.get(f"/zones/?ref={LREF}")
    assert got.status_code == 200 and "held" in got.text
    assert {q["ask"] for q in P.asked(LREF, lined)} >= {"held"}


def test_a_page_with_no_scan_is_refused_before_the_screen_opens(lined, capsys):  # noqa: F811
    from harness.cli import main
    assert main(["zones", "edit", "1-999", "--root", str(lined)]) == 2
    assert "no scan of 1-999" in capsys.readouterr().err


def test_a_numbered_line_that_is_no_printed_line_goes_and_comes_back(lined):  # noqa: F811
    st = edit(lined, op="drop", line=1, note="a smudge")
    assert [r[2] for r in rows(st)] == [200, 400]
    assert [o["note"] for o in st["omits"]] == ["a smudge"]    # the ink only it held
    for _ in range(2):                                         # the ink, then the line
        st = edit(lined, op="back", x=300, y=320)
    assert [r[2] for r in rows(st)] == [200, 300, 400] and st["omits"] == []
