"""`edition build`: the reading view written to disk as a static site.

It fails on a link with nothing behind it or an entry nothing reaches, and two builds
of one tree are the same bytes.
"""
from __future__ import annotations

import filecmp
import json
import re
from pathlib import Path

import pytest
from conftest import write_project
from test_edition import page
from test_edition_runs import _scan
from test_entities import entry
from test_generate import nfd, ruled

from harness import web
from harness.web.build import build, norm_base

#: The tooling's words, which no reader's page may show.
READER_FORBIDDEN = re.compile(
    r"\b(?:mz|gt)/|[^/\w]tei/|\bharness |tei generate|edition serve|--drafts"
    r"|authorities\.json")


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = write_project(tmp_path / "repo")
    entry(root, "place:markova", review="mz", aliases=[("Markova", True)])
    page(root, "1-021", '<pb n="1"/><p>At '
         '<rs ref="place:markova" resp="#mz">Markova</rs>.</p>')
    _scan(root, "1-021")
    return root


def _files(d: Path) -> list[str]:
    return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file())


def test_a_tree_with_nothing_missing_builds_clean(tree, tmp_path):
    site = build(tree, tmp_path / "site", base="/bogoras")
    assert site.rows == []
    out = tmp_path / "site"
    # The `partial/` fragment is reached only through a `data-ref`.
    for rel in ("index.html", "page/1-021/index.html", "page/1-021.png",
                "entity/place/markova/index.html", "entity/place/index.html",
                "partial/entity/place/markova/index.html",
                "annotations/index.html", "static/js/edition.js",
                "static/js/geomap.js", "static/js/mapdata.js", "static/js/entrymap.js",
                "geo/atlas.json"):
        assert (out / rel).is_file(), rel
    # The page composes every map, so none is written down.
    assert not (out / "map").exists() and not (out / "partial" / "map").exists()


def test_every_link_names_the_base_and_none_names_the_live_mount(tree, tmp_path):
    build(tree, tmp_path / "site", base="/bogoras/")
    for p in (tmp_path / "site").rglob("*.html"):
        text = p.read_text(encoding="utf-8")
        assert "'/edition/" not in text and '"/edition/' not in text, p
        assert "'/static/" not in text and '"/static/' not in text, p
    assert "/bogoras/entity/place/markova" in (
        tmp_path / "site" / "page" / "1-021" / "index.html").read_text()


def test_a_static_page_offers_no_search_and_no_ratify(tree, tmp_path):
    build(tree, tmp_path / "site")
    card = (tmp_path / "site" / "entity" / "place" / "markova" / "index.html").read_text()
    assert "/search" not in card
    assert "data-entry" not in card and "entry.js" not in card


def test_a_static_page_speaks_to_a_reader(tree, tmp_path):
    """The questions put to editors and the tooling's names stay on `edition serve`."""
    p = tree / "tei" / "chukchi-1-021.xml"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "</p>", "<!-- entity candidate: 'Markova' --></p>", 1), encoding="utf-8")
    build(tree, tmp_path / "site")
    site = tmp_path / "site"
    leaf = (site / "page" / "1-021" / "index.html").read_text(encoding="utf-8")
    assert "entity candidate" not in leaf and 'class="flag' not in leaf
    card = (site / "entity" / "place" / "markova" / "index.html").read_text(encoding="utf-8")
    assert "<code>place:markova</code>" not in card and "<div class='meta'></div>" not in card
    assert ">auto<" not in card and "linked</span>" not in card
    for f in site.rglob("*.html"):
        assert not READER_FORBIDDEN.search(f.read_text(encoding="utf-8")), f


def test_no_edition_template_says_the_tooling_to_a_reader():
    """The fixture site cannot reach every branch."""
    tags = re.compile(r"\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}", re.S)
    for f in (Path(web.__file__).parent / "templates" / "edition").glob("*.html"):
        assert not READER_FORBIDDEN.search(tags.sub("", f.read_text(encoding="utf-8"))), f


def test_two_builds_of_one_tree_are_the_same_bytes(tree, tmp_path):
    """One of them pooled."""
    build(tree, tmp_path / "a", base="/x", jobs=1)
    build(tree, tmp_path / "b", base="/x", jobs=2)
    a, b = _files(tmp_path / "a"), _files(tmp_path / "b")
    assert a == b
    _match, mismatch, errors = filecmp.cmpfiles(
        tmp_path / "a", tmp_path / "b", a, shallow=False)
    assert mismatch == [] and errors == []


def test_a_link_with_no_file_behind_it_is_refused_and_names_who_links_it(
        tree, tmp_path):
    """The scan is named only by `data-scan`, which a crawl of hrefs would miss."""
    (tree / "scans" / "chukchi-1-021.png").unlink()
    site = build(tree, tmp_path / "site")
    assert [(r["url"], r["from"]) for r in site.rows] == [
        ("/page/1-021.png", ["/page/1"])]
    assert "HTTP 404" in site.rows[0]["why"]


def test_an_entry_nothing_mentions_is_still_reached_through_its_index(
        tree, tmp_path):
    entry(tree, "person:unmentioned", aliases=[("Unmentioned", False)])
    site = build(tree, tmp_path / "site")
    assert site.rows == []
    assert "/entity/person/unmentioned" in site.files


def test_a_card_nothing_links_to_is_still_reached_through_its_list(tree, tmp_path):
    """Two entries claiming a form make a card; no page here prints the form."""
    entry(tree, "person:twin-a", aliases=[("Twin", False)])
    entry(tree, "person:twin-b", aliases=[("Twin", False)])
    site = build(tree, tmp_path / "site")
    assert site.rows == []
    assert "/entity/disambig" in site.files and "/entity/disambig/twin" in site.files


def test_a_phrase_no_word_is_known_only_from_is_reached_through_its_words(tree, tmp_path):
    from harness import addresses
    ruled(tree, "dictionary", "keˊlᴇ ñaˊw | | spirit woman |")
    page(tree, "1-021", nfd('<pb n="1"/><p><phr resp="#llm"><foreign xml:lang="ckt" '
                            'resp="#llm">keˊlᴇ</foreign> <foreign xml:lang="ckt" '
                            'resp="#llm">ñaˊw</foreign></phr></p>'))
    site = build(tree, tmp_path / "site")
    assert site.rows == []
    assert f"/{addresses.lexicon(nfd('keˊlᴇ ñaˊw'))}" in site.files


def test_what_nothing_links_to_is_an_orphan(tree, tmp_path, monkeypatch):
    """The crawl is not seeded from the stores, which would hide that nobody can find
    the page; they are asked afterwards."""
    from harness.web import build as B

    links = B._links
    monkeypatch.setattr(B, "_links", lambda text, base: [
        x for x in links(text, base) if not x.endswith("/annotations")])
    site = build(tree, tmp_path / "site")
    # The class pages are reached only through the index, so they go with it.
    assert site.rows == [{"url": u, "why": "nothing links to it", "from": []}
                         for u in ("/annotation/notice", "/annotation/supplement",
                                   "/annotations")]
    assert not (tmp_path / "site" / "annotations").exists()


def test_a_trimmed_address_forwards_to_its_index(tree, tmp_path):
    site = build(tree, tmp_path / "site", base="/x")
    assert site.rows == []
    for at, to in (("entity", "entities"), ("annotation", "annotations")):
        assert f"url=/x/{to}'" in (tmp_path / "site" / at / "index.html").read_text("utf-8")


def test_a_redirect_is_a_stub_that_keeps_the_fragment(tmp_path):
    from harness.web.build import _stub
    stub = _stub("/x/run/chI#leaf-1-004")
    assert "location.replace" in stub and "url=/x/run/chI#leaf-1-004" in stub


def test_a_chapter_is_written_at_its_name_and_a_reference_forwards_to_it(tree, tmp_path):
    """The page cannot know a chapter's name, so `See Chapter I.` links the number,
    and the build writes a stub there that forwards."""
    (tree / "edition").mkdir(exist_ok=True)
    (tree / "edition" / "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "I", "title": "The Land",
         "page_start": 1, "id": "chI"}]}), encoding="utf-8")
    page(tree, "1-021", '<pb n="1"/><milestone unit="chapter" n="chI" resp="#mz"/>'
         '<p>At <rs ref="place:markova" resp="#mz">Markova</rs>. See Chapter '
         '<ref type="chapter" n="I" resp="#mz">I</ref>.</p>')
    site = build(tree, tmp_path / "site", base="/x")
    assert site.rows == []
    out = tmp_path / "site"
    full = (out / "chapter" / "i" / "the-land" / "index.html").read_text(encoding="utf-8")
    assert "location.replace" not in full and 'id="i-the-land"' in full
    # Nothing else is written for the chapter: no run id, and no number in the
    # printed case.
    stub = (out / "chapter" / "i" / "index.html").read_text(encoding="utf-8")
    assert "url=/x/chapter/i/the-land" in stub
    assert not (out / "run" / "chI").exists() and not (out / "chapter" / "I").exists()


@pytest.mark.parametrize("given,want", [("/", ""), ("", ""), ("/bogoras/", "/bogoras"),
                                        ("bogoras", "/bogoras")])
def test_the_base_is_normalised(given, want):
    assert norm_base(given) == want


@pytest.mark.parametrize("url", ["/x/lexicon/Ke%27let", "/x/lexicon/Ke'let",
                                 "/x/entity/person:x", "/x/run/chXII"])
def test_a_file_name_outside_the_alphabet_is_refused_and_never_written(tmp_path, url):
    """Every address is `addresses.py`'s, so one outside `[a-z0-9._/-]` went around
    it. An encoded name, a colon or a capital could fold into another file's."""
    from harness.web.build import Site, _Fetched, _write
    out = tmp_path / "out"
    out.mkdir()
    site = Site(out=out, base="/x")
    _write(site, url, _Fetched(body=b"<p>x</p>", html=True, ctype="text/html",
                               links=[], redirect=False, refused=""), {})
    assert [r["url"] for r in site.rows] == [url]
    assert "outside [a-z0-9._/-]" in site.rows[0]["why"]
    assert site.files == {} and list(out.iterdir()) == []


def test_a_clean_build_writes_only_safe_names(tree, tmp_path):
    site = build(tree, tmp_path / "site")
    assert site.rows == []
    from harness import addresses
    names = [p.relative_to(tmp_path / "site").as_posix()
             for p in (tmp_path / "site").rglob("*") if p.is_file()]
    assert names and all(addresses.is_safe(p) for p in names), \
        [p for p in names if not addresses.is_safe(p)]


def test_the_title_is_the_books_own_and_a_text_with_no_header_shows_its_folder(tree, tmp_path):
    (tree / "tei" / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        '<title type="main">The Koryak</title><title type="sub">an edition</title>'
        '</titleStmt></fileDesc></teiHeader>', encoding="utf-8")
    build(tree, tmp_path / "a", base="/x")
    html = (tmp_path / "a" / "index.html").read_text(encoding="utf-8")
    assert "<title>The Koryak" in html and "The Chukchee" not in html
    (tree / "tei" / "corpus-header.xml").unlink()
    build(tree, tmp_path / "b", base="/x")
    assert f"<title>{tree.name}" in (tmp_path / "b" / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["text", "ancestor", "store", "foreign"])
def test_a_build_refuses_to_clear_what_it_did_not_write(tree, tmp_path, name):
    (tree / "gt" / "ocr").mkdir(parents=True, exist_ok=True)
    (tmp_path / "foreign").mkdir()
    (tmp_path / "foreign" / "notes.txt").write_text("mine")
    out = {"text": tree, "ancestor": tree.parent, "store": tree / "edition",
           "foreign": tmp_path / "foreign"}[name]
    before = _files(out)
    with pytest.raises(ValueError, match="refusing to clear"):
        build(tree, out)
    assert _files(out) == before


def test_a_build_clears_an_earlier_build(tree, tmp_path):
    out = tmp_path / "site"
    build(tree, out)
    (out / "stale.html").write_text("left over")
    build(tree, out)
    assert not (out / "stale.html").exists()


def test_a_build_writes_the_thumbnails_the_index_asks_for(tree, tmp_path):
    zones = tree / "gt" / "zones"
    zones.mkdir(parents=True, exist_ok=True)
    (zones / "_cover.lst").write_text("chukchi-1-001.xml\n", encoding="utf-8")
    _scan(tree, "1-001")
    site = build(tree, tmp_path / "site", base="/bogoras")
    assert site.rows == []
    assert (tmp_path / "site" / "thumb" / "1-001.jpg").is_file()


def test_every_page_answers_at_its_number_and_its_scan_linked_or_not(tree, tmp_path):
    """And a number two pages have is a page that offers both, though it is a 3xx."""
    from harness import folios
    for ref, n in (("1-001", "vi"), ("1-002", "vi"), ("1-003", "90")):
        (tree / "gt" / "zones").mkdir(parents=True, exist_ok=True)
        with (tree / "gt" / "zones" / "_plate.lst").open("a") as f:
            f.write(f"chukchi-{ref}.png\n")
        folios.record(ref, n, True, tree)
    site = build(tree, tmp_path / "site", base="/bogoras")
    out = tmp_path / "site"
    at = lambda name: (out / name / "index.html").read_text()
    assert "/bogoras/page/90'" in at("folio/90")
    assert "p. 90" in at("page/90") and "p. 90" in at("page/1-003")
    assert "More than one page is page VI" in at("page/vi")
    assert [r for r in site.rows if "/page/" in r["url"] and ".png" not in r["url"]
            and "/thumb/" not in r["url"]] == []
