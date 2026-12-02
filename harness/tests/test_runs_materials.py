"""Runs and titles for a text read in a deeper unit than its chapters.

The 1900 *Materials*' ToC level 1 is three Sections of up to 230 pages; the unit
a reader reads whole is the numbered text, its level 2, and its front matter
opens no milestone at all. Each is the text's own declaration in
`edition/runs.json`, and a text that declares none — *The Chukchee* — reads as
it did.
"""
from __future__ import annotations

import json
from pathlib import Path

from harness import chapters
from harness.web import stores


def _runs_json(root: Path, doc: dict) -> None:
    d = root / "edition"
    d.mkdir(parents=True, exist_ok=True)
    (d / "runs.json").write_text(json.dumps(doc), encoding="utf-8")


def test_the_run_level_is_the_text_s_to_declare(tmp_path):
    assert chapters.level(tmp_path) == chapters.LEVEL
    _runs_json(tmp_path, {"chapter_level": 2, "runs": []})
    assert chapters.level(tmp_path) == 2


def test_front_matter_is_a_declared_text_run(tmp_path):
    _runs_json(tmp_path, {"runs": [], "text_runs": [
        {"id": "foreword", "title_en": "Salemann's foreword", "refs": ["1-15", "1-016"]},
        {"id": "introduction", "toc_id": "front.introduction", "title": "Введеніе",
         "title_en": "Introduction", "refs": ["1-021"]}]})
    got = chapters.declared(tmp_path)
    assert [r["id"] for r in got] == ["foreword", "introduction"]
    assert got[0]["refs"] == ["1-015", "1-016"] and got[0]["kind"] == chapters.KIND
    # A page that prints no heading has no printed title to show; the run is
    # listed by the editor's English and claims nothing printed.
    assert got[0]["title"] == got[0]["title_en"] == "Salemann's foreword"
    assert got[1]["slug"] == "front/introduction" and got[1]["title"] == "Введеніе"


def test_a_declared_run_has_no_toc_neighbours(tmp_path):
    """It stands outside the ToC's chapters; asking for its neighbours raised
    `StopIteration`, which the server turned into a 500 on every front-matter run."""
    _runs_json(tmp_path, {"chapter_level": 2, "runs": []})
    assert chapters.neighbours(tmp_path, "foreword") == (None, None)


def test_a_short_title_is_read_from_the_header(tmp_path):
    t = tmp_path / "tei"
    t.mkdir()
    ns = "http://www.tei-c.org/ns/1.0"
    (t / "corpus-header.xml").write_text(
        f'<teiHeader xmlns="{ns}"><fileDesc><titleStmt>'
        '<title type="main">Матеріалы по изученію чукотскаго языка</title>'
        '<title type="short" xml:lang="en">Chukchee Materials</title>'
        '</titleStmt></fileDesc></teiHeader>', encoding="utf-8")
    w = stores.work(tmp_path)
    assert w["short"] == "Chukchee Materials" and w["title"].startswith("Матеріалы")


def test_a_header_with_no_short_title_shows_its_title(tmp_path):
    t = tmp_path / "tei"
    t.mkdir()
    (t / "corpus-header.xml").write_text(
        '<teiHeader xmlns="http://www.tei-c.org/ns/1.0"><fileDesc><titleStmt>'
        '<title type="main">The Chukchee</title></titleStmt></fileDesc></teiHeader>',
        encoding="utf-8")
    assert stores.work(tmp_path)["short"] == "The Chukchee"
