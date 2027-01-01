"""`tools/identify.py`'s offline half: how an adopted identity is written into its entry."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness import entities as E
from harness.tests.test_entities import entry

ROOT = Path(__file__).resolve().parent.parent.parent


def test_an_adopted_item_is_the_entrys_link_and_its_article_beside_it(tmp_path, monkeypatch):
    pytest.importorskip("requests")
    spec = importlib.util.spec_from_file_location("_identify_tool", ROOT / "tools/identify.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    entry(tmp_path, "river:lena", aliases=[("Lena", True)], gloss="A river.",
          extra="- link: geonames:2013\n")
    monkeypatch.setattr(w, "entities", lambda qids: {
        q: {"label": "Lena", "enwiki": "Lena River"} for q in qids})
    said = SimpleNamespace(root=str(tmp_path), pairs=["river:lena=Q46841"], from_file=None,
                           replace=False, commit=True)
    assert w.run_set(said) == 0
    rec = E.load(tmp_path)["river:lena"]
    assert rec["links"] == ["geonames:2013", "wikidata:Q46841", "wikipedia:Lena_River"]
    assert rec["gloss"] == "A river." and [t["form"] for t in rec["aliases"]] == ["Lena"]
