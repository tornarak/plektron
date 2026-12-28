"""`entity rename`: what it writes must pass the corpus's own gate."""
from __future__ import annotations

from harness.cli import main

CARD = """\
# place:markovo — Markovo

- by: ed
- review: mz

A village.

## aliases

| form | lang | auto | note |
|---|---|---|---|
"""


def test_the_filed_old_name_passes_normalize(tmp_path, capsys):
    """An empty cell is `| |`: two spaces in a row is a §2.9 finding."""
    d = tmp_path / "edition" / "entities" / "place"
    d.mkdir(parents=True)
    (d / "markovo.md").write_text(CARD, encoding="utf-8")
    root = ["--root", str(tmp_path)]
    assert main([*root, "entity", "rename", "place:markovo", "place:markova",
                 "--canonical", "Markova", "--commit"]) == 0
    assert "| Markovo |" in (d / "markova.md").read_text(encoding="utf-8")
    assert main([*root, "corpus", "normalize", "--all"]) == 0, capsys.readouterr().out
