"""Chapter runs: spans derived from the ToC's order and the leaf each chapter's head
is on, and the page that serves one."""
from __future__ import annotations

import json
import re
from pathlib import Path
from unittest import mock

import pytest
from conftest import jesup_rules
from test_edition import draft, page

from harness import apparatus, chapters

R = jesup_rules()


def _toc(root: Path, *ids: str) -> None:
    """A ToC of chapters only, numbered I, II, … in the order given."""
    romans = ["I", "II", "III", "IV", "V"]
    root.joinpath("edition").mkdir(parents=True, exist_ok=True)
    root.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": romans[i], "number": romans[i],
         "title": f"Chapter {romans[i]}", "page_start": 10 * (i + 1), "id": cid}
        for i, cid in enumerate(ids)]}), encoding="utf-8")


def _opens(cid: str, before: str = "") -> str:
    return f'<pb n="1"/>{before}<milestone unit="chapter" n="{cid}" resp="#mz"/><p>Text.</p>'


def _at(body: str, ident: str) -> int:
    """Where the element with this id starts. Macros and lxml quote it differently."""
    m = re.search(rf"""id=["']{re.escape(ident)}["']""", body)
    assert m, f"no element with id {ident!r}"
    return m.start()


def _exempt(root: Path, *refs: str, kind: str = "plate") -> None:
    p = root / "gt" / "zones" / f"_{kind}.lst"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(f"chukchi-{r}.xml\n" for r in refs), encoding="utf-8")


# ------------------------------------------------------------------- the span


def test_a_span_runs_from_one_opener_to_the_leaf_before_the_next(tmp_path):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>More.</p>')
    _exempt(tmp_path, "1-005")                       # a plate, no TEI at all
    page(tmp_path, "1-006", _opens("chII"))
    page(tmp_path, "1-007", '<pb n="4"/><p>End.</p>')
    runs, problems = chapters.derive(tmp_path)
    assert problems == []
    assert [(r["id"], r["refs"]) for r in runs] == [
        ("chI", ["1-003", "1-004", "1-005"]),
        ("chII", ["1-006", "1-007"])]
    assert runs[0]["kind"] == "chapter" and runs[0]["title"] == "I. Chapter I"


def test_a_title_page_before_the_next_opener_is_not_this_chapters_tail(tmp_path):
    """A plate stays in the chapter it is bound in, but a title page before the next
    opener is the next division's (`Отдѣлъ II.`, 1-213), and so is a blank beside it."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    _exempt(tmp_path, "1-004")                       # a plate: the chapter's
    _exempt(tmp_path, "1-005", kind="blank")
    _exempt(tmp_path, "1-006", kind="cover")         # the next division's title page
    page(tmp_path, "1-007", _opens("chII"))
    runs, problems = chapters.derive(tmp_path)
    assert problems == []
    assert [(r["id"], r["refs"]) for r in runs] == [
        ("chI", ["1-003", "1-004"]), ("chII", ["1-007"])]


def test_an_untitled_heading_is_shown_bracketed_and_its_address_does_not_move():
    """The bracketed title is for display; the store and the slug keep the empty one."""
    e = {"id": "n131", "number": "131", "level": 2, "chapter": "II", "title": "",
         "title_en": ""}
    assert chapters.shown(e, "ru")["title"] == "[безъ заглавія]"
    assert chapters.shown(e, "ru")["title_en"] == "[untitled]"
    assert chapters.shown(e, "en") == {**e, "title": "[untitled]"}
    assert e["title"] == ""                          # not mutated
    assert chapters.slug(chapters.shown(e, "ru")) != chapters.slug(e)  # why `slug(e)`
    titled = {**e, "title": "Сказка"}
    assert chapters.shown(titled, "ru") is titled


def test_a_heading_links_to_the_run_it_opens_on_a_leaf_two_runs_share():
    """Text 134 opens on text 133's last leaf, 1-395."""
    runs = [{"id": "n133", "toc_id": "n133", "kind": "chapter", "slug": "ii/133",
             "refs": ["1-390", "1-395"]},
            {"id": "n134", "toc_id": "n134", "kind": "chapter", "slug": "ii/134",
             "refs": ["1-395", "1-396"]}]
    entry = {"id": "n134", "chapter": "II"}
    with mock.patch.object(apparatus, "load_toc",
                           return_value=[{"id": "n133", "chapter": "II"}, entry]):
        got = apparatus._heading("n134", entry, Path("."), runs,
                                 {"n134": [{"ref": "1-395"}]}, {"n134": "134"})
    assert got["run"] == "n134"


def test_the_last_chapter_of_a_part_ends_at_its_last_text_leaf(tmp_path):
    """What follows is the binding's (blanks, the back cover), and a chapter never
    crosses a part."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-009", '<pb n="9"/><p>Last.</p>')
    page(tmp_path, "2-003", _opens("chII"))
    runs, _ = chapters.derive(tmp_path)
    assert runs[0]["refs"][-1] == "1-009"
    assert runs[1]["refs"] == ["2-003"]


def test_leaves_the_editor_gives_a_page_of_their_own_are_no_chapters(tmp_path):
    """The Chukchee's map and its note, after the last chapter of Part 1; and one between
    two chapters."""
    _toc(tmp_path, "chI", "chII", "chIII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>A note.</p>')
    page(tmp_path, "1-005", _opens("chII"))
    page(tmp_path, "1-006", '<pb n="4"/><p>Another.</p>')
    page(tmp_path, "2-003", _opens("chIII"))
    (tmp_path / "edition" / "runs.json").write_text(json.dumps({"runs": [], "text_runs": [
        {"id": "note", "title": "Note", "refs": ["1-004"], "under": "part-1"},
        {"id": "map", "title": "Map", "refs": ["1-006", "1-007"], "under": "part-1"}]}),
        encoding="utf-8")
    runs, problems = chapters.derive(tmp_path)
    assert problems == []
    assert {r["id"]: r["refs"] for r in runs} == {
        "note": ["1-004"], "map": ["1-006", "1-007"],
        "chI": ["1-003"], "chII": ["1-005"], "chIII": ["2-003"]}
    assert runs[1]["slug"] == "part-1/map"


def test_a_draft_opener_counts_and_the_signed_page_wins(tmp_path):
    _toc(tmp_path, "chI", "chII")
    draft(tmp_path, "1-003", _opens("chI"))
    draft(tmp_path, "1-005", _opens("chII"))          # the generator's guess
    page(tmp_path, "1-005", '<pb n="3"/><p>No head here after all.</p>')
    page(tmp_path, "1-006", _opens("chII"))
    runs, problems = chapters.derive(tmp_path)
    assert problems == []
    assert runs[0]["refs"] == ["1-003", "1-004", "1-005"]


def test_a_leaf_with_text_before_the_head_is_shared(tmp_path):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", _opens("chII", before="<p>The end of one.</p>"))
    runs, _ = chapters.derive(tmp_path)
    assert runs[0]["refs"] == ["1-003", "1-004"] and runs[0]["tail_shared"]
    assert runs[1]["refs"] == ["1-004"] and runs[1]["head_shared"]


def test_the_header_and_comments_are_not_text_before_the_head(tmp_path):
    """`preceding::` reaches both."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI", before="<!-- zone-opens: fresh -->"))
    (run,), _ = chapters.derive(tmp_path)
    assert not run["head_shared"]


def test_a_missing_opener_derives_neither_it_nor_the_chapter_before(tmp_path):
    """The chapter before ends where the missing one starts, so its end is unknown
    too. Both are served a leaf at a time."""
    _toc(tmp_path, "chI", "chII", "chIII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-008", _opens("chIII"))
    runs, problems = chapters.derive(tmp_path)
    assert [r["id"] for r in runs] == ["chIII"]
    assert {(p["chapter"], p["rule"]) for p in problems} == {
        ("chI", "no-end"), ("chII", "no-opener")}


def test_a_chapter_opened_twice_is_refused(tmp_path):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-009", _opens("chI"))
    runs, problems = chapters.derive(tmp_path)
    assert runs == [] and problems[0]["rule"] == "no-opener"
    assert "1-003" in problems[0]["detail"] and "1-009" in problems[0]["detail"]


def test_the_gate_reports_an_underived_chapter(tmp_path):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    errors = apparatus.check(tmp_path)["errors"]
    assert {e["rule"] for e in errors} >= {"chapter-no-end", "chapter-no-opener"}


# ---------------------------------------------------------------- the locator


def test_a_heading_link_lands_on_the_heading(tmp_path):
    """Not at the top of its leaf, and with no witness in the folio index."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>x</p>')
    out = apparatus.locate(tmp_path, toc_id="chI", index={})
    assert (out["url"], out["anchor"]) == ("/chapter/i/chapter-i", "i-chapter-i")
    out = apparatus.locate(tmp_path, ref="1-004", index={})
    assert (out["url"], out["anchor"]) == ("/chapter/i/chapter-i", "leaf-1-004")


# --------------------------------------------------------------- the view


@pytest.fixture
def client(tmp_path):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app

    def make():
        return TestClient(create_app(tmp_path, Sessions(root=tmp_path),
                                     editor="edition"))
    return make


def test_the_contents_links_a_heading_into_its_chapter(tmp_path, client):
    """Neither page here prints a folio the index knows, and the link needs none."""
    root = tmp_path
    root.joinpath("edition").mkdir(parents=True, exist_ok=True)
    root.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "I", "title": "One",
         "page_start": 10, "id": "chI"},
        {"level": 2, "chapter": "I", "title": "Names", "page_start": 11,
         "id": "chI.1"}]}), encoding="utf-8")
    page(root, "1-003", '<pb/><milestone unit="chapter" n="chI" resp="#mz"/><p>a</p>')
    page(root, "1-004", '<pb/><milestone unit="section" n="chI.1" resp="#mz"/><p>b</p>')
    body = client().get("/edition/chapter/i/one").text
    assert "href='/edition/chapter/i/one#names'" in body
    assert "href='/edition/chapter/i/one#i-one'" in body


def test_a_run_with_a_declared_picture_is_headed_by_it(tmp_path, client):
    """`chapter_images.json`'s picture is the run's link preview and its hero."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", _opens("chII"))
    tmp_path.joinpath("edition", "chapter_images.json").write_text(json.dumps({"images": {
        "chI": {"image": "file:edition/one.jpg", "image-source": "https://a.example/",
                "image-caption": "A tale's picture."}}}),
        encoding="utf-8")
    c = client()
    one = c.get("/edition/chapter/i/chapter-i").text
    assert "run-picture" in one and "<figcaption>A tale&#39;s picture." in one
    assert "/cover/chi-640.jpg" in one
    two = c.get("/edition/chapter/ii/chapter-ii").text
    assert "run-picture" not in two


def test_a_map_in_a_run_is_shown_where_it_falls(tmp_path, client):
    """Its own address leads into the run, so nowhere else would show it."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb/><p>Names.</p>')
    _exempt(tmp_path, "1-005", kind="map")
    (tmp_path / "edition" / "runs.json").write_text(json.dumps({"runs": [], "text_runs": [
        {"id": "names", "title": "Place Names", "refs": ["1-004"], "under": "part-1"},
        {"id": "map", "title": "Map", "refs": ["1-005"], "under": "part-1"}]}),
        encoding="utf-8")
    # Neither is in the printed Contents, which is no clash.
    assert not [e for e in apparatus.check(tmp_path)["errors"]
                if e["rule"] == "duplicate-toc-id"]
    r = client().get("/edition/page/1-005")
    assert r.url.path == "/edition/chapter/part-1/map"
    assert "whole-scan" in r.text and "/edition/page/1-005.png" in r.text
    assert ">Map</span>" in r.text and "Names." not in r.text


def test_a_leaf_redirects_into_its_chapter(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>x</p>')
    r = client().get("/edition/page/1-004", follow_redirects=False)
    assert r.headers["location"] == "/edition/chapter/i/chapter-i#leaf-1-004"


def test_notes_are_scoped_to_their_leaf(tmp_path, client):
    """Every leaf numbers its notes from 1."""
    _toc(tmp_path, "chI")
    for ref in ("1-003", "1-004"):
        page(tmp_path, ref,
             ('<milestone unit="chapter" n="chI" resp="#mz"/>' if ref == "1-003"
              else "")
             + '<pb n="1"/><p>A<ref type="note" n="1">¹</ref>.</p>'
               '<note n="1" place="bottom">The note.</note>')
    body = client().get("/edition/chapter/i/chapter-i").text
    for ref in ("1-003", "1-004"):
        assert f'id="ref-{ref}-1" href="#note-{ref}-1"' in body
        assert f"id='note-{ref}-1'" in body
    assert 'href="#note-1"' not in body
    # Pooled in one foot after the text, grouped by leaf, numbered as printed.
    foot = body[body.index("id='foot'"):]
    assert body.index("id='foot'") > _at(body, "leaf-1-004")
    assert foot.count("class='foot-leaf'") == 2
    assert foot.index("note-1-003-1") < foot.index("note-1-004-1")
    assert ">1</a>" in foot and ">2</a>" not in foot


def test_notices_and_supplements_are_pooled_once(tmp_path, client):
    """The notice above the text, the supplement below it."""
    from test_annotation_render import annotation
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>Second leaf.</p>')
    annotation(tmp_path, "notice", "warn", attaches=("page:1-003", "page:1-004"),
               title="Careful", links="", summary="Mind this.")
    annotation(tmp_path, "supplement", "more", attaches=("page:1-004",),
               title="Further", links="", summary="And this.")
    body = client().get("/edition/chapter/i/chapter-i").text
    assert body.count("id='ann-notice-warn'") == 1
    assert body.count("id='ann-supplement-more'") == 1
    assert body.index("ann-notice-warn") < _at(body, "leaf-1-003")
    assert body.index("ann-supplement-more") > body.index("Second leaf.")


def _chapter(c, roman: str) -> str:
    return c.get(f"/edition/chapter/{roman}/chapter-{roman}").text


def _walk(body: str, way: str) -> tuple[str, str] | None:
    """Where prev or next leads from this page, and what it says; one answer at both ends."""
    got = set(re.findall(rf"<a class='page-{way}'\s+href='([^']*)'>([^<]*)</a>", body))
    assert len(got) <= 1
    return got.pop() if got else None


def test_each_run_shows_its_own_part_of_a_shared_leaf(tmp_path, client):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", _opens("chII", before="<p>Tail of one.</p>")
         .replace("Text.", "Head of two."))
    c = client()
    one, two = _chapter(c, "i"), _chapter(c, "ii")
    assert "Tail of one." in one and "Head of two." not in one
    assert "Head of two." in two and "Tail of one." not in two
    assert "other-chapter" not in one + two
    # Both have the leaf's mark, and its address leads to the first.
    assert _at(one, "leaf-1-004") and _at(two, "leaf-1-004")
    r = c.get("/edition/page/1-004", follow_redirects=False)
    assert r.headers["location"] == "/edition/chapter/i/chapter-i#leaf-1-004"


def test_three_runs_on_one_leaf_are_three_steps(tmp_path, client):
    """1-232 of the 1900 *Materials*: 61 ends, 62 is whole and 63 opens."""
    _toc(tmp_path, "chI", "chII", "chIII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>Of one.</p>'
         '<milestone unit="chapter" n="chII" resp="#mz"/><p>Of two.</p>'
         '<milestone unit="chapter" n="chIII" resp="#mz"/><p>Of three.</p>')
    c = client()
    at = {r: f"/edition/chapter/{r}/chapter-{r}" for r in ("i", "ii", "iii")}
    bodies = {r: c.get(u).text for r, u in at.items()}
    for r, own in (("i", "one"), ("ii", "two"), ("iii", "three")):
        assert [w for w in ("one", "two", "three") if f"Of {w}." in bodies[r]] == [own]
    assert _walk(bodies["i"], "next") == (at["ii"], "II. Chapter II →")
    assert _walk(bodies["ii"], "next") == (at["iii"], "III. Chapter III →")
    assert _walk(bodies["iii"], "prev") == (at["ii"], "← II. Chapter II")
    assert _walk(bodies["ii"], "prev") == (at["i"], "← I. Chapter I")
    assert _walk(bodies["i"], "prev") is None and _walk(bodies["iii"], "next") is None


def test_a_blank_and_a_division_s_title_page_are_no_step_between_two_runs(tmp_path, client):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    _exempt(tmp_path, "1-004", "1-007", kind="blank")
    _exempt(tmp_path, "1-005", "1-006", "1-008", kind="cover")
    page(tmp_path, "1-009", _opens("chII"))
    c = client()
    two = "/edition/chapter/ii/chapter-ii"
    assert _walk(_chapter(c, "i"), "next") == (two, "II. Chapter II →")
    assert _walk(_chapter(c, "ii"), "prev")[1] == "← I. Chapter I"
    # A cover leads to the covers beside it, and a blank to neither.
    cover = c.get("/edition/page/1-006").text
    assert _walk(cover, "prev")[0] == "/edition/page/1-005"
    assert _walk(cover, "next")[0] == "/edition/page/1-008"
    assert _walk(c.get("/edition/page/1-008").text, "next")[0] == two


def test_a_shared_leafs_footnotes_go_with_the_text_they_are_of(tmp_path, client):
    def noted(words: str, n: int) -> str:
        return f'<p>{words}<ref type="note" n="{n}">{n}</ref>.</p>'

    def note(words: str, n: str = "") -> str:
        return f'<note place="bottom"{n and f""" n="{n}" """}>{words}</note>'
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI") + noted("A", 1) + note("Begun,", "1"))
    page(tmp_path, "1-004", '<pb n="2"/>' + noted("B", 1)
         + '<milestone unit="chapter" n="chII" resp="#mz"/>' + noted("C", 2)
         + note("and ended.") + note("Of B.", "1") + note("Of C.", "2") + note("Of none.", "3"))
    c = client()
    foot = {r: (b := _chapter(c, r))[b.index("id='foot'"):] for r in ("i", "ii")}
    assert "Begun, and ended." in re.sub(r"\s+", " ", foot["i"])
    assert "Of B." in foot["i"] and "Of C." not in foot["i"]
    assert "Of C." in foot["ii"] and "Of B." not in foot["ii"] and "and ended" not in foot["ii"]
    # A note no marker calls is in both, for it is not known whose it is.
    assert "Of none." in foot["i"] and "Of none." in foot["ii"]


def test_a_neighbours_section_notice_stays_off_a_shared_leaf(tmp_path, client):
    from test_annotation_render import annotation
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", _opens("chII", before="<p>Tail of one.</p>"))
    annotation(tmp_path, "notice", "warn", attaches=("toc:chII",),
               title="Careful", links="", summary="Mind this.")
    c = client()
    assert "Mind this." in _chapter(c, "ii") and "Mind this." not in _chapter(c, "i")


def test_words_on_a_shared_leaf_are_found_in_the_run_that_shows_them(tmp_path):
    from harness.web import edition
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", _opens("chII", before="<p>The tail of one.</p>")
         .replace("Text.", "The head of two."))
    parts = edition._shared_parts("1-004", tmp_path)
    assert [r["id"] for r, _ in parts] == ["chI", "chII"]
    assert edition.run_with(parts, "head of two")["id"] == "chII"
    assert edition.run_with(parts, "the tail")["id"] == "chI"
    assert edition.run_with(parts, "the")["id"] == "chI"            # in both: the first
    assert edition._shared_parts("1-003", tmp_path) == []
    assert edition.run_with([], "the") is None


# -------------------------------------------------------- readable addresses


@pytest.mark.parametrize("title,want", [
    ("Hunting and Fishing; War", "hunting-and-fishing-war"),
    ("Family, Marriage", "family-marriage"),
    ("Taˊn˙ñɪn Wars", "tannin-wars"),          # marks gone, `ɪ` read as `i`
    ("Заговоръ о дѣланіи дикихъ оленей.", "zagovor-o-delanii-dikikh-olenei"),
    ("Сказка. Два двоюродныхъ брата.", "skazka-dva-dvoiurodnykh-brata"),
    ("Pehiˊttin and ᴇnnaˊn", "pehittin-and-ennan"),
    ("Ke'let", "kelet"),                          # an apostrophe joins, not splits
    ("Other “Beings”", "other-beings"),
])
def test_a_title_slugs_by_one_rule(title, want):
    from harness import addresses
    assert chapters.slugify(title) == want
    assert addresses.is_safe(want)


def test_every_heading_in_the_contents_slugs_to_a_safe_address():
    """Over the real ToC, whose titles are amended and may gain native forms."""
    import json
    from pathlib import Path

    from harness import addresses
    toc = Path(__file__).resolve().parents[2] / "jesup" / "bogoras-chukchee" / "edition" / "toc.json"
    titles = [e.get("title") or "" for e in json.loads(toc.read_text("utf-8"))["entries"]]
    assert titles and all(addresses.is_safe(chapters.slugify(t)) for t in titles)


def test_a_chapters_slug_leads_with_its_roman():
    entry = {"level": 1, "chapter": "VI", "number": "VI",
             "title": "Hunting and Fishing; War", "id": "chVI"}
    assert chapters.slug(entry) == "vi/hunting-and-fishing-war"
    assert chapters.url(entry) == "/chapter/vi/hunting-and-fishing-war"
    assert chapters.heading(entry) == "vi-hunting-and-fishing-war"


def _sectioned(root: Path, *entries: tuple[int, str, str, str]) -> list[dict]:
    """A ToC of `(level, chapter, title, id)` rows, written and returned."""
    toc = [{"level": lv, "chapter": ch, "number": ch if lv == 1 else None,
            "title": t, "page_start": 10, "id": i} for lv, ch, t, i in entries]
    root.joinpath("edition").mkdir(parents=True, exist_ok=True)
    root.joinpath("edition", "toc.json").write_text(json.dumps({"entries": toc}),
                                                    encoding="utf-8")
    return toc


def test_a_title_twice_is_told_apart_by_what_holds_it(tmp_path):
    """Twins under two parents take their parents' slugs; twins in two chapters
    part on the roman, even where the parents' titles are one word too."""
    toc = _sectioned(
        tmp_path,
        (1, "I", "Trade", "chI"), (2, "I", "Anui Fair", "chI.1"),
        (2, "I", "Reindeer", "chI.2"), (3, "I", "Races", "chI.2.1"),
        (2, "I", "Maritime", "chI.3"), (3, "I", "Races", "chI.3.1"),
        (1, "II", "Wars", "chII"), (2, "II", "Trade", "chII.1"),
        (3, "II", "Anui Fair", "chII.1.1"))
    frags, collisions = chapters.fragments(toc)
    assert collisions == []
    assert frags["chI.2.1"] == "reindeer-races"
    assert frags["chI.3.1"] == "maritime-races"
    assert frags["chI.1"] == "i-trade-anui-fair"
    assert frags["chII.1.1"] == "trade-anui-fair"
    assert frags["chI"] == "i-trade" and frags["chI.2"] == "reindeer"


def test_twins_nothing_tells_apart_keep_their_ids_and_are_reported(tmp_path):
    """Two `Names` in one section; neither gets the address by being first."""
    toc = _sectioned(tmp_path, (1, "I", "One", "chI"),
                     (2, "I", "Names", "chI.1"), (2, "I", "Names", "chI.2"))
    frags, collisions = chapters.fragments(toc)
    assert (frags["chI.1"], frags["chI.2"]) == ("chI.1", "chI.2")
    assert [c["toc_id"] for c in collisions] == ["chI.1", "chI.2"]
    errors = apparatus.check(tmp_path)["errors"]
    assert {e["run"] for e in errors if e["rule"] == "fragment-collision"} == {
        "chI.1", "chI.2"}


def test_a_printed_number_parts_twins_and_names_an_untitled_item():
    """The 1900 Materials titles dozens of its numbered items «Сказка.», so the number
    leads the address. An item with a number and no title still has one."""
    toc = [{"level": 1, "chapter": "I", "number": "I", "title": "Тексты", "id": "secI"},
           {"level": 2, "chapter": "I", "number": "18", "title": "Сказка.", "id": "n18"},
           {"level": 2, "chapter": "I", "number": "30", "title": "Сказка.", "id": "n30"},
           {"level": 2, "chapter": "I", "number": "168", "title": "", "id": "n168"}]
    frags, collisions = chapters.fragments(toc)
    assert collisions == []
    assert (frags["n18"], frags["n30"], frags["n168"]) == (
        "18-skazka", "30-skazka", "168")


def test_a_heading_carries_its_fragment_and_its_old_id(tmp_path, client):
    """So that a `#chI.1` already out in the world still lands."""
    _toc_with_sections(tmp_path)
    page(tmp_path, "1-003", _opens("chI") + '<milestone unit="section" n="chI.1" '
                                            'resp="#mz"/><p>Text.</p>')
    body = client().get("/edition/chapter/i/names-and-habitat").text
    assert ('<span class="milestone legacy" id="chI.1"></span>'
            '<h2 class="milestone section" id="names">') in body
    assert '<span class="milestone legacy" id="chI"></span>' in body
    assert 'id="i-names-and-habitat"' in body


def test_a_chapter_by_number_forwards_to_its_name(tmp_path, client):
    """`See Chapter XII.` links the number, since the page cannot know the name. A run
    id is not an address."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    c = client()
    r = c.get("/edition/run/chI", follow_redirects=False)
    assert r.status_code == 404 and "/chapter/i/chapter-i" in r.text
    for name in ("I", "i", "i/a-title-since-amended", "I/chapter-i", "i/CHAPTER-I"):
        r = c.get(f"/edition/chapter/{name}", follow_redirects=False)
        assert (r.status_code, r.headers["location"]) == (
            302, "/edition/chapter/i/chapter-i#i-chapter-i"), name
    r = c.get("/edition/chapter/i/chapter-i", follow_redirects=False)
    assert r.status_code == 200 and "Text." in r.text


def test_an_underived_chapters_name_does_not_forward_to_itself(tmp_path, client):
    """Chapter II never opens, so chapter I has no run, and its name resolves to the
    leaf its head is on."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    c = client()
    for name in ("i/chapter-i", "I"):
        r = c.get(f"/edition/chapter/{name}", follow_redirects=False)
        assert r.headers["location"] == "/edition/page/1#i-chapter-i", name


@pytest.mark.parametrize("name", ["IX", "ix/chapter-ix", "zz/nothing", "i-chapter-i", ""])
def test_a_name_the_contents_does_not_hold_is_refused(tmp_path, client, name):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    r = client().get(f"/edition/chapter/{name}", follow_redirects=False)
    assert r.status_code == 404


def test_shared_text_is_titled_by_the_tocs_neighbour_across_a_gap(tmp_path, client):
    """III has no opener, so neither it nor II derives. IV's first leaf carries III's
    tail, not that of I, the nearest derived chapter."""
    _toc(tmp_path, "chI", "chII", "chIII", "chIV")
    page(tmp_path, "1-001", _opens("chI"))
    page(tmp_path, "1-003", _opens("chII"))
    page(tmp_path, "1-006", _opens("chIV", before="<p>Tail of three.</p>"))
    body = client().get("/edition/chapter/iv/chapter-iv").text
    # A label and no link: the neighbour has no run to send a reader to.
    assert "<span class='other-label'>← from III. Chapter III</span>" in body
    assert "← from I. Chapter I" not in body
    grey = body[body.index("<div class='other-text'>"):body.index('id="chIV"')]
    assert "Tail of three." in grey


def test_a_chapter_with_no_text_of_its_own_derives_no_run(tmp_path):
    """Its head and the next one's stand together. A run of no leaves would break its
    readers, which all index into it."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", '<pb n="1"/><milestone unit="chapter" n="chI" resp="#mz"/>'
                            '<milestone unit="chapter" n="chII" resp="#mz"/><p>Text.</p>')
    runs, problems = chapters.derive(tmp_path)
    assert [r["id"] for r in runs] == ["chII"]
    assert [(p["chapter"], p["rule"]) for p in problems] == [("chI", "no-text")]


def test_sweeps_over_the_text_reach_the_inside_of_a_chapter(tmp_path, client):
    """Search and an entity's mentions walk the leaves, not the listing, where a
    chapter is one entry."""
    from test_entities import entry

    entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>walrus at '
                            '<rs ref="place:markova" resp="#mz">Markova</rs>.</p>')
    c = client()
    at = "/edition/chapter/i/chapter-i#folio-2' title='scan 1-004'>p. 2</a>"
    assert at in c.get("/edition/search?q=walrus").text
    assert at in c.get("/edition/entity/place/markova").text


def test_the_index_counts_leaves_and_not_the_listing(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>More.</p>')
    _exempt(tmp_path, "1-001", kind="cover")
    assert "2 pages" in client().get("/edition/").text


def test_a_division_between_two_on_one_leaf_keeps_its_row(tmp_path, client):
    """I and III land on one leaf and II on none: the Contents still shows II."""
    _toc(tmp_path, "chI", "chII", "chIII")
    page(tmp_path, "1-003", '<pb n="1"/><milestone unit="chapter" n="chI" resp="#mz"/>'
                            '<p>a</p><milestone unit="chapter" n="chIII" resp="#mz"/><p>b</p>')
    assert "Chapter II<" in client().get("/edition/").text


def test_the_search_cap_holds_across_pages_and_says_so(tmp_path, client):
    for i in range(3, 8):
        page(tmp_path, f"1-{i:03d}", f'<pb n="{i}"/><p>{"walrus " * 90}</p>')
    body = client().get("/edition/search?q=walrus").text
    assert body.count("<mark>") == 200 and "the first 200 in the text" in body


def _paras(body: str) -> list[str]:
    """The article's paragraphs, as text with tags stripped."""
    art = body[body.index("run-chapter"):body.index("</article>")]
    # The page mark is drawn in the margin, not read as part of the sentence.
    art = re.sub(r"""<span class=["']leaf-at["'].*?</a>(<span class=["']run-tag["']>[^<]*</span>)?</span>""",
                 "", art, flags=re.S)
    return [re.sub(r"<[^>]+>", "", p).split() for p in
            re.findall(r"<p\b[^>]*>(.*?)</p>", art, re.S)]


def test_a_paragraph_the_leaf_break_cut_is_one_paragraph(tmp_path, client):
    """The next leaf says it continues (`zone-opens: continued`), so the halves are one
    `<p>` with the page mark inside it."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI") + "<p>The reindeer of the</p>")
    page(tmp_path, "1-004", '<pb n="2"/><!-- zone-opens: continued (z) -->'
                            "<p>tundra are small.</p><p>A new one.</p>")
    body = client().get("/edition/chapter/i/chapter-i").text
    paras = _paras(body)
    assert ["The", "reindeer", "of", "the", "tundra", "are", "small."] in paras
    assert ["A", "new", "one."] in paras
    at = _at(body, "leaf-1-004")
    assert body.rindex("of the", 0, at) > body.rindex("<p", 0, at)
    assert body.index("tundra", at) < body.index("</p>", at)


def test_the_turn_carries_a_labelled_page_break(tmp_path, client):
    """EPUB's page list and screen readers read `doc-pagebreak`. The element is empty
    because the role is a separator and may hold no links."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI") + "<p>The reindeer of the</p>")
    page(tmp_path, "1-004", '<pb n="2"/><!-- zone-opens: continued (z) -->'
                            "<p>tundra are small.</p>")
    body = client().get("/edition/chapter/i/chapter-i").text
    # Re-serialized by the join (`edition._chapter_body`), so lxml's quoting.
    brk = '<span role="doc-pagebreak" id="folio-2" aria-label="2"></span>'
    assert brk in body
    at = body.index(brk)
    assert body.rindex("of the", 0, at) > body.rindex("<p", 0, at)
    assert body.index("tundra", at) < body.index("</p>", at)


def test_a_fresh_paragraph_is_not_joined(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI") + "<p>Ends here.</p>")
    page(tmp_path, "1-004", '<pb n="2"/><!-- zone-opens: fresh (z) -->'
                            "<p>Begins here.</p>")
    paras = _paras(client().get("/edition/chapter/i/chapter-i").text)
    assert ["Ends", "here."] in paras
    assert not any("Ends" in p and "Begins" in p for p in paras)


def test_a_plate_between_the_halves_moves_above_the_paragraph(tmp_path, client):
    """`tei generate`'s rule for a figure the prose runs past."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI") + "<p>Half of a</p>")
    _exempt(tmp_path, "1-004")
    page(tmp_path, "1-005", '<pb n="2"/><!-- zone-opens: continued (z) -->'
                            "<p>sentence.</p>")
    body = client().get("/edition/chapter/i/chapter-i").text
    assert any(p[:3] == ["Half", "of", "a"] and "sentence." in p for p in _paras(body))
    assert _at(body, "leaf-1-004") < body.index("Half of a")


def test_a_gap_is_never_joined_across(tmp_path, client):
    """Nothing says what an unread leaf's text did."""
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI") + "<p>Half of a</p>")
    draft(tmp_path, "1-004", '<pb n="2"/><p>hidden</p>')
    page(tmp_path, "1-005", '<pb n="3"/><!-- zone-opens: continued (z) -->'
                            "<p>sentence.</p>")
    paras = _paras(client().get("/edition/chapter/i/chapter-i").text)
    assert not any("Half" in p and "sentence." in p for p in paras)



def test_the_listing_keeps_a_chapter_whose_opener_is_unread(tmp_path, client):
    """The head stands for the run whenever any leaf of it can be shown."""
    _toc(tmp_path, "chI")
    draft(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-004", '<pb n="2"/><p>x</p>')
    body = client().get("/edition/").text
    assert "1-003" in body
    assert "/edition/page/1-004" not in body


# ------------------------------------------------------------- the outline


def _toc_with_sections(root: Path) -> None:
    """Chapter I with a section and a subsection under it, and chapter II."""
    root.joinpath("edition").mkdir(parents=True, exist_ok=True)
    root.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "I", "title": "Names and Habitat",
         "page_start": 10, "id": "chI"},
        {"level": 2, "chapter": "I", "number": None, "title": "Names",
         "page_start": 10, "id": "chI.1"},
        {"level": 3, "chapter": "I", "number": None, "title": "Ancient Names",
         "page_start": 11, "id": "chI.1.1"},
        {"level": 1, "chapter": "II", "number": "II", "title": "Trade",
         "page_start": 20, "id": "chII"},
    ]}), encoding="utf-8")


def _li(body: str, marker: str) -> str:
    """The outline row that contains `marker`, with the sections' `<li>`s inside it."""
    outline = body.split("<ul class='outline'>")[1].split("</div>")[0]
    items = re.split(r"(?=<li class='ol-)", outline)[1:]
    hits = [it for it in items if marker in it]
    assert len(hits) == 1, f"{len(hits)} rows carry {marker!r}"
    return hits[0]


def test_the_index_nests_a_chapters_sections_under_its_row(tmp_path, client):
    _toc_with_sections(tmp_path)
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-005", _opens("chII"))
    body = client().get("/edition/").text
    row = _li(body, "Names and Habitat")
    assert "href='/edition/chapter/i/names-and-habitat'" in row
    assert "<span class='toc-num'>I.</span>" in row
    assert "toc-d2" in row and ">Names<" in row
    assert "toc-d3" in row and "Ancient Names" in row
    assert "Trade" not in row
    assert body.index("Names and Habitat") < body.index(" Trade</a>")



def test_a_division_nothing_places_keeps_its_place_and_says_so(tmp_path, client):
    """III opens nowhere, so neither it nor II derives a run. II's milestone still
    places it; III is listed where the Contents puts it, with no leaf claimed."""
    _toc(tmp_path, "chI", "chII", "chIII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-005", _opens("chII"))
    body = client().get("/edition/").text
    assert "href='/edition/chapter/i/chapter-i'" in body
    two, three = _li(body, "Chapter II<"), _li(body, "Chapter III<")
    assert two.startswith("<li class='ol-page'>")
    assert "href='/edition/page/1-005'" in two and "not located" not in two
    assert three.startswith("<li class='ol-toc'>")
    assert "not located" in three and "href=" not in three
    assert body.index("Chapter I<") < body.index("Chapter II<") < body.index("Chapter III<")



def test_the_outline_heads_each_part(tmp_path, client):
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "2-003", _opens("chII"))
    body = client().get("/edition/").text
    assert body.index("<h4>Part I</h4>") < body.index("Chapter I<") \
        < body.index("<h4>Part II</h4>") < body.index("Chapter II")


def _titled(root: Path, *titles: str) -> None:
    (root / "tei").mkdir(exist_ok=True)
    (root / "tei" / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><listBibl type="parts">'
        + "".join(f'<bibl n="{n}"><title level="a">{t}</title></bibl>'
                  for n, t in enumerate(titles, 1))
        + "</listBibl></teiHeader>", encoding="utf-8")


def _restarting(root: Path) -> None:
    """Two parts, each with a chapter I."""
    _titled(root, "Myths", "Life")
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / "edition" / "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "I", "title": f"Chapter of {n}", "part": n,
         "page_start": 10 * n, "id": f"sec{n}.I"} for n in (1, 2)]}), encoding="utf-8")
    page(root, "1-003", _opens("sec1.I"))
    page(root, "2-003", _opens("sec2.I")
         + '<p>See Chapter <ref type="chapter" n="I" resp="#mz">I</ref> and Part I, Chapter '
           '<ref type="chapter" n="I" cRef="Part I" resp="#mz">I</ref>.</p>')


def test_numbers_that_begin_again_name_a_chapter_with_its_part(tmp_path, client):
    _restarting(tmp_path)
    assert [r["slug"] for r in chapters.runs(tmp_path)] == [
        "part-1/i-chapter-of-1", "part-2/i-chapter-of-2"]
    c = client()
    for name, goes_to in (("part-2/i", "part-2/i-chapter-of-2"),
                          ("part-1/i-a-title-since-amended", "part-1/i-chapter-of-1")):
        r = c.get(f"/edition/chapter/{name}", follow_redirects=False)
        assert r.headers["location"].startswith(f"/edition/chapter/{goes_to}#"), name
    for name in ("i", "part-3/i", "part-1", "part-1/ii"):
        assert c.get(f"/edition/chapter/{name}", follow_redirects=False).status_code == 404, name


def test_a_cited_chapter_is_the_pages_own_parts_unless_the_print_says(tmp_path, client):
    _restarting(tmp_path)
    body = client().get("/edition/chapter/part-2/i-chapter-of-2").text
    assert re.findall(r'class="chapref"[^>]*href="([^"]+)"', body) == [
        "/edition/chapter/part-2/i", "/edition/chapter/part-1/i"]


def test_each_part_is_headed_by_its_title_and_the_panel_tells_two_chapters_apart(
        tmp_path, client):
    _restarting(tmp_path)
    c = client()
    body = c.get("/edition/").text
    assert "<h4>Part I. Myths</h4>" in body and "<h4>Part II. Life</h4>" in body
    panel = c.get("/edition/chapter/part-2/i-chapter-of-2").text
    assert "<li class='toc-part'>Part I. Myths</li>" in panel
    assert "<li class='toc-part'>Part II. Life</li>" in panel


def test_the_panel_heads_the_parts_of_a_book_whose_contents_do_not_print_them(
        tmp_path, client):
    _toc(tmp_path, "chI", "chII")
    _titled(tmp_path, "Life", "Religion")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "2-003", _opens("chII"))
    panel = client().get("/edition/chapter/i/chapter-i").text
    assert panel.index("<li class='toc-part'>Part I. Life</li>") \
        < panel.index("<li class='toc-part'>Part II. Religion</li>")


def test_a_part_alone_does_not_change_a_chapters_address(tmp_path):
    """Numbered through the book: the Contents may say the parts, and no address does."""
    _toc(tmp_path, "chI", "chII")
    p = tmp_path / "edition" / "toc.json"
    doc = json.loads(p.read_text())
    for n, e in enumerate(doc["entries"], 1):
        e["part"] = n
    p.write_text(json.dumps(doc))
    assert [chapters.slug(e) for e in chapters.load_toc(tmp_path)] == [
        "i/chapter-i", "ii/chapter-ii"]


# ---------------------------------------------------------- the outline's rows


def _front(root: Path, *entries: tuple[str, int]) -> None:
    """A ToC of level-0 divisions: no run derives from one, and the folio index places
    it on a page row."""
    root.joinpath("edition").mkdir(parents=True, exist_ok=True)
    root.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 0, "chapter": None, "number": None, "title": title,
         "page_start": at, "id": f"front.{title.lower()}"}
        for title, at in entries]}), encoding="utf-8")


def _raster(root: Path, ref: str, size: tuple[int, int] = (1000, 1400)) -> None:
    from PIL import Image
    p = root / "scans" / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", size, 255).save(p)


def test_a_blank_leaves_the_outline_and_the_walk_and_keeps_its_address(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-001", '<pb n="1"/><p>x</p>')
    _exempt(tmp_path, "1-002", kind="blank")
    page(tmp_path, "1-003", _opens("chI"))
    c = client()
    outline = c.get("/edition/").text.split("<ul class='outline'>")[1]
    assert "1-002" not in outline
    blank = c.get("/edition/page/1-002")
    assert blank.status_code == 200
    one = c.get("/edition/page/1-001").text
    assert "/edition/page/1-002'" not in one
    assert _walk(one, "next") == ("/edition/chapter/i/chapter-i", "I. Chapter I →")
    assert _walk(blank.text, "next") == _walk(one, "next")


def test_a_leaf_of_apparatus_in_no_run_is_passed_over_as_a_blank_is(tmp_path, client):
    """A bare `PLATE I.` before its plate: no row, no step, no word in the chapter."""
    _toc(tmp_path, "chI", "chII")
    page(tmp_path, "1-001", '<pb n="1"/><p>x</p>')
    _exempt(tmp_path, "1-002", "1-004", "1-006", kind="apparatus")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-005", '<pb n="3"/><p>More.</p>')
    page(tmp_path, "1-007", _opens("chII"))
    c = client()
    assert "1-002" not in c.get("/edition/").text.split("<ul class='outline'>")[1]
    assert _walk(c.get("/edition/page/1-001").text, "next")[1] == "I. Chapter I →"
    one = _chapter(c, "i")
    assert "More." in one and "<span class='leaf-tag'>" not in one
    assert _at(one, "leaf-1-004") and "leaf-1-006" not in one
    assert _walk(one, "next")[1] == "II. Chapter II →"
    assert c.get("/edition/page/1-006", follow_redirects=False).status_code == 200


def test_a_blank_with_a_division_on_it_keeps_its_row(tmp_path, client):
    """Dropping it would drop a Contents entry with it."""
    _front(tmp_path, ("Intro", 1))
    page(tmp_path, "1-021", '<pb n="1"/><p>x</p>')
    _exempt(tmp_path, "1-021", kind="blank")
    row = _li(client().get("/edition/").text, "Intro<")
    assert row.startswith("<li class='ol-leaf'>") and "1-021" in row


def test_covers_share_a_row_across_a_blank_and_not_across_a_part(tmp_path, client):
    _toc(tmp_path, "chI")
    _exempt(tmp_path, "1-001", "1-003", "2-001", kind="cover")
    _exempt(tmp_path, "1-002", kind="blank")
    page(tmp_path, "1-004", _opens("chI"))
    body = client().get("/edition/").text
    first = _li(body, "thumb/1-001.jpg")
    assert first.startswith("<li class='ol-covers'") and "thumb/1-003.jpg" in first
    assert "thumb/2-001.jpg" in _li(body, "/thumb/2-001.jpg") and ">2-001<" not in first
    assert "src='/edition/thumb/1-003.jpg'" in first
    # Each opens its scan over the page, and the row is one set to walk.
    assert "data-lightbox-group" in first
    assert "data-lightbox='/edition/page/1-003.png'" in first


def test_a_cover_with_a_division_on_it_is_a_row_of_its_own(tmp_path, client):
    _front(tmp_path, ("Intro", 1))
    page(tmp_path, "1-021", '<pb n="1"/><p>x</p>')
    _exempt(tmp_path, "1-021", kind="cover")
    row = _li(client().get("/edition/").text, "Intro<")
    assert row.startswith("<li class='ol-leaf'>")
    assert "ol-thumb-cover" in row and "/edition/thumb/1-021.jpg" in row


def test_the_map_is_a_picture_on_its_row(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    _exempt(tmp_path, "1-005", kind="map")
    row = _li(client().get("/edition/").text, "thumb/1-005.jpg")
    assert "ol-thumb-map" in row and "/edition/thumb/1-005.jpg" in row


def test_the_bar_links_the_books_map_where_it_has_one(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    assert ">Map</a>" not in client().get("/edition/").text
    _exempt(tmp_path, "1-005", kind="map")
    body = client().get("/edition/").text
    assert "href='/edition/page/1-005'>Map</a>" in body
    # The bar and the thumbnail both open it over the page, as the scan here.
    assert body.count("data-lightbox='/edition/page/1-005.png'") == 2


def test_the_map_opens_as_its_two_layers_where_they_are_built(tmp_path, client):
    from PIL import Image
    _exempt(tmp_path, "1-005", kind="map")
    master = tmp_path / "edition" / "page-img" / "chukchi-1-005.png"
    layers = tmp_path / "mz" / "page-img"
    master.parent.mkdir(parents=True)
    layers.mkdir(parents=True)
    Image.new("RGB", (8, 8)).save(master)
    Image.new("RGB", (8, 8)).save(layers / "chukchi-1-005.colour.jpg")
    Image.new("L", (8, 8)).save(layers / "chukchi-1-005.lines.png")
    body = client().get("/edition/").text
    assert "data-lightbox='/edition/leaf/1-005/lines.png'" in body
    assert "data-lightbox-under='/edition/leaf/1-005/colour.jpg'" in body
    assert "data-full='/edition/leaf/1-005.png'" in body


def test_every_page_loads_the_one_script_and_no_other_of_the_readers(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-050", '<pb n="1"/><p>x</p>')
    c = client()
    for url in ("/edition/", "/edition/lexicon", "/edition/entities",
                "/edition/annotations", "/edition/page/1-050", "/edition/chapter/i/chapter-i"):
        body = c.get(url).text
        assert body.count("js/edition.js") == 1, url
        # The omnibar is named, for when it is asked for, and not loaded.
        scripts = set(re.findall(r"<script[^>]* src=\"[^\"]*js/(\w+)\.js", body))
        assert scripts <= {"edition", "entry", "issues"}, (url, scripts)


def _alphabet_run(root: Path) -> None:
    (root / "edition").mkdir(parents=True, exist_ok=True)
    (root / "edition" / "alphabet.json").write_text(json.dumps({"sorts": []}), encoding="utf-8")
    (root / "edition" / "runs.json").write_text(json.dumps({"runs": [
        {"id": "alphabet", "kind": "alphabet", "title": "Alphabet", "refs": ["1-030"],
         "source": "edition/alphabet.json"}]}), encoding="utf-8")


def test_the_key_opens_over_the_page_except_on_its_own(tmp_path, client):
    _alphabet_run(tmp_path)
    page(tmp_path, "1-003", '<pb n="1"/><p>x</p>')
    c = client()
    assert "data-modal='/edition/partial/alphabet'" in c.get("/edition/").text
    own = c.get("/edition/run/alphabet")
    assert own.status_code == 200 and "data-modal" not in own.text
    bare = c.get("/edition/partial/alphabet")
    assert bare.status_code == 200 and "<html" not in bare.text
    assert "run-alphabet" in bare.text


def test_a_book_with_no_key_has_no_fragment_of_one(tmp_path, client):
    page(tmp_path, "1-003", '<pb n="1"/><p>x</p>')
    c = client()
    assert c.get("/edition/partial/alphabet").status_code == 404
    assert "data-modal" not in c.get("/edition/").text


def test_a_page_joins_the_division_before_it(tmp_path, client):
    """`1-022` under *Introductory*: one row for the division, not one per page."""
    _front(tmp_path, ("Intro", 1), ("Auth", 3))
    page(tmp_path, "1-021", '<pb n="1"/><p>x</p>')
    page(tmp_path, "1-022", '<pb n="2"/><p>x</p>')
    page(tmp_path, "1-023", '<pb n="3"/><p>x</p>')
    body = client().get("/edition/").text
    row = _li(body, "Intro<")
    assert "href='/edition/page/1'" in row
    assert body.count("<li class='ol-page'>") == 2
    # Located by its first leaf, as a Contents entry is: one number, not two.
    assert row.count("class='ol-at'") == 1 and "scan 1-022" not in body


def test_a_joined_row_of_signed_pages_says_no_count(tmp_path, client):
    _front(tmp_path, ("Intro", 1), ("Auth", 3))
    for ref, n in (("1-021", 1), ("1-022", 2), ("1-023", 3)):
        page(tmp_path, ref, f'<pb n="{n}"/><p>x</p>')
    body = client().get("/edition/").text
    row = _li(body, "Intro<")
    assert "scan 1-022" not in body and "collated" not in row


@pytest.mark.parametrize("hole", ["gap", "leaf"])
def test_a_page_does_not_join_across_a_hole(tmp_path, client, hole):
    _front(tmp_path, ("Intro", 1), ("Auth", 3))
    page(tmp_path, "1-021", '<pb n="1"/><p>x</p>')
    if hole == "leaf":
        _exempt(tmp_path, "1-022")
    page(tmp_path, "1-023", '<pb n="2"/><p>x</p>')
    page(tmp_path, "1-024", '<pb n="3"/><p>x</p>')
    body = client().get("/edition/").text
    assert "scan 1-023" not in _li(body, "Intro<")
    assert _li(body, "scan 1-023").startswith("<li class='ol-page'>")


def test_a_page_does_not_join_when_the_next_entry_is_unplaced(tmp_path, client):
    """"Lost" might open on this very leaf, so the span has no known end."""
    _front(tmp_path, ("Intro", 1), ("Lost", 99))
    page(tmp_path, "1-021", '<pb n="1"/><p>x</p>')
    page(tmp_path, "1-022", '<pb n="2"/><p>x</p>')
    body = client().get("/edition/").text
    assert "scan 1-022" not in _li(body, "Intro<")
    assert _li(body, "scan 1-022").startswith("<li class='ol-page'>")


def test_a_row_shows_its_folio_and_the_scan_only_where_none_is_known(tmp_path, client):
    _toc(tmp_path, "chI")
    page(tmp_path, "1-003", _opens("chI"))
    page(tmp_path, "1-002", "<p>no folio printed</p>")
    body = client().get("/edition/").text
    row = _li(body, "Chapter I<")
    assert "title='scan 1-003'>1</a>" in row and ">1-003<" not in row
    assert ">page before p. 1</a>" in _li(body, "/edition/page/1-002")



def _jpeg(resp):
    from io import BytesIO

    from PIL import Image
    assert resp.status_code == 200 and resp.headers["content-type"] == "image/jpeg"
    with Image.open(BytesIO(resp.content)) as im:
        return im.format, im.size


def test_a_thumbnail_is_a_jpeg_of_its_kinds_width(tmp_path, client):
    _exempt(tmp_path, "1-001", kind="cover")
    _exempt(tmp_path, "1-005", kind="map")
    _raster(tmp_path, "1-001")
    _raster(tmp_path, "1-005")
    c = client()
    assert _jpeg(c.get("/edition/thumb/1-001.jpg")) == ("JPEG", (100, 140))
    assert _jpeg(c.get("/edition/thumb/1-005.jpg")) == ("JPEG", (720, 1008))


def test_a_thumbnail_prefers_the_editors_leaf(tmp_path, client):
    from PIL import Image
    _exempt(tmp_path, "1-005", kind="map")
    _raster(tmp_path, "1-005")
    master = tmp_path / "edition" / "page-img" / "chukchi-1-005.png"
    master.parent.mkdir(parents=True)
    Image.new("RGB", (2000, 1000), "red").save(master)
    assert _jpeg(client().get("/edition/thumb/1-005.jpg"))[1] == (720, 360)


def test_only_the_kinds_the_index_shows_small_have_a_thumbnail(tmp_path, client):
    _exempt(tmp_path, "1-002", kind="blank")
    page(tmp_path, "1-003", '<pb n="1"/><p>x</p>')
    _exempt(tmp_path, "1-009", kind="cover")      # ruled, and no raster to shrink
    _raster(tmp_path, "1-002")
    _raster(tmp_path, "1-003")
    for ref in ("1-002", "1-003", "1-009"):
        assert client().get(f"/edition/thumb/{ref}.jpg").status_code == 404, ref


def test_a_numbered_text_redirects_to_its_run_naming_no_fragment(tmp_path, client):
    """With no fragment of its own, the redirect keeps the `#c-12` a reader came with."""
    tmp_path.joinpath("edition").mkdir(parents=True, exist_ok=True)
    tmp_path.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "4", "title": "Four",
         "page_start": 10, "id": "n4"}]}), encoding="utf-8")
    page(tmp_path, "1-003", _opens("n4"))
    c = client()
    r = c.get("/edition/text/4", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/edition/chapter/i/four"
    assert c.get("/edition/text/8712", follow_redirects=False).status_code == 404


def test_a_shared_leaf_s_other_text_keeps_no_note_ids(tmp_path, client):
    """Text 3 opens on the leaf where text 2's notes end, and every text numbers its
    notes from 1: text 2's `c-1` would catch a link to text 3's."""
    tmp_path.joinpath("edition").mkdir(parents=True, exist_ok=True)
    tmp_path.joinpath("edition", "toc.json").write_text(json.dumps({"entries": [
        {"level": 1, "chapter": "I", "number": "2", "title": "Two",
         "page_start": 10, "id": "n2"},
        {"level": 1, "chapter": "I", "number": "3", "title": "Three",
         "page_start": 11, "id": "n3"}]}), encoding="utf-8")
    note = ('<ab type="commentary"><note type="commentary" n="1" place="end">'
            '<label>1 (стр. 1).</label> {}.</note></ab>')
    page(tmp_path, "1-003", _opens("n2"))
    page(tmp_path, "1-004", '<pb n="11"/>' + note.format("Of text two")
         + '<milestone unit="chapter" n="n3" resp="#mz"/><p>Text.</p>'
         + note.format("Of text three"))
    body = client().get("/edition/chapter/i/three").text
    ids = re.findall(r"""id=["']c-1["']""", body)
    assert len(ids) == 1
    assert "Of text three" in body[_at(body, "c-1"):]
