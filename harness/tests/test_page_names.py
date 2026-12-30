"""What a leaf is called to a reader, and the pages authored prose cites by their scan."""
from __future__ import annotations

from harness import folios
from harness.page_names import Book, Citer, Name, Names, names

RUNS = [{"id": "foreword", "title_en": "Foreword", "refs": ["1-001"], "slug": "front/foreword"},
        {"id": "introduction", "title_en": "Introduction", "refs": ["1-002", "1-003"],
         "slug": "front/introduction"},
        {"id": "place-names", "title": "Place Names", "refs": ["1-007"], "slug": "part-1/names"}]


def _names(tmp_path, monkeypatch) -> Names:
    monkeypatch.setattr("harness.zones.load_splits", lambda root: {
        "1-004": "plate", "1-005": "blank", "1-006": "blank"})
    folios.record("1-002", "I", False, tmp_path)
    index = {"vi": [{"ref": "1-001", "witness": "tei"}, {"ref": "1-003", "witness": "tei"}],
             "i": [{"ref": "1-002", "witness": "leaf"}]}
    return names(tmp_path, index, RUNS, [f"1-00{n}" for n in range(1, 8)],
                 lambda ref: ref != "1-006")


def test_a_leaf_goes_by_its_number_and_else_by_what_it_is(tmp_path, monkeypatch):
    got = _names(tmp_path, monkeypatch)
    assert {r: n.said for r, n in got.items()} == {
        "1-001": "p. VI (Foreword)", "1-002": "p. I", "1-003": "p. VI (Introduction)",
        "1-004": "plate after p. VI", "1-005": "blank after p. VI",
        "1-006": "blank after p. VI (2)", "1-007": "Place Names"}
    assert got["1-002"].scan == "scan 1-002; the page does not print its number"
    assert got["1-003"].url == "/chapter/front/introduction#folio-vi"
    assert got["1-006"].url == ""                       # a leaf no view shows
    assert got["9-999"] == Name("", "9-999", "scan 9-999", "")


def _citer(bare=None) -> Citer:
    book = Names({f"1-0{n}": Name(str(n - 20), f"p. {n - 20}", f"scan 1-0{n}", f"/p#{n - 20}")
                  for n in range(48, 54)})
    book["1-060"] = Name("", "Map", "scan 1-060", "/map")
    far = Names({"1-031": Name("XI", "p. XI", "scan 1-031", "/x")})
    books = {"chukchi": Book("The Chukchee", book, lambda _, n: "/edition" + n.url),
             "chukchi-materials": Book("Materials", far, lambda _, n: "/m" + n.url)}
    return Citer("chukchi", books.get, bare)


def _plain(html: str) -> str:
    import re
    return re.sub(r"</?a[^>]*>", "", html)


def test_a_cited_scan_is_said_as_its_page_and_linked():
    assert _citer()("(chukchi-1-048), a") == (
        '(<a class="pageref" href="/edition/p#28" title="scan 1-048">p. 28</a>), a')


def test_pages_cited_together_are_said_together():
    said = lambda s: _plain(_citer()(s))
    assert said("(chukchi-1-048 to chukchi-1-053)") == "(pp. 28–33)"
    assert said("chukchi-1-048, chukchi-1-050 and chukchi-1-052.") == "pp. 28, 30 and 32."
    assert said("chukchi-1-048, and at chukchi-1-050") == "p. 28, and at p. 30"
    assert said("chukchi-1-048, chukchi-1-060") == "p. 28, Map"
    assert said("p. chukchi-1-048; scans chukchi-1-049") == "p. 28; p. 29"


def test_another_books_page_names_the_book():
    assert _citer()("chukchi-materials-1-031") == (
        '<em>Materials</em>, <a class="pageref" target="_blank" href="/m/x" '
        'title="scan 1-031">p. XI</a>')


def test_a_code_the_book_does_not_have_is_left_alone():
    assert _citer()("chukchi-9-999, koryak-1-048") == "chukchi-9-999, koryak-1-048"


def test_a_bare_code_is_a_page_only_where_that_is_said():
    assert _plain(_citer()("(1-048)")) == "(1-048)"
    assert _plain(_citer(lambda _: True)("(1-048, 1-049), pp. 1-052")) == "(pp. 28, 29), pp. 1-052"
    assert _plain(_citer(lambda ref: ref == "1-048")("1-048 x 1-049")) == "p. 28 x 1-049"
