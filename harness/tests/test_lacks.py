"""`entity open`: what the entries themselves lack."""
from __future__ import annotations

import json
from pathlib import Path

from test_entities import entry

from harness import lacks


def _authorities(root: Path, *works) -> None:
    p = root / "edition"
    p.mkdir(parents=True, exist_ok=True)
    (p / "authorities.json").write_text(json.dumps({"authorities": [
        {"key": k, "cited_as": [{"name": n, "volume": v, "short_title": t}
                                for n, v, t in cited]}
        for k, cited in works]}), encoding="utf-8")


def names(root, *aliases, extra="", **kw):
    entry(root, "source:dall-1870", aliases=[(a, True) for a in aliases],
          extra="- authority: dall1870\n" + extra, **kw)
    return [r["form"] for r in lacks.ask(root)["printed_name"]]


def test_a_cited_works_printed_names_are_wanted_until_its_entry_has_them(tmp_path):
    """The book sets both `Dall, I` and `Dall I`, and both are its spellings."""
    _authorities(tmp_path, ("dall1870", [("Dall", "I", None), ("Dall", None, "Alaska")]))
    assert names(tmp_path, "Dall") == ["Dall, Alaska", "Dall, I", "Dall I"]
    assert names(tmp_path, "Dall", "Dall, I", "Dall I") == ["Dall, Alaska"]


def test_a_bare_surname_is_no_name_of_a_work(tmp_path):
    """It names the man as readily, and a rule links it by its page number."""
    _authorities(tmp_path, ("dall1870", [("Dall", None, None)]))
    assert names(tmp_path) == []


def test_a_printed_name_another_entry_has_says_whose(tmp_path):
    _authorities(tmp_path, ("dall1870", [("Dall", "I", None)]))
    entry(tmp_path, "person:dall", aliases=[("Dall, I", False)])
    names(tmp_path)
    assert {r["form"]: r["also_names"] for r in lacks.ask(tmp_path)["printed_name"]} == {
        "Dall, I": "person:dall", "Dall I": ""}


def test_a_book_with_no_bibliography_asks_for_none(tmp_path):
    entry(tmp_path, "source:dall-1870", extra="- authority: dall1870\n")
    assert lacks.ask(tmp_path)["printed_name"] == []


def test_an_entry_wants_approval_and_each_spelling_added_since(tmp_path):
    entry(tmp_path, "place:a", review="mz", aliases=[("A", True)])
    p = entry(tmp_path, "place:b", aliases=[("B", True), ("Be", True)])
    p.write_text(p.read_text(encoding="utf-8").replace(
        "| Be |  | yes | |", "| Be | | yes | | model:x | model:y |"), encoding="utf-8")
    got = lacks.ask(tmp_path)
    assert [(r["id"], r["spelling"]) for r in got["approval"]] == [
        ("place:a", ""), ("place:b", "Be")]
    assert [r["id"] for r in got["reader"]] == ["place:a"], "place:b's was read by model:y"


def test_a_name_an_unapproved_entry_also_claims_is_a_clash(tmp_path):
    entry(tmp_path, "place:a", aliases=[("Markova", True)])
    entry(tmp_path, "person:a", review="mz", aliases=[("Markova", True)])
    assert lacks.ask(tmp_path)["clash"] == [
        {"form": "Markova", "approved": "place:a", "unapproved": "person:a"}]
    entry(tmp_path, "person:a", aliases=[("Markova", False)])
    assert lacks.ask(tmp_path)["clash"] == [], "two approved ones have a card"


def test_a_place_outside_the_atlas_wants_a_position_and_a_person_never_does(tmp_path):
    entry(tmp_path, "place:a")
    entry(tmp_path, "person:b")
    entry(tmp_path, "place:c", extra="- geo: 66.05 -169.6\n")
    assert [r["id"] for r in lacks.ask(tmp_path)["position"]] == ["place:a"]
