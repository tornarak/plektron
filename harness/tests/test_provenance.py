"""The `mz/` provenance record: what it refuses, what it round-trips, what it
declines to guess."""
from __future__ import annotations

import pytest
from lxml import etree

from harness import provenance as P
from harness.ns import ALTO_NS, TEI_NS

MODEL = {"step": "harness zones predict --decode dp",
         "label": "region segmentation", "kind": "model",
         "version": "kraken 7.0.3",
         "model": "models/zones-seg/zones-seg.safetensors",
         "sha256": "deadbeef", "device": "cuda:0"}


def test_a_model_producer_must_name_its_model_and_hash():
    for missing in ("model", "sha256"):
        with pytest.raises(ValueError, match="cannot be told"):
            P.Producer(**{**MODEL, missing: None})


def test_a_rule_producer_must_not_carry_a_checkpoint():
    with pytest.raises(ValueError, match="no model and no sha256"):
        P.Producer(step="harness fig propose", label="embedded-image placement",
                   kind="rule", version="harness 1", model="something.safetensors")


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValueError, match="kind must be"):
        P.Producer(**{**MODEL, "kind": "guess"})


def test_the_record_round_trips_through_the_settings_string():
    """An input that is not a string becomes one on construction."""
    p = P.Producer(**MODEL, inputs={"raster": "scans/x.png", "paragraph_cuts": 3})
    assert P._decode(P._encode(p)) == p
    assert p.inputs["paragraph_cuts"] == "3"


def test_a_legacy_free_text_block_reads_as_unwitnessed():
    """The exact strings the writers used before the record existed."""
    for legacy in (
        "model: models/zones-seg/zones-seg.safetensors; sha256: ab; device: cpu",
        "models/fig-seg/fig-seg.safetensors sha256:abcd device:cuda:0",
        "data/pdf_images.json embedded-image placement",
        "region segmentation, harness zones predict --decode raw",
        "",
    ):
        assert P._decode(legacy) is None, f"{legacy!r} must not reconstruct"


def test_a_block_that_opens_with_the_marker_but_will_not_parse_is_unwitnessed():
    assert P._decode("harness: 1; kind: model; step: x") is None
    assert P._decode("harness: 99; kind: rule; step: x; label: y; version: 1") is None


def test_a_value_holding_the_field_separator_is_refused_not_escaped():
    """It would parse back as two fields."""
    p = P.Producer(**MODEL, inputs={"raster": "a; b"})
    with pytest.raises(ValueError, match="field separator"):
        p.settings()


def test_the_description_is_the_string_the_writers_already_wrote():
    """`label, step`. Another shape would make every `mz/` file differ."""
    assert P.Producer(**MODEL).description == \
        "region segmentation, harness zones predict --decode dp"


def test_alto_and_kraken_paths_write_the_same_settings_string():
    """kraken's own ALTO template renders `settings` as `k: v` joined by '; ', and one
    parser serves both."""
    p = P.Producer(**MODEL)
    el = P.alto_processing(p)
    hand = el.find(f"{{{ALTO_NS}}}processingStepSettings").text
    assert hand == "; ".join(f"{k}: {v}" for k, v in p.settings().items())
    assert P._decode(hand) == p


def test_reading_an_alto_file_back(tmp_path):
    p = P.Producer(**MODEL)
    root = etree.Element(f"{{{ALTO_NS}}}alto")
    desc = etree.SubElement(root, f"{{{ALTO_NS}}}Description")
    desc.append(P.alto_processing(p))
    f = tmp_path / "page.xml"
    f.write_bytes(etree.tostring(root))
    assert P.read_producer(f) == p
    assert P.witnessed(f)


def test_two_producers_are_kept_and_the_last_one_wins(tmp_path):
    """`ocr predict` segments and then recognizes, with two models. The recognizer is
    last, and shaped the text."""
    seg = P.Producer(step="harness ocr predict", label="baseline segmentation",
                     kind="model", version="kraken 7.0.3", model="seg", sha256="a")
    rec = P.Producer(step="harness ocr predict", label="recognition",
                     kind="model", version="kraken 7.0.3", model="rec", sha256="b")
    root = etree.Element(f"{{{ALTO_NS}}}alto")
    desc = etree.SubElement(root, f"{{{ALTO_NS}}}Description")
    desc.append(P.alto_processing(seg, ident="OCR_1"))
    desc.append(P.alto_processing(rec, ident="OCR_2"))
    f = tmp_path / "page.xml"
    f.write_bytes(etree.tostring(root))
    assert P.read_producers(f) == [seg, rec]
    assert P.read_producer(f) == rec


def test_the_tei_appinfo_round_trips_and_uses_the_default_namespace(tmp_path):
    p = P.Producer(step="harness tei generate", label="rule-built page",
                   kind="rule", version="5", inputs={"digest": "abc123"})
    xml = etree.tostring(P.tei_appinfo(p), encoding="unicode")
    assert "ns0:" not in xml
    f = tmp_path / "page.xml"
    f.write_text(f'<TEI xmlns="{TEI_NS}"><teiHeader><encodingDesc>{xml}'
                 f'</encodingDesc></teiHeader></TEI>')
    assert P.read_producer(f) == p


def test_the_tei_appinfo_validates_against_the_projects_own_schema(tmp_path):
    """TEI's `application` takes `<label>` then `<p>`; a `<note>` does not validate."""
    p = P.Producer(step="harness tei generate", label="rule-built page",
                   kind="rule", version="5", inputs={"digest": "abc123"})
    info = etree.tostring(P.tei_appinfo(p), encoding="unicode").replace(
        f' xmlns="{TEI_NS}"', "")
    doc = (f'<TEI xmlns="{TEI_NS}"><teiHeader><fileDesc>'
           "<titleStmt><title>t</title></titleStmt>"
           "<publicationStmt><p>p</p></publicationStmt>"
           "<sourceDesc><p>s</p></sourceDesc></fileDesc>"
           f"<encodingDesc>{info}</encodingDesc></teiHeader>"
           "<text><body><p>x</p></body></text></TEI>")
    from harness.schema import check
    assert check(etree.ElementTree(etree.fromstring(doc.encode()))) == []


def test_kraken_version_is_read_not_written_down():
    """From the distribution's metadata: `kraken.__version__` does not exist."""
    v = P.kraken_version()
    assert v.startswith("kraken ") and "unknown" not in v
    assert v.split()[1][0].isdigit()


def test_the_census_counts_a_legacy_file_as_unwitnessed(tmp_path):
    d = tmp_path / "mz" / "zones"
    d.mkdir(parents=True)
    root = etree.Element(f"{{{ALTO_NS}}}alto")
    desc = etree.SubElement(root, f"{{{ALTO_NS}}}Description")
    proc = etree.SubElement(desc, f"{{{ALTO_NS}}}Processing")
    etree.SubElement(proc, f"{{{ALTO_NS}}}processingStepSettings").text = \
        "model: m; sha256: a; device: cpu"
    (d / "chukchi-1-001.xml").write_bytes(etree.tostring(root))

    desc.append(P.alto_processing(P.Producer(**MODEL)))
    (d / "chukchi-1-002.xml").write_bytes(etree.tostring(root))

    row = next(r for r in P.census(tmp_path) if r["store"] == "mz/zones")
    assert (row["files"], row["witnessed"], row["unwitnessed"]) == (2, 1, 1)
    assert "harness zones predict --decode dp [model]" in row["producers"]


def test_the_census_reports_every_mz_store_even_when_absent(tmp_path):
    """`mz/` is derived, and a fresh clone has none of it."""
    rows = P.census(tmp_path)
    assert [r["store"] for r in rows] == [s for s, _ in P.MZ_STORES]
    assert all(r["files"] == 0 for r in rows)


# --- the PNG carrier and the derived farms ----------------------------------


def _png(path, meta=None):
    from PIL import Image
    Image.new("L", (4, 4), 255).save(path, pnginfo=meta)
    return path


def test_a_png_carries_the_same_settings_string_the_alto_does(tmp_path):
    """A raster copied out of the tree has to say on its own what made it."""
    p = P.Producer(step="harness ocr blot", label="painted", kind="rule",
                   version="1", inputs={"ref": "1-048", "store": "ocr"})
    got = P.read_producers(_png(tmp_path / "a.png", P.png_meta(p)))
    assert got == [p]
    settings = P.alto_processing(p).find(f"{{{ALTO_NS}}}processingStepSettings")
    assert settings.text == P.encode(p)


def test_an_unstamped_png_reads_as_unwitnessed_not_as_an_error(tmp_path):
    assert P.read_producers(_png(tmp_path / "b.png")) == []
    assert not P.witnessed(tmp_path / "b.png")


def test_a_file_that_is_not_a_png_at_all_is_unwitnessed_rather_than_a_crash(tmp_path):
    """One unreadable file in a farm must not stop a corpus-wide census."""
    (tmp_path / "c.png").write_bytes(b"not a png")
    assert P.read_producers(tmp_path / "c.png") == []


def test_the_census_covers_the_painted_farms_and_the_review_images(tmp_path):
    """What a human looks at when ratifying, listed even when empty."""
    rows = {r["store"] for r in P.census(tmp_path)}
    assert {"scans/w-blotted", "scans/w-figs-blotted", "scans/fig-crops",
            "review/*/crops", "review/captions/sheets"} <= rows


def test_a_farm_row_counts_across_every_ref_rather_than_one_row_each(tmp_path):
    p = P.Producer(step="harness ocr crops", label="cut", kind="rule",
                   version="1", inputs={"ref": "1-048"})
    for ref in ("1-048", "1-049"):
        d = tmp_path / "review" / ref / "crops"
        d.mkdir(parents=True)
        _png(d / "000-001-x.png", P.png_meta(p))
    bare = tmp_path / "review" / "1-050" / "crops"
    bare.mkdir(parents=True)
    _png(bare / "000-001-y.png")

    row = next(r for r in P.census(tmp_path) if r["store"] == "review/*/crops")
    assert (row["files"], row["witnessed"], row["unwitnessed"]) == (3, 2, 1)


def test_the_digest_is_of_the_file_and_matches_hashlib(tmp_path):
    import hashlib
    p = tmp_path / "d.bin"
    p.write_bytes(b"x" * (1 << 21))
    assert P.digest(p) == hashlib.sha256(b"x" * (1 << 21)).hexdigest()
