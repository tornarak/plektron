"""`harness/mets.py`: a manifest for any ALTO store, never written into the store it
describes."""
from __future__ import annotations

from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from harness.mets import ALTO_STORES, METS_NS, build_mets, write_mets


def _store(root: Path, store: str, names: list[str]) -> None:
    d = root / store
    d.mkdir(parents=True, exist_ok=True)
    for n in names:
        (d / n).write_text("<alto/>", encoding="utf-8")


class TestBuildMets:
    def test_one_file_entry_and_one_page_div_per_name(self):
        xml = build_mets(["chukchi-1-001.xml", "chukchi-1-002.xml"])
        t = ET.fromstring(xml)
        assert len(t.findall(f".//{{{METS_NS}}}file")) == 2
        divs = t.findall(f".//{{{METS_NS}}}div[@TYPE='page']")
        assert len(divs) == 2

    def test_every_fptr_resolves_to_a_declared_file_id(self):
        t = ET.fromstring(build_mets([f"chukchi-1-{i:03d}.xml" for i in range(1, 6)]))
        ids = {f.get("ID") for f in t.findall(f".//{{{METS_NS}}}file")}
        ptrs = {p.get("FILEID") for p in t.findall(f".//{{{METS_NS}}}fptr")}
        assert ptrs == ids
        assert len(ids) == 5

    def test_a_name_needing_escaping_survives_as_a_value(self):
        """The corpus has no such name, so nothing else would notice."""
        t = ET.fromstring(build_mets(['a&b"c.xml']))
        loc = t.find(f".//{{{METS_NS}}}FLocat")
        assert loc.get("{http://www.w3.org/1999/xlink}href") == 'a&b"c.xml'

    def test_no_image_filegrp(self):
        """It would name rasters the archive does not carry; on import the pages match
        images already in the document."""
        t = ET.fromstring(build_mets(["chukchi-1-001.xml"]))
        uses = {g.get("USE") for g in t.findall(f".//{{{METS_NS}}}fileGrp")}
        assert uses == {"export"}


class TestWriteMets:
    def test_it_serves_a_store_that_is_not_gt_fig(self, tmp_path):
        _store(tmp_path, "gt/ocr", ["chukchi-1-002.xml", "chukchi-1-001.xml"])
        rep = write_mets("gt/ocr", tmp_path / "out", tmp_path, stem="chukchi")
        assert rep["store"] == "gt/ocr"
        assert rep["files"] == 2
        assert (tmp_path / "out" / "METS.xml").exists()

    def test_names_are_sorted_which_for_this_corpus_is_page_order(self, tmp_path):
        _store(tmp_path, "gt/ocr",
               ["chukchi-1-010.xml", "chukchi-1-002.xml", "chukchi-1-001.xml"])
        rep = write_mets("gt/ocr", tmp_path / "out", tmp_path, stem="chukchi")
        assert (rep["first"], rep["last"]) == ("chukchi-1-001.xml",
                                               "chukchi-1-010.xml")

    def test_it_writes_only_where_told_and_never_into_the_store(self, tmp_path):
        _store(tmp_path, "gt/ocr", ["chukchi-1-001.xml"])
        write_mets("gt/ocr", tmp_path / "out", tmp_path, stem="chukchi")
        assert not (tmp_path / "gt" / "ocr" / "METS.xml").exists()

    def test_a_non_page_file_beside_the_altos_is_not_manifested(self, tmp_path):
        _store(tmp_path, "gt/ocr", ["chukchi-1-001.xml"])
        (tmp_path / "gt" / "ocr" / "METS.xml").write_text("<mets/>")
        (tmp_path / "gt" / "ocr" / "notes.txt").write_text("x")
        rep = write_mets("gt/ocr", tmp_path / "out", tmp_path, stem="chukchi")
        assert rep["files"] == 1

    def test_an_empty_store_raises_rather_than_writing_an_empty_manifest(self, tmp_path):
        """An empty manifest would import as a document with no pages."""
        (tmp_path / "mz" / "fig").mkdir(parents=True)
        with pytest.raises(ValueError, match="no chukchi"):
            write_mets("mz/fig", tmp_path / "out", tmp_path, stem="chukchi")
        assert not (tmp_path / "out").exists()

    def test_an_absent_store_raises_too(self, tmp_path):
        """The ordinary case on a fresh clone: every `mz/` tree is gitignored."""
        with pytest.raises(ValueError, match="no chukchi"):
            write_mets("mz/ocr", tmp_path / "out", tmp_path, stem="chukchi")

    def test_two_stores_into_one_directory_keep_the_second(self, tmp_path):
        """Known and not prevented: eScriptorium needs the name `METS.xml`."""
        _store(tmp_path, "gt/ocr", ["chukchi-1-001.xml"])
        _store(tmp_path, "gt/fig", ["chukchi-2-001.xml", "chukchi-2-002.xml"])
        write_mets("gt/ocr", tmp_path / "out", tmp_path, stem="chukchi")
        write_mets("gt/fig", tmp_path / "out", tmp_path, stem="chukchi")
        t = ET.parse(tmp_path / "out" / "METS.xml").getroot()
        assert len(t.findall(f".//{{{METS_NS}}}file")) == 2


class TestStorePool:
    def test_the_pool_is_the_stores_the_repo_declares(self):
        assert len(set(ALTO_STORES)) == len(ALTO_STORES)
        for s in ALTO_STORES:
            assert not s.startswith("/") and not s.endswith("/")
            assert s.count("/") <= 1

    def test_the_views_are_gone_and_the_pair_is_the_export(self):
        """No store blends `gt/` and `mz/`; that export is the ordered pair."""
        from harness.mets import parse_stores
        assert "ocr" not in ALTO_STORES and "zones" not in ALTO_STORES
        assert parse_stores("gt/ocr,mz/ocr") == ("gt/ocr", "mz/ocr")
        assert parse_stores("gt/fig") == ("gt/fig",)
        with pytest.raises(ValueError, match="not an ALTO store"):
            parse_stores("ocr")
        with pytest.raises(ValueError, match="named twice"):
            parse_stores("gt/ocr,gt/ocr")

    def test_a_pair_copies_each_pages_winning_file_beside_the_manifest(self, tmp_path):
        """No directory holds the combined set, so the files travel with the manifest.
        The first store wins where both hold the page."""
        for store, names in (("gt/ocr", ["chukchi-1-001.xml"]),
                             ("mz/ocr", ["chukchi-1-001.xml", "chukchi-1-002.xml"])):
            d = tmp_path / store
            d.mkdir(parents=True)
            for n in names:
                (d / n).write_text(f"<x store='{store}'/>")
        rep = write_mets(("gt/ocr", "mz/ocr"), tmp_path / "out", tmp_path, stem="chukchi")
        assert (rep["files"], rep["from gt/ocr"], rep["from mz/ocr"]) == (2, 1, 1)
        assert (tmp_path / "out" / "chukchi-1-001.xml").read_text() == "<x store='gt/ocr'/>"
        assert (tmp_path / "out" / "chukchi-1-002.xml").read_text() == "<x store='mz/ocr'/>"
        t = ET.parse(tmp_path / "out" / "METS.xml").getroot()
        assert len(t.findall(f".//{{{METS_NS}}}file")) == 2
        # A second run would manifest this run's copies as its own.
        with pytest.raises(ValueError, match="already holds"):
            write_mets(("gt/ocr", "mz/ocr"), tmp_path / "out", tmp_path, stem="chukchi")

    def test_write_mets_does_not_enforce_the_pool(self, tmp_path):
        """The list is a CLI convenience."""
        _store(tmp_path, "elsewhere", ["chukchi-1-001.xml"])
        assert write_mets("elsewhere", tmp_path / "out", tmp_path, stem="chukchi")["files"] == 1
