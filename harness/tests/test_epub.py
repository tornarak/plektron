"""The EPUB file: what is in it, the gate, the command (`harness/epub/package.py`,
`harness/epub/make.py`)."""
from __future__ import annotations

import ast
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path

import pytest
from lxml import etree
from PIL import Image

from harness import addresses, tei_book
from harness.epub import cover, make, package
from harness.ns import TEI_NS
from harness.tests import test_epub_back as back
from harness.tests.test_epub_xhtml import _all, _said
from harness.tests.test_epub_xhtml import _page as xhtml_page
from harness.tests.test_tei_book import annotated, listed, native, small  # noqa: F401
from harness.tests.test_tei_english import FORM, russian  # noqa: F401

WHEN = "2026-12-27T10:00:00Z"
HEADER = f"""<teiHeader xmlns="{TEI_NS}"><fileDesc><titleStmt>
<title type="main">The Chukchee</title><title type="sub">an annotated digital edition</title>
<author><persName><forename>Waldemar</forename> <surname>Bogoras</surname></persName></author>
</titleStmt><publicationStmt><authority>Plectrum Press</authority>
<ptr target="https://plectrum.example/"/><availability>
<licence target="https://creativecommons.org/publicdomain/zero/1.0/"><p><hi rend="bold">CC0 1.0
Universal</hi>. The contents of <gi>p</gi>.</p></licence></availability></publicationStmt>
<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"""
PLATE = ('<figure type="plate" n="I" xml:id="plate-I"><figure xml:id="fig-1-045-001">'
         '<figDesc>Fig. 1. A camp.</figDesc>'
         '<graphic url="https://x.example/fig/1-045/001.png"/></figure></figure>')


def _book(chapter: str = "<p>He came.</p>"):
    doc = back._doc(chapter + f'<pb n="17" xml:id="leaf-1-045"/>{PLATE}')
    doc.insert(0, etree.fromstring(HEADER))
    text = doc.find(f"{{{TEI_NS}}}text")
    text.find(f"{{{TEI_NS}}}front").append(etree.fromstring(
        f'<div xmlns="{TEI_NS}" type="contents" xml:id="contents"><head>Contents</head><list>'
        '<item><ref target="#chI">I. Of names</ref><list><item><ref target="#chI.1">Of the people'
        "</ref></item></list></item></list></div>"))
    return doc


SECTION = '<div type="section" xml:id="chI.1"><p><label>PEOPLE.</label> They.</p></div>'


@pytest.fixture
def picture(tmp_path: Path) -> Path:
    path = tmp_path / "crop.png"
    Image.new("L", (3000, 1500), 200).save(path)
    return path


def _build(path: Path | None, doc=None, **kw) -> zipfile.ZipFile:
    data = package.build(doc if doc is not None else _book(SECTION), lambda url: path,
                         address="https://plectrum.example/a/b", modified=WHEN,
                         cover=kw.get("cover"))
    return zipfile.ZipFile(io.BytesIO(data))


def _xml(z: zipfile.ZipFile, name: str):
    return etree.fromstring(z.read(f"epub/{name}"))


def test_the_mimetype_is_first_and_stored(picture):
    first = _build(picture).infolist()[0]
    assert (first.filename, first.compress_type) == ("mimetype", zipfile.ZIP_STORED)


def test_two_builds_are_the_same_bytes(picture):
    one, two = (package.build(_book(SECTION), lambda url: picture, modified=WHEN, cover=None,
                              address="https://plectrum.example/a/b") for _ in range(2))
    assert one == two


def test_the_document_given_is_left_as_it_was(picture):
    """The site keeps one joined book and hands it to both downloads."""
    doc = _book(SECTION)
    was = etree.tostring(doc)
    _build(picture, doc)
    assert etree.tostring(doc) == was


def test_every_name_inside_is_safe(picture):
    names = _build(picture).namelist()
    assert [n for n in names if not addresses.is_safe(n)] == ["META-INF/container.xml"]
    assert len(set(names)) == len(names)


def test_the_contents_nest_and_the_page_list_has_every_printed_number(picture):
    nav = _xml(_build(picture), "nav.xhtml")
    toc, = _all(nav, "//h:nav[@epub:type='toc']")
    assert toc.get("role") == "doc-toc"
    # The chapter by the Contents' name for it, where its own heading has another.
    assert [_said(a) for a in _all(toc, "./h:ol/h:li/h:a")][:4] == [
        "Title page", "Contents", "I. Of names", "Notices and supplements"]
    assert [a.get("href") for a in _all(toc, "./h:ol/h:li[3]/h:ol/h:li/h:a")] == [
        "ch-i.xhtml#chI.1"]
    assert [_said(a) for a in _all(nav, "//h:nav[@epub:type='page-list']//h:a")] == ["16", "17"]


def test_the_title_page_and_the_colophon_say_whose_it_is(picture):
    z = _build(picture)
    title = _said(_xml(z, "title.xhtml"))
    assert "The Chukchee" in title and "Waldemar Bogoras" in title and "Plectrum" in title
    end = _said(_xml(z, "colophon.xhtml"))
    assert "as it stood on 27 December 2026" in end and "TEI" not in end
    assert "CC0 1.0 Universal" in end and "Charis SIL" in end and "SIL Open Font License" in end
    opf = _xml(z, "package.opf")
    dc = lambda n: opf.findtext(f".//{{http://purl.org/dc/elements/1.1/}}{n}")
    assert (dc("creator"), dc("publisher"), dc("language")) == (
        "Waldemar Bogoras", "Plectrum Press", "en")
    assert WHEN in opf.xpath("//*[@property='dcterms:modified']/text()")


def test_a_picture_is_a_jpeg_no_side_over_1200(picture):
    data = _build(picture).read("epub/img/fig-1-045-001.jpg")
    with Image.open(io.BytesIO(data)) as im:
        assert (im.format, im.size) == ("JPEG", (1200, 600))


def test_a_picture_that_is_not_there_is_refused_by_name(tmp_path):
    for path in (None, tmp_path / "gone.png"):
        with pytest.raises(ValueError, match=r"fig/1-045/001\.png"):
            _build(path)


def test_what_a_library_shows_of_the_file(picture):
    """Calibre sets a subtitle in the title, and shows no date, series or blurb it is not given."""
    doc = _book(SECTION)
    doc.find("{*}teiHeader").append(etree.fromstring(
        f'<profileDesc xmlns="{TEI_NS}"><abstract><p>Of the people.</p><p>With maps.</p></abstract>'
        '<textClass><keywords><term>Siberia</term><term>Shamanism</term></keywords></textClass>'
        '</profileDesc>'))
    opf = _xml(_build(picture, doc), "package.opf")
    said = lambda name: [e.text for e in opf.iter(f"{{*}}{name}")]
    assert said("description") == ["Of the people.\n\nWith maps."]
    assert said("subject") == ["Siberia", "Shamanism"] and said("date") == [WHEN[:10]]
    kinds = {e.get("refines"): e.text for e in opf.iter("{*}meta")
             if e.get("property") == "title-type"}
    assert kinds == {"#title": "main", "#edition": "edition"}


@pytest.mark.parametrize(("text", "title"), [
    ("en", "Materials (Translated)"), ("ru", "Матеріалы (Annotated)"),
    ("ru-en", "Materials, Russian and English (Translated)")])
def test_each_of_three_files_has_a_title_of_its_own(text, title):
    book = {"names": ["Матеріалы", "Materials"], "langs": ["ru", "en"][: 1 + ("-" in text)],
            "short": "Materials", "printed": "Матеріалы"}
    assert package.filed_as(book, text) == title


def test_a_cover_is_declared_and_is_on_no_page(picture):
    """Kindle shows the declared one, and a page of it is a second."""
    z = _build(picture, cover=package.jpeg(picture))
    with Image.open(io.BytesIO(z.read("epub/img/cover.jpg"))) as im:
        assert im.size == (1200, 600)
    opf = _xml(z, "package.opf")
    assert opf.xpath("//*[@properties='cover-image']/@href") == ["img/cover.jpg"]
    assert opf.xpath("//*[local-name()='itemref']/@idref")[0] == "title.xhtml"
    assert "epub/cover.xhtml" not in z.namelist()
    assert b"cover" not in z.read("epub/nav.xhtml")


def test_a_cover_is_the_size_a_shop_asks_for(tmp_path):
    assert _covered(tmp_path, (230, 40)).size == (1600, 2560)


def _covered(tmp_path: Path, shades: tuple[int, int], crop=None, drawing=False,
             **said) -> Image.Image:
    """The cover round a picture of one shade over another."""
    im = Image.new("L", (400, 300), shades[1])
    im.paste(shades[0], (0, 0, 400, 150))
    im.save(tmp_path / "p.png")
    book = {"names": ["The Chukchee"], "langs": ["en"], "tongue": "en", "sub": "an edition",
            "author": "Waldemar Bogoras", "series": ""} | said
    return Image.open(io.BytesIO(cover.draw(make.compiler(), book, tmp_path / "p.png", crop, drawing)))


def test_a_covers_ground_is_paper_under_a_pale_sky_and_ink_under_a_dark_one(tmp_path):
    pale, dark = (_covered(tmp_path, s).convert("L") for s in ((230, 40), (20, 220)))
    assert pale.size == dark.size == (1600, 2560)
    assert pale.getpixel((5, 5)) > 200 > 50 > dark.getpixel((5, 5))
    # The title stands on the ground, and the picture runs to the foot.
    assert min(pale.crop((126, 137, 1474, 800)).tobytes()) < 60
    assert pale.getpixel((800, 2550)) < 60 < 200 < dark.getpixel((800, 2550))


def test_a_line_drawing_stands_on_the_covers_own_paper(tmp_path):
    """The grain of the sheet it was printed on made a grey band, and the fade took the signs
    at its head (the editor, 2027-01-01)."""
    top = lambda **k: _covered(tmp_path, (225, 235), **k).convert("L").crop((0, 1400, 1600, 2560))
    assert min(top(drawing=True).tobytes()) > 220 and len(set(top(drawing=True).tobytes())) <= 3


def test_a_series_that_is_the_title_is_not_said_twice(tmp_path):
    plain = _covered(tmp_path, (230, 40)).tobytes()
    assert _covered(tmp_path, (230, 40), series="The Chukchee").tobytes() == plain
    assert _covered(tmp_path, (230, 40), series="A series").tobytes() != plain


def test_several_authors_stand_a_line_each(tmp_path):
    def lines(author: str) -> int:
        im = _covered(tmp_path, (230, 40), author=author, sub="").convert("L")
        inked = [min(im.crop((0, y, 1600, y + 1)).tobytes()) < 100 for y in range(1143)]
        return sum(b and not a for a, b in zip(inked, inked[1:], strict=False))
    assert lines("HE, HE, HE, HE") == lines("HE") + 3


def test_a_covers_paper_and_ink_are_the_reading_views():
    css = (Path(cover.__file__).parents[1] / "web/static/css/edition.css").read_text()
    light = css[:css.index("prefers-color-scheme: dark")]
    assert f"--bg:{cover.PAPER}; --fg:{cover.INK};" in light


def test_a_long_title_and_its_english_stay_above_the_picture(tmp_path):
    long = "Матеріалы по изученію чукотскаго языка и фольклора, собранные въ Колымскомъ округѣ"
    im = _covered(tmp_path, (230, 40), names=[long, "Chukchee Materials"], tongue="ru",
                  langs=["ru", "en"], series="A series").convert("L")
    assert min(im.crop((0, 1029, 1600, 1143)).tobytes()) > 200      # clear under the words
    assert min(im.crop((1486, 0, 1600, 1143)).tobytes()) > 200     # and at their right


def test_a_cover_has_a_title_for_each_language_of_the_file(tmp_path):
    """The English file's title page gives the printed title too, and its cover does not."""
    shown = lambda *names, langs: _covered(tmp_path, (230, 40), names=list(names),
                                           langs=langs, tongue="ru").tobytes()
    english = shown("Chukchee Materials", langs=["en"])
    assert shown("Chukchee Materials", "Матеріалы", langs=["en"]) == english
    assert shown("Матеріалы", "Chukchee Materials", langs=["ru", "en"]) != shown(
        "Матеріалы", langs=["ru"])


def test_a_cover_whose_typeface_is_not_there_is_refused(tmp_path, monkeypatch):
    here = tmp_path / "epub"
    here.mkdir()
    (here / "cover.typ").write_text((cover._HERE / "cover.typ").read_text())
    monkeypatch.setattr(cover, "_HERE", here)
    with pytest.raises(ValueError, match="unknown font family"):
        _covered(tmp_path, (230, 40))


def test_a_crop_outside_the_picture_is_refused(tmp_path):
    _covered(tmp_path, (230, 40), crop=[0, 0, 400, 300])
    with pytest.raises(ValueError, match="not inside the picture"):
        _covered(tmp_path, (230, 40), crop=[0, 0, 401, 300])


def test_the_colophon_says_what_a_museums_number_is_where_a_caption_has_one(picture):
    said = lambda z: _said(_xml(z, "colophon.xhtml"))
    assert "Museum of Natural History’s" not in said(_build(picture))
    sled = '<p>a <num resp="#llm">70/?957</num> b</p>'
    z = _build(picture, _book(SECTION + sled))
    assert "a question mark is a digit they could not make out" in said(z)
    assert "a 70/?957 b" in _said(_xml(z, "ch-i.xhtml"))


def test_only_what_is_used_is_in_the_manifest(picture):
    z = _build(picture)
    opf = _xml(z, "package.opf")
    named = {f"epub/{h}" for h in opf.xpath("//*[local-name()='item']/@href")}
    assert named == set(z.namelist()) - {"mimetype", "META-INF/container.xml",
                                         "epub/package.opf"}
    text = b"".join(z.read(n) for n in z.namelist() if n.endswith((".xhtml", ".css")))
    unused = {n for n in named if n.endswith((".jpg", ".ttf", ".css"))
              and n.removeprefix("epub/").encode() not in text}
    assert unused == set()


def test_an_annotations_picture_is_found_where_the_workspace_keeps_it(annotated):  # noqa: F811
    """`…/annotation/notice/one/image-1920.jpg` is the store's own file, not a crop."""
    p = annotated / "edition" / "annotations" / "notice" / "one.md"
    p.write_text(p.read_text().replace(
        "- status: approved\n", "- status: approved\n- image: file:edition/images/a.jpg\n"
        "- image-source: https://x.example/a\n- image-caption: A camp\n", 1))
    (annotated / "edition" / "images").mkdir()
    Image.new("RGB", (40, 30)).save(annotated / "edition" / "images" / "a.jpg")
    find = make.pictures(annotated)
    assert find("https://x.example/a/annotation/notice/one/image-1920.jpg") == (
        annotated / "edition" / "images" / "a.jpg")
    assert find("https://x.example/a/annotation/notice/two/image-1920.jpg") is None


def test_an_entrys_picture_is_the_copy_kept_of_it_or_the_workspaces_own(annotated):  # noqa: F811
    from harness import pictures
    from harness.tests.test_pictures import _ledger, _row
    from harness.tests.test_tei_book import _entity, _fields
    _ledger(annotated, {"Q1": "A.jpg"}, {"A.jpg": _row(sha1="ab12")})
    _entity(annotated, "place:b", "B")
    _fields(annotated, "place:b", "- image: file:edition/images/b.jpg\n"
            "- image-source: https://a.example/p\n- image-caption: B.\n")
    find = make.pictures(annotated)
    assert find("https://x.example/a/entity/place/b/image-1920.jpg") == (
        annotated / "edition" / "images" / "b.jpg")
    with pytest.raises(ValueError, match="entity_images.py --keep"):
        find(pictures.full_url("A.jpg"))
    kept = annotated / "cache" / "commons" / "ab12"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"jpeg")
    assert find(pictures.full_url("A.jpg")) == kept


def test_a_leafs_picture_is_the_editors_leaf_and_an_inset_is_cut_from_it(tmp_path, monkeypatch):
    from harness import edition_ui
    leaf = tmp_path / "leaf.png"
    im = Image.new("RGB", (400, 300), "white")
    im.paste("red", (100, 50, 160, 90))
    im.save(leaf)
    monkeypatch.setattr(edition_ui, "leaf_source", lambda ref, root: (
        (leaf, "ed") if ref == "1-361" else (None, "scan")))
    find = make.pictures(tmp_path)
    assert find("https://x.example/a/edition/leaf/1-361.png") == leaf
    assert find("https://x.example/a/edition/leaf/1-007.png") is None
    cut = find("https://x.example/a/edition/leaf/1-361.png#xywh=100,50,60,40")
    with Image.open(io.BytesIO(cut)) as got:
        assert got.size == (60, 40) and got.convert("RGB").getextrema() == ((255, 255), (0, 0), (0, 0))


def test_a_leafs_picture_is_kept_large_enough_to_read(picture):
    """A map's names are lost at the size that does for a photograph."""
    doc = _book(SECTION)
    url = "https://x.example/a/edition/leaf/1-361.png"
    for u in (url, url + "#xywh=1,2,3,4"):
        doc.find(f".//{{{TEI_NS}}}body").append(etree.fromstring(
            f'<div xmlns="{TEI_NS}" type="section" xml:id="m{len(u)}"><head>Map</head>'
            f'<figure><graphic url="{u}"/></figure></div>'))
    book = _build(picture, doc)
    sizes = {n: Image.open(io.BytesIO(book.read(n))).size for n in book.namelist() if "leaf-1-361" in n}
    assert sizes == {"epub/img/edition-leaf-1-361.jpg": (2400, 1200),
                     "epub/img/edition-leaf-1-361-1-2-3-4.jpg": (2400, 1200)}


def test_a_map_is_painted_and_where_it_cannot_be_the_reason_is_given(
        annotated, monkeypatch):  # noqa: F811
    from harness.web import mapshots, stores
    monkeypatch.setattr(stores, "mapshots", lambda _root: {"place:b": b"png"})
    find = make.pictures(annotated)
    assert find("https://x.example/a/map/place/b.png") == b"png"
    assert find("https://x.example/a/map/place/c.png") is None

    def missing(_root):
        raise mapshots.Unavailable("no Node")
    monkeypatch.setattr(stores, "mapshots", missing)
    with pytest.raises(ValueError, match="no Node"):
        make.pictures(annotated)("https://x.example/a/map/place/b.png")


def test_an_entrys_picture_is_kept_smaller_than_the_books():
    part = lambda kind, url: package.Part(f"{kind}.xhtml", "", etree.fromstring(
        f'<div xmlns="{TEI_NS}"><graphic url="{url}"/></div>'), kind)
    buf = io.BytesIO()
    Image.new("L", (2000, 1000)).save(buf, "PNG")
    got = package._pictures([part("chapter", "https://x.example/fig/1-045/001.png"),
                             part("entities", "https://x.example/map/place/b.png")],
                            lambda url: buf.getvalue())
    assert [Image.open(io.BytesIO(d)).width for d in got.values()] == [1200, 640]


def test_a_long_foreign_title_makes_a_short_file_name_and_keeps_two_apart():
    from harness.epub.xhtml import picture_name
    from harness.pictures import full_url
    one, two = (picture_name(full_url("Рисунок_с_видом_на_Зашиверск_" + end))
                for end in ("XVIII_века.jpg", "XVII_века.jpg"))
    assert one != two and max(map(len, (one, two))) < 100
    assert re.fullmatch(r"[a-z0-9._/-]+", one)


def test_the_book_is_joined_again_when_a_picture_or_a_shape_changes(annotated):  # noqa: F811
    from harness.tests.test_pictures import _ledger, _row
    from harness.web import stores
    was = stores._joined_key(annotated)
    _ledger(annotated, {}, {"A.jpg": _row()})
    now = stores._joined_key(annotated)
    shape = annotated / "edition" / "geo" / "x.json"
    shape.parent.mkdir(parents=True, exist_ok=True)
    shape.write_text("{}")
    assert len({was, now, stores._joined_key(annotated)}) == 3


def test_what_shows_through_a_picture_is_white():
    buf = io.BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(buf, "PNG")
    with Image.open(io.BytesIO(package.jpeg(buf.getvalue()))) as im:
        assert min(im.convert("L").getdata()) > 250


def test_a_link_has_the_sites_colour_for_what_it_leads_to():
    """`epub.css` restates the site's light theme, having no variables to share."""
    from harness.entities import ENTITY_CLASSES
    from harness.web import STATIC
    site = (STATIC / "css" / "edition.css").read_text(encoding="utf-8")
    light = site[:site.index("prefers-color-scheme")]
    token = lambda name: re.search(rf"--{name}:\s*(#\w+)", light)[1]
    ours = (Path(package.__file__).parent / "epub.css").read_text(encoding="utf-8")
    colour = lambda sel: re.search(
        rf"(?:^|, ?|\n){re.escape(sel)}(?=[ ,{{])[^{{]*{{ color: (#\w+)", ours)[1]
    for cls in (*ENTITY_CLASSES, "disambig"):
        rule = re.search(rf'\[data-ref\^="{cls}:"\][^{{]*{{ --link:var\(--(\w+)\)', site)
        assert colour(f"a.{cls}") == token(rule[1]), cls
    assert (colour("a"), colour("a.word")) == (token("accent"), token("lex"))


# ------------------------------------------------------------------------------ the gate


needs_checker = pytest.mark.skipif(package.checker() is None, reason="no EPUBCheck here")


@needs_checker
def test_epubcheck_passes_the_small_book(picture):
    data = package.build(
        _book(f'{SECTION}<p>a<ref type="note" n="1" target="#note-1-045-1">¹</ref> '
              "<choice><sic>wrod</sic><corr>word</corr></choice></p>"
              "<table><head>T</head><row role='label'><cell>h</cell></row>"
              "<row><cell>c</cell></row></table>" + back.FOOT),
        lambda url: picture, address="https://plectrum.example/a/b", modified=WHEN,
        cover=package.jpeg(picture))
    assert package.check(data) == []


@needs_checker
def test_epubcheck_faults_what_is_broken():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
    assert package.check(buf.getvalue())


@pytest.fixture
def offered(listed: Path) -> Path:  # noqa: F811
    """A text that offers an EPUB, with every kind of part."""
    p = listed / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"epub": True}))
    from harness.layout import _project
    _project.cache_clear()
    return listed


@pytest.fixture
def passes(monkeypatch):
    """EPUBCheck, finding nothing."""
    monkeypatch.setattr(package, "checker", lambda: ["true"])
    monkeypatch.setattr(package, "check", lambda data: [])


def _cli(root: Path, *more: str) -> int:
    from harness.cli import main
    return main(["edition", "epub", "--root", str(root), *more])


def test_the_command_writes_the_file(offered, passes, tmp_path_factory):
    assert _cli(offered) == 0
    with zipfile.ZipFile(offered / "tei" / "chukchi.epub") as z:
        assert "epub/ch-i.xhtml" in z.namelist() and "epub/illustrations.xhtml" in z.namelist()
        # In no repository, so its date is a fixed one and never the build's.
        assert b"1980-01-01T00:00:00Z" in z.read("epub/package.opf")
    out = tmp_path_factory.mktemp("out") / "a.epub"
    assert _cli(offered, "--out", str(out)) == 0 and out.exists()


def test_the_covers_go_into_the_repositorys_scratch_by_themselves(offered, passes, monkeypatch,
                                                                  request):
    drawn = b"a jpeg"
    monkeypatch.setattr(make, "cover", lambda root, book: drawn)
    assert make.cover_file(offered) is None and _cli(offered) == 0        # in no repository
    (offered.parent / ".git").mkdir()
    # The folder is every later test's too, and one of them must be in no repository.
    request.addfinalizer((offered.parent / ".git").rmdir)
    (offered.parent / "scratch").mkdir()
    alone = offered.parent / "scratch" / "chukchi-cover.jpg"
    assert _cli(offered, "--out", str(offered / "a.epub")) == 0 and not alone.exists()
    assert _cli(offered) == 0 and alone.read_bytes() == drawn


def test_the_command_lists_what_the_book_left_and_says_when_it_is_too_big(
        offered, passes, monkeypatch, capsys):
    from harness.tests.test_tei_book import _annotate
    _annotate(offered, "notice:one", "toc:chX")
    monkeypatch.setattr(package, "MEANT", 0)
    assert _cli(offered) == 0
    said = capsys.readouterr()
    assert "notice:one on toc:chX" in said.out
    assert "MB" in said.err and "meant" in said.err


def test_a_text_whose_site_offers_none_can_still_be_made_into_one(listed, passes):  # noqa: F811
    """`epub` in the manifest is what the site offers (the editor, 2026-12-28)."""
    assert _cli(listed) == 0
    assert (listed / "tei" / "chukchi.epub").exists()


def test_with_no_checker_nothing_is_written(offered, monkeypatch, capsys):
    monkeypatch.setattr(package, "checker", lambda: None)
    assert _cli(offered) == 1 and "EPUBCHECK" in capsys.readouterr().err
    assert not (offered / "tei" / "chukchi.epub").exists()


def test_a_file_epubcheck_faults_is_not_written(offered, passes, monkeypatch, capsys):
    monkeypatch.setattr(package, "check", lambda data: ["RSC-005 ch-i.xhtml:3 bad"])
    assert _cli(offered) == 1 and "RSC-005" in capsys.readouterr().err
    assert not (offered / "tei" / "chukchi.epub").exists()


def test_a_book_that_is_not_tei_is_refused(offered, passes, monkeypatch):
    monkeypatch.setattr(tei_book, "errors", lambda *a: ["no such element"])
    with pytest.raises(ValueError, match="no such element"):
        make.make(offered)


def test_a_checker_that_is_named_and_not_there_is_none(monkeypatch, tmp_path):
    monkeypatch.setenv("EPUBCHECK", str(tmp_path / "epubcheck.jar"))
    assert package.checker() is None


def test_the_manifest_field_is_true_or_false(listed):  # noqa: F811
    from harness import layout
    p = listed / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"epub": "yes"}))
    layout._project.cache_clear()
    with pytest.raises(layout.ProjectError, match="epub"):
        layout.epub(listed)


# ------------------------------------------------------------------------------ the site


def _site(root: Path):
    from harness.tests.test_edition_runs import _app
    return _app(root)


def _page_of(data: bytes, name: str) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read(f"epub/{name}").decode()


def test_the_site_offers_the_epub_where_the_text_does(offered, passes):
    site = _site(offered)
    assert "/edition/chukchi.epub" in site.get("/edition/").text
    got = site.get("/edition/chukchi.epub")
    assert (got.status_code, got.headers["content-type"]) == (200, "application/epub+zip")
    assert "Said of" in _page_of(got.content, "ch-i.xhtml")
    assert site.get("/edition/koryak.epub").status_code == 404


def test_the_site_offers_none_where_the_text_does_not(listed, passes):  # noqa: F811
    site = _site(listed)
    assert ".epub" not in site.get("/edition/").text
    assert site.get("/edition/chukchi.epub").status_code == 404


def test_no_link_is_shown_where_the_file_cannot_be_checked(offered, monkeypatch):
    monkeypatch.setattr(package, "checker", lambda: None)
    site = _site(offered)
    assert ".epub" not in site.get("/edition/").text
    got = site.get("/edition/chukchi.epub")
    assert got.status_code == 500 and "EPUBCHECK" in got.text


def test_a_word_ruled_since_is_in_the_next_download(offered, passes):
    """The dictionary, with its longer notes, and an annotation are each a store."""
    from harness.tests.test_generate import ruled
    from harness.tests.test_tei_book import OWNER, _annotate, _ckt, _page
    _page(offered, f'<milestone unit="chapter" n="chI"/><p>The {_ckt(OWNER)} came.</p>')
    site = _site(offered)
    get = lambda name: _page_of(site.get("/edition/chukchi.epub").content, name)
    assert "a rich man" not in get("lexicon-1.xhtml")
    ruled(offered, "dictionary", f"{OWNER} | | a rich man |")
    assert "a rich man" in get("lexicon-1.xhtml")
    assert b"a rich man" in site.get("/edition/chukchi.xml").content
    _annotate(offered, "notice:one", "toc:chI", summary="Said since.")
    assert "Notice: " in get("ch-i.xhtml") and "Said since." in get("notice.one.xhtml")
    ruled(offered, "dictionary", f"{OWNER} | | | | a rich man | | Noted since.")
    assert "Noted since." in get("lexicon-1.xhtml")


def test_a_refused_epub_is_made_once_and_again_when_a_store_moves(offered, passes, monkeypatch):
    from harness.epub import make as M
    from harness.tests.test_tei_book import _annotate
    asked = []

    def refuse(*a, **kw):
        asked.append(1)
        raise ValueError("no rule for <x>")
    monkeypatch.setattr(package, "build", refuse)
    site = _site(offered)
    for _ in range(2):
        got = site.get("/edition/chukchi.epub")
        assert got.status_code == 500 and "no rule for" in got.text
    assert len(asked) == 1
    _annotate(offered, "notice:one", "toc:chI", summary="Said since.")
    site.get("/edition/chukchi.epub")
    assert len(asked) == 2

    # What the machine lacks is no store's, and is looked for again.
    def lacks(*a, **kw):
        asked.append(1)
        raise M.Unequipped("no Node")
    monkeypatch.setattr(package, "build", lacks)
    _annotate(offered, "notice:one", "toc:chI", summary="Said again.")
    site.get("/edition/chukchi.epub")
    site.get("/edition/chukchi.epub")
    assert len(asked) == 4


def test_another_cover_is_in_the_next_download(offered, passes):
    p = offered / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {
        "image": {"image": "file:art/c.png", "image-caption": "x",
                  "image-source": "https://a.example/c"}}))
    from harness.layout import _project
    _project.cache_clear()
    (offered / "art").mkdir()
    site, shown = _site(offered), []
    for turned in (0, 180):              # a lighter one is no other: the cover evens its tones
        Image.linear_gradient("L").rotate(turned).save(offered / "art" / "c.png")
        with zipfile.ZipFile(io.BytesIO(site.get("/edition/chukchi.epub").content)) as z:
            shown.append(z.read("epub/img/cover.jpg"))
    assert shown[0] != shown[1]
    assert {Image.open(io.BytesIO(c)).size for c in shown} == {(1600, 2560)}


def test_a_static_build_writes_the_epub_as_a_file(offered, passes, tmp_path_factory):
    from harness.web.build import build
    out = tmp_path_factory.mktemp("site") / "out"
    site = build(offered, out, base="/b", jobs=1)
    assert "Said of" in _page_of((out / "chukchi.epub").read_bytes(), "ch-i.xhtml")
    assert not [r for r in site.rows if "epub" in r["url"]]


def test_a_static_build_that_cannot_check_it_says_so(offered, monkeypatch, tmp_path_factory):
    from harness.web.build import build
    monkeypatch.setattr(package, "checker", lambda: None)
    out = tmp_path_factory.mktemp("site") / "out"
    row, = [r for r in build(offered, out, base="/b", jobs=1).rows if "epub" in r["url"]]
    assert row["url"] == "/b/chukchi.epub" and "EPUBCHECK" in row["why"]
    assert not (out / "chukchi.epub").exists()


# ---------------------------------------------------------- a text with a translation


@pytest.fixture
def translated(russian: Path) -> Path:  # noqa: F811
    (russian / "edition" / "toc.json").write_text(json.dumps([
        {"id": "s1", "level": 1, "number": "1", "title": "Сказка", "title_en": "A Tale",
         "page_start": 1}], ensure_ascii=False), encoding="utf-8")
    page = russian / "tei" / "chukchi-1-021.xml"
    page.write_text(page.read_text(encoding="utf-8").replace(
        '<pb n="1"/>', '<pb n="1"/><milestone unit="chapter" n="s1"/>'), encoding="utf-8")
    p = russian / "project.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"epub": True}))
    from harness.layout import _project
    _project.cache_clear()
    return russian


def _made(root: Path, text: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(make.make(root, text=text)[0]))


def _text_of(z: zipfile.ZipFile) -> str:
    """What is said on the pages of the book itself."""
    names = [n for n in z.namelist() if n.endswith(".xhtml") and not re.search(
        r"/(title|translation|colophon|nav|lexicon|entities|cover|places)", n)]
    return " ".join(_said(etree.fromstring(z.read(n)).find("{*}body")) for n in names)


def test_a_translated_text_has_three(translated, passes):
    assert make.texts(translated) == ("en", "ru", "ru-en")
    assert _cli(translated) == 0
    got = sorted(p.name for p in (translated / "tei").glob("*.epub"))
    assert got == ["chukchi-en.epub", "chukchi-ru-en.epub", "chukchi-ru.epub"]


def test_one_of_them_is_made_by_its_name(translated, passes, tmp_path_factory, capsys):
    out = tmp_path_factory.mktemp("out") / "a.epub"
    assert _cli(translated, "--text", "ru", "--out", str(out)) == 0 and out.exists()
    assert _cli(translated, "--out", str(out)) == 2 and "--text" in capsys.readouterr().err
    assert _cli(translated, "--text", "de") == 1 and "ru-en" in capsys.readouterr().err
    assert not list((translated / "tei").glob("*.epub"))


def test_each_says_what_it_is_in(translated, passes):
    langs, ids = {}, set()
    for text in make.texts(translated):
        opf = etree.fromstring(_made(translated, text).read("epub/package.opf"))
        langs[text] = [e.text for e in opf.iter("{*}language")]
        ids.add(opf.find(".//{*}identifier").text)
    assert langs == {"en": ["en"], "ru": ["ru"], "ru-en": ["ru", "en"]} and len(ids) == 3


def test_the_english_one_has_no_russian_and_the_russian_one_no_english(translated, passes):
    en, ru = (_text_of(_made(translated, t)) for t in ("en", "ru"))
    assert "He went home. He slept." in en and "Translator’s note:" in en
    assert not re.search("[\u0400-\u04ff]", en.replace(FORM, ""))
    assert unicodedata.normalize("NFD", "Онъ пошелъ домой.") in ru
    assert not re.search("He |Tr|Koryak", ru)


def test_each_says_the_same_pages_name_a_thing(translated, passes):
    """The book names it in its own words, whether or not the English is marked with it."""
    from harness.tests.test_tei_english import _translate
    _translate(translated, "1-021", [
        "There lived a Koryak¹.", f"{FORM}, “strength”.", None, "He went", "Proceedings."])
    for text in make.texts(translated):
        page = etree.fromstring(_made(translated, text).read("epub/entities-people.xhtml"))
        assert "Pages: 1" in _said(page), text


def test_the_english_is_under_the_russian(translated, passes):
    z = _made(translated, "ru-en")
    page = next(d for n in z.namelist() if n.endswith(".xhtml")
                and "Онъ" in _said(d := etree.fromstring(z.read(n))))
    p = next(p for p in page.iter("{*}p") if _said(p).startswith("Онъ"))
    under = [p.getnext(), p.getnext().getnext()]
    assert [(e.get("class"), e.get("lang"), _said(e)) for e in under] == [
        ("english", "en", "He went home."), ("english", "en", "He slept.")]
    note = next(p for p in page.iter("{*}p") if p.get("class") == "inote")
    assert _said(note).startswith("Translator’s note:")
    assert note.getprevious().get("class") == "english"


def test_the_two_with_english_say_what_it_is_in_the_sites_words(translated, passes):
    from harness.web.edition import templates
    macro = templates.env.get_template("edition/_translation_note.html").module.disclaimer
    site = etree.fromstring(str(macro(["A model"])).replace("'", '"'))
    assert _said(package._translated("https://a.example/").el.find(
        f"{{{TEI_NS}}}p")) == _said(site)
    has = {t: "epub/translation.xhtml" in _made(translated, t).namelist()
           for t in make.texts(translated)}
    assert has == {"en": True, "ru": False, "ru-en": True}


def test_a_block_with_no_english_is_marked_in_the_english_one(translated, passes):
    from harness.tests.test_tei_english import _translate
    _translate(translated, "1-022", ["home.", None])
    en, ru = (_text_of(_made(translated, t)) for t in ("en", "ru"))
    said = unicodedata.normalize("NFD", "Конецъ.")
    assert f"[Not translated] {said}" in en and "Not translated" not in ru and said in ru


def test_a_line_number_of_the_print_ends_no_line():
    page = xhtml_page('<p>one <lb n="5"/>two<lb/>three</p>')
    assert len(_all(page, "//h:p//h:br")) == 1


@needs_checker
def test_epubcheck_passes_all_three(translated, monkeypatch):
    monkeypatch.setattr(make, "address", lambda root: "https://plectrum.example/a/b")
    for text in make.texts(translated):
        _made(translated, text)


def test_the_site_offers_all_three(translated, passes):
    site = _site(translated)
    front = site.get("/edition/").text
    for text, words in (("en", "in English"), ("ru", "in Russian"),
                        ("ru-en", "in Russian, with the English")):
        assert f"/edition/chukchi-{text}.epub" in front and f"EPUB {words}<" in front
        assert site.get(f"/edition/chukchi-{text}.epub").status_code == 200
    assert site.get("/edition/chukchi.epub").status_code == 404


def test_the_back_half_reads_no_store():
    """What the EPUB says is what the TEI says: only `make` knows the text's folder."""
    here = Path(package.__file__).parent
    for name in ("xhtml", "back", "package", "cover"):
        said = {part for node in ast.walk(ast.parse((here / f"{name}.py").read_text()))
                if isinstance(node, ast.Import | ast.ImportFrom)
                and getattr(node, "module", "") != "__future__"
                for n in [*(a.name for a in node.names), getattr(node, "module", "") or ""]
                for part in n.split(".")}
        assert not said & {"entities", "lexicon", "annotations", "rulings", "layout", "web"}


@pytest.mark.parametrize(("described", "unread", "claimed", "said"), [
    (3, 1, False, "3 of 4 pictures have alternative text of their own; the rest are described by "
                  "their captions alone."),
    (4, 1, True, "Every picture has alternative text. 1 of the 4 descriptions was written by a "
                 "language model and has not been checked by the editor."),
    (4, 2, True, "Every picture has alternative text. 2 of the 4 descriptions were written by a "
                 "language model and have not been checked by the editor."),
    (4, 0, True, "Every picture has alternative text, checked by the editor.")])
def test_the_file_claims_no_more_than_its_pictures_have(described, unread, claimed, said):
    got = package.accessibility(described, unread, 4)
    assert (("accessibilityFeature", "alternativeText") in got) is claimed
    assert ("accessibilitySummary", said) in got


def test_a_map_is_not_counted_among_the_pictures_described(picture):
    doc = _book(SECTION)
    graphic, = doc.iter(f"{{{TEI_NS}}}graphic")
    graphic.append(etree.fromstring(
        f'<desc xmlns="{TEI_NS}" type="alt" resp="#gt">Tents.</desc>'))
    place, = doc.xpath("//*[@xml:id='place.markovo']")
    place.append(etree.fromstring(
        f'<note xmlns="{TEI_NS}" type="map" resp="#mz"><figure><graphic url="https://x.example/'
        'map/place/markovo.png"/><p>Markovo, within Anadyr</p></figure></note>'))
    opf = _xml(_build(picture, doc), "package.opf")
    assert opf.xpath("//*[@property='schema:accessibilitySummary']/text()") == [
        "Every picture has alternative text, checked by the editor."]


# --- the Contents, as the website has them --------------------------------------------------

def _outlined():
    """A book in two parts, whose printed Contents leave out the list bound in the first."""
    doc = _book(SECTION)
    body = doc.find(f"{{{TEI_NS}}}text/{{{TEI_NS}}}body")
    for xml in (
            '<div type="section" xml:id="place-names"><pb xml:id="leaf-1-359"/>'
            '<head type="supplied">Place Names</head><head>EXPLANATORY NOTE.</head><p>Names.</p></div>',
            '<div type="chapter" n="II" xml:id="chII"><pb n="277" xml:id="leaf-2-012"/>'
            "<head>II. Of beliefs</head><p>They.</p></div>"):
        el = etree.fromstring(xml.replace(" ", f' xmlns="{TEI_NS}" ', 1))
        body.append(el)
    lst = doc.find(f".//{{{TEI_NS}}}div[@type='contents']/{{{TEI_NS}}}list")
    lst.append(etree.fromstring(f'<item xmlns="{TEI_NS}"><ref target="#chII">II. Of beliefs</ref></item>'))
    return doc


def test_the_contents_have_the_parts_the_pages_and_what_the_printed_list_leaves_out(picture):
    page = _xml(_build(picture, _outlined()), "contents.xhtml")
    rows = [_said(li) for li in _all(page, "//h:section/h:ul/h:li")]
    assert rows[:5] == ["Part I", "I. Of names 16Of the people 16", "Place Names", "Part II",
                        "II. Of beliefs 277"]
    link, = _all(page, "//h:a[.='Place Names']")
    assert link.get("href") == "place-names.xhtml#place-names"


def test_the_contents_end_on_what_the_edition_adds(picture):
    page = _xml(_build(picture, _outlined()), "contents.xhtml")
    rows = [_said(li) for li in _all(page, "//h:section/h:ul/h:li")]
    assert rows[5:] == ["In this edition", "Notices and supplements", "Encyclopedia", "Lexicon"]
    for a in _all(page, "//h:section/h:ul/h:li[position() > 6]//h:a"):
        assert a.get("href").partition("#")[0].endswith(".xhtml")
        assert a.get("class") == "xref"             # and not an address outside the book


def test_the_page_the_printed_contents_give_goes_before_the_leafs_own(picture):
    """The first page of a chapter prints no number, and the Contents give it one."""
    doc = _outlined()
    ref, = (r for r in doc.iter(f"{{{TEI_NS}}}ref") if r.get("target") == "#chII")
    ref.getparent().set("n", "276")
    assert "II. Of beliefs 276" in _said(_xml(_build(picture, doc), "contents.xhtml"))


def test_a_printed_heading_stands_under_the_one_the_edition_gives(picture):
    page = _xml(_build(picture, _outlined()), "place-names.xhtml")
    assert [(h.tag.rpartition("}")[2], _said(h)) for h in _all(page, "//h:h1 | //h:h2")] == [
        ("h1", "Place Names"), ("h2", "EXPLANATORY NOTE.")]


def test_a_book_in_one_part_has_no_part_heading(picture):
    page = _xml(_build(picture), "contents.xhtml")
    assert "Part I" not in _said(page)


def test_the_menu_has_the_chapters_under_their_parts(picture):
    doc = _outlined()
    doc.find(f".//{{{TEI_NS}}}teiHeader").append(etree.fromstring(
        f'<listBibl xmlns="{TEI_NS}" type="parts"><bibl n="1"><title>Names</title></bibl>'
        '<bibl n="2"><title>Beliefs</title></bibl></listBibl>'))
    toc, = _all(_xml(_build(picture, doc), "nav.xhtml"), "//h:nav[@epub:type='toc']")
    over = {_said(li.find("{*}a")): [_said(a) for a in _all(li, "./h:ol/h:li/h:a")]
            for li in _all(toc, "./h:ol/h:li")}
    assert over["Part I. Names"] == ["I. Of names", "Place Names"]
    assert over["Part II. Beliefs"] == ["II. Of beliefs"]
    assert list(over)[:3] == ["Title page", "Contents", "Part I. Names"]


def test_the_menu_calls_a_list_what_the_edition_does(picture):
    nav = _xml(_build(picture, _outlined()), "nav.xhtml")
    toc, = _all(nav, "//h:nav[@epub:type='toc']")
    assert "Place Names" in _said(toc) and "EXPLANATORY" not in _said(toc)
