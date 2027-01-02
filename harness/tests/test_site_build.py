"""`site build`: every published text under one landing page, rebuilt only if stale.

The error to avoid is a false skip, so most of this is what has to count as upstream.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
from conftest import write_project
from test_edition import page
from test_edition_build import _files
from test_edition_exempt import _fig_alto
from test_edition_runs import _scan
from test_entities import entry

from harness import layout
from harness.web import cache, site
from harness.web.build import build
from harness.web.site import OUT_MARK, SITE_MARK, STAMP, build_site, stale, upstream


def _publish(root: Path, value: str | None = "edition") -> None:
    p = root / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec.pop("publish", None)
    if value:
        rec["publish"] = value
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()


def _as_own(path: Path, stem: str) -> Path:
    """The shared helpers spell one book's stem; under any other, a text builds empty."""
    return path.rename(path.with_name(path.name.replace("chukchi-", f"{stem}-", 1)))


def _age(top: Path) -> None:
    """Everything set up so far is an hour old, so a build's mark cannot tie with it."""
    old = time.time() - 3600
    for d, dirs, files in os.walk(top):
        for n in (*dirs, *files):
            os.utime(Path(d) / n, (old, old), follow_symlinks=False)
    os.utime(top, (old, old))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


def make_repo(tmp_path: Path) -> Path:
    """Two published texts in one workspace under a landing page, aged an hour."""
    repo = tmp_path / "repo"
    ws = repo / "ws"
    ws.mkdir(parents=True)
    (ws / "workspace.json").write_text('{"title": "A Series"}', encoding="utf-8")
    for stem, ref in (("one", "1-021"), ("two", "1-022")):
        root = write_project(ws / f"text-{stem}", stem=stem)
        _publish(root)
        _as_own(page(root, ref, f'<pb n="1"/><p>In {stem}.</p>'), stem)
        _scan(root, ref)
        _as_own(root / "scans" / f"chukchi-{ref}.png", stem)
    (repo / "site").mkdir()
    (repo / "site" / "landing.html").write_text("<h1>Above</h1>", encoding="utf-8")
    _age(repo)
    return repo


def _states(rep) -> dict[str, str]:
    return {r["text"]: r["state"] for r in rep.rows}


ONE, TWO = "ws/text-one", "ws/text-two"


def test_both_texts_are_written_and_the_landing_page_links_both(repo, tmp_path):
    rep = build_site(repo, tmp_path / "out", jobs=1)
    assert _states(rep) == {ONE: "built", TWO: "built"}, rep.refused
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert "<h1>Above</h1>" in html and "A Series" in html
    assert 'href="/ws/text-one/"' in html and 'href="/ws/text-two/"' in html
    # The workspace's own address leads to its place on the landing page.
    assert '<section id="ws">' in html
    assert "url=/#ws'" in (tmp_path / "out" / "ws" / "index.html").read_text(encoding="utf-8")
    assert (tmp_path / "out" / ONE / "page" / "1-021" / "index.html").is_file()
    assert (tmp_path / "out" / TWO / "page" / "1-022" / "index.html").is_file()
    assert (tmp_path / "out" / "static" / "css" / "edition.css").is_file()
    assert (tmp_path / "out" / "static" / "css" / "landing.css").is_file()
    # The marks the landing page names, and the icon a text's own pages name.
    assert (tmp_path / "out" / "static" / "site" / "plektron.svg").is_file()
    assert (tmp_path / "out" / "favicon.ico").is_file()
    assert 'src="/static/site/plektron.svg"' in html
    assert '<footer><a href="https://github.com/tornarak/plektron" target="_blank"' in html
    page = (tmp_path / "out" / ONE / "index.html").read_text(encoding="utf-8")
    assert f'href="/{ONE}/static/site/favicon.ico"' in page
    assert (tmp_path / "out" / ONE / "static" / "site" / "favicon.ico").is_file()


def test_a_build_says_how_near_the_hosts_limit_it_is(repo, tmp_path, capsys, monkeypatch):
    from harness.cli import main
    from harness.web import site
    out = tmp_path / "site"
    assert main(["site", "build", str(out), "--jobs", "1", "--root", str(repo)]) == 0
    n = sum(p.is_file() for p in out.rglob("*"))
    assert f"{n:,} files: room for {20_000 - n:,} more" in capsys.readouterr().err
    monkeypatch.setattr(site, "FREE_FILES", 3)
    assert main(["site", "build", str(out), "--jobs", "1", "--root", str(repo)]) == 0
    assert "files: more than the 3 " in capsys.readouterr().err


def test_a_text_links_back_to_the_landing_page_and_a_plain_build_does_not(repo, tmp_path):
    build_site(repo, tmp_path / "out", jobs=1)
    assert "all editions" in (tmp_path / "out" / ONE / "index.html").read_text("utf-8")
    build(repo / "ws" / "text-one", tmp_path / "alone", base="/ws/text-one")
    assert "all editions" not in (tmp_path / "alone" / "index.html").read_text("utf-8")


def test_a_text_that_declares_nothing_is_not_published(repo, tmp_path):
    _publish(repo / "ws" / "text-two", None)
    rep = build_site(repo, tmp_path / "out", jobs=1)
    assert _states(rep) == {ONE: "built", TWO: "unpublished"}
    assert not (tmp_path / "out" / TWO).exists()
    # Its line is on the front page, and nothing there leads to it.
    html = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert "text-two" in html and "In progress" in html
    assert f'href="/{TWO}' not in html and f'src="/{TWO}' not in html



def test_a_second_run_rebuilds_nothing_and_force_rebuilds(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    canary = out / ONE / "canary.txt"
    canary.write_text("this build's folder was not cleared")
    assert _states(build_site(repo, out, jobs=1)) == {ONE: "fresh", TWO: "fresh"}
    assert canary.exists()
    assert _states(build_site(repo, out, force=True, jobs=1)) == {ONE: "built", TWO: "built"}
    assert not canary.exists()


def test_a_store_touched_rebuilds_its_text_and_names_why(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    (repo / "ws" / "text-one" / "project.json").touch()
    rep = build_site(repo, out, jobs=1)
    assert _states(rep) == {ONE: "built", TWO: "fresh"}
    why = next(r["why"] for r in rep.rows if r["text"] == ONE)
    assert why == "project.json is newer"


def test_a_shared_store_touched_rebuilds_every_text(repo, tmp_path):
    out = tmp_path / "out"
    (repo / "ws" / "edition").mkdir()
    shared = repo / "ws" / "edition" / "shared.json"
    shared.write_text("{}")
    _age(repo)
    build_site(repo, out, jobs=1)
    shared.touch()
    assert _states(build_site(repo, out, jobs=1)) == {ONE: "built", TWO: "built"}


def test_a_deleted_file_rebuilds_though_no_surviving_file_changed(repo, tmp_path):
    out = tmp_path / "out"
    gone = repo / "ws" / "text-one" / "edition" / "gone.json"
    gone.parent.mkdir(parents=True, exist_ok=True)
    gone.write_text("{}")
    _age(repo)
    build_site(repo, out, jobs=1)
    gone.unlink()
    rep = build_site(repo, out, jobs=1)
    assert _states(rep)[ONE] == "built"
    assert next(r["why"] for r in rep.rows if r["text"] == ONE) == "edition is newer"


def test_a_tie_with_the_mark_rebuilds(repo, tmp_path):
    """mtimes here are coarse (`cache.py`), so equal says nothing about order."""
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    root = repo / "ws" / "text-one"
    t = (out / ONE / OUT_MARK).stat().st_mtime_ns
    os.utime(root / "project.json", ns=(t, t))
    assert stale(root, out / ONE, "/ws/text-one") == "project.json is newer"


def test_the_code_that_renders_is_upstream(repo):
    paths = set(upstream(repo / "ws" / "text-one"))
    code = layout.repo_root()
    assert code / "harness" / "web" / "build.py" in paths
    assert code / "harness" / "web" / "templates" / "edition" / "base.html" in paths
    assert code / "uv.lock" in paths
    assert not any("__pycache__" in p.parts for p in paths)
    assert code / "harness" / "tests" / "test_site_build.py" not in paths


def test_a_stylesheet_edit_is_copied_over_a_fresh_text_and_rebuilds_nothing(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    canary = out / ONE / "canary.txt"
    canary.write_text("this build's folder was not cleared")
    sheet = out / ONE / "static" / "css" / "edition.css"
    source = sheet.read_text("utf-8")
    sheet.write_text("/* the last build's sheet */")
    assert _states(build_site(repo, out, jobs=1)) == {ONE: "fresh", TWO: "fresh"}
    assert canary.exists()
    assert sheet.read_text("utf-8") == source


def test_a_static_file_gone_from_the_source_rebuilds(repo, tmp_path):
    """A page may still link it, and only a crawl would refuse that."""
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    gone = out / ONE / "static" / "css" / "retired.css"
    gone.write_text("/* since deleted from the source */")
    rep = build_site(repo, out, jobs=1)
    assert _states(rep) == {ONE: "built", TWO: "fresh"}
    assert "retired.css is gone" in next(r["why"] for r in rep.rows if r["text"] == ONE)
    assert not gone.exists()


def test_a_sibling_text_is_not_upstream(repo):
    paths = {p.resolve() for p in upstream(repo / "ws" / "text-one")}
    assert (repo / "ws" / "text-one" / "project.json").resolve() in paths
    assert (repo / "ws" / "text-two" / "project.json").resolve() not in paths



def test_a_refused_build_leaves_no_stamp_and_the_next_run_retries(
        repo, tmp_path, monkeypatch):
    out = tmp_path / "out"
    real = site.build

    def refusing(*a, **k):
        s = real(*a, **k)
        s.rows.append({"url": "/ws/x", "why": "a test's refusal", "from": []})
        return s
    with monkeypatch.context() as m:
        m.setattr(site, "build", refusing)
        rep = build_site(repo, out, jobs=1)
    assert set(_states(rep).values()) == {"refused"} and len(rep.refused) == 2
    assert not (out / ONE / STAMP).exists()
    assert _states(build_site(repo, out, jobs=1)) == {ONE: "built", TWO: "built"}


def test_an_unpublished_text_comes_down_and_a_foreign_folder_stays(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    foreign = out / "ws" / "not-ours"
    foreign.mkdir()
    (foreign / "notes.txt").write_text("mine")
    _publish(repo / "ws" / "text-two", None)
    _age(repo)
    rep = build_site(repo, out, jobs=1)
    assert not (out / TWO).exists()
    assert (foreign / "notes.txt").exists()
    # Keyed by text, and the two rows for it are its removal and its census.
    assert [r["state"] for r in rep.rows if r["text"] == TWO] == ["withdrawn", "unpublished"]


def test_an_out_no_site_build_wrote_is_refused(repo, tmp_path):
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    (foreign / "notes.txt").write_text("mine")
    before = _files(foreign)
    with pytest.raises(ValueError, match="holds no"):
        build_site(repo, foreign, jobs=1)
    assert _files(foreign) == before


def test_an_out_inside_a_text_is_refused(repo):
    with pytest.raises(ValueError, match="which a build reads"):
        build_site(repo, repo / "ws" / "text-one" / "site", jobs=1)


def test_nothing_published_is_refused_rather_than_an_empty_site(repo, tmp_path):
    for t in ("text-one", "text-two"):
        _publish(repo / "ws" / t, None)
    with pytest.raises(ValueError, match="nothing to build"):
        build_site(repo, tmp_path / "out", jobs=1)


def test_a_published_text_in_no_workspace_is_refused(repo, tmp_path):
    (repo / "ws" / "workspace.json").unlink()
    with pytest.raises(ValueError, match="sits in no workspace"):
        build_site(repo, tmp_path / "out", jobs=1)


def test_a_bad_publish_value_is_refused(repo):
    root = repo / "ws" / "text-one"
    rec = json.loads((root / "project.json").read_text("utf-8"))
    (root / "project.json").write_text(json.dumps({**rec, "publish": "yes"}))
    layout._project.cache_clear()
    with pytest.raises(layout.ProjectError, match="`publish` must be"):
        layout.publish(root)


def test_every_store_a_build_reads_is_upstream(repo, tmp_path, monkeypatch):
    """A store outside `upstream` would be a false skip and pass every other test here."""
    root = (repo / "ws" / "text-one").resolve()
    entry(root, "place:markova", review="mz", aliases=[("Markova", True)])
    seen: set[Path] = set()
    real = cache.file_digest

    def spying(path):
        seen.add(Path(path).resolve())
        return real(path)
    monkeypatch.setattr(cache, "file_digest", spying)
    build(root, tmp_path / "out", base="/ws/text-one")
    assert seen, "the build read nothing through the cache: this test has gone blind"
    walked = {p.resolve() for p in upstream(root)}
    assert {p for p in seen if p.exists()} - walked == set()


def test_two_sites_build_in_one_process_through_the_pool(repo, tmp_path):
    rep = build_site(repo, tmp_path / "pooled", jobs=2)
    assert _states(rep) == {ONE: "built", TWO: "built"}, rep.refused
    build_site(repo, tmp_path / "serial", jobs=1)
    assert _files(tmp_path / "pooled") == _files(tmp_path / "serial")


def test_the_licence_text_is_the_headers_own_words_with_its_links(repo, tmp_path):
    (repo / "ws" / "text-one" / "tei").mkdir(exist_ok=True)
    (repo / "ws" / "text-one" / "tei" / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        '<title type="main">The Koryak</title><author><persName>'
        '<forename>Waldemar</forename> <surname>Jochelson</surname></persName></author>'
        '</titleStmt><publicationStmt><availability><licence target="https://x.example/">'
        '<p>Applies to <gi>p</gi> &amp; more.<!-- not for readers --> See '
        '<ref target="https://y.example/">here</ref>.</p></licence>'
        '<p><bibl><title>A Gazetteer</title>, taken from elsewhere.</bibl></p></availability>'
        '</publicationStmt><sourceDesc><biblStruct><monogr><imprint><date>1908</date>'
        '</imprint></monogr></biblStruct></sourceDesc></fileDesc></teiHeader>',
        encoding="utf-8")
    _age(repo)
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert "The Koryak" in html and "Waldemar Jochelson, 1908" in html
    assert 'Applies to p &amp; more. See <a href="https://y.example/">here</a>.' in html
    assert "not for readers" not in html
    # The licences in view, then the sources, whatever order the header states them in.
    at = html.index('<section id="sources"')
    assert at < html.index("Applies to p") < html.index("A Gazetteer")


def test_the_marks_are_where_the_upload_rule_expects_them(repo, tmp_path):
    """`.assetsignore` leaves `.edition-*` behind, so every mark has to match it."""
    build_site(repo, tmp_path / "out", jobs=1)
    marks = {p.name for p in (tmp_path / "out").rglob(".*") if p.is_file()}
    assert marks == {SITE_MARK, OUT_MARK, STAMP, ".assetsignore"}
    assert all(m.startswith(".edition-") for m in marks - {".assetsignore"})
    assert (tmp_path / "out" / ".assetsignore").read_text(encoding="utf-8") == site.ASSETS_IGNORE
    assert ".edition-*" in site.ASSETS_IGNORE.splitlines()


def test_the_site_has_a_not_found_page_at_its_root(repo, tmp_path):
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    html = (out / "404.html").read_text(encoding="utf-8")
    assert "Not found" in html and "href=\"/\"" in html
    for sheet in ("edition.css", "landing.css"):
        assert f"/static/css/{sheet}" in html and (out / "static" / "css" / sheet).is_file()


def _declare_image(root: Path, stem: str, *, crop: bool = True) -> None:
    from PIL import Image
    p = root / layout.PROJECT_JSON
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["image"] = {"image": f"fig:{stem}-1-021/001", "image-caption": "A plate."}
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()
    _fig_alto(root, "1-021", [("fig_1-021_001", "GraphicZone", 0, 0, 1000, 500)])
    _as_own(root / "gt" / "fig" / "chukchi-1-021.xml", stem)
    if crop:
        out = root / "scans" / "fig-crops" / f"{stem}-1-021-001.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (1000, 500), 200).save(out)


def test_a_declared_image_stands_on_the_landing_page_and_links_to_its_text(repo, tmp_path):
    _declare_image(repo / ONE, "one")
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert f'src="/{ONE}/cover-640.jpg"' in html and 'alt="A plate."' in html
    # Served by the text itself, which its own index heads with the same picture.
    assert (tmp_path / "out" / ONE / "cover-640.jpg").is_file()
    assert (tmp_path / "out" / ONE / "cover-1200.jpg").is_file()
    index = (tmp_path / "out" / ONE / "index.html").read_text(encoding="utf-8")
    assert f"<img src='/{ONE}/cover-640.jpg'" in index and "<figcaption>A plate." in index
    # And nothing for the text that declares none.
    assert f"/{TWO}/cover-" not in html
    assert not (tmp_path / "out" / TWO / "cover-640.jpg").exists()
    assert "index-cover" not in (tmp_path / "out" / TWO / "index.html").read_text("utf-8")


def test_a_whole_leaf_can_stand_for_a_text_with_no_pictures(repo, tmp_path):
    """The 1900 *Materials* has no figures; its printed wrapper stands for it."""
    from PIL import Image
    p = repo / ONE / layout.PROJECT_JSON
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["image"] = {"image": "leaf:one-1-021", "image-caption": "The wrapper."}
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()
    scans = repo / ONE / "scans"
    scans.mkdir(exist_ok=True)
    Image.new("L", (800, 1200), 200).save(scans / "one-1-021.png")
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert f'src="/{ONE}/cover-640.jpg"' in html and 'alt="The wrapper."' in html
    assert (tmp_path / "out" / ONE / "cover-1200.jpg").is_file()


def test_a_picture_from_outside_the_book_is_kept_in_its_tree(repo, tmp_path):
    """A `file` with the `source` it came from: the 1900 *Materials*' AMNH photograph."""
    from PIL import Image
    p = repo / ONE / layout.PROJECT_JSON
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["image"] = {"image": "file:edition/cover.jpg", "image-source": "https://example.org/a",
                    "image-caption": "A photograph."}
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()
    (repo / ONE / "edition").mkdir(exist_ok=True)
    Image.new("RGB", (900, 600), (120, 100, 80)).save(repo / ONE / "edition" / "cover.jpg")
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text(encoding="utf-8")
    assert f'src="/{ONE}/cover-640.jpg"' in html and 'alt="A photograph."' in html


def test_a_cover_comes_down_with_its_declaration(repo, tmp_path):
    _declare_image(repo / ONE, "one")
    build_site(repo, tmp_path / "out", jobs=1)
    p = repo / ONE / layout.PROJECT_JSON
    rec = json.loads(p.read_text(encoding="utf-8"))
    del rec["image"]
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()
    build_site(repo, tmp_path / "out", jobs=1)
    assert not (tmp_path / "out" / ONE / "cover-640.jpg").exists()
    assert "cover-" not in (tmp_path / "out" / "index.html").read_text("utf-8")


def test_a_declared_image_with_no_crop_refuses_before_anything_builds(repo, tmp_path):
    _declare_image(repo / ONE, "one", crop=False)
    with pytest.raises(ValueError, match="views build fig-crops"):
        build_site(repo, tmp_path / "out", jobs=1)
    assert not (tmp_path / "out" / ONE).exists()


@pytest.mark.parametrize("image", [
    "fig:one-1-021/001", {"image": "fig:1-021/001"}, {"image": "fig:one-1-021"},
    {"image": "leaf:one-1-021"}, {"image": "none"}, {"image-caption": "x"},
    {"image": "fig:one-1-021/001", "turn": 90},
    {"image": "fig:one-1-021/001", "image-source": "https://example.org/a"},
    {"image": "file:edition/cover.jpg", "image-caption": "x"},
    {"image": "file:../cover.jpg", "image-source": "https://a.example/", "image-caption": "x"},
    {"image": "file:c.jpg", "image-source": "javascript:x", "image-caption": "x"}])
def test_a_malformed_image_is_a_manifest_error(repo, image):
    p = repo / ONE / layout.PROJECT_JSON
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["image"] = image
    p.write_text(json.dumps(rec), encoding="utf-8")
    layout._project.cache_clear()
    with pytest.raises(layout.ProjectError, match="image"):
        layout.image(repo / ONE)
    layout._project.cache_clear()


def test_the_header_says_which_licence_words_are_bold(tmp_path):
    from lxml import etree

    from harness.ns import TEI_NS
    from harness.web.stores import _header_html
    el = etree.fromstring(f'<p xmlns="{TEI_NS}">Licensed <hi rend="bold"><ref target="u">'
                          'CC BY</ref></hi>, <hi>not this</hi>.</p>')
    assert _header_html(el) == 'Licensed <strong><a href="u">CC BY</a></strong>, not this.'
    # A source is named by its `<title>`, which is bold wherever one is cited.
    el = etree.fromstring(f'<p xmlns="{TEI_NS}"><bibl><title>GeoNames</title>, a gazetteer.'
                          '</bibl></p>')
    assert _header_html(el) == '<strong>GeoNames</strong>, a gazetteer.'


def test_the_index_is_headed_by_the_books_title(repo, tmp_path):
    root = repo / ONE
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei" / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        '<title type="main">A Book</title><author><persName><surname>Writer</surname>'
        '</persName></author></titleStmt></fileDesc></teiHeader>', encoding="utf-8")
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / ONE / "index.html").read_text(encoding="utf-8")
    assert "<h1>A Book</h1>" in html and "<p>Writer</p>" in html


def test_a_figure_whose_crop_is_upright_is_not_turned_again(repo, tmp_path):
    """The crop is cut upright (`figures.turns`), and a record that turned it too laid the
    *Chukchee*'s cover and twelve chapters' pictures on their sides (2026-12-28)."""
    from PIL import Image
    _declare_image(repo / ONE, "one")
    build_site(repo, tmp_path / "out", jobs=1)
    with Image.open(tmp_path / "out" / ONE / "cover-640.jpg") as im:
        assert im.size == (640, 320)




def test_what_the_edition_keeps_for_itself_makes_nothing_stale(tmp_path):
    """`mz/words.json` is made of the stores and written by whoever reads the edition."""
    from harness.web.site import upstream
    for name in ("mz/words.json", "mz/ocr/a.xml", "edition/toc.json"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}")
    seen = {p.relative_to(tmp_path).as_posix() for p in upstream(tmp_path)
            if p.is_relative_to(tmp_path)}
    assert {"mz/ocr/a.xml", "edition/toc.json"} <= seen
    assert not {"mz", "mz/words.json"} & seen


def _in_series(root: Path, volume: int, part: int = 0) -> None:
    """A header that says which volume of `A Series` the text is."""
    (root / "tei").mkdir(exist_ok=True)
    scope = f'<biblScope unit="part" n="{part}">Part</biblScope>' if part else ""
    (root / "tei" / "corpus-header.xml").write_text(
        f'<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        f'<title type="main">{root.name}</title></titleStmt><sourceDesc><biblStruct>'
        f'<series><title level="s">A Series</title><biblScope unit="volume" n="{volume}">V'
        f'</biblScope>{scope}</series></biblStruct></sourceDesc></fileDesc></teiHeader>',
        encoding="utf-8")


def _rows(repo: Path, *names: str) -> list[tuple[str, list[str], list[str]]]:
    from lxml import html as LH

    from harness.web.site import landing_html
    tree = LH.fromstring(landing_html(repo, [repo / n for n in names]))
    at = lambda el, cls: [a.get("href") for a in el.xpath(
        f'.//div[@class="{cls}"]//a[@class="text-title"]')]
    return [(" ".join("".join(li.xpath('.//div[@class="text-vol"]//text()')).split()),
             at(li, "text"), at(li, "text text-under")) for li in tree.xpath("//ol/li")]


def _said(repo: Path, where: str, *names: str) -> list[str]:
    from lxml import html as LH

    from harness.web.site import landing_html
    tree = LH.fromstring(landing_html(repo, [repo / n for n in names]))
    return [" ".join(el.text_content().split()) for el in tree.xpath(where)]


def _workspace(repo: Path, **more) -> None:
    (repo / "ws" / "workspace.json").write_text(json.dumps({"title": "W"} | more),
                                                encoding="utf-8")


SERIES = {"title": "A Series", "volumes": 3}


def test_a_series_stands_in_its_order_with_its_gaps(repo):
    _in_series(repo / ONE, 2, 3)
    _in_series(repo / TWO, 1)
    _workspace(repo, series=SERIES)
    assert _rows(repo, ONE, TWO) == [
        ("Volume I", [f"/{TWO}/"], []),
        ("Volume II Part III", [f"/{ONE}/"], [])]
    assert _said(repo, '//p[@class="blank"]', ONE, TWO) == [
        "TBD: volumes II (Part I), II (Part II), III"]


def test_the_public_books_come_first_and_the_others_short_beneath(repo):
    _in_series(repo / ONE, 1)
    _in_series(repo / TWO, 2)
    _workspace(repo, series=SERIES)
    _publish(repo / ONE, None)
    assert _rows(repo, ONE, TWO) == [("Volume II", [f"/{TWO}/"], [])]
    going = _said(repo, '//ul[@class="going"]/li', ONE, TWO)
    assert len(going) == 1 and "text-one" in going[0] and "Volume I" in going[0]
    assert _said(repo, '//p[@class="blank"]', ONE, TWO) == ["TBD: volume III"]


def test_a_public_book_set_under_one_that_is_not_stands_by_itself(repo):
    _in_series(repo / ONE, 1)
    _workspace(repo, series=SERIES | {"volumes": 1}, under={"two": "one"})
    _publish(repo / ONE, None)
    assert _rows(repo, ONE, TWO) == [("", [f"/{TWO}/"], [])]
    assert len(_said(repo, '//ul[@class="going"]/li', ONE, TWO)) == 1


def test_a_text_of_no_volume_stands_small_under_another(repo):
    _in_series(repo / ONE, 1)
    _declare_image(repo / TWO, "two")
    _workspace(repo, series=SERIES | {"volumes": 1}, under={"two": "one"})
    assert _rows(repo, ONE, TWO) == [("Volume I", [f"/{ONE}/"], [f"/{TWO}/"])]
    from harness.web.site import landing_html
    html = landing_html(repo, [repo / ONE, repo / TWO])
    assert 'alt="A plate." title="A plate."' in html and "<figcaption>" not in html
    # Where the one it goes under is not on the page, it comes after the series.
    assert _rows(repo, TWO) == [("", [f"/{TWO}/"], [])]


def test_a_text_set_under_one_that_is_not_there_is_refused(repo):
    _workspace(repo, under={"two": "three"})
    with pytest.raises(ValueError, match="`under` names three"):
        _rows(repo, ONE, TWO)


def _header(root: Path, title: str, *paragraphs: str, licence: str = "Free.") -> None:
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei" / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        f'<title type="main">{title}</title></titleStmt><publicationStmt><availability>'
        f'<licence target="https://x.example/"><p>{licence}</p></licence>'
        + "".join(f"<p>{p}</p>" for p in paragraphs)
        + "</availability></publicationStmt></fileDesc></teiHeader>", encoding="utf-8")


SCANS = '<bibl type="scans"><title>{}</title> was read from a library.</bibl>'
GAZETTEER = "<bibl><title>A Gazetteer</title>: places.</bibl>"


def test_a_source_two_books_share_is_said_once_and_one_they_word_apart_twice(repo, tmp_path):
    _header(repo / ONE, "First", SCANS.format("First"), "The maps come from these.", GAZETTEER,
            "<bibl><title>An Atlas</title>: shapes.</bibl>")
    _header(repo / TWO, "Second", SCANS.format("Second"), GAZETTEER,
            "<bibl><title>An Atlas</title>: coasts.</bibl>", licence="Free, with credit.")
    _age(repo)
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert html.count("A Gazetteer") == 1 and html.count("An Atlas") == 2
    assert html.count("was read from a library") == 2
    assert "The maps come from these" not in html       # the section has words of its own
    assert "Free." in html and "Free, with credit." in html


def test_a_book_not_public_adds_no_source_and_a_contents_page_links_to_them(repo, tmp_path):
    _header(repo / ONE, "First", GAZETTEER)
    _header(repo / TWO, "Second", SCANS.format("Second"), licence="Its own.")
    _publish(repo / TWO, None)
    _age(repo)
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert "Second" in html and "was read from" not in html and "Its own." not in html
    index = tmp_path / "out" / ONE / "index.html"
    assert "href='/#sources'" in index.read_text("utf-8")
    build(repo / ONE, tmp_path / "alone", base=f"/{ONE}")
    assert "#sources" not in (tmp_path / "alone" / "index.html").read_text("utf-8")


def test_a_book_not_public_shows_its_cover_from_the_front_pages_own_folder(repo, tmp_path):
    _declare_image(repo / TWO, "two")
    _publish(repo / TWO, None)
    out = tmp_path / "out"
    build_site(repo, out, jobs=1)
    html = (out / "index.html").read_text("utf-8")
    assert 'src="/static/covers/two-640.jpg"' in html and "A plate." in html
    assert (out / "static" / "covers" / "two-640.jpg").is_file()
    assert f"/{TWO}/" not in html                       # the credit would lead there
    # One with no crop is shown without, and stops nothing.
    (repo / TWO / "scans" / "fig-crops" / "two-1-021-001.png").unlink()
    build_site(repo, out, jobs=1)
    assert "covers/two" not in (out / "index.html").read_text("utf-8")
    assert not (out / "static" / "covers").exists()


def test_the_front_page_has_each_books_stages(repo, tmp_path):
    _publish(repo / TWO, None)
    build_site(repo, tmp_path / "out", jobs=1)
    html = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert html.count('class="label">transcribe<') == 2 and "scanned" not in html
    assert 'class="said">1 page not done<' in html      # the whole bar, so no count before it
    assert html.count('class="label">proofread<span class="visually-hidden"> N/A<') == 2


def test_a_page_with_nothing_counted_yet_says_so(repo):
    from harness.web.site import landing_html
    html = landing_html(repo, [repo / ONE])
    assert "Counting" in html and "transcribed" not in html
