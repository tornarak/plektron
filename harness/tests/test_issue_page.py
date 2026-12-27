"""The page of single lines from many pages, and what keeps them apart: one page's text must
never arrive in another's field."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import jesup_rules

from harness.review import decisions_path
from harness.tests.conftest import write_scan, write_zone_config

R = jesup_rules()

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _page(root: Path, ref: str, n: int = 2) -> None:
    """A predicted page plus a proposal — the least that renders a review."""
    write_scan(root, ref)
    write_zone_config(root)
    lines = "".join(
        f'<TextLine ID="mz_{ref}_l{i}" HPOS="700" VPOS="{600 + i * 80}" '
        f'WIDTH="1400" HEIGHT="60" '
        f'BASELINE="700 {655 + i * 80} 2100 {655 + i * 80}">'
        f'<Shape><Polygon POINTS="700 {600 + i * 80} 2100 {660 + i * 80}"/></Shape>'
        f'<String CONTENT="machine {ref} {i}" HPOS="700" VPOS="{600 + i * 80}" '
        f'WIDTH="1400" HEIGHT="60"/></TextLine>'
        for i in range(1, n + 1))
    p = root / "mz" / "ocr" / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f'<alto xmlns="{ALTO_NS}"><Layout>'
        # The crop scaler takes the raster:ALTO ratio per axis off WIDTH/HEIGHT.
        f'<Page WIDTH="2824" HEIGHT="3897">'
        f'<PrintSpace HPOS="400" VPOS="400" WIDTH="2000" HEIGHT="3000">'
        f'<TextBlock ID="mz_{ref}_r1" TAGREFS="T1">{lines}</TextBlock>'
        "</PrintSpace></Page></Layout>"
        '<Tags><OtherTag ID="T1" TYPE="type" LABEL="MainZone-P"/></Tags></alto>',
        encoding="utf-8")
    prop = root / "review" / ref / "proposal.json"
    prop.parent.mkdir(parents=True, exist_ok=True)
    prop.write_text(json.dumps({
        "ref": ref,
        "lines": {str(i): {"text": f"human {ref} {i}"} for i in range(n)},
    }), encoding="utf-8")


class Session:
    """A served session, driven over a `TestClient`: real requests, because the routing,
    and the payload shape are what is tested. What needs a
    socket is in `test_web_shell.py`."""

    def __init__(self, refs, root, issues=None):
        from starlette.testclient import TestClient

        from harness.web import Sessions, create_app

        self.refs, self.root = list(dict.fromkeys(refs)), root
        self.base = "/review"
        session = {"queue": self.refs, "issues": list(issues or [])}
        self.app = create_app(root, Sessions(root=root,
                                             by_editor={"review": session}),
                              editor="review")

        class _Stoppable:
            should_exit = False

        self.app.state.server = _Stoppable()
        self.client = TestClient(self.app, raise_server_exceptions=False)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, path):
        r = self.client.get(self.base + path)
        if r.status_code >= 400:
            raise HTTPError(r.status_code, r.text)
        return r.text

    def post(self, path, payload):
        r = self.client.post(self.base + path, json=payload)
        if r.status_code >= 400:
            raise HTTPError(r.status_code, r.text)
        return r.json()


class HTTPError(Exception):
    """Carries the status and the body."""

    def __init__(self, code: int, body: str):
        super().__init__(f"HTTP {code}")
        self.code, self.body = code, body

    def read(self):
        return self.body.encode("utf-8")


@pytest.fixture(autouse=True)
def _no_browser(monkeypatch):
    """`serve` opens a browser."""
    import webbrowser
    monkeypatch.setattr(webbrowser, "open", lambda *a, **k: True)


@pytest.fixture
def two(tmp_path):
    _page(tmp_path, "2-046")
    _page(tmp_path, "2-047")
    return tmp_path


# --- the issue list: the one page that merges refs ---------------------------
#
# A browser may refill textareas by position, which puts one page's text in another's
# field, and naming the ref in the payload cannot catch it. `prior` can.

@pytest.fixture
def flagged(tmp_path):
    from harness.accept import accept
    for r in ("2-046", "2-047"):
        _page(tmp_path, r)
        accept(r, tmp_path, commit=True)
    return tmp_path


def _saved(root: Path, ref: str) -> dict:
    p = decisions_path(ref, root)
    return json.loads(p.read_text())["lines"] if p.exists() else {}


ISSUES = [{"ref": "2-046", "index": 1, "issue": "bare g"},
          {"ref": "2-047", "index": 1, "issue": "small-cap E"}]


def _edits(**over):
    return [{"ref": i["ref"], "index": i["index"], "text": f"human {i['ref']} {i['index']}",
             "prior": f"human {i['ref']} {i['index']}", "note": "fine", **over}
            for i in ISSUES]


def test_the_list_parses_and_refuses_what_it_cannot_act_on():
    from harness.review import parse_issues

    assert parse_issues("# a heading\n\n2-046:1  bare g\n") == [
        {"ref": "2-046", "index": 1, "issue": "bare g"}]
    with pytest.raises(ValueError, match="issue text"):
        parse_issues("2-046:1")
    # Two entries for one field would render two boxes writing to one place.
    with pytest.raises(ValueError, match="listed twice"):
        parse_issues("2-046:1 a\n2-046:1 b")


def test_every_flagged_line_shows_its_issue_and_a_neighbour_either_side(flagged):
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        html = s.get("/issues")
    assert "bare g" in html and "small-cap E" in html
    assert "2-046" in html and "2-047" in html
    # The neighbours are read-only: only the flagged line has an entry box.
    assert "class=ctx" in html
    assert html.count("data-ruling") == 2


@pytest.mark.parametrize("edits, says", [
    (_edits()[:1], "whole or not at all"),
    (_edits(note=""), "no ruling on 2-046:1, 2-047:1"),
    (_edits(text=" "), "the reading is empty"),
])
def test_a_save_that_is_not_an_answer_to_every_line_writes_nothing(flagged, edits, says):
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": edits})
    assert says in e.value.body
    assert not _saved(flagged, "2-046") and not _saved(flagged, "2-047")


def test_a_stale_prior_is_refused_naming_both_texts(flagged):
    """A browser that restores textareas by position moves `value` and leaves the
    server-rendered attributes, so the box no longer matches its own prior."""
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        edits = _edits()
        edits[0]["prior"] = "what another page held"
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": edits})
        body = e.value.body
        assert "changed under this page" in body
        assert "what another page held" in body
        assert "Nothing was written" in body
    assert not _saved(flagged, "2-046") and not _saved(flagged, "2-047")


def test_a_save_answers_the_listed_lines_and_no_other(flagged):
    from harness.lines import page_lines
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        edits = _edits()
        edits[0] |= {"text": "human 2-046 1 CORRECTED", "note": "dot below the g, at 4x"}
        out = s.post("/issues/save", {"edits": edits})
    assert out["saved"] == [{"ref": "2-046", "changed": 1}, {"ref": "2-047", "changed": 0}]
    assert _saved(flagged, "2-046") == {"1": {
        "text": "human 2-046 1 CORRECTED", "edited": True, "note": "dot below the g, at 4x"}}
    assert _saved(flagged, "2-047") == {
        "1": {"text": "human 2-047 1", "edited": False, "note": "fine"}}
    assert [r["text"] for r in page_lines(flagged / "llm/ocr/chukchi-2-046.xml", flagged)
            ] == ["human 2-046 0", "human 2-046 1 CORRECTED"]


def test_a_failed_request_shows_its_reason_and_the_server_stays_up(flagged, monkeypatch):
    import harness.lines as L
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        def boom(*a, **kw):
            raise RuntimeError("the crop scaler fell over")
        with monkeypatch.context() as m, pytest.raises(HTTPError) as e:
            m.setattr(L, "write_line_crops", boom)
            s.get("/issues")
        assert e.value.code == 500 and "the crop scaler fell over" in e.value.body
        assert "2-046" in s.get("/issues")


def test_the_boxes_are_set_in_the_named_face_over_the_standing_fallbacks():
    """An uninstalled name must still leave a readable page."""
    from harness.review import font_stack
    assert font_stack().startswith("'Brill', 'DejaVu Serif'")
    assert font_stack("Junicode").startswith("'Junicode', 'DejaVu Serif'")
    promoted = font_stack("Charis SIL")
    assert promoted.startswith("'Charis SIL'") and promoted.count("Charis SIL") == 1


# ------------------------------------- what the Tier-1 flag may not invent


def nfd(s: str) -> str:
    import unicodedata
    return unicodedata.normalize("NFD", s)


def test_pre_reform_russian_does_not_flag_a_line_as_tier1():
    """`3-149` L3-4. й is и + U+0306 under NFD, and U+0306 is an inventory member."""
    from harness.review import tier1_glyphs
    assert tier1_glyphs(nfd("(служилый приказный человѣкъ)"), R) == ""


def test_a_german_name_does_not_flag_a_line_as_tier1():
    """U+0308 is an inventory member and German's commonest diacritic."""
    from harness.review import tier1_glyphs
    assert tier1_glyphs(nfd("Müller, Nordenskiöld and Lütke"), R) == ""


def test_a_real_tier1_line_still_flags():
    """`ä`/`ë` are §2.3 sorts and are not discounted with the German diaereses."""
    from harness.review import tier1_glyphs
    assert tier1_glyphs(nfd("vaˊɪrg̣ɪt"), R) != ""
    assert tier1_glyphs(nfd("Geëk Land"), R) != ""


def test_the_flag_and_the_frequency_tables_agree():
    """One question asked in two places."""
    from harness.detectors import bears_inventory
    from harness.review import tier1_glyphs
    for s in ("служилый", "Müller", "vaˊɪrg̣ɪt", "Geëk", "kŭmɪˊñɪn", "ÿ"):
        assert bool(tier1_glyphs(nfd(s), R)) == bears_inventory(nfd(s), R), s
