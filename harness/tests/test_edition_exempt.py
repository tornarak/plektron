"""Pages a human ruled not a text page, in the reading view. They never get a `tei/`
page, and the edition serves them all the same.

The kind is read (`zones.LEAF_KINDS`), never inferred from figure boxes, from a
neighbouring leaf or from what the page looks like.
"""
from __future__ import annotations

from pathlib import Path

from conftest import write_captions

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"
TEI_NS = "http://www.tei-c.org/ns/1.0"


def _exempt_lst(root: Path, *refs: str, kind: str = "plate") -> None:
    """Rule these leaves, all as one kind. A `plate` shows its figure crops."""
    p = root / "gt" / "zones" / f"_{kind}.lst"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(f"chukchi-{r}.xml\n" for r in refs), encoding="utf-8")


def _fig_alto(root: Path, ref: str, blocks) -> None:
    p = root / "gt" / "fig" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(
        f'<TextBlock ID="{i}" TAGREFS="{"BT77" if lab.endswith("FigDesc") else "BT78"}"'
        f' HPOS="{x}.0" VPOS="{y}.0" WIDTH="{w}.0" HEIGHT="{h}.0"/>'
        for i, lab, x, y, w, h in blocks)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout><Page WIDTH="2824" HEIGHT="3897">'
        f"<PrintSpace>{body}</PrintSpace></Page></Layout><Tags>"
        '<OtherTag ID="BT77" TYPE="type" LABEL="GraphicZone-FigDesc"/>'
        '<OtherTag ID="BT78" TYPE="type" LABEL="GraphicZone"/>'
        "</Tags></alto>", encoding="utf-8")


def _readings(root: Path, blocks: dict[str, str]) -> None:
    write_captions(root, blocks)


def _tei(root: Path, ref: str, body: str) -> None:
    p = root / "tei" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc><titleStmt><title>t</title>'
        "</titleStmt><publicationStmt><p>p</p></publicationStmt>"
        "<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"
        f"<text><body>{body}</body></text></TEI>", encoding="utf-8")


def _raster(root: Path, ref: str) -> None:
    from PIL import Image
    p = root / "scans" / f"chukchi-{ref}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("L", (2824, 3897), 255).save(p)


def _app(root, drafts: bool = False):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    return TestClient(create_app(root, Sessions(root=root), editor="edition"))


# -- the two shapes -----------------------------------------------------------

def test_an_exempt_page_with_figures_shows_them(tmp_path):
    # A plate's caption stands rotated to the right of its picture; to the left it
    # pairs with nothing (`figures._gap`).
    _exempt_lst(tmp_path, "1-049")
    _fig_alto(tmp_path, "1-049", [
        ("fig_1-049_001", "GraphicZone", 400, 2400, 1800, 900),
        ("fig_1-049_002", "GraphicZone-FigDesc", 2250, 2400, 90, 460),
        ("fig_1-049_003", "GraphicZone", 400, 600, 1800, 900),
        ("fig_1-049_004", "GraphicZone-FigDesc", 2250, 600, 90, 460)])
    _readings(tmp_path, {"1-049|002": "Fig. 2. Village Nuˊnligren.",
                         "1-049|004": "Fig. 1. Village Uñiˊsak."})
    _raster(tmp_path, "1-049")

    r = _app(tmp_path).get("/edition/page/1-049")
    assert r.status_code == 200
    assert "/edition/fig/1-049/001.png" in r.text
    assert "/edition/fig/1-049/003.png" in r.text
    # The served caption is NFD, and this file's literal is precomposed.
    import re
    import unicodedata
    # The visible words: the native one is a link of its own.
    shown = unicodedata.normalize("NFD", re.sub(r"<[^>]+>", "", r.text))
    assert unicodedata.normalize("NFD", "Village Uñiˊsak") in shown, \
        "the caption comes with the picture"
    assert "whole-scan" not in r.text


def test_a_leaf_with_no_figures_shows_the_whole_leaf(tmp_path):
    """The kind chooses the framing; `gt/fig/` decides whether there are crops."""
    _exempt_lst(tmp_path, "1-050", kind="cover")
    _readings(tmp_path, {})
    _raster(tmp_path, "1-050")

    r = _app(tmp_path).get("/edition/page/1-050")
    assert r.status_code == 200
    assert "whole-scan" in r.text
    assert "/edition/page/1-050.png" in r.text


def test_a_blank_is_still_served_but_not_at_plate_size(tmp_path):
    """"Blank" is a ruling, and the reader can look at the paper behind it."""
    _exempt_lst(tmp_path, "1-050", kind="blank")
    _readings(tmp_path, {})
    _raster(tmp_path, "1-050")

    text = _app(tmp_path).get("/edition/page/1-050").text
    assert "whole-scan blank-leaf" in text
    assert "/edition/page/1-050.png" in text, "the paper is still reachable"
    assert "/edition/fig/" not in text


def test_the_page_says_the_kind_the_store_holds_and_no_other(tmp_path):
    """On the page itself, since a typed URL skips the listing."""
    _exempt_lst(tmp_path, "1-001", kind="cover")
    _readings(tmp_path, {})
    _raster(tmp_path, "1-001")

    import re
    text = _app(tmp_path).get("/edition/page/1-001").text
    # The prose only: the markup has `target='_blank'`, and a script may name `map.js`.
    text = re.sub(r"(?s)<script\b.*?</script>", "", text)
    prose = " ".join(re.findall(r">([^<>]+)<", text)).lower()
    assert "cover" in prose and "title or wrapper leaf" in prose
    for other in ("plate", "blank", "foldout", "map"):
        assert other not in prose, f"the store does not witness {other!r} here"


def test_a_leaf_the_store_says_nothing_about_falls_back(tmp_path):
    """In no kind list, it gets the ordinary answer for a page with no TEI."""
    _readings(tmp_path, {})
    _raster(tmp_path, "1-001")
    assert _app(tmp_path).get("/edition/page/1-001").status_code == 404


# -- the reading order --------------------------------------------------------

def test_prev_next_crosses_an_exempt_page(tmp_path):
    _exempt_lst(tmp_path, "1-050")
    _readings(tmp_path, {})
    _raster(tmp_path, "1-050")
    _tei(tmp_path, "1-049", "<p>before</p>")
    _tei(tmp_path, "1-051", "<p>after</p>")

    c = _app(tmp_path)
    assert "/edition/page/1-050" in c.get("/edition/page/1-049").text
    on_plate = c.get("/edition/page/1-050").text
    assert "/edition/page/1-049" in on_plate
    assert "/edition/page/1-051" in on_plate


def test_a_page_nobody_ruled_on_still_says_it_has_no_page_yet(tmp_path):
    _exempt_lst(tmp_path)
    _readings(tmp_path, {})
    _raster(tmp_path, "2-100")

    r = _app(tmp_path).get("/edition/page/2-100")
    assert r.status_code == 404
    assert "no page in the edition yet" in r.text


# -- succession ---------------------------------------------------------------

def _f(n, key):
    return {"key": key, "n": n, "zone_ids": [key], "caption_zone": "",
            "caption": "", "box": (0, 0, 10, 10), "y": 0}


def test_figures_run_in_the_order_the_book_numbers_them(tmp_path):
    """A rotated plate numbers as the turned page reads: `1-049` runs 3, 1, 2 down the
    sheet, `1-227` 2, 4, 1, 3."""
    from harness.figures import in_printed_order
    got = in_printed_order([_f("3", "a"), _f("1", "b"), _f("2", "c")])
    assert [f["n"] for f in got] == ["1", "2", "3"]


def test_a_page_with_an_unnumbered_figure_keeps_its_geometric_order(tmp_path):
    """As on `1-215`; nothing says where the unnumbered one would go."""
    from harness.figures import in_printed_order
    figs = [_f("2", "a"), _f(None, "b"), _f("1", "c")]
    assert [f["key"] for f in in_printed_order(figs)] == ["a", "b", "c"]


def test_non_integer_figure_numbers_fall_back_to_position(tmp_path):
    """Another book may number IV or 12a."""
    from harness.figures import in_printed_order
    figs = [_f("IV", "a"), _f("II", "b")]
    assert [f["key"] for f in in_printed_order(figs)] == ["a", "b"]
