"""The IIIF manifest of a published text (`web/iiif.py`): what it names has to be on the site,
and what the book does not say has to be absent."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_edition import page
from test_edition_runs import _app, _scan
from test_site_build import ONE, TWO, _age, _as_own, _publish, make_repo
from test_site_meta import HOST, _built, _header

from harness.web import iiif
from harness.web.site import build_site

AT = f"{HOST}/{ONE}"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


def _toc(root: Path, *entries: dict) -> None:
    p = root / "edition" / "toc.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps({"source": {}, "entries": list(entries)}), encoding="utf-8")


def _entry(ident: str, level: int, title: str, folio: int | None) -> dict:
    return {"id": ident, "level": level, "chapter": "I", "number": None, "title": title,
            "page_start": folio}


def test_every_scan_a_manifest_names_is_on_the_site_at_its_true_size(repo, tmp_path):
    from PIL import Image
    out = _built(repo, tmp_path)
    m = json.loads((out / ONE / "manifest.json").read_text("utf-8"))
    assert m["id"] == f"{AT}/manifest.json" and m["type"] == "Manifest"
    assert m["label"] == {"en": ["A Book"]} and m["rights"] == iiif.RIGHTS
    assert [c["label"] for c in m["items"]] == [{"none": ["1"]}]
    for c in m["items"]:
        body = c["items"][0]["items"][0]["body"]
        with Image.open(out / body["id"].removeprefix(HOST + "/")) as im:
            assert im.size == (c["width"], c["height"]) == (body["width"], body["height"])
        assert c["items"][0]["items"][0]["target"] == c["id"]
    assert f"/{ONE}/manifest.json" in (out / ONE / "index.html").read_text("utf-8")


def test_only_a_manifest_and_its_scans_may_be_fetched_from_another_site(repo, tmp_path):
    out = _built(repo, tmp_path)
    allow = "\n  Access-Control-Allow-Origin: *\n"
    assert (out / "_headers").read_text("utf-8") == (
        f"/{ONE}/manifest.json{allow}/{ONE}/page/*{allow}")


def test_a_text_with_no_address_or_not_published_has_no_manifest(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)                       # no header, so no address
    assert not (out / ONE / "manifest.json").exists() and not (out / "_headers").exists()
    _header(repo / TWO)
    _publish(repo / TWO, None)
    assert not iiif.offered(repo / TWO)
    assert _app(repo / TWO).get("/edition/manifest.json").status_code == 404


def test_the_contents_nest_and_an_entry_that_cannot_be_placed_is_left_out(repo):
    root = repo / ONE
    _header(root)
    for n, ref in ((2, "1-022"), (3, "1-023")):
        _as_own(page(root, ref, f'<pb n="{n}"/><p>More.</p>'), "one")
        _scan(root, ref)
        _as_own(root / "scans" / f"chukchi-{ref}.png", "one")
    _toc(root, _entry("a", 1, "First", 1), _entry("b", 2, "Under it", 2),
         _entry("c", 2, "Nowhere", 99), _entry("d", 1, "Last", 3))
    _age(repo)
    ranges = iiif.manifest(root)["structures"]
    assert [r["label"] for r in ranges] == [{"en": ["First"]}, {"en": ["Last"]}]
    first = ranges[0]["items"]
    assert first[0] == {"id": f"{AT}/canvas/1-021", "type": "Canvas"}
    assert [(r["label"]["en"], [c["id"][-5:] for c in r["items"]]) for r in first[1:]] == [
        (["Under it"], ["1-022"])]


def test_an_entry_has_the_page_the_next_one_starts_on_where_its_text_runs_on_to_it(repo):
    root = repo / ONE
    _header(root)
    _as_own(page(root, "1-021", '<pb n="1"/><milestone unit="section" n="a"/><head>First</head>'
                 '<p>Text.</p>'), "one")
    _as_own(page(root, "1-022", '<pb n="2"/><p>Its end.</p><milestone unit="section" n="b"/>'
                 '<head>Next</head><p>More.</p>'), "one")
    _scan(root, "1-022")
    _as_own(root / "scans" / "chukchi-1-022.png", "one")
    _toc(root, _entry("a", 1, "First", 1), _entry("b", 1, "Next", 2))
    _age(repo)
    assert [[c["id"][-5:] for c in r["items"]] for r in iiif.manifest(root)["structures"]] == [
        ["1-021", "1-022"], ["1-022"]]
