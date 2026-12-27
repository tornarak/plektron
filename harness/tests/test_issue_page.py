"""What the reading screen's tests stand on: a page to serve and a session to serve it in; and
the list of lines handed to it, its typeface and its flag for native words."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import jesup_rules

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


def test_the_list_parses_and_refuses_what_it_cannot_act_on():
    from harness.review import parse_issues

    assert parse_issues("# a heading\n\n2-046:1  bare g\n") == [
        {"ref": "2-046", "index": 1, "issue": "bare g"}]
    with pytest.raises(ValueError, match="issue text"):
        parse_issues("2-046:1")
    # Two entries for one field would render two boxes writing to one place.
    with pytest.raises(ValueError, match="listed twice"):
        parse_issues("2-046:1 a\n2-046:1 b")


def test_a_failed_request_shows_its_reason_and_the_server_stays_up(two, monkeypatch):
    import harness.lines as L
    with Session([], two) as s:
        def boom(*a, **kw):
            raise RuntimeError("the crop scaler fell over")
        with monkeypatch.context() as m, pytest.raises(HTTPError) as e:
            m.setattr(L, "write_line_crops", boom)
            s.get("/page/2-046")
        assert e.value.code == 500 and "the crop scaler fell over" in e.value.body
        assert "2-046" in s.get("/page/2-046")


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
