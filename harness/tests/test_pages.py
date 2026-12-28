"""`tei generate` over many pages: it says what changed, checks what it built, and gives
the same answer however many processes it ran in.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from test_generate import lines_at, measured
from test_generate import stores as write_stores

from harness import generate as gen
from harness import pages
from harness.cli import main
from harness.rulings import Consulted

REFS = [f"1-02{n}" for n in range(1, 7)]


def said(ref: str, *more: str) -> list:
    return [("MainZone-P", lines_at([f"Body of {ref}.", "It runs on", *more]))]


@pytest.fixture
def book(tmp_path: Path) -> Path:
    for r in REFS:
        write_stores(tmp_path, r, said(r))
    measured(tmp_path, *REFS)
    return tmp_path


def generate(root: Path, capsys, *argv: str) -> tuple[int, dict]:
    code = main(["tei", "generate", *(argv or ("--all",)), "--json", "--root", str(root)])
    return code, json.loads(capsys.readouterr().out)


def reword(root: Path, ref: str, *more: str) -> None:
    write_stores(root, ref, said(ref, *more))
    measured(root, *REFS)


def test_only_the_changed_pages_are_listed_with_their_lines(book, capsys):
    code, got = generate(book, capsys)
    assert code == 0 and got["built"] == {"pages": 6, "new": 6, "changed": 0, "unchanged": 0,
                                          "not_built": 0, "failed": 0}
    assert "changed" not in got
    reword(book, "1-023", "to a third line.")
    code, got = generate(book, capsys)
    assert code == 0
    assert (got["built"]["changed"], got["built"]["unchanged"]) == (1, 5)
    assert [(r["ref"], r["was"], r["now"]) for r in got["changed"]] == [
        ("1-023", "It runs on</p>", "It runs on"), ("1-023", "", "to a third line.</p>")]
    code, got = generate(book, capsys)
    assert "changed" not in got and got["built"]["unchanged"] == 6


def test_a_long_list_is_a_count_a_page_unless_all_of_it_is_asked_for(book, capsys, monkeypatch):
    from harness.cli import _tei
    monkeypatch.setattr(_tei, "SHOWN", 3)
    generate(book, capsys)
    for r in ("1-022", "1-024"):
        reword(book, r, "to a third line.")
    _, got = generate(book, capsys)
    assert got["changed"] == [{"ref": "1-022", "lines": 2}, {"ref": "1-024", "lines": 2}]
    for r in ("1-022", "1-024"):
        reword(book, r)
    _, got = generate(book, capsys, "--all", "--full")
    assert len(got["changed"]) == 4 and "was" in got["changed"][0]


def test_a_page_that_fails_its_check_fails_the_build_and_says_where_it_is_put_right(book, capsys):
    (book / "data" / "opens.json").unlink()
    code, got = generate(book, capsys, "1-021")
    assert code == 1 and got["built"]["failed"] == 1
    row, = [r for r in got["found"] if r["kind"] == "error"]
    assert (row["ref"], row["kind"], row["step"], row["fix"]) == (
        "1-021", "error", "Zones", "harness zones opens 1-021 --commit")
    assert "opens" in row["finding"]


def test_what_only_the_builder_can_have_done_is_not_sent_back_to_the_builder(book, capsys,
                                                                            monkeypatch):
    real = gen.build

    def bad(*a, **k):
        doc, rep = real(*a, **k)
        return doc.replace("<p>Body", "<p><lb/>Body"), rep
    monkeypatch.setattr(gen, "build", bad)
    code, got = generate(book, capsys, "1-021")
    row, = [r for r in got["found"] if r["kind"] == "error"]
    assert code == 1 and row["step"] == "Page" and "tei generate" not in row["fix"]


def test_several_processes_give_what_one_does(book, tmp_path):
    """The rows, their order, the bytes written and the rulings reached."""
    from harness.text import held
    got = []
    for jobs in (1, 3):
        for r in REFS:
            gen.gen_path(r, book).unlink(missing_ok=True)
        used = Consulted()
        with held(), pages.Pages(book, len(REFS), jobs=jobs) as run:
            built = run.build(REFS, used)
            checked = run.check(REFS)
        got.append(([b._asdict() for b in built], used, [(r.ref, r.errors, r.warnings, r.metrics)
                                                       for r in checked],
                    [gen.gen_path(r, book).read_bytes() for r in REFS]))
    assert got[0] == got[1]
    assert [b["ref"] for b in got[0][0]] == REFS


def test_a_page_that_cannot_be_built_is_a_row_whichever_process_met_it(book):
    from harness.text import held
    next((book / "gt" / "zones").glob("*1-024.xml")).unlink()
    for jobs in (1, 3):
        with held(), pages.Pages(book, len(REFS), jobs=jobs) as run:
            built = run.build(REFS)
        assert [b.ref for b in built if b.why] == ["1-024"]


@pytest.mark.parametrize("kind", ["one of ours", "lxml's own"])
def test_a_failure_in_another_process_names_its_page(book, monkeypatch, kind):
    """lxml's error cannot be handed between processes, and without its own name the run
    would stop on the handing over."""
    from lxml import etree

    from harness.text import held
    real = gen.build

    def bad(ref, *a, **k):
        if ref == "1-025":
            if kind == "one of ours":
                raise ValueError("no")
            etree.fromstring("<not xml")
        return real(ref, *a, **k)
    monkeypatch.setattr(gen, "build", bad)
    with held(), pytest.raises(ValueError) as e:
        with pages.Pages(book, len(REFS), jobs=3) as run:
            run.build(REFS)
    assert "1-025" in " ".join([str(e.value), *getattr(e.value, "__notes__", ())])
