"""Which text an invocation means: the four outcomes, and the two groups that need none."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import write_project

from harness import cli
from harness.entities import alias_index, auto_forms, load, rank_of
from harness.entity_file import approve_text
from harness.layout import (
    ProjectError,
    citation_errors,
    dpi,
    lang,
    native_langs,
    page_files,
    project,
    project_root,
    px,
    recorded,
    ref_of,
    refuse_another_texts,
    repo_root,
    shared,
    site_base,
    unlisted_langs,
    witness,
    witnesses,
    workspace_root,
    workspace_stems,
)


def test_a_named_root_with_a_manifest_is_that_text(tmp_path):
    assert project_root(tmp_path) == tmp_path


def test_a_named_root_without_one_refuses_and_never_falls_back_to_the_cwd(
        tmp_path, monkeypatch):
    """A mistyped root would otherwise write to the wrong book."""
    monkeypatch.chdir(write_project(tmp_path / "here"))
    with pytest.raises(ProjectError, match="no project.json"):
        project_root(tmp_path / "typo")


def test_named_nothing_the_nearest_ancestor_answers_relative_to_the_cwd(
        tmp_path, monkeypatch):
    """Relative, because what a run records must not carry this machine's paths."""
    text = write_project(tmp_path / "ws" / "text")
    (text / "gt" / "ocr").mkdir(parents=True)
    monkeypatch.chdir(text)
    assert project_root(None) == Path(".")
    monkeypatch.chdir(text / "gt" / "ocr")
    assert project_root(None) == Path("../..")


def test_named_nothing_outside_any_text_refuses_and_names_what_exists(
        tmp_path, monkeypatch):
    bare = tmp_path / "bare"
    bare.mkdir()
    (tmp_path / "project.json").unlink()
    monkeypatch.chdir(bare)
    with pytest.raises(ProjectError, match="jesup/bogoras-chukchee"):
        project_root(None)


def test_a_workspace_is_found_above_a_text_and_is_optional(tmp_path):
    text = write_project(tmp_path / "ws" / "text")
    assert workspace_root(text) is None
    (tmp_path / "ws" / "workspace.json").write_text("{}", encoding="utf-8")
    assert workspace_root(text) == (tmp_path / "ws").resolve()


def test_a_recorded_path_never_carries_this_machines_directories(tmp_path):
    text = write_project(tmp_path / "ws" / "text")
    (tmp_path / "ws" / "workspace.json").write_text("{}", encoding="utf-8")
    assert recorded(text, "models/a.mlmodel") == "models/a.mlmodel"
    assert recorded(text, text / "models/a.mlmodel") == "models/a.mlmodel"
    assert recorded(text, tmp_path / "ws/other/models/a.mlmodel") == "../other/models/a.mlmodel"
    assert recorded(text, tmp_path / "elsewhere/a.mlmodel") == "a.mlmodel"


def test_the_cli_exits_2_outside_a_text_and_the_repo_groups_still_answer(capsys):
    """`verbs` and `agents` read the repo, so a person at its top may ask them."""
    os.chdir(repo_root())
    try:
        assert cli.main(["corpus", "state", "--all"]) == 2
        assert "not inside a text" in capsys.readouterr().err
        assert cli.main(["verbs", "show", "tei generate"]) == 0
    finally:
        os.chdir(repo_root() / "jesup" / "bogoras-chukchee")


def test_verbs_reads_the_harness_reference_whatever_root_names(capsys):
    """A reading pass types `--root jesup/bogoras-materials` on every call."""
    text = repo_root() / "jesup" / "bogoras-materials"
    assert cli.main(["verbs", "show", "tei generate", "--root", str(text)]) == 0
    assert "### tei generate" in capsys.readouterr().out


def test_a_text_composes_over_its_workspace_by_relative_path(tmp_path):
    """Reads fall through; a write lands in the workspace unless the text holds the
    store, so adding one entry cannot start shadowing all of them."""
    (tmp_path / "ws" / "workspace.json").parent.mkdir(parents=True)
    (tmp_path / "ws" / "workspace.json").write_text("{}", encoding="utf-8")
    text = write_project(tmp_path / "ws" / "text")
    ws = (tmp_path / "ws").resolve()
    assert shared(text, "edition/entities") == ws / "edition/entities"
    (text / "edition/entities").mkdir(parents=True)
    assert shared(text, "edition/entities") == text / "edition/entities"
    assert shared(tmp_path, "edition/entities") == tmp_path / "edition/entities"


def test_a_model_fitted_to_another_text_is_read_but_not_overwritten_or_scored(tmp_path):
    (tmp_path / "ws" / "models").mkdir(parents=True)
    (tmp_path / "ws" / "workspace.json").write_text("{}", encoding="utf-8")
    text = write_project(tmp_path / "ws" / "text", "koryak")
    man = tmp_path / "ws" / "models" / "m.json"
    man.write_text('{"text": "chukchi"}', encoding="utf-8")
    with pytest.raises(ValueError, match="fitted to `chukchi`"):
        refuse_another_texts(man, text)
    man.write_text('{"text": "koryak"}', encoding="utf-8")
    refuse_another_texts(man, text)


def _workspace_with(tmp_path, *stems):
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "workspace.json").write_text("{}", encoding="utf-8")
    return [write_project(ws / f"t{i}", s) for i, s in enumerate(stems)]


def test_a_citation_in_a_shared_store_names_a_book_a_text_declares(tmp_path):
    text, _ = _workspace_with(tmp_path, "chukchi", "koryak")
    assert citation_errors("see chukchi-1-044 and koryak-2-010", text) == []
    assert "is bare" in citation_errors("see 1-044", text)[0]
    assert "no text here declares" in citation_errors("see yukaghir-1-044", text)[0]
    # Neither a URL's digits nor a printed date is a page.
    assert citation_errors("https://x.org/a/1-044 in 1904-1907", text) == []


def test_two_texts_sharing_a_stem_are_found(tmp_path):
    text, _ = _workspace_with(tmp_path, "chukchi", "chukchi")
    assert workspace_stems(text) == ["chukchi", "chukchi"]


def test_an_alias_table_licenses_the_rule_on_its_own_text_only(tmp_path):
    """What a form means is a fact about a book, and approving from a book approves its own
    table."""
    chukchi, koryak = _workspace_with(tmp_path, "chukchi", "koryak")
    f = tmp_path / "ws" / "edition" / "entities" / "place" / "markova.md"
    f.parent.mkdir(parents=True)
    head = "| form | lang | auto | note |\n|---|---|---|---|\n"
    f.write_text("# place:markova — Markova\n\n- by: ed\n- review: ed\n\n## aliases\n\n"
                 f"{head}| Markovo | | yes | |\n\n## aliases: chukchi\n\n"
                 f"{head}| Markova | | yes | |\n\n## aliases: koryak\n\n"
                 "| form | lang | auto | note | by | review |\n|---|---|---|---|---|---|\n"
                 "| Маркова | ru | yes | | model:a | mz |\n", encoding="utf-8")
    assert auto_forms(alias_index(load(chukchi))) == {
        "Markova": "place:markova", "Markovo": "place:markova"}
    assert load(koryak)["place:markova"]["review"] == "ed"
    ranks = lambda: {f: rank_of(c) for f, c in alias_index(load(koryak)).items()}
    assert ranks() == {"Markovo": "#mz", "Маркова": "#llm"}

    f.write_text(approve_text(f.read_text(encoding="utf-8"), koryak), encoding="utf-8")
    assert f.read_text(encoding="utf-8").count("| model:a | ed |") == 1
    assert ranks() == {"Markovo": "#mz", "Маркова": "#mz"}
    assert approve_text(f.read_text(encoding="utf-8"), koryak) == f.read_text(encoding="utf-8")


def test_a_sites_prefix_comes_from_its_folders(tmp_path):
    text, _ = _workspace_with(tmp_path, "chukchi", "koryak")
    assert site_base(text) == "/ws/t0"
    assert site_base(write_project(tmp_path / "alone")) == "/alone"


# --- what a second text declares -------------------------------------------


def _manifest(root: Path, **fields) -> Path:
    """`root`'s manifest with `fields` laid over the fixture's."""
    write_project(root)
    p = root / "project.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps({**rec, **fields}) + "\n", encoding="utf-8")
    return root


def test_a_manifest_that_says_nothing_means_what_the_first_text_always_meant(tmp_path):
    assert (lang(tmp_path), dpi(tmp_path)) == ("en", 300)
    assert witnesses(tmp_path) == []
    assert px(tmp_path, 20) == 20


def test_a_manifest_declares_its_prose_language_from_the_table(tmp_path):
    assert lang(_manifest(tmp_path / "ru", lang="ru", prose_langs=["ru"])) == "ru"
    with pytest.raises(ProjectError, match="not in langs.LANGS"):
        lang(_manifest(tmp_path / "xx", lang="xx"))


def test_a_books_prose_is_never_in_a_tier1_language(tmp_path):
    """A Tier-1 base would make every unmarked span a native form."""
    with pytest.raises(ProjectError, match="Tier-1"):
        lang(_manifest(tmp_path, lang="ckt"))


def test_which_languages_are_native_is_the_books_own_setting(tmp_path):
    from harness.langs import is_tier1
    a = _manifest(tmp_path / "a", prose_langs=["ru"], native_langs=["sah"])
    b = _manifest(tmp_path / "b", prose_langs=["sah"], native_langs=["ckt"])
    assert (is_tier1("sah", native_langs(a)), is_tier1("ru", native_langs(a))) == (True, False)
    assert not is_tier1("sah", native_langs(b)) and is_tier1("ckt-Cyrl", native_langs(b))
    assert is_tier1("und", native_langs(b)) and is_tier1("mul", native_langs(b))
    assert unlisted_langs(["sah", "ru", "en", "mul", "ckt"], a) == ["ckt"]


@pytest.mark.parametrize("fields", [
    {"prose_langs": ["xx"]}, {"native_langs": ["und"]}, {"native_langs": ["ckt-Cyrl"]},
    {"native_langs": "ckt"}, {"prose_langs": ["ru"], "native_langs": ["ru"]},
    {"native_langs": ["en"]}])
def test_a_language_list_that_says_nothing_sound_is_refused(tmp_path, fields):
    with pytest.raises(ProjectError, match="_langs"):
        project(_manifest(tmp_path, **fields))


def test_a_manifest_naming_a_notation_is_refused_and_told_where_the_rules_are(tmp_path):
    """The rules are the text's `config/keying.json` over its workspace's."""
    with pytest.raises(ProjectError, match="config/keying.json"):
        project(_manifest(tmp_path / "k", notation="kolyma-1900"))


def test_a_hyphen_at_the_lines_head_is_the_texts_to_declare(tmp_path):
    from harness.layout import hyphen_leads

    assert not hyphen_leads(tmp_path)
    assert hyphen_leads(_manifest(tmp_path / "m", hyphen_leads=True))
    with pytest.raises(ProjectError, match="hyphen_leads"):
        hyphen_leads(_manifest(tmp_path / "x", hyphen_leads="yes"))


@pytest.mark.parametrize("bad", [0, -300, 600.0, "600", True])
def test_dpi_is_a_positive_integer(tmp_path, bad):
    with pytest.raises(ProjectError, match="dpi"):
        dpi(_manifest(tmp_path, dpi=bad))


def test_a_threshold_keeps_its_physical_size_at_another_resolution(tmp_path):
    root = _manifest(tmp_path, dpi=600)
    assert px(root, 20) == 40
    assert px(root, 6) == 12


def test_a_covers_crop_is_four_pixels_of_the_picture_the_text_names(tmp_path):
    from harness.layout import cover_crop, cover_drawing
    image = {"image": "file:art/c.png", "image-caption": "x",
             "image-source": "https://a.example/c"}
    assert cover_crop(_manifest(tmp_path / "none", image=image)) is None
    assert cover_crop(_manifest(tmp_path / "m", image=image,
                                cover={"crop": [1, 2, 30, 40]})) == [1, 2, 30, 40]
    for i, bad in enumerate(([1, 2, 30], [30, 2, 1, 40], [1, 2, 30, "40"])):
        with pytest.raises(ProjectError, match="crop"):
            project(_manifest(tmp_path / f"x{i}", image=image, cover={"crop": bad}))
    with pytest.raises(ProjectError, match="names none"):
        project(_manifest(tmp_path / "bare", cover={"crop": [1, 2, 30, 40]}))
    for i, bad in enumerate(({}, {"drawing": False}, {"drawing": True, "fade": 0}, "whole")):
        with pytest.raises(ProjectError, match="drawing"):
            project(_manifest(tmp_path / f"d{i}", image=image, cover=bad))
    assert cover_drawing(_manifest(tmp_path / "d", image=image, cover={"drawing": True}))
    assert not cover_drawing(tmp_path / "m")


def test_a_witness_pdf_is_declared_under_its_own_folder_and_is_not_a_part(tmp_path):
    """Under `pdfs/witness/`, because `scans` substring-matches part names over
    `pdfs/*.pdf`, and a witness named like the master would be cut into `scans/`."""
    w = {"id": "b", "pdf": "pdfs/witness/copy-2.pdf", "label": "Berkeley copy"}
    root = _manifest(tmp_path / "ok", witnesses=[w])
    assert witness(root, "b") == w
    with pytest.raises(ProjectError, match="declared: b"):
        witness(root, "c")
    with pytest.raises(ProjectError, match="witness"):
        project(_manifest(tmp_path / "flat", witnesses=[{**w, "pdf": "pdfs/copy-2.pdf"}]))
    with pytest.raises(ProjectError, match="twice"):
        project(_manifest(tmp_path / "dup", witnesses=[w, w]))


def test_masterless_entries_are_refs(tmp_path):
    with pytest.raises(ProjectError, match="masterless"):
        project(_manifest(tmp_path, masterless=["1"]))


def test_a_stem_that_prefixes_another_is_not_that_other(tmp_path):
    """`chukchi` is a prefix of `chukchi-materials`, and both live in one workspace.
    A page file, a ref and a ratification must each match the stem whole."""
    chukchi, materials = _workspace_with(tmp_path, "chukchi", "chukchi-materials")
    scans = materials / "scans"
    scans.mkdir()
    (scans / "chukchi-materials-1-058.png").write_bytes(b"")
    assert page_files(scans, ".png", chukchi) == []
    assert [p.name for p in page_files(scans, ".png", materials)] == [
        "chukchi-materials-1-058.png"]
    with pytest.raises(ValueError):
        ref_of("chukchi-materials-1-058", chukchi)
    assert ref_of("chukchi-materials-1-058", materials) == "1-058"

    f = tmp_path / "ws" / "edition" / "entities" / "place" / "markova.md"
    f.parent.mkdir(parents=True)
    f.write_text("# place:markova — Markova\n\n- by: ed\n- review: ed\n\n"
                 "## aliases: chukchi-materials\n\n"
                 "| form | lang | auto | note |\n|---|---|---|---|\n| Маркова | ru | yes | |\n",
                 encoding="utf-8")
    assert load(chukchi)["place:markova"]["aliases"] == []
    assert [t["form"] for t in load(materials)["place:markova"]["aliases"]] == ["Маркова"]
