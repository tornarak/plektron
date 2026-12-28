"""One way to name a picture, taken wherever one stands: a book's cover, a chapter's head, an
entry, an annotation (`harness/pictures.py`)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_captions, write_project
from PIL import Image
from test_annotation_render import annotation
from test_chapters import _opens, _toc
from test_edition import page
from test_edition_exempt import _fig_alto
from test_entities import entry
from test_pictures import _client, _ledger, _row

from harness import annotations, entities, layout, pictures

CAPTION = "Fig. 1. A Shaman."
FIELDS = {
    "fig": {"image": "fig:chukchi-2-181/007"},
    "leaf": {"image": "leaf:chukchi-2-181", "image-caption": "The plate."},
    "file": {"image": "file:edition/images/p.jpg", "image-caption": "A house.",
             "image-source": "https://example.org/r"},
    "commons": {"image": "commons:W.jpg"},
}
#: What a page says beside each, and what the picture's own link goes to.
SAID = {"fig": (CAPTION, "/edition/page/2-181"), "leaf": ("The plate.", "/edition/page/2-181"),
        "file": ("A house.", "https://example.org/r"),
        "commons": ("A. Photographer", _row()["page"])}
PLACES = {"cover": ("/edition/", "/edition/cover-{}.jpg", (640, 1200)),
          "chapter": ("/edition/chapter/i/chapter-i", "/edition/cover/chi-{}.jpg", (640, 1200)),
          "entry": ("/edition/entity/person/x", "/edition/entity/person/x/image-{}.jpg",
                    (330, 1920)),
          "annotation": ("/edition/annotation/supplement/s",
                         "/edition/annotation/supplement/s/image-{}.jpg", (800, 1920))}


def plate(root: Path, stem: str = "chukchi") -> None:
    """A leaf with one picture and its caption, the crop cut."""
    _fig_alto(root, "2-181", [("fig_2-181_007", "GraphicZone", 482, 2495, 1468, 740),
                              ("fig_2-181_008", "GraphicZone-FigDesc", 1968, 2605, 76, 570)])
    p = root / "gt" / "fig" / "chukchi-2-181.xml"
    p.rename(p.with_name(f"{stem}-2-181.xml"))
    write_captions(root, {"2-181|008": CAPTION})
    (root / "scans" / "fig-crops").mkdir(parents=True)
    Image.new("L", (74, 146), 128).save(root / "scans" / "fig-crops" / f"{stem}-2-181-007.png")
    Image.new("L", (200, 300), 128).save(root / "scans" / f"{stem}-2-181.png")


def fields(rec: dict) -> str:
    return "".join(f"- {k}: {v}\n" for k, v in rec.items())


def hang(root: Path, place: str, rec: dict) -> None:
    """`rec` as the picture of `place`, everything else about it being there already."""
    if place == "cover":
        p = root / "project.json"
        p.write_text(json.dumps(json.loads(p.read_text("utf-8")) | {"image": rec}), "utf-8")
        layout._project.cache_clear()
    elif place == "chapter":
        (root / pictures.CHAPTER_IMAGES).write_text(
            json.dumps({"images": {"chI": rec}}), "utf-8")
    elif place == "entry":
        entry(root, "person:x", extra=fields(rec))
    else:
        p = annotation(root, "supplement", "s", summary="Prose.", links="")
        p.write_text(p.read_text("utf-8").replace(
            "\n## summary", fields(rec) + "\n## summary", 1), "utf-8")


@pytest.fixture
def book(tmp_path: Path) -> Path:
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-021", '<pb n="2"/><p>x</p>')
    plate(tmp_path)
    (tmp_path / "edition" / "images").mkdir(parents=True)
    Image.new("L", (60, 40), 128).save(tmp_path / "edition" / "images" / "p.jpg")
    _ledger(tmp_path, {}, {"W.jpg": _row()})
    return tmp_path


@pytest.mark.parametrize("kind", FIELDS)
@pytest.mark.parametrize("place", PLACES)
def test_every_kind_is_taken_in_every_place(book, place, kind):
    hang(book, place, FIELDS[kind])
    assert entities.check(book)["ok"] and annotations.check(book)["ok"]
    url, served, widths = PLACES[place]
    c = _client(book)
    got = c.get(url)
    said, link = SAID[kind]
    assert got.status_code == 200 and said in got.text and f"href='{link}'" in got.text
    if kind == "commons":
        assert "CC BY-SA 4.0" in got.text and "330px-W.jpg" in got.text
        assert c.get(served.format(widths[0])).status_code == 404
        return
    assert served.format(widths[0]) in got.text and served.format(widths[1]) in got.text
    pic = c.get(served.format(widths[0]))
    assert pic.status_code == 200 and pic.headers["content-type"] == "image/jpeg"
    assert c.get(served.format(7)).status_code == 404


def test_a_figure_takes_the_records_caption_over_the_books(book):
    hang(book, "entry", {**FIELDS["fig"], "image-caption": "The shaman of p. 450."})
    got = _client(book).get("/edition/entity/person/x").text
    assert "The shaman of p. 450." in got and CAPTION not in got


@pytest.mark.parametrize("image,why", [
    ("fig:chukchi-2-181/001", "no picture is boxed as 001 on 2-181"),
    ("fig:chukchi-2-181/008", "no picture is boxed as 008"),
    ("fig:elsewhere-2-181/007", "no text here is `elsewhere`"),
], ids=["no-box", "a-caption", "no-book"])
def test_a_figure_that_is_not_there_fails_the_check(book, image, why):
    hang(book, "entry", {"image": image})
    hang(book, "annotation", {"image": image})
    for rep in (entities.check(book), annotations.check(book)):
        assert any(why in e for e in rep["errors"]), rep["errors"]


def test_a_figure_of_another_book_is_shown_and_linked_there(tmp_path):
    (tmp_path / "workspace.json").write_text('{"title": "S", "text": "one"}', "utf-8")
    one, two = (write_project(tmp_path / f"text-{s}", stem=s) for s in ("one", "two"))
    plate(two, "two")
    entry(tmp_path, "person:x", extra="- image: fig:two-2-181/007\n")
    c = _client(one)
    got = c.get("/edition/entity/person/x").text
    assert f"href='/{tmp_path.name}/text-two/page/2-181'" in got and CAPTION in got
    assert c.get("/edition/entity/person/x/image-330.jpg").status_code == 200
    from harness.web.site import upstream
    assert (two / "gt" / "fig" / "two-2-181.xml").resolve() in set(upstream(one))


def test_the_commons_files_of_every_place_are_the_ledgers(book):
    """The tool fetches what a cover or an annotation names, and the check calls it no
    orphan."""
    for place in ("cover", "chapter", "annotation"):
        hang(book, place, {"image": f"commons:{place.title()}.jpg"})
    assert {r["image"] for r in pictures.elsewhere(book)} == {
        "commons:Cover.jpg", "commons:Chapter.jpg", "commons:Annotation.jpg"}
    _ledger(book, {}, {"Cover.jpg": _row()})
    assert {(r["file"], r["state"]) for r in entities.check(book)["picture_rows"]} == {
        ("Chapter.jpg", "awaiting fetch"), ("Annotation.jpg", "awaiting fetch")}
