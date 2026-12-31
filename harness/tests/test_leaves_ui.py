"""A leaf by hand (`leaf edit`): what is changed is the editor's and nothing else is, and a
leaf marked done is theirs whole, down to having no picture."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from harness import figures as F
from harness import leaves as L
from harness import leaves_ui as ui
from harness import readings as R
from harness import zones
from harness.tests.conftest import PROJECT, write_zone_config
from harness.tests.test_leaves import CAP, PIC, REF, _human, _photos, _second, _verdict
from harness.tests.test_leaves import root as _root
from harness.web import Sessions, create_app

root = _root


@pytest.fixture(autouse=True)
def _config(root):
    write_zone_config(root)
    for f in (PROJECT / "config" / "marks.json", PROJECT.parent / "config" / "keying.json"):
        (root / "config" / f.name).write_bytes(f.read_bytes())


def _body(root, **kw):
    st = ui.state(REF, root)
    return {"ref": REF, "mark": st["mark"], "kind": st["kind"], "figs": st["figs"],
            "fig_exempt": {}} | kw


def test_a_leaf_nobody_has_read_opens_on_the_pdfs_pictures_and_is_done_by_hand(root):
    _photos(root, PIC)
    st = ui.state(REF, root)
    assert [(b["by"], L.xy(b)) for b in st["figs"]] == [("pdf", PIC)] and not st["read"]
    figs = st["figs"] + [{"id": "", "label": F.FIGDESC, "x0": CAP[0], "y0": CAP[1],
                          "x1": CAP[2], "y1": CAP[3], "lines": ["Fig. 3. Adze.", ""]}]
    with pytest.raises(ValueError, match="Done takes the whole"):
        ui.save(_body(root, figs=figs), root)
    assert ui.save(_body(root, figs=figs, whole=True), root)["done"]
    f, = F.figure_boxes(REF, root)
    assert (f["n"], f["caption"], f["resp"]) == ("3", "Fig. 3. Adze.", "#gt")
    assert REF in zones.text_ruled(root) and L.unready(REF, root) == ""


def test_text_with_no_picture_can_be_said(root):
    assert ui.save(_body(root, whole=True), root)["done"]
    assert F.none_refs(root) == {REF} and REF in zones.text_ruled(root)
    assert ui.standing([REF], root) == [
        {"ref": REF, "kind": "text", "by": "editor", "called": "", "done": True}]


def test_a_change_to_a_read_leaf_is_the_editors_and_the_rest_the_readers(root):
    _verdict(root, pictures=[{"box": PIC}, {"box": [600, 800, 700, 900]}])
    L.accept(REF, root, commit=True)
    body = _body(root)
    cap = next(b for b in body["figs"] if b["label"] == F.FIGDESC)
    cap["lines"] = ["Fig. 12. Knife."]
    body["figs"] = [b for b in body["figs"] if L.xy(b) != [600, 800, 700, 900]]
    assert not ui.save(body, root)["done"]
    assert {b["label"]: b["by"] for b in L.items(REF, root)} == {
        F.GRAPHIC: "reader", F.FIGDESC: "editor"}
    assert F.figure_boxes(REF, root)[0]["caption"] == "Fig. 12. Knife."
    assert R.fig_source(REF, root)[0] == R.LLM_FIGS and F.fig_refs(root) == []


def test_a_question_is_closed_from_the_page(root):
    _photos(root, [600, 800, 750, 950])
    _verdict(root, notes=["a smudge"])
    assert len(ui.state(REF, root)["asked"]) == 2
    ui.save(_body(root, notes=True, dismissed=[
        {"picture": True, "box": ui.state(REF, root)["asked"][0]["box"]}]), root)
    assert ui.state(REF, root)["asked"] == []


def test_a_box_looked_at_and_left_is_the_editors(root):
    _verdict(root)
    ui.save(_body(root, right=["001"]), root)
    assert {b["id"]: b["by"] for b in L.items(REF, root)} == {"001": "editor", "002": "reader"}


def test_a_page_opened_before_the_leaf_changed_saves_nothing(root):
    _verdict(root)
    body = _body(root, whole=True)
    L.answer(REF, "001", root, commit=True)
    with pytest.raises(ValueError, match="has changed since"):
        ui.save(body, root)
    assert not F.saved(REF, root)


@pytest.mark.parametrize("kind,lines,say", [
    ("text", [], "has no text"), ("blank", ["x"], "holds no picture"),
    ("text", ["{nosuchkey}"], "nosuchkey"), ("text", ["ă"], "unlicensed")])
def test_what_cannot_stand_writes_nothing(root, kind, lines, say):
    _verdict(root)
    body = _body(root, kind=kind, whole=True)
    next(b for b in body["figs"] if b["label"] == F.FIGDESC)["lines"] = lines
    with pytest.raises(ValueError, match=say):
        ui.save(body, root)
    assert not F.saved(REF, root) and zones.own_splits(root) == {}


def test_calling_a_zoned_leaf_a_plate_asks_first(root):
    zones.save_zones(REF, [{"label": "MainZone-P", "y0": 150, "y1": 450, "x0": 100,
                            "x1": 600}], root)
    body = _body(root, kind="plate")
    assert "1 zones" in ui.save(body, root)["ask"] and zones.has_zones(REF, root)
    ui.save(body | {"sure": True}, root)
    assert zones.own_splits(root)[REF] == "plate" and not zones.has_zones(REF, root)


def test_a_finding_on_a_finished_leaf_can_be_ruled_right(root):
    _photos(root, [600, 800, 750, 950])
    _human(root, (F.GRAPHIC, PIC))
    rule = "unaccounted-picture"
    assert rule in {f["rule"] for f in ui.save(_body(root, whole=True), root)["findings"]}
    ui.save(_body(root, whole=True, fig_exempt={rule: "a stain"}), root)
    assert F.load_rule_exempt(root)[REF] == {rule: "a stain"}


def test_finishing_a_leaf_says_what_it_leaves_asked(root):
    """A caption set on its side, so the picture beside it may lie on its side too."""
    side = {"id": "", "label": F.FIGDESC, "x0": 510, "y0": 200, "x1": 540, "y1": 600,
            "lines": ["Fig. 3. Adze."]}
    pic = {"id": "", "label": F.GRAPHIC, **dict(zip(("x0", "y0", "x1", "y1"), PIC, strict=True))}
    got = ui.save(_body(root, figs=[pic, side], whole=True), root)
    assert [(q["ask"], q["item"], q["other"]) for q in got["asked"]] == [("turn", "001", "90")]


def test_the_routes_serve_the_sheet_the_leaf_and_the_saves(root):
    _verdict(root, kind="plate")
    app = create_app(root, Sessions(root=root, by_editor={"leaf": {"queue": [REF]}}),
                     editor="leaf")
    web = TestClient(app, raise_server_exceptions=False)
    page = web.get("/leaf/").text
    assert f'data-ref=\'{REF}\'' in page and '"called": "plate"' in page
    got = web.get(f"/leaf/thumb/{REF}.png")
    assert got.status_code == 200
    assert web.get(f"/leaf/thumb/{REF}.png",
                   headers={"if-none-match": got.headers["etag"]}).status_code == 304
    assert "boxes.js" in web.get(f"/leaf/page/{REF}").text
    assert web.get("/leaf/asked").json() == {}
    assert web.get("/leaf/page/1-099").status_code == 404
    body = json.loads(json.dumps(_body(root, whole=True)))
    assert "a reader called it plate" in web.post("/leaf/save", json=body).json()["ask"]
    assert web.post("/leaf/save", json=body | {"sure": True}).json()["done"]
    stale = web.post("/leaf/save", json=body)
    assert stale.status_code == 409
    row, = web.post("/leaf/kind", json={"refs": [REF], "kind": "text"}).json()["rows"]
    assert (row["kind"], row["by"], row["done"]) == ("text", "editor", True)


@pytest.mark.parametrize("kind,done", [("cover", True), ("blank", True), ("plate", False),
                                       ("text", False)])
def test_a_kind_alone_settles_a_leaf_that_holds_no_picture_as_a_rule(root, kind, done):
    L.answer_kind([REF], kind, root, commit=True)
    assert ui.standing([REF], root)[0]["done"] is done


def _mark(root, kind, **kw):
    web = TestClient(create_app(root, Sessions("leaf", {"queue": [REF]})))
    return web.post("/leaf/kind", json={"refs": [REF], "kind": kind, **kw}).json()


def test_a_mark_that_contradicts_a_reader_stops_and_says_so(root):
    _verdict(root)                                          # called text
    got = _mark(root, "blank")
    assert "rows" not in got and f"{REF}: a reader called it text" in got["ask"]
    assert REF not in zones.own_splits(root)
    assert _mark(root, "blank", sure=True)["rows"][0]["kind"] == "blank"
    assert "rows" in _mark(root, "blank")                   # said already


def test_a_mark_one_of_two_readers_gives_contradicts_nobody(root):
    _verdict(root)
    _second(root, kind="plate")
    assert _mark(root, "plate")["rows"][0]["kind"] == "plate"


def test_a_mark_says_what_is_still_asked_of_its_own_leaves(root):
    """The sheet counted the whole book again after every mark, 25 s each on *The Koryak*, and
    the leaves' pictures waited behind."""
    _verdict(root, notes=["a smudge"])
    assert _mark(root, "text")["asked"] == {REF: 1}
    src = (Path(ui.__file__).parent / "web/static/js/leaf-sheet.js").read_text(encoding="utf-8")
    assert src.count("count()") == 2                        # what it is, and once on opening


def test_a_mark_on_a_leaf_nobody_read_stops_for_nothing(root):
    assert _mark(root, "blank")["rows"][0]["done"]


def test_the_leafs_own_page_stops_too(root):
    _verdict(root)
    assert "a reader called it text" in ui.save(_body(root, kind="plate"), root)["ask"]


def test_a_caption_deleted_from_a_finished_leaf_is_gone(root):
    _verdict(root)
    ui.save(_body(root, whole=True), root)
    body = _body(root)
    body["figs"] = [b for b in body["figs"] if b["label"] == F.GRAPHIC]
    ui.save(body, root)
    assert [b["label"] for b in ui.state(REF, root)["figs"]] == [F.GRAPHIC]


@pytest.mark.skipif(not shutil.which("node"), reason="no node to run the page's own code")
def test_the_arrows_walk_the_contact_sheet():
    """Eight leaves, three to a row: 0-2, 3-5, 6-7."""
    src = (Path(ui.__file__).parent / "web/static/js/leaf-sheet.js").read_text(encoding="utf-8")
    fn = src[src.index("function step("):]
    fn = fn[:fn.index("\n}\n") + 3]
    goes = {(0, "ArrowRight"): 1, (2, "ArrowRight"): 3, (7, "ArrowRight"): 7, (0, "ArrowLeft"): 0,
            (4, "ArrowUp"): 1, (1, "ArrowUp"): 1, (1, "ArrowDown"): 4, (5, "ArrowDown"): 7,
            (6, "ArrowDown"): 6, (4, "Home"): 0, (4, "End"): 7}
    calls = ",".join(f"step({i},'{k}',8,3)" for i, k in goes)
    r = subprocess.run(["node", "-e", f"{fn}\nconsole.log(JSON.stringify([{calls}]))"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == list(goes.values())


def test_a_leaf_out_of_the_text_takes_its_page_number(root):
    from harness import folios
    ui.save(_body(root, kind="plate", whole=True, folio={"n": "90", "printed": True}), root)
    assert folios.recorded(root)[REF] == (90, True, "#gt")
    assert ui.state(REF, root)["folio"] == {"n": "90", "printed": True, "known": False}
    with pytest.raises(ValueError, match="no page number"):
        ui.save(_body(root, folio={"n": "p. 90", "printed": True}), root)
    ui.save(_body(root, folio={"n": "", "printed": True}), root)
    assert REF not in folios.recorded(root)


def test_a_readers_page_number_goes_in_unreviewed_where_the_leaf_is_no_text(root):
    from harness import folios
    _verdict(root, folio="VI")
    L.accept(REF, root, commit=True)
    assert folios.recorded(root) == {}                      # a page of text says its own
    zones.mark([REF], "plate", root, commit=True)
    L.accept(REF, root, commit=True)
    assert folios.recorded(root)[REF] == ("vi", True, "#llm")
    _verdict(root, folio="six")
    assert "folio is the page number" in L.issues(REF, root)["errors"][0]


def test_a_number_the_page_already_has_is_not_recorded_again(root):
    p = root / "tei" / f"chukchi-{REF}.xml"
    p.parent.mkdir(exist_ok=True)
    p.write_text('<TEI xmlns="http://www.tei-c.org/ns/1.0"><text><body><pb n="12"/></body></text></TEI>')
    with pytest.raises(ValueError, match="numbered already: 12"):
        L.answer_folio(REF, "13", True, root)
