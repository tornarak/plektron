"""An entity's picture: the `image:` field, the ledger, the gate and the card.

The network half, `tools/entity_images.py` asking Wikidata and Commons, is tested on
canned answers.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from harness import entities, pictures
from harness.tests.test_entities import entry

ROOT = Path(__file__).resolve().parent.parent.parent


def _row(**kw) -> dict:
    row = {"page": "https://commons.wikimedia.org/wiki/File:W.jpg",
           "thumb": "https://upload.wikimedia.org/330px-W.jpg",
           "width": 330, "height": 220, "sha1": "abc",
           "licence": "CC BY-SA 4.0",
           "licence_url": "https://creativecommons.org/licenses/by-sa/4.0",
           "artist": "A. Photographer", "attribution_required": True,
           "retrieved": "2026-10-13"}
    return {**row, **kw}


def _ledger(root: Path, p18=None, files=None) -> None:
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / pictures.LEDGER).write_text(
        json.dumps({"p18": p18 or {}, "files": files or {}}), encoding="utf-8")


def _parse(extra: str, ident: str = "taxon:x") -> dict:
    return entities.parse(f"# {ident} — X\n\n- by: ed\n- review: ed\n{extra}"
                          "\n## gloss\n\nx\n")


# ------------------------------------------------------------- the field

@pytest.mark.parametrize("raw,want", [
    ("commons:Canis lupus laying.jpg", "commons:Canis_lupus_laying.jpg"),
    ("commons:canis_lupus.jpg", "commons:Canis_lupus.jpg"),
    ("none", "none"),
])
def test_image_takes_a_commons_title_or_none(raw, want):
    """Spaces, underscores and a lowercase initial are one file to MediaWiki, so they
    are one key here."""
    assert _parse(f"- image: {raw}\n")["image"] == want


@pytest.mark.parametrize("raw", [
    "https://upload.wikimedia.org/x.jpg",
    "commons:File:Wolf.jpg",
    "Wolf.jpg",
    "commons:Wolf",
])
def test_image_refuses_a_url_a_prefix_or_a_bare_title(raw):
    with pytest.raises(entities.Malformed):
        _parse(f"- image: {raw}\n")


def test_image_is_given_once():
    with pytest.raises(entities.Malformed):
        _parse("- image: none\n- image: commons:W.jpg\n")


# ------------------------------------------------------------- resolution

def _rec(extra: str = "", ident: str = "taxon:x") -> dict:
    return _parse(extra, ident)


def test_p18_is_reached_through_the_entrys_own_qid():
    led = {"p18": {"Q1": "W.jpg"}, "files": {"W.jpg": _row()}}
    got = pictures.resolve(_rec("- link: wikidata:Q1\n"), led)
    assert got["file"] == "W.jpg" and got["source"] == "wikidata:P18"


def test_an_editors_line_beats_the_rule_and_none_beats_both():
    led = {"p18": {"Q1": "W.jpg"},
           "files": {"W.jpg": _row(), "E.jpg": _row(sha1="e")}}
    over = pictures.resolve(
        _rec("- link: wikidata:Q1\n- image: commons:E.jpg\n"), led)
    assert over["file"] == "E.jpg" and over["source"] == "editor"
    assert pictures.resolve(_rec("- link: wikidata:Q1\n- image: none\n"), led) is None


def test_the_class_is_read_at_render():
    """An entry moved out of scope loses its picture with no ledger row touched."""
    led = {"p18": {"Q1": "W.jpg"}, "files": {"W.jpg": _row()}}
    assert pictures.resolve(_rec("- link: wikidata:Q1\n", "people:x"), led)
    assert pictures.resolve(_rec("- link: wikidata:Q1\n", "being:x"), led) is None


# ------------------------------------------------------------- the gate

def test_check_counts_pictures_and_passes_a_clean_ledger(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    r = entities.check(tmp_path)
    assert r["ok"], r["errors"]
    assert r["pictures"] == 1 and r["picture_rows"] == []


def test_check_refuses_an_image_line_out_of_scope(tmp_path):
    entry(tmp_path, "being:x", extra="- image: commons:W.jpg\n")
    assert any("Pictures are for" in e for e in entities.check(tmp_path)["errors"])


def test_check_refuses_a_p18_with_no_file_row(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {})
    assert not entities.check(tmp_path)["ok"]


def test_check_refuses_a_licence_the_card_cannot_attribute(tmp_path):
    """The tool refuses by the same pattern, so this catches a hand-edited row."""
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row(licence="GFDL")})
    assert any("GFDL" in e for e in entities.check(tmp_path)["errors"])


def test_check_refuses_a_row_missing_a_field(tmp_path):
    row = _row()
    del row["artist"]
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": row})
    assert any("lacks artist" in e for e in entities.check(tmp_path)["errors"])


def test_awaiting_and_orphans_are_reported_and_gate_nothing(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- image: commons:New.jpg\n")
    _ledger(tmp_path, {"Q9": "Old.jpg"}, {"Old.jpg": _row(), "Stray.jpg": _row()})
    r = entities.check(tmp_path)
    assert r["ok"], r["errors"]
    assert {x["state"] for x in r["picture_rows"]} == {
        "awaiting fetch", "orphaned p18", "orphaned file"}


@pytest.mark.parametrize("lic", ["Public domain", "CC0", "CC BY 2.0",
                                 "CC BY-SA 3.0 de", "CC BY-SA 4.0",
                                 "Copyrighted free use"])
def test_the_five_families_pass(lic):
    assert pictures.licence_ok(lic)


@pytest.mark.parametrize("lic", ["GFDL", "Attribution", "FAL", "CC BY-NC 2.0", ""])
def test_everything_else_is_refused(lic):
    assert not pictures.licence_ok(lic)


def test_a_rename_leaves_the_picture_in_place(tmp_path):
    """The ledger is keyed by QID and file, so `rename` has nothing to rewrite."""
    entry(tmp_path, "place:a", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    old = entities.path_for("place:a", tmp_path)
    new = entities.path_for("land:a", tmp_path)
    new.parent.mkdir(parents=True, exist_ok=True)
    new.write_text(old.read_text(encoding="utf-8").replace("place:a", "land:a"),
                   encoding="utf-8")
    old.unlink()
    store = entities.load(tmp_path)
    assert pictures.resolve(store["land:a"], pictures.load(tmp_path))


def test_the_ledger_is_written_nfd_and_sorted():
    import unicodedata
    led = {"p18": {"Q2": "B.jpg", "Q1": "A.jpg"},
           "files": {"Sámi.jpg": _row()}}
    text = pictures.dump(led)
    assert text == unicodedata.normalize("NFD", text)
    assert text.index('"Q1"') < text.index('"Q2"')


# ------------------------------------------------------------- the card

def _client(root):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    return TestClient(create_app(root, Sessions(root=root), editor="edition"))


def test_the_card_shows_the_picture_and_owes_it_a_caption(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    got = _client(tmp_path).get("/edition/partial/entity/taxon/wolf").text
    assert "330px-W.jpg" in got
    assert "A. Photographer" in got and "CC BY-SA 4.0" in got
    assert "Wikimedia Commons" in got and "via Wikidata" in got


def test_the_picture_links_its_file_page_and_carries_the_lightbox_size(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    got = _client(tmp_path).get("/edition/partial/entity/taxon/wolf").text
    assert "data-full='https://commons.wikimedia.org/wiki/Special:FilePath/W.jpg" \
           "?width=1920'" in got
    head = got.split("<figure class='entity-img'>")[1].split("<img")[0]
    assert "class='pic'" in head and f"href='{_row()['page']}'" in head


def test_an_entrys_picture_says_what_it_shows_else_the_entrys_name(tmp_path):
    from harness.tests.test_generate import ruled
    entry(tmp_path, "taxon:wolf", canonical="Wolf", extra="- link: wikidata:Q1\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    alt = lambda: _client(tmp_path).get("/edition/partial/entity/taxon/wolf").text.split(
        "<figure class='entity-img'>")[1].split("alt='")[1].split("'")[0]
    assert alt() == "Wolf"
    ruled(tmp_path, "picture_text", "commons:W.jpg | A grey wolf lying down. | ")
    assert alt() == "A grey wolf lying down."


def test_an_editors_pick_does_not_say_via_wikidata(tmp_path):
    entry(tmp_path, "taxon:wolf", extra="- image: commons:W.jpg\n")
    _ledger(tmp_path, {}, {"W.jpg": _row()})
    got = _client(tmp_path).get("/edition/partial/entity/taxon/wolf").text
    assert "330px-W.jpg" in got and "via Wikidata" not in got


def test_no_picture_out_of_scope_or_unresolved(tmp_path):
    entry(tmp_path, "being:x", extra="- link: wikidata:Q1\n")
    entry(tmp_path, "taxon:y", extra="- link: wikidata:Q2\n")
    _ledger(tmp_path, {"Q1": "W.jpg"}, {"W.jpg": _row()})
    c = _client(tmp_path)
    for path in ("being/x", "taxon/y"):
        assert "entity-img" not in c.get(f"/edition/partial/entity/{path}").text


# ------------------------------------------------------------- the tool

def _tool():
    """Loaded by path: `tools/` is not a package."""
    pytest.importorskip("requests")
    spec = importlib.util.spec_from_file_location(
        "_entity_images_tool", ROOT / "tools" / "entity_images.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_entity_images_tool"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_preferred_beats_normal_and_deprecated_is_never_taken():
    t = _tool()
    assert t.choose([("normal", "a.jpg"), ("preferred", "b.jpg")]) == ("b.jpg", 1)
    assert t.choose([("deprecated", "a.jpg"), ("normal", "b.jpg"),
                     ("normal", "c.jpg")]) == ("b.jpg", 2)
    assert t.choose([("deprecated", "a.jpg")]) == ("", 0)


def test_the_artist_comes_out_of_its_html():
    t = _tool()
    assert t.text_of('<a href="//x">Jane&nbsp;Doe</a>\n (talk)') == "Jane Doe (talk)"
    assert t.text_of("") == ""


class _Answer:
    def __init__(self, content=b"", kind="image/jpeg", status=200, **headers):
        self.content, self.status_code = content, status
        self.headers = {"Content-Type": kind, **headers}

    def raise_for_status(self):
        pass


def test_keeping_a_copy_asks_for_each_shown_picture_once_and_names_a_failure(tmp_path):
    t = _tool()
    entry(tmp_path, "taxon:x", extra="- link: wikidata:Q1\n")
    entry(tmp_path, "taxon:y", extra="- link: wikidata:Q2\n")
    _ledger(tmp_path, {"Q1": "A.jpg", "Q2": "B.jpg"},
            {"A.jpg": _row(sha1="a1"), "B.jpg": _row(sha1="b2")})
    asked = []

    def get(url):
        asked.append(url)
        return _Answer(b"jpeg") if "A.jpg" in url else _Answer(b"busy", "text/html")
    assert t.keep(tmp_path, get) == (1, ["B.jpg: text/html, not a picture"])
    assert pictures.kept(_row(sha1="a1"), tmp_path).read_bytes() == b"jpeg"
    assert not pictures.kept(_row(sha1="b2"), tmp_path).exists()
    t.keep(tmp_path, get)
    assert len([u for u in asked if "A.jpg" in u]) == 1


def test_a_server_that_says_wait_is_waited_for_and_then_left_alone(tmp_path, monkeypatch):
    t = _tool()
    waits = []
    monkeypatch.setattr(t.time, "sleep", waits.append)
    entry(tmp_path, "taxon:x", extra="- link: wikidata:Q1\n")
    entry(tmp_path, "taxon:y", extra="- link: wikidata:Q2\n")
    _ledger(tmp_path, {"Q1": "A.jpg", "Q2": "B.jpg"},
            {"A.jpg": _row(sha1="a1"), "B.jpg": _row(sha1="b2")})
    answers = [_Answer(status=429, **{"Retry-After": "7"}), _Answer(b"jpeg"),
               _Answer(status=429), _Answer(status=429), _Answer(b"never asked for")]
    got, failed = t.keep(tmp_path, lambda url: answers.pop(0))
    assert (got, waits) == (1, [7, 60])
    assert failed == ["B.jpg: still told to wait; run this again later for the rest"]
    assert len(answers) == 1


def _store(tmp_path, *specs):
    for ident, extra in specs:
        entry(tmp_path, ident, extra=extra)
    return entities.load(tmp_path)


def _item(*claims):
    return {"p18": list(claims)}


def test_sweep_writes_the_pick_and_reports_of_n(tmp_path):
    t = _tool()
    store = _store(tmp_path, ("taxon:wolf", "- link: wikidata:Q1\n"))
    empty = {"p18": {}, "files": {}}
    new, rows = t.sweep(store, empty,
                        {"Q1": _item(("normal", "W 1.jpg"), ("normal", "W2.jpg"))},
                        {"W_1.jpg": {"row": _row()}})
    assert new["p18"] == {"Q1": "W_1.jpg"}
    assert rows[0]["mark"] == "+" and rows[0]["note"] == "of 2"


def test_sweep_drops_a_refused_licence_and_its_p18(tmp_path):
    t = _tool()
    store = _store(tmp_path, ("taxon:wolf", "- link: wikidata:Q1\n"))
    new, rows = t.sweep(store, {"p18": {}, "files": {}},
                        {"Q1": _item(("normal", "W.jpg"))},
                        {"W.jpg": {"row": _row(licence="GFDL")}})
    assert new == {"p18": {}, "files": {}}
    assert "refused" in rows[0]["note"]


def test_a_failed_lookup_keeps_the_prior_row(tmp_path):
    t = _tool()
    store = _store(tmp_path, ("taxon:wolf", "- link: wikidata:Q1\n"))
    prior = {"p18": {"Q1": "W.jpg"}, "files": {"W.jpg": _row()}}
    new, rows = t.sweep(store, prior, {"Q1": {"failed": "timeout", "p18": []}}, {})
    assert new == prior and rows[0]["mark"] == "!"
    new, rows = t.sweep(store, prior, {"Q1": _item(("normal", "W.jpg"))},
                        {"W.jpg": {"failed": "timeout"}})
    assert new == prior and rows[0]["mark"] == "!"


def test_an_unchanged_file_keeps_its_retrieved_date(tmp_path):
    t = _tool()
    store = _store(tmp_path, ("taxon:wolf", "- link: wikidata:Q1\n"))
    prior = {"p18": {"Q1": "W.jpg"}, "files": {"W.jpg": _row(retrieved="2020-01-01")}}
    new, rows = t.sweep(store, prior, {"Q1": _item(("normal", "W.jpg"))},
                        {"W.jpg": {"row": _row(retrieved="2026-10-13")}})
    assert new["files"]["W.jpg"]["retrieved"] == "2020-01-01"
    assert rows[0]["mark"] == "="
    new, rows = t.sweep(store, prior, {"Q1": _item(("normal", "W.jpg"))},
                        {"W.jpg": {"row": _row(sha1="new")}})
    assert rows[0]["mark"] == "~"


def test_imageinfo_maps_answers_back_through_normalized_and_redirects():
    """Titles go out NFC; the API's own lists say what each came back as."""
    t = _tool()
    asked = []

    def get(params, api):
        asked.append(params["titles"])
        return {"query": {
            "normalized": [{"from": "File:Sámi.jpg", "to": "File:Sámi.jpg"}],
            "redirects": [{"from": "File:Old.jpg", "to": "File:New.jpg"}],
            "pages": {
                "1": {"title": "File:Sámi.jpg", "imageinfo": [{
                    "descriptionurl": "d", "url": "u", "thumburl": "t",
                    "width": 900, "height": 600, "thumbwidth": 330,
                    "thumbheight": 220, "sha1": "s",
                    "extmetadata": {"LicenseShortName": {"value": "CC0"},
                                    "Artist": {"value": "<b>X</b>"}}}]},
                "2": {"title": "File:New.jpg", "imageinfo": [{
                    "descriptionurl": "d2", "url": "u2", "width": 100,
                    "height": 100, "sha1": "s2", "extmetadata": {}}]},
                "-1": {"title": "File:Gone.jpg", "missing": ""}}}}

    import unicodedata
    nfd = unicodedata.normalize("NFD", "Sámi.jpg")
    got = t.imageinfo([nfd, "Old.jpg", "Gone.jpg"], "2026-10-13", get=get)
    assert "́" not in asked[0], "titles must go out NFC"
    assert got[nfd]["row"]["artist"] == "X" and got[nfd]["row"]["width"] == 330
    assert got["Old.jpg"]["row"]["thumb"] == "u2"
    assert got["Gone.jpg"] == {"missing": True}


# ------------------------------------------------- a picture the repo keeps

def _kept(root: Path, extra: str = "", write: bool = True) -> None:
    if write:
        (root / "edition" / "images").mkdir(parents=True, exist_ok=True)
        from PIL import Image
        Image.new("L", (40, 60), 128).save(root / "edition" / "images" / "p.jpg")
    entry(root, "person:kuvar", aliases=[("Kuvar", True)],
          extra="- image: file:edition/images/p.jpg\n" + extra)


def test_a_kept_file_resolves_with_its_own_credit(tmp_path):
    """No ledger row: the entry's caption is the credit, its source the anchor."""
    _ledger(tmp_path)
    _kept(tmp_path, "- image-source: https://example.org/r\n"
                    "- image-caption: Kuvar. A library, image 1.\n")
    rec = entities.load(tmp_path)["person:kuvar"]
    got = pictures.resolve(rec, pictures.load(tmp_path))
    assert (got["local"], got["file"], got["page"], got["caption"]) == (
        True, "edition/images/p.jpg", "https://example.org/r", "Kuvar. A library, image 1.")
    assert not [e for e in entities.check(tmp_path)["errors"] if "kuvar" in e]


@pytest.mark.parametrize("extra,write,why", [
    ("", True, "wants `image-source:`"),
    ("- image-source: https://example.org/r\n- image-caption: K.\n", False, "no such file"),
], ids=["uncredited", "missing"])
def test_a_kept_file_needs_its_credit_and_its_bytes(tmp_path, extra, write, why):
    _ledger(tmp_path)
    _kept(tmp_path, extra, write)
    assert any(why in e for e in entities.check(tmp_path)["errors"])


def test_a_kept_files_path_stays_inside_the_workspace():
    with pytest.raises(entities.Malformed):
        _parse("- image: file:../outside.jpg\n", "person:x")


@pytest.mark.parametrize(("said", "credit"), [
    ("Jane Doe", "Jane Doe"),
    ("Dean Biggins (U.S. Fish and Wildlife Service)",
     "Dean Biggins (U.S. Fish and Wildlife Service)"),
    ("Unknown authorUnknown author", "Unknown author"),
    ("AnonymousUnknown author", "Unknown author"),
    ("", "Unknown author"),
    ("No machine-readable author provided. Mohonu~commonswiki assumed (based on copyright "
     "claims).", "Mohonu"),
    ("https://www.flickr.com/photos/katakun/", "katakun, Flickr"),
    ("Southern_cassowary.jpg: Frank Wouters of Antwerp, Belgium Head_Peacock.jpg: "
     "http://commons.wikimedia.org/wiki/User:Jkather", "Frank Wouters of Antwerp, Belgium and others"),
    ("File:Far Eastern (numbered).svg: NuclearVacuum derivative work: Seryo93",
     "NuclearVacuum and others"),
    ("creator of composite, User:Medeis; original authors, as credited: User:Panda3",
     "Medeis and others"),
    ("Martin Mecnarowski (http://www.photomecan.eu/)", "Martin Mecnarowski"),
])
def test_commons_author_is_said_as_a_name(said, credit):
    assert pictures.author(said) == credit


def test_a_run_over_some_entries_leaves_the_rows_of_the_rest():
    from tools.entity_images import merged
    rec = lambda i, q="", image="": {"id": i, "class": "taxon", "image": image,
                                     "links": [f"wikidata:{q}"] if q else []}
    row = lambda s: {"sha1": s}
    prior = {"p18": {"Q1": "Black.jpg", "Q2": "Fox.jpg", "Q3": "Shared.jpg"},
             "files": {"Black.jpg": row("b"), "Fox.jpg": row("f"), "Shared.jpg": row("s")}}
    store = {r["id"]: r for r in (rec("taxon:bear", "Q1", "commons:Brown.jpg"),
                                  rec("taxon:fox", "Q2"), rec("taxon:hare", "Q3"),
                                  rec("taxon:new", "Q4"))}
    asked = {"p18": {}, "files": {"Brown.jpg": row("n")}}
    got = merged(asked, prior, [store["taxon:bear"]], store, [])
    assert got["p18"] == {"Q2": "Fox.jpg", "Q3": "Shared.jpg"}
    assert set(got["files"]) == {"Brown.jpg", "Fox.jpg", "Shared.jpg"}      # nobody shows Black
    kept = merged({"p18": {}, "files": {}}, prior, [store["taxon:bear"]], store,
                  [{"id": "ed:note", "image": "commons:Black.jpg"}])
    assert "Black.jpg" in kept["files"]
