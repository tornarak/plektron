"""The render layer: three modes over one payload, and rendering never changes a value.

A mode is compared with the payload, not with a golden string: the layout may change.
"""
from __future__ import annotations

import io
import json
import re
import sys
from types import SimpleNamespace

import pytest

from harness import render as R
from harness.emit import emit

# One of everything the renderer distinguishes, including a value holding the TOON
# delimiter and a form whose combining mark makes len() and display width disagree.
ROWS = [
    {"ref": "1-048", "folio": None, "keyed": True, "zones": 6,
     "share": 93.9, "note": "", "form": "g̣"},
    {"ref": "1-101", "folio": 115, "keyed": False, "zones": 12,
     "share": 6.1, "note": "pdftoppm -r 300, then greyscale", "form": "ɪ"},
]

ANSI = re.compile(r"\033\[[0-9;]*m")


def args(**kw):
    return SimpleNamespace(**kw)


def plain(text: str) -> str:
    return ANSI.sub("", text)


# ----------------------------------------------------------------- mode choice


def test_a_pipe_gets_toon_and_a_terminal_gets_a_table(monkeypatch):
    """An agent's Bash tool pipes both streams, so neither reader needs a flag."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert R.mode(args()) == "toon"
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert R.mode(args()) == "table"


@pytest.mark.parametrize("tty", [True, False])
def test_the_flags_beat_the_terminal(monkeypatch, tty):
    monkeypatch.setattr(sys.stdout, "isatty", lambda: tty)
    assert R.mode(args(json=True)) == "json"
    assert R.mode(args(toon=True)) == "toon"


def test_toon_mode_is_byte_identical_to_the_old_emitter():
    for obj in (ROWS, ROWS[0], ["1-048", "1-101"], [], {"a": [1, 2]}):
        assert R.render(obj, "toon") == emit(obj)
        assert R.render(obj, "json") == emit(obj, as_json=True)


# ------------------------------------------------- rendering is not a transform


def test_every_value_survives_into_the_table():
    """No cell is dropped, reordered, rounded or abbreviated."""
    text = plain(R.render(ROWS, "table"))
    lines = [ln for ln in text.split("\n") if ln.strip()]
    assert lines[0].split() == list(ROWS[0]), "header is the record's own key order"
    for row, line in zip(ROWS, lines[1:], strict=True):
        for value in row.values():
            if value == "":
                continue
            assert R._scalar(value) in line, f"{value!r} missing from {line!r}"


def test_nothing_is_ever_truncated(monkeypatch):
    """rich ellipsizes by default, so the console is built at the table's natural
    width. 80 columns is the fallback terminal size."""
    wide = [{"ref": r["ref"], "builder": "harness views build w-figs-blotted",
             "note": "pdftoppm -r 300 over pdfs/, then tools/greyscale_scans.py "
                     "--commit, and never a re-render"} for r in ROWS]
    for width in (40, 80, 100, 120):
        monkeypatch.setattr(R, "_term_width", lambda w=width: w)
        text = plain(R.render(wide, "table"))
        assert "…" not in text, f"truncated at width {width}"
        for row in wide:
            for value in row.values():
                assert value in text


def test_scalars_are_spelled_the_way_toon_spells_them():
    """`null`/`true`/`false`, never Python's `None`/`True`."""
    assert (R._scalar(None), R._scalar(True), R._scalar(False)) == \
        ("null", "true", "false")
    table = plain(R.render(ROWS, "table"))
    for word in ("null", "true", "false"):
        assert word in table
    assert "None" not in table and "True" not in table and "False" not in table


def test_a_combining_mark_does_not_stagger_its_column():
    """`len("g̣")` is 2 and its display width is 1, the store being NFD."""
    from rich.cells import cell_len

    rows = [{"form": f, "n": 1} for f in ("g", "g̣", "ä", "ɪ")]
    lines = [ln for ln in plain(R.render(rows, "table")).split("\n") if ln.strip()]
    assert len({cell_len(ln) for ln in lines}) == 1, "columns do not line up"


# -------------------------------------------------------------- shape fallback


def test_a_ragged_or_nested_payload_falls_back_to_toon():
    """A table over a ragged key set would leave a hole and say nothing about it."""
    for obj in (
        [{"a": 1}, {"b": 2}],                    # ragged key sets
        [{"a": 1}, {"a": 2, "b": 3}],            # a missing field
        [{"a": [1, 2]}],                         # a list in a cell
        {"a": {"b": 1}},                         # a nested record
        [[1, 2], [3, 4]],                        # not records at all
    ):
        assert R.render(obj, "table") == emit(obj), f"{obj!r} should fall back"


def test_a_flat_record_renders_as_aligned_pairs():
    text = plain(R.render(ROWS[0], "table"))
    assert text.startswith("ref:   1-048")
    assert "folio: null" in text


def test_a_list_of_scalars_wraps(monkeypatch):
    monkeypatch.setattr(R, "_term_width", lambda: 30)
    text = R.render([f"1-{i:03d}" for i in range(12)], "table")
    assert "\n" in text and max(len(ln) for ln in text.split("\n")) <= 30
    assert "1-011" in text


def test_an_empty_payload_says_so_rather_than_drawing_a_header():
    assert R.render([], "table") == "(none)"


# --------------------------------------------------------------------- colour


def test_colour_follows_the_environment_not_the_renderer(monkeypatch):
    """`NO_COLOR` beats `FORCE_COLOR`, and both beat the TTY test, as in argparse."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setenv("NO_COLOR", "1")
    monkeypatch.setenv("FORCE_COLOR", "3")
    assert R.colour() is False
    monkeypatch.delenv("NO_COLOR")
    assert R.colour() is True
    monkeypatch.delenv("FORCE_COLOR")
    assert R.colour() is True
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert R.colour() is False


def test_no_ansi_escapes_reach_toon_or_json(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "3")
    for m in ("toon", "json"):
        assert ANSI.search(R.render(ROWS, m)) is None


def test_the_literals_are_painted_and_numbers_are_not(monkeypatch):
    """The palette is by type, never by verdict: the renderer cannot know whether a
    `false` is a failed gate. Numbers stay plain, being most of the cells. Which escape
    a literal gets is not asserted, since rich's theme may change."""
    monkeypatch.setenv("FORCE_COLOR", "3")
    styled = {R._scalar(v): ANSI.findall(R.render([{"x": v}], "table").split("\n")[1])
              for v in (None, True, False, 6, "1-048")}
    assert not styled["6"] and not styled["1-048"], styled
    lit = {k: tuple(v) for k, v in styled.items() if k in ("null", "true", "false")}
    assert all(lit.values()), f"an unpainted literal: {lit}"
    assert len(set(lit.values())) == 3, lit


def test_colour_is_a_layer_over_the_payload_and_strips_back_to_it(monkeypatch):
    monkeypatch.setenv("FORCE_COLOR", "3")
    monkeypatch.delenv("NO_COLOR", raising=False)
    lit = R.render(ROWS, "table")
    monkeypatch.setenv("NO_COLOR", "1")
    assert plain(lit) == R.render(ROWS, "table")
    assert ANSI.search(lit), "nothing was painted, so the test proved nothing"


def test_a_gate_report_is_painted_only_at_a_terminal(monkeypatch):
    """`tei validate` prints its report in every mode, so without the mode test
    `FORCE_COLOR` would put ANSI into a piped one."""
    monkeypatch.setenv("FORCE_COLOR", "3")
    text = "RESULT: FAIL\nERROR: no @resp on a Tier-1 span\nMETRICS: lines=59"
    assert R.report(text, "toon") == text
    painted = R.report(text, "table")
    assert plain(painted) == text
    assert ANSI.search(painted)


def test_a_gate_report_is_never_cropped(monkeypatch):
    """Printing through a rich `Console` would crop at its width."""
    monkeypatch.setenv("FORCE_COLOR", "3")
    monkeypatch.setattr(R, "_term_width", lambda: 40)
    text = "METRICS: " + " ".join(f"k{i}={i}" for i in range(40))
    assert plain(R.report(text, "table")) == text


# --------------------------------------------------------------- startup cost


def test_the_pipe_path_never_imports_rich():
    """rich would add well over half to the startup of every piped invocation. In a
    subprocess, because this suite has imported rich already."""
    import subprocess

    src = ("import sys;"
           "from harness.cli import main;"
           "main(['lexicon','marks']);"
           "sys.stderr.write(str(any(m.startswith('rich') for m in sys.modules)))")
    p = subprocess.run([sys.executable, "-c", src], capture_output=True, text=True,
                       cwd=str(__import__("pathlib").Path(__file__).parents[2]))
    assert p.stderr.strip().endswith("False"), p.stderr


# -------------------------------------------------------------- one document


@pytest.fixture(autouse=True)
def _no_leftover_sections():
    """The buffer is module state, so an unflushed one would leak into the next test."""
    R._SECTIONS.clear()
    yield
    R._SECTIONS.clear()


def test_a_single_section_is_the_bare_payload():
    R.collect(None, ROWS, "check")
    assert json.loads(R.flush()) == ROWS


def test_several_sections_become_one_keyed_document():
    R.collect(None, {"ok": True}, "check")
    R.collect("pages", ROWS, "check")
    assert json.loads(R.flush()) == {"check": {"ok": True}, "pages": ROWS}


def test_the_primary_section_takes_the_action_name():
    """So a verb names only its extra tables, which may be conditional."""
    R.collect(None, [1], "paragraphs")
    R.collect("boundaries", [2], "paragraphs")
    assert list(json.loads(R.flush())) == ["paragraphs", "boundaries"]


def test_a_name_collision_refuses_rather_than_dropping_a_table():
    R.collect(None, [1], "check")
    R.collect(None, [2], "check")
    with pytest.raises(ValueError, match="distinct name"):
        R.flush()


def test_flush_empties_the_buffer():
    R.collect(None, [1], "x")
    R.flush()
    assert R.flush() is None


@pytest.mark.parametrize("action", ["figrefs", "informants", "runs", "rules"])
def test_a_summary_line_stays_out_of_the_document(action, monkeypatch, capsys):
    """An action's closing count goes to stderr, or `--json` does not parse."""
    from harness import apparatus, informants, keying
    from harness.cli import _corpus, _edition
    from harness.web import edition, stores

    monkeypatch.setattr(stores, "text_leaves", lambda root: ["1-001"])
    monkeypatch.setattr(edition, "figref_census", lambda root, refs, tick=None: {
        "rows": [], "counts": {"link": 0}, "pages": 1})
    monkeypatch.setattr(informants, "check", lambda root: {
        "census": [], "warnings": [], "errors": [], "records": 0, "narrators": 0})
    monkeypatch.setattr(apparatus, "check", lambda root: {
        "runs": [], "leaf_kinds": [], "leaves": [], "editor_leaves": [],
        "warnings": [], "errors": [], "folios": 0})
    monkeypatch.setattr(keying, "table_rows", lambda root: [])
    run = {"figrefs": _edition.run_figrefs, "informants": _edition.run_informants,
           "runs": _edition.run_runs, "rules": _corpus.run_rules}[action]
    run(SimpleNamespace(root=".", json=True, refs=[], all=True, refused=False,
                        limit=0, overrides=False, action=action))
    assert capsys.readouterr().out == ""
    json.loads(R.flush())


# ------------------------------------------------------------------- progress


class _FakeTTY(io.StringIO):
    def isatty(self):
        return True


# A redrawing bar uses cursor-up and erase-line (`[1A`, `[2K`) as well as colour.
# `ANSI` matches only colour, so a payload test sees anything else that leaks.
CSI = re.compile(r"\033\[[0-9;?]*[a-zA-Z]")


def _frames(buf) -> list[str]:
    return [f.strip() for f in CSI.sub("\n", buf.getvalue()).split("\n") if f.strip()]


def test_no_bar_when_stderr_is_not_a_terminal(monkeypatch):
    """`tick` is None and `pmap` skips the call."""
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    with R.progress("x") as tick:
        assert tick is None
    assert buf.getvalue() == ""


def test_a_short_sweep_draws_nothing(monkeypatch):
    """The threshold is elapsed time: an item count cannot tell a 4-page raster sweep
    from a 40-page `ocr lines`."""
    from harness.parallel import pmap

    buf = _FakeTTY()
    monkeypatch.setattr(sys, "stderr", buf)
    monkeypatch.setattr(R, "PROGRESS_AFTER", 10.0)
    with R.progress("checking") as tick:
        pmap(lambda x: x, range(30), 4, tick)
    assert _frames(buf) == []


def test_a_long_sweep_draws_a_bar_and_leaves_nothing_behind(monkeypatch):
    from harness.parallel import pmap

    buf = _FakeTTY()
    monkeypatch.setattr(sys, "stderr", buf)
    monkeypatch.setattr(R, "PROGRESS_AFTER", 0.0)
    with R.progress("checking zones") as tick:
        pmap(lambda x: x, range(30), 4, tick)
    # The whole stream: rich's Live refreshes on its own clock, so which frame is
    # last depends on thread timing.
    drawn = " ".join(_frames(buf))
    assert drawn, "no bar drawn"
    assert "checking zones" in drawn and "30/30" in drawn
    # `transient`: the last thing written is an erase.
    assert buf.getvalue().rstrip().endswith("\033[2K")


def test_the_bar_names_the_current_item(monkeypatch):
    from harness.parallel import pmap

    buf = _FakeTTY()
    monkeypatch.setattr(sys, "stderr", buf)
    monkeypatch.setattr(R, "PROGRESS_AFTER", 0.0)
    with R.progress("recognizing") as tick:
        pmap(lambda x: x, [f"1-{i:03d}" for i in range(30)], 1, tick)
    assert "1-029" in " ".join(_frames(buf))


# ---------------------------------------------------------------------- pager


def test_the_mode_is_resolved_before_the_pager_can_hide_the_terminal(monkeypatch):
    """`main` replaces `sys.stdout` with the pager's pipe before the action runs, so a
    mode asked for again would come back as TOON; hence the cache."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    a = args()
    assert R.mode(a) == "table"
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert R.mode(a) == "table", "mode changed when stdout was redirected"


def test_only_table_mode_pages(monkeypatch, tmp_path):
    """A pipe never pages, even when asked."""
    sink = tmp_path / "paged"
    monkeypatch.setenv("PAGER", f"tee {sink}")
    for m, paged in (("toon", False), ("json", False), ("table", True)):
        sink.unlink(missing_ok=True)
        with R.pager(args(_mode=m, pager=True)):
            print("payload")
        assert sink.exists() is paged, f"{m}: paged={sink.exists()}"


def test_the_pager_is_opt_in(monkeypatch, tmp_path):
    sink = tmp_path / "paged"
    monkeypatch.setenv("PAGER", f"tee {sink}")
    with R.pager(args(_mode="table")):
        print("payload")
    assert not sink.exists()


def test_an_opted_out_action_refuses_the_flag(monkeypatch, tmp_path):
    """`zones edit` and `reading review` print a URL and block on a server, so they declare
    `pageable=False`: in a pager the URL would sit unread."""
    sink = tmp_path / "paged"
    monkeypatch.setenv("PAGER", f"tee {sink}")
    with R.pager(args(_mode="table", pager=True, _pageable=False)):
        print("payload")
    assert not sink.exists()


def test_an_absent_pager_falls_back_to_printing(monkeypatch, capsys):
    monkeypatch.setenv("PAGER", "definitely-not-a-real-pager-9c3f")
    with R.pager(args(_mode="table", pager=True)):
        print("payload")
    assert capsys.readouterr().out.strip() == "payload"


def test_the_payload_reaches_the_pager_intact_and_stdout_is_restored(
        monkeypatch, tmp_path):
    """`main` prints the `--json` flush and any `ERROR:` after the context closes."""
    sink = tmp_path / "paged"
    monkeypatch.setenv("PAGER", f"tee {sink}")
    before = sys.stdout
    with R.pager(args(_mode="table", pager=True)):
        assert sys.stdout is not before, "stdout was not redirected"
        print(R.render(ROWS, "table"))
    assert sys.stdout is before, "stdout was not restored"
    text = sink.read_text()
    assert "1-048" in text and "g̣" in text and "pdftoppm -r 300" in text


def test_a_real_multi_section_verb_emits_one_document(tmp_path, capsys):
    """Through `main`, for the wiring: `out` defers and `main` flushes. `corpus
    normalize` is the cheapest multi-section verb, printing both passes and then its
    `verdict` even over an empty root. The order is asserted too."""
    from harness.cli import main

    assert main(["--root", str(tmp_path), "corpus", "normalize", "--all",
                 "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert list(doc) == ["normalize", "would_convert", "verdict"]
    assert doc["verdict"]["exit"] == 0
