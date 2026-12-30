"""The pictures nobody has described: asked about, dealt out to `picture-agent`s with a file
to look at, and put before the editor beside what was said of them."""
from __future__ import annotations

import io
import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from harness import cards as C
from harness import figures, pictures
from harness import questions as Q
from harness import rounds as R
from harness import rulings_db as db
from harness.tests.test_entities import entry
from harness.tests.test_picture_text import SLEDGE, WOLF, another, said
from harness.tests.test_pictures import _ledger, _row
from harness.tests.test_rulings_db import A, add, made, one, run

pytestmark = pytest.mark.skipif(shutil.which("dolt") is None, reason="needs dolt")
KIND = ("picture_text",)
BEAR = "commons:Bear.jpg"


@pytest.fixture
def book(tmp_path: Path, monkeypatch) -> Path:
    """Two figures on one page, the first in two boxes; and an entry showing a wolf that is
    kept here, and one showing a bear that is not."""
    root = made(tmp_path)
    figs = [{"n": "3", "caption": "Fig. 3. The keˊlet.", "y": 1, "caption_zone": "",
             "zone_ids": ["fig_1-044_001", "fig_1-044_002"]},
            {"n": None, "caption": "", "y": 9, "caption_zone": "", "zone_ids": ["fig_1-044_004"]}]
    crop = tmp_path / "crop.png"
    Image.new("1", (3000, 1500), 1).save(crop)
    monkeypatch.setattr(figures, "figure_boxes", lambda ref, *_: figs if ref == "1-044" else [])
    monkeypatch.setattr(figures, "fig_refs", lambda *_: ["1-044"])
    monkeypatch.setattr(figures, "crop_source", lambda *_: (crop, ""))
    monkeypatch.setattr(pictures, "_figure", lambda _root, ref, key: next(
        (f for f in figs if f"fig_{ref}_{key}" in f["zone_ids"]), None))
    monkeypatch.setattr(Q, "pages", lambda _root: ["1-021", "1-044"])
    entry(root, "taxon:wolf", canonical="Wolf", extra="- image: commons:Wolf.jpg\n",
          gloss="A grey one.\n\nMore of it.")
    entry(root, "person:hunter", canonical="Hunter", extra="- image: commons:Wolf.jpg\n")
    entry(root, "taxon:bear", canonical="Bear", extra="- image: commons:Bear.jpg\n")
    _ledger(root, files={"Wolf.jpg": _row(sha1="w0lf"), "Bear.jpg": _row(sha1="b3ar")})
    kept = pictures.kept({"sha1": "w0lf"}, root)
    kept.parent.mkdir(parents=True)
    Image.new("RGB", (400, 300)).save(kept, "JPEG")
    return root


def asked(root: Path, refs: list[str]) -> list[dict]:
    return Q.ask(root, refs, KIND)["picture_text"]


def test_every_box_nobody_described_is_asked_about_once_in_order(book):
    got = asked(book, ["1-044"])
    assert [(q["row"], q["ref"]) for q in got] == [
        (f"fig:chukchi-1-044/{k}", "1-044") for k in ("001", "002", "004")]
    assert (got[0]["caption"], got[2]["caption"]) == ("Fig. 3. The keˊlet.", "")
    assert add(book, said(SLEDGE, "Two men.")) == 0
    assert [q["row"][-3:] for q in asked(book, ["1-044"])] == ["002", "004"]
    assert asked(book, ["1-021"]) == []


def test_an_entrys_picture_is_asked_about_with_the_whole_book_and_once(book):
    got = [q for q in asked(book, ["1-021", "1-044"]) if not q["ref"]]
    assert [q["row"] for q in got] == [BEAR, WOLF]
    # Two entries show it, and what is said must do for both.
    assert got[1]["entry"] == "Hunter; Wolf"
    assert "A grey one." in got[1]["gloss"] and "More of it" not in got[1]["gloss"]


def test_a_picture_another_book_hangs_is_that_books_to_ask_about(book):
    _ledger(book, files={f: _row() for f in ("Fox.jpg", "Bear.jpg", "Wolf.jpg")})
    other = another(book)
    (other / "edition").mkdir()
    (other / "edition" / "chapter_images.json").write_text(json.dumps(
        {"images": {"chI": {"image": "commons:Bear.jpg"}, "chII": {"image": "commons:Fox.jpg"}}}))
    assert "commons:Fox.jpg" not in [q["row"] for q in asked(book, ["1-021", "1-044"])]


def test_a_link_in_a_gloss_is_the_name_it_leads_to(book):
    entry(book, "taxon:bear", canonical="Bear", extra="- image: commons:Bear.jpg\n",
          gloss="Hunted by [[person:hunter]],\nand by [[taxon:wolf]].")
    q, = [q for q in asked(book, ["1-021", "1-044"]) if q["row"] == BEAR]
    assert q["gloss"] == "Hunted by Hunter, and by Wolf."


def test_another_books_row_answers_for_a_shared_picture(book):
    other = another(book)
    shutil.copytree(book / "edition", other / "edition")
    assert add(other, said(WOLF, "A wolf.")) == 0
    assert [q["row"] for q in asked(book, ["1-021", "1-044"]) if not q["ref"]] == [BEAR]


def test_a_batch_is_twenty_and_a_picture_not_here_is_dealt_to_nobody(book, monkeypatch):
    got = R.cut(book, "p1", ["1-021", "1-044"], A, agents=("picture",))
    assert [b["id"] for b in got["batches"]] == ["picture-01"]
    assert BEAR not in got["batches"][0]["asks"]["picture_text"] and got["not_here"] == [BEAR]
    monkeypatch.setattr(R, "WORDS", 3)
    assert [len(b["asks"]["picture_text"]) for b in R.cut(
        book, "p1", ["1-021", "1-044"], A, agents=("picture",))["batches"]] == [3, 1]


def test_no_round_deals_pictures_that_did_not_ask_to(book):
    got = R.cut(book, "w1", ["1-021", "1-044"], A)
    assert all("picture_text" not in b["asks"] for b in got["batches"])
    assert got["not_here"] == []


def test_a_claimed_batch_has_a_file_to_open_for_each_picture(book, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(R, "BATCHES", tmp_path / "scratch" / "rulings")
    assert run(book, "queue", "p1", "--all", "--agent", "picture", "--what", "a trial", "--by", A,
               "--commit") == 0
    said_ = capsys.readouterr().err
    assert "picture-agent" in said_ and "Bear.jpg" in said_
    assert run(book, "claim", "p1", "picture", "--json") == 0
    rows = json.loads(capsys.readouterr().out)["picture_text"]
    assert rows[0]["caption"] == "Fig. 3. The {ke'let}."
    for r in rows:
        with Image.open(r["look"]) as im:                     # a name `Read` opens as a picture
            assert r["look"].endswith(".jpg") and max(im.size) <= R.LOOK


def test_the_editor_sees_each_row_nobody_ratified_beside_its_picture(book):
    from harness.tests.test_ruling_edit import client
    assert add(book, said(SLEDGE, "Two men.")) == 0
    s = C.Sitting(book, ["1-044"], KIND)
    known = ""
    while not (got := s.counts(known))["done"]:
        known = got["mark"]
    assert got["failed"] == ""
    cards = {c["row"]: c for c in s.cards("picture_text", 0, 20)}
    c = cards[SLEDGE]
    assert c["picture"] == SLEDGE and c["stands"]["cells"] == [("what it shows", "Two men.")]
    assert any("Fig. 3. The keˊlet." in f for f in c["facts"])
    assert [b["col"] for b in c["boxes"]] == ["alt", "longer"]
    assert len(cards) == 3
    drawn = client(book).get("/ruling/picture", params={"name": SLEDGE})
    assert drawn.status_code == 200
    assert Image.open(io.BytesIO(drawn.content)).size[0] <= 1200
    assert client(book).get("/ruling/picture", params={"name": "file:project.json"}
                            ).status_code == 404
    assert run(book, "answer", "picture_text", SLEDGE, "--commit") == 0
    assert one(book, "picture_text")["review"] == "ed"
    s = C.Sitting(book, ["1-044"], KIND)
    while not s.counts("", 1)["done"]:
        pass
    assert SLEDGE not in [c["row"] for c in s.cards("picture_text", 0, 20)]


def test_a_coordinator_is_shown_what_a_description_is_of(book):
    assert add(book, said(SLEDGE, "Two men."), said(WOLF, "A wolf.")) == 0
    got = {r["row"]: r["at"] for r in R.to_read(book, "", "model:c")["rows"]}
    assert "Fig. 3. The {ke'let}." in got[SLEDGE][0]
    assert "Hunter; Wolf" in got[WOLF][0]
    assert db.read(book, "picture_text")[0]["review"] == "mz"
