"""One review server over several pages, and what keeps them apart.

Each page's fields, saves and decisions belong to one ref, and the payload says which:
one page's text must never arrive in another's fields. Whether a page is adjudicated is
read off the disk, never held in the serving process.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import REPO, jesup_rules

from harness.review import decisions_path, page_context
from harness.tests.conftest import write_scan

R = jesup_rules()

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def render_queue_html(ref, store, root, **kw):
    """The review page as a string, through the template the server uses."""
    from harness.web import templates

    ctx = page_context(ref, root, store, **kw)
    return templates.get_template("review/page.html").render(
        **ctx, base="/review", static="/static", request=None)


def _page(root: Path, ref: str, n: int = 2) -> None:
    """A predicted page plus a proposal — the least that renders a review."""
    write_scan(root, ref)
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
    the payload shape and the shutdown on the last page are what is tested. What needs a
    socket is in `test_web_shell.py`."""

    def __init__(self, refs, root, issues=None):
        from starlette.testclient import TestClient

        from harness.web import Sessions, create_app

        self.refs, self.root = list(dict.fromkeys(refs)), root
        self.base = "/review"
        session = {"queue": self.refs, "store": "mz/ocr",
                   "issues": list(issues or [])}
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


# --- the page itself -------------------------------------------------------

def test_one_page_renders_no_strip(tmp_path):
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "class=q>" not in html
    assert "this session:" not in html
    # A one-entry queue is the same thing.
    one = render_queue_html("2-046", "mz/ocr", tmp_path,
                            queue=[{"ref": "2-046", "done": False}])
    assert "this session:" not in one


def test_the_strip_marks_current_and_done_distinctly(two):
    html = render_queue_html("2-046", "mz/ocr", two, queue=[
        {"ref": "2-046", "done": False}, {"ref": "2-047", "done": True}])
    assert "<span class=cur>2-046</span>" in html
    assert 'href="/review/p/2-047"' in html
    assert 'class="done"' in html
    assert "1/2 adjudicated" in html


def test_the_done_button_says_whether_it_ends_the_session(two):
    more = render_queue_html("2-046", "mz/ocr", two, queue=[
        {"ref": "2-046", "done": False}, {"ref": "2-047", "done": False}])
    assert "Done → next (1 left)" in more

    last = render_queue_html("2-046", "mz/ocr", two, queue=[
        {"ref": "2-046", "done": False}, {"ref": "2-047", "done": True}])
    assert "Done → next" not in last
    assert ">Done</button>" in last


def test_the_page_carries_its_own_ref_for_every_write(two):
    """The server holds no 'current page' that the browser could contradict."""
    html = render_queue_html("2-046", "mz/ocr", two)
    assert 'REF="2-046"' in html
    js = (REPO / "harness/web/static/js/review.js").read_text(encoding="utf-8")
    assert "{ref:REF,lines:collect()}" in js


# --- the session -----------------------------------------------------------

def test_bare_root_opens_the_first_unadjudicated_page(two):
    decisions_path("2-046", two).parent.mkdir(parents=True, exist_ok=True)
    decisions_path("2-046", two).write_text(
        json.dumps({"lines": {}}), encoding="utf-8")
    with Session(["2-046", "2-047"], two) as s:
        assert "<h1>2-047" in s.get("/")


def test_a_ref_outside_the_session_is_not_servable(two):
    """Its Done button would belong to some other session."""
    with Session(["2-046"], two) as s:
        with pytest.raises(Exception) as e:
            s.get("/p/2-047")
        assert "404" in str(e.value)


def test_a_save_writes_the_page_it_names_and_no_other(two):
    with Session(["2-046", "2-047"], two) as s:
        s.get("/p/2-047")
        s.post("/save", {"ref": "2-047",
                         "lines": {"0": {"text": "keyed into 2-047"}}})
        assert decisions_path("2-047", two).exists()
        assert not decisions_path("2-046", two).exists(), \
            "a save named 2-047 and touched 2-046"
        got = json.loads(decisions_path("2-047", two).read_text())
        assert got["lines"]["0"]["text"] == "keyed into 2-047"


def test_a_save_naming_no_page_is_refused_rather_than_guessed(two):
    """There is deliberately no fallback to a 'current page'."""
    with Session(["2-046", "2-047"], two) as s:
        with pytest.raises(Exception) as e:
            s.post("/save", {"lines": {"0": {"text": "nowhere"}}})
        # 422: `ref` is a required field of the payload, so the parser refuses it.
        assert "422" in str(e.value)
        assert not decisions_path("2-046", two).exists()
        assert not decisions_path("2-047", two).exists()


def test_done_advances_and_only_the_last_one_stops_the_server(two):
    with Session(["2-046", "2-047"], two) as s:
        s.post("/save", {"ref": "2-046", "lines": {"0": {"text": "a"}}})
        assert s.post("/done", {"ref": "2-046"})["next"] == "2-047"
        assert not s.app.state.server.should_exit, \
            "a session with a page left must stay up"
        # Still serving, and now showing 2-046 as done.
        assert 'class="done"' in s.get("/p/2-047")

        s.post("/save", {"ref": "2-047", "lines": {"0": {"text": "b"}}})
        assert s.post("/done", {"ref": "2-047"})["next"] is None
        assert s.app.state.server.should_exit, \
            "the last Done must stop the server"


def test_adjudicatedness_comes_from_the_disk_not_the_process(two):
    """A decision file written by something other than this server still counts."""
    with Session(["2-046", "2-047"], two) as s:
        assert "0/2 adjudicated" in s.get("/p/2-046")
        decisions_path("2-047", two).write_text(
            json.dumps({"lines": {}}), encoding="utf-8")
        assert "1/2 adjudicated" in s.get("/p/2-046")
        # ...so Done on 2-046 ends the session: nothing is left wanting one.
        s.post("/save", {"ref": "2-046", "lines": {"0": {"text": "a"}}})
        assert s.post("/done", {"ref": "2-046"})["next"] is None


def test_the_page_links_to_its_own_full_scan(two):
    """A speck, a dropped line or a run-in heading is settled on the whole page."""
    with Session(["2-046", "2-047"], two) as s:
        html = s.get("/p/2-046")
        assert 'href="/review/scan/2-046"' in html
        assert "target=_blank" in html


def test_the_scan_route_serves_the_raster_and_only_for_queued_refs(two):
    """A route rather than a data URI: the sheet is megabytes and seldom opened."""
    with Session(["2-046"], two) as s:
        r = s.client.get(s.base + "/scan/2-046")
        assert r.headers["content-type"] == "image/png"
        assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
        with pytest.raises(Exception) as e:
            s.get("/scan/2-047")
        assert "404" in str(e.value)


def test_the_static_render_points_at_the_file_on_disk(tmp_path):
    """`--html` is opened off the filesystem, where `/scan/…` means nothing, and a
    browser will not follow file:// from an http origin, so the two hrefs differ."""
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "/scan/2-046" not in html
    assert "../../scans/chukchi-2-046.png" in html


def test_a_human_note_is_opt_in_and_absent_until_written(two):
    """A button per line, not an empty box competing with the entry box."""
    html = render_queue_html("2-046", "mz/ocr", two)
    assert "class=hnb" in html, "no button to open a note"
    # In the markup but hidden: opening one costs no round trip.
    assert 'data-note="0"' in html
    assert html.count("hidden></textarea>") >= 2, "note fields should start hidden"


def test_an_empty_note_is_not_stored(two):
    """A line that was remarked on is found by `note` existing."""
    with Session(["2-046"], two) as s:
        s.post("/save", {"ref": "2-046",
                         "lines": {"0": {"text": "a", "note": "   "},
                                   "1": {"text": "b", "note": "speck, not type"}}})
        got = json.loads(decisions_path("2-046", two).read_text())
        assert "note" not in got["lines"]["0"]
        assert got["lines"]["1"]["note"] == "speck, not type"


def test_a_saved_note_renders_open(two):
    """Visible, and with its button hidden."""
    with Session(["2-046"], two) as s:
        s.post("/save", {"ref": "2-046",
                         "lines": {"1": {"text": "b", "note": "scanner smudge"}}})
        html = s.get("/p/2-046")
        assert "scanner smudge" in html
        assert 'class=hnb data-line="1" hidden' in html


def test_an_emptied_note_folds_back_to_the_button(two):
    """Asserted on the script's text: the blur handler is scoped to note fields
    (`data-note`), and a note with content is never closed under the typist."""
    js = (REPO / "harness/web/static/js/review.js").read_text(encoding="utf-8")
    assert "t.dataset.note!==undefined" in js, "blur handler not scoped to notes"
    js = (REPO / "harness/web/static/js/review.js").read_text(encoding="utf-8")
    assert "addEventListener('blur'" in js
    assert "if(t.value.trim()) return;" in js


def test_restore_reports_a_note_on_a_line_nobody_edited(two):
    """`edits` lists only lines whose text differs from the proposal, and the commonest
    note sits on a line nobody changed."""
    from harness.review import restore
    with Session(["2-046"], two) as s:
        s.post("/save", {"ref": "2-046",
                         "lines": {"0": {"text": "human 2-046 0"},        # unchanged
                                   "1": {"text": "human 2-046 1",
                                         "note": "speck, not type"}}})
    rep = restore("2-046", two, "mz/ocr")
    assert rep["edited_by_human"] == 0, "no text was changed"
    assert rep["edits"] == []
    assert rep["noted"] == 1
    assert rep["notes"] == [{"line": 1, "note": "speck, not type"}]


def test_notes_are_not_posted_as_line_readings(two):
    """The note boxes are textareas too, so a selector that means "a line's reading"
    is scoped to [data-line]."""
    js = (REPO / "harness/web/static/js/review.js").read_text(encoding="utf-8")
    assert "querySelectorAll('textarea[data-line]')" in js
    assert "for(const t of document.querySelectorAll('textarea'))\n" not in js


def test_the_edit_jump_markup_is_the_same_on_both_sides():
    """The server renders the fragment (`review._edit_jump_inner`) and the client rebuilds
    it after each save (`review.js`'s `rebuildEditJump`). Held on its literals: the
    label, the anchor, and the empty case."""
    js = (REPO / "harness/web/static/js/review.js").read_text(encoding="utf-8")
    from harness.review import _edit_jump_inner

    assert _edit_jump_inner([]) == "<b>Edited lines:</b> none yet"
    assert "'<b>Edited lines:</b> none yet'" in js

    rendered = _edit_jump_inner([3])
    assert rendered == "<b>Edited lines:</b> <a href='#l3'>3</a>"
    assert "'<b>Edited lines:</b> '" in js
    assert "<a href='#l${i}'>${i}</a>" in js


def test_a_repeated_ref_is_queued_once(two):
    with Session(["2-046", "2-046", "2-047"], two) as s:
        assert "0/2 adjudicated" in s.get("/")


# --- failure is reported where it happened ---------------------------------

def test_a_store_that_cannot_answer_refuses_before_the_socket_is_bound(two, capsys):
    """A page may have ground truth and no prediction, and `review` reads `--store mz` by
    default. A failure on navigation would reach only the server's log."""
    from harness.cli import main

    (two / "mz" / "ocr" / "chukchi-2-047.xml").unlink()
    # Through the CLI, where the check lives: before `serve` is reached at all.
    assert main(["reading", "review", "2-046", "2-047",
                 "--root", str(two)]) == 2
    msg = capsys.readouterr().err
    assert "2-047" in msg and "2-046" not in msg, "names the pages that are missing"
    assert "--store gt" in msg, "names the store that would answer"


def test_a_failed_request_renders_the_reason_instead_of_resetting(two, monkeypatch):
    """An unhandled exception is a page, not a dropped connection, and the server
    stays up."""
    import harness.lines as L
    with Session(["2-046"], two) as s:
        def boom(*a, **kw):
            raise RuntimeError("the crop scaler fell over")
        monkeypatch.setattr(L, "write_line_crops", boom)
        with pytest.raises(HTTPError) as e:
            s.get("/p/2-046")
        assert e.value.code == 500
        body = e.value.read().decode("utf-8")
        assert "the crop scaler fell over" in body, "the cause is on the page"
        assert "RuntimeError" in body and "Traceback" in body
        assert "/p/2-046" in body, "and the request that raised"
        monkeypatch.undo()
        assert "2-046" in s.get("/p/2-046"), "the server survived it"


# --- the type controls -----------------------------------------------------
#
# The entry box is set in the printed face, a Brill, so that a crop and the entry
# under it compare glyph for glyph.

def test_the_default_face_is_brill_over_the_standing_fallbacks(tmp_path):
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "--f:'Brill', 'DejaVu Serif'" in html


def test_a_named_face_is_prepended_not_substituted(tmp_path):
    """An uninstalled name must still leave a readable page."""
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path, font="Junicode")
    assert "--f:'Junicode', 'DejaVu Serif'" in html
    assert "sans-serif" in html


def test_a_face_already_in_the_stack_is_promoted_not_repeated(tmp_path):
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path, font="Charis SIL")
    stack = html.split("--f:", 1)[1].split(";", 1)[0]
    assert stack.count("Charis SIL") == 1
    assert stack.startswith("'Charis SIL'")


def test_size_and_box_reach_the_page_as_variables(tmp_path):
    """Variables, because the in-page steppers move the same two values live."""
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path, font_size=21,
                             box_lines=3)
    assert "--fs:21px" in html
    assert "--bl:3" in html


def test_a_box_of_zero_lines_is_not_reachable(tmp_path):
    _page(tmp_path, "2-046")
    assert "--bl:1" in render_queue_html("2-046", "mz/ocr", tmp_path, box_lines=0)


def test_the_box_floor_does_not_cap_growth(tmp_path):
    """`min-height`, never `rows`: a long line still expands to hold itself, and
    a reviewer who drags the box larger keeps it."""
    css = (REPO / "harness/web/static/css/review.css").read_text(encoding="utf-8")
    assert "min-height:calc(var(--bl) * 1.45em" in css
    assert "resize:vertical" in css


def test_clearing_a_page_is_refused_unless_it_is_stated(two):
    """An empty payload would replace the page's whole adjudication with nothing, and no
    workflow does that: `{}` is a dropped key, a mistyped ref or a careless probe."""
    with Session(["2-046", "2-047"], two) as s:
        s.get("/p/2-047")
        s.post("/save", {"ref": "2-047", "lines": {"0": {"text": "adjudicated"}}})

        with pytest.raises(HTTPError) as e:
            s.post("/save", {"ref": "2-047", "lines": {}})
        # On the body: `str(e.value)` carries the status alone.
        assert "refusing to replace 1 adjudicated line" in e.value.body

        got = json.loads(decisions_path("2-047", two).read_text())
        assert got["lines"]["0"]["text"] == "adjudicated"


def test_a_first_save_of_nothing_is_not_refused(two):
    """The guard is about replacing a record, and there is none yet."""
    with Session(["2-046", "2-047"], two) as s:
        s.get("/p/2-047")
        s.post("/save", {"ref": "2-047", "lines": {}})
        assert decisions_path("2-047", two).exists()


# --- the issue list: the one page that merges refs ---------------------------
#
# A browser may refill textareas by position, which puts one page's text in another's
# field, and naming the ref in the payload cannot catch it. `prior` can.

def _adjudicate(root: Path, ref: str, n: int = 2) -> None:
    """A decision for every line, which is what an issue list patches."""
    d = decisions_path(ref, root)
    d.parent.mkdir(parents=True, exist_ok=True)
    d.write_text(json.dumps({
        "ref": ref, "saved_at": "2026-01-01T00:00:00+0000",
        "lines": {str(i): {"text": f"human {ref} {i}", "edited": False}
                  for i in range(n)},
    }), encoding="utf-8")


@pytest.fixture
def flagged(tmp_path):
    for r in ("2-046", "2-047"):
        _page(tmp_path, r)
        _adjudicate(tmp_path, r)
    return tmp_path


ISSUES = [{"ref": "2-046", "index": 1, "issue": "bare g"},
          {"ref": "2-047", "index": 1, "issue": "small-cap E"}]


def _edits(root, issues=ISSUES, **over):
    out = []
    for i in issues:
        saved = json.loads(decisions_path(i["ref"], root).read_text())["lines"]
        out.append({"ref": i["ref"], "index": i["index"],
                    "text": saved[str(i["index"])]["text"],
                    "prior": saved[str(i["index"])]["text"],
                    "note": "fine", **over})
    return out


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


def test_a_save_short_of_the_list_writes_nothing(flagged):
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        before = decisions_path("2-046", flagged).read_text()
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": _edits(flagged)[:1]})
        assert "whole or not at all" in e.value.body
        assert decisions_path("2-046", flagged).read_text() == before


def test_a_flagged_line_with_no_ruling_is_refused(flagged):
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": _edits(flagged, note="")})
        assert "no ruling on 2-046:1, 2-047:1" in e.value.body
        # The refusal names "fine", so nobody makes a text edit they do not owe.
        assert "'fine'" in e.value.body


def test_a_stale_prior_is_refused_naming_both_texts(flagged):
    """A browser that restores textareas by position moves `value` and leaves the
    server-rendered attributes, so the box no longer matches its own prior."""
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        edits = _edits(flagged)
        edits[0]["prior"] = "what another page held"
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": edits})
        body = e.value.body
        assert "changed under this page" in body
        assert "what another page held" in body
        assert "Nothing was written" in body


def test_a_ref_with_no_decision_is_refused_rather_than_adjudicated(tmp_path):
    """Merging edits over a proposal would write every unlisted line as though a human
    had read it."""
    _page(tmp_path, "2-046")
    _adjudicate(tmp_path, "2-046")
    _page(tmp_path, "2-047")          # proposal only, never adjudicated
    issues = [{"ref": "2-047", "index": 1, "issue": "bare g"}]
    with Session(["2-047"], tmp_path, issues=issues) as s:
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": _edits(tmp_path, [
                {"ref": "2-046", "index": 1, "issue": "x"}])})
        # Refused before the store is reached: the payload does not match the list.
        assert e.value.code == 400
    assert not decisions_path("2-047", tmp_path).exists()


def test_a_whole_save_patches_only_the_listed_lines(flagged):
    with Session(["2-046", "2-047"], flagged, issues=ISSUES) as s:
        edits = _edits(flagged)
        edits[0]["text"] = "human 2-046 1 CORRECTED"
        edits[0]["note"] = "dot below the g, at 4x"
        out = s.post("/issues/save", {"edits": edits})
    assert len(out["saved"]) == 2
    got = json.loads(decisions_path("2-046", flagged).read_text())["lines"]
    assert got["1"]["text"] == "human 2-046 1 CORRECTED"
    assert got["1"]["note"] == "dot below the g, at 4x"
    # `restore` refuses a page with any line missing.
    assert got["0"]["text"] == "human 2-046 0"
    other = json.loads(decisions_path("2-047", flagged).read_text())["lines"]
    assert other["1"]["note"] == "fine"
    assert other["1"]["text"] == "human 2-047 1"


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


def _prose_stands(root: Path, ref: str) -> None:
    """`_page`, on a text carrying the `prose_stands` ruling: line 0 plain Russian,
    line 1 listing a native form."""
    _page(root, ref)
    pj = root / "project.json"
    pj.write_text(json.dumps({**json.loads(pj.read_text()),
                              "prose_stands": "the editor's ruling"}))
    # The Materials' prose alphabet is what lets a Russian line stand; a fixture text
    # has no workspace to take one from.
    kj = root / "config" / "keying.json"
    mat = json.loads((REPO / "jesup" / "bogoras-materials" / "config" / "keying.json")
                     .read_text(encoding="utf-8"))
    kj.write_text(json.dumps({**json.loads(kj.read_text(encoding="utf-8")),
                              "prose_alphabet": mat["prose_alphabet"]}))
    (root / "review" / ref / "proposal.json").write_text(json.dumps({
        "ref": ref, "lines": {"0": {"text": "простое слово"},
                              "1": {"text": "слово ӄора", "native": "ӄора"}}}))


def test_under_prose_stands_only_the_queue_is_posted(tmp_path):
    """A standing line is shown but carries no `data-line`, so `collect()` cannot
    post it into `decision.json`, which records human acts alone."""
    _prose_stands(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert 'data-sline="0"' in html and 'data-line="0"' not in html.split(
        "<textarea", 1)[1].split(">", 1)[0]
    assert 'textarea data-line="1"' in html
    assert ">NATIVE<" in html and "ӄора" in html
    assert "1 to rule" in html and "1 standing as prose" in html
    assert 'class=ovr data-line="0"' in html


def test_a_decided_line_no_longer_stands(tmp_path):
    from harness.review import save_decisions
    _prose_stands(tmp_path, "2-046")
    save_decisions("2-046", {"0": {"text": "простое слово"},
                             "1": {"text": "слово ӄора"}}, tmp_path)
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "data-sline" not in html and "0 standing as prose" in html


def test_a_line_with_no_text_neither_stands_nor_crashes_the_index(tmp_path):
    """A reader's note on a discarded line can leave `{"note": ""}` (1-063 l12)."""
    from harness.proposal_check import check
    from harness.review import adjudicated, standing
    _prose_stands(tmp_path, "2-046")
    p = tmp_path / "review" / "2-046" / "proposal.json"
    data = json.loads(p.read_text())
    data["lines"]["2"] = {"note": ""}
    p.write_text(json.dumps(data))
    assert set(standing("2-046", tmp_path)) == {0}
    assert adjudicated("2-046", tmp_path) is False
    assert any(i["line"] == "2" and i["issue"] == "line has no text field"
               and i["severity"] == "defect" for i in check(p, "2-046", tmp_path))


def test_without_the_ruling_every_line_is_posted(tmp_path):
    _page(tmp_path, "2-046")
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "data-sline" not in html and "standing as prose" not in html


def test_a_proposal_revised_after_its_decision_is_offered_again(two):
    """A doubt added to an already-reviewed page must reach the reviewer."""
    import os

    from harness.review import adjudicated, proposal_path
    decisions_path("2-046", two).write_text(json.dumps({"lines": {}}), encoding="utf-8")
    prop = proposal_path("2-046", two)
    t = decisions_path("2-046", two).stat().st_mtime
    os.utime(prop, (t - 10, t - 10))
    assert adjudicated("2-046", two)
    os.utime(prop, (t + 10, t + 10))
    assert not adjudicated("2-046", two)


# ------------------------------------------- the doubt pass, before the page

def _doubtful(root: Path, ref: str) -> None:
    """`_prose_stands`, with its native line carrying the reader's doubt."""
    _prose_stands(root, ref)
    (root / "review" / ref / "proposal.json").write_text(json.dumps({
        "ref": ref, "lines": {
            "0": {"text": "простое слово"},
            "1": {"text": "слово ӄора", "native": "ӄора", "class": "doubt",
                  "note": "ӄ or к?"}}}))


def test_doubt_items_lists_the_doubt_lines_and_nothing_else(tmp_path):
    from harness.review import doubt_items
    _doubtful(tmp_path, "2-046")
    assert doubt_items(["2-046"], tmp_path) == [
        {"ref": "2-046", "index": 1, "issue": "doubt: ӄора"}]


def test_under_prose_stands_a_doubt_pass_writes_a_partial_decision(tmp_path):
    """The batch's doubts are ruled on one document first, then each page whole. The first
    save holds the ruled lines alone and keeps the page open and off `restore`."""
    from harness.review import (
        adjudicated,
        doubt_items,
        is_partial,
        restore,
        restore_skip,
        save_decisions,
    )
    _doubtful(tmp_path, "2-046")
    items = doubt_items(["2-046"], tmp_path)
    with Session(["2-046"], tmp_path, issues=items) as s:
        page = s.get("/issues")
        assert "partial" in page
        # Native forms are named, as on the page review: the reviewer reads no Russian.
        assert ">NATIVE<" in page and "ӄора" in page and "ns-new" in page
        s.post("/issues/save", {"edits": [
            {"ref": "2-046", "index": 1, "text": "слово кора",
             "prior": "слово ӄора", "note": "separate curl: к"}]})
    doc = json.loads(decisions_path("2-046", tmp_path).read_text())
    assert doc["partial"] is True and set(doc["lines"]) == {"1"}
    assert is_partial("2-046", tmp_path) and not adjudicated("2-046", tmp_path)
    assert "doubt pass" in restore_skip("2-046", tmp_path)
    with pytest.raises(ValueError, match="doubt pass"):
        restore("2-046", tmp_path, "mz/ocr")
    # The page review shows the ruling as decided, and its save completes the page.
    html = render_queue_html("2-046", "mz/ocr", tmp_path)
    assert "слово кора" in html and "separate curl: к" in html
    save_decisions("2-046", {"1": {"text": "слово кора",
                                   "note": "separate curl: к"}}, tmp_path)
    assert not is_partial("2-046", tmp_path) and adjudicated("2-046", tmp_path)


def test_a_stale_prior_on_a_first_pass_is_refused_against_the_proposal(tmp_path):
    from harness.review import doubt_items
    _doubtful(tmp_path, "2-046")
    with Session(["2-046"], tmp_path,
                 issues=doubt_items(["2-046"], tmp_path)) as s:
        with pytest.raises(HTTPError) as e:
            s.post("/issues/save", {"edits": [
                {"ref": "2-046", "index": 1, "text": "x",
                 "prior": "what another page held", "note": "fine"}]})
        assert "changed under this page" in e.value.body
    assert not decisions_path("2-046", tmp_path).exists()
