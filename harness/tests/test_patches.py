"""Structure patches: a `MainZone-Other` band's table, list, verse or dialogue,
from `tei/patches/`, with the generator's own text laid into it.

A patch says where the band's text breaks and nothing else. Its characters must
be the band's, whitespace aside, and nothing the generator marked may be cut in
two; either failure refuses the splice and the band asks again. The elements it
sets carry its rank and name its file, and `validate` re-derives both.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree

from harness import generate as gen
from harness import rulings
from harness.patch import Refused, plain, report, splice
from harness.tests.test_generate import LINE_H, lines_at, stores

TEI = rulings.TEI_NS
SPEECH = ["Mother. What are you doing?", "Raven. I am digging a hole."]
BLOCKS = [("MainZone-P", lines_at(["The dialogue runs thus."])),
          ("MainZone-Other", lines_at(SPEECH, 200 + LINE_H))]
DIALOGUE = ("<sp><speaker>Mother.</speaker> <p>What are you doing?</p></sp>"
            "<sp><speaker>Raven.</speaker> <p>I am digging a hole.</p></sp>")


def _patch(body: str, status: str = "proposed", by: str = "model:x") -> rulings.Patch:
    top = etree.fromstring(f'<patch xmlns="{TEI}">{body}</patch>')
    return rulings.Patch(status, by, "s", "", tuple(top), "patches/mz_1.xml")


def _file(tmp_path: Path, a: dict, body: str, *, status="proposed",
          by="model:x", name: str | None = None, root_tag="patch") -> Path:
    d = rulings.patch_dir(tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name or a['first']}.xml"
    p.write_text(f'<{root_tag} xmlns="{TEI}" ref="{a["ref"]}" first="{a["first"]}" '
                 f'last="{a["last"]}" seen="{a["seen"]}" status="{status}" '
                 f'by="{by}">{body}</{root_tag}>', encoding="utf-8")
    return p


def _asked(tmp_path: Path) -> dict:
    stores(tmp_path, "1-021", BLOCKS)
    (got,) = rulings.block_pending(tmp_path, ["1-021"])
    return got


# --- the splice --------------------------------------------------------------

INNER = ('1. <foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">Teñ-uweˊlᴇ</seg>'
         '</foreign> (“quite black”).\n2. <rs ref="taxon:x" resp="#mz">white fox'
         '</rs> (“gray”).')


def test_the_generators_markup_lands_in_the_patchs_structure():
    out = splice(_patch("<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>"
                        "<item>2. white fox (“gray”).</item></list>"), INNER)
    assert out.strip().startswith('<list resp="#llm" source="patches/mz_1.xml">')
    assert ('<item>1. <foreign xml:lang="ckt" resp="#llm"><seg resp="#gt">'
            'Teñ-uweˊlᴇ</seg></foreign> (“quite black”).</item>') in out
    assert '<item>2. <rs ref="taxon:x" resp="#mz">white fox</rs> (“gray”).</item>' in out


def test_whitespace_is_the_patchs_and_a_break_may_fall_without_one():
    """Where a line broke is the generator's business inside a cell; between
    cells the patch's own spacing stands, and a cell may end mid-run."""
    out = splice(_patch("<list>\n  <item>1.   Teñ-uweˊlᴇ\n(“quite black”).</item>\n"
                        "  <item>2.</item><item>white fox (“gray”).</item>\n</list>"),
                 INNER)
    assert "<item>2.</item><item><rs" in out
    assert "\n  <item>1. <foreign" in out


def test_a_patch_that_changes_a_character_is_refused():
    with pytest.raises(Refused, match="not the band's"):
        splice(_patch("<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>"
                      "<item>2. white fox (“grey”).</item></list>"), INNER)


@pytest.mark.parametrize("body", [
    "<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item></list>",   # drops a word
    "<list><item>2. white fox (“gray”).</item>"                   # reorders
    "<item>1. Teñ-uweˊlᴇ (“quite black”).</item></list>",
])
def test_a_patch_cannot_drop_or_reorder_text(body):
    with pytest.raises(Refused):
        splice(_patch(body), INNER)


def test_a_link_cut_in_two_by_a_cell_is_refused():
    with pytest.raises(Refused, match="<rs> 'white fox' runs across"):
        splice(_patch("<table><row><cell>1. Teñ-uweˊlᴇ (“quite black”). 2. white</cell>"
                      "<cell>fox (“gray”).</cell></row></table>"), INNER)


def test_a_precomposed_patch_still_matches_the_decomposed_band():
    """The patch's text is only a guard; NFD on both sides, and the page keeps
    the generator's characters."""
    nfc = "<list><item>1. Teñ-uweˊlᴇ (“quite black”).</item>" \
          "<item>2. white fox (“gray”).</item></list>"
    import unicodedata
    out = splice(_patch(unicodedata.normalize("NFC", nfc)), INNER)
    assert "Teñ-uweˊlᴇ" in out


def test_plain_is_the_text_a_draft_starts_from():
    assert plain(INNER) == "1. Teñ-uweˊlᴇ (“quite black”).\n2. white fox (“gray”)."


# --- the store -----------------------------------------------------------------

@pytest.mark.parametrize("kw,body,why", [
    ({"root_tag": "ruling"}, DIALOGUE, "the root is <patch>"),
    ({"status": "maybe"}, DIALOGUE, "status"),
    ({"by": "ed"}, DIALOGUE, "a human's act"),
    ({"by": "someone"}, DIALOGUE, "`ed`, or `model:NAME`"),
    ({"name": "mz_elsewhere"}, DIALOGUE, "named for its band's first line"),
    ({}, "<p>Mother. What are you doing? Raven. I am digging a hole.</p>",
     "a rulings/blocks.md row"),
    ({}, "<sp><speaker>Mother.</speaker> <p>What <foreign>are</foreign></p></sp>",
     "is not a patch's"),
    ({}, '<sp resp="#gt"><speaker>Mother.</speaker></sp>', "a patch writes only"),
    ({}, f"stray {DIALOGUE}", "would be lost"),
])
def test_a_malformed_patch_raises(tmp_path, kw, body, why):
    a = {"ref": "1-021", "first": "mz_1", "last": "mz_2", "seen": "s"}
    _file(tmp_path, a, body, **kw)
    with pytest.raises(rulings.Malformed, match=why):
        rulings.patches(tmp_path)


# --- the generator, and what it reports ---------------------------------------------

def test_a_patched_band_is_its_structure_at_the_patchs_rank(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE)
    doc, rep = gen.build("1-021", tmp_path)
    src = f'source="patches/{a["first"]}.xml"'
    assert f'<sp resp="#llm" {src}><speaker>Mother.</speaker>' in doc
    assert "unresolved zone" not in doc
    assert rep["patches"] == 1 and rep["unresolved"] == 0
    r = rulings.dead(tmp_path, ["1-021"])
    assert r["summary"]["patch"] == "1/1 live" and not r["dead"]


def test_a_refused_patch_leaves_the_band_asking_and_says_why(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE.replace("hole", "pit"))
    doc, rep = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc and "patch refused" in doc
    assert rep["patches_refused"] == 1
    r = rulings.dead(tmp_path, ["1-021"])
    assert [(d["kind"], d["cost"]) for d in r["dead"]] == [("patch", "report")]
    assert "not the band's" in r["dead"][0]["why"]


def test_a_recut_band_reaches_no_patch(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a | {"last": a["first"]}, DIALOGUE)
    doc, _ = gen.build("1-021", tmp_path)
    assert "unresolved zone" in doc
    (d,) = rulings.dead(tmp_path, ["1-021"])["dead"]
    assert "no MainZone-Other band runs" in d["why"]


def test_a_draft_is_checked_and_installed_only_when_it_passes(tmp_path):
    a = _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    assert draft.exists() and row["check"].startswith("malformed: ")  # bare skeleton
    text = draft.read_text(encoding="utf-8")
    assert "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>" in text
    draft.write_text(text.replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE),
        encoding="utf-8")
    (row,) = report(tmp_path, ["1-021"], commit=True)
    assert row["state"] == "installed" and not draft.exists()
    assert (rulings.patch_dir(tmp_path) / f"{a['first']}.xml").exists()
    (row,) = report(tmp_path, ["1-021"])
    assert row["state"] == "spliced"


def _move_under(draft: Path) -> None:
    """The band moves under its draft: the draft keeps a `seen` it no longer has."""
    text = draft.read_text(encoding="utf-8")
    old = text.split('seen="', 1)[1].split('"', 1)[0]
    draft.write_text(text.replace(f'seen="{old}"', 'seen="0000000000"'),
                     encoding="utf-8")


def test_a_bare_skeleton_the_band_moved_under_is_drafted_again(tmp_path):
    a = _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    _move_under(draft)
    (row,) = report(tmp_path, ["1-021"])
    assert row["check"].startswith("stale: ")     # said, even without by
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    assert f'seen="{a["seen"]}"' in draft.read_text(encoding="utf-8")
    assert row["check"].startswith("malformed: ")  # a fresh bare skeleton


def test_an_edited_draft_the_band_moved_under_is_kept_and_not_installed(tmp_path):
    _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    draft.write_text(draft.read_text(encoding="utf-8").replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE),
        encoding="utf-8")
    _move_under(draft)
    (row,) = report(tmp_path, ["1-021"], by="model:x", commit=True)
    assert row["state"] == "none" and row["check"].startswith("stale: ")
    assert "<sp>" in draft.read_text(encoding="utf-8")


def test_a_models_draft_cannot_enter_ratified(tmp_path):
    _asked(tmp_path)
    (row,) = report(tmp_path, ["1-021"], by="model:x")
    draft = tmp_path / row["draft"]
    draft.write_text(draft.read_text(encoding="utf-8").replace(
        "<p>Mother. What are you doing?\nRaven. I am digging a hole.</p>", DIALOGUE
    ).replace('status="proposed"', 'status="ratified"'), encoding="utf-8")
    (row,) = report(tmp_path, ["1-021"], commit=True)
    assert row["state"] == "none" and "enters at proposed" in row["check"]


# --- validate ------------------------------------------------------------------------

def _patch_errors(tmp_path: Path, doc: str) -> list[str]:
    from harness.validate import validate
    out = tmp_path / "tei" / "chukchi-1-021.xml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    errs = validate(out, {"page_ref": "1-021", "root": str(tmp_path),
                          "figures_on_page": [], "ocr_lines": [],
                          "toc_window": []}).errors
    return [e for e in errs if "patch" in e]


def test_a_patchs_rank_re_derives_from_its_file(tmp_path):
    a = _asked(tmp_path)
    p = _file(tmp_path, a, DIALOGUE, status="ratified", by="ed")
    doc, _ = gen.build("1-021", tmp_path)
    assert 'resp="#gt"' in doc and not _patch_errors(tmp_path, doc)
    p.write_text(p.read_text(encoding="utf-8").replace(
        'status="ratified" by="ed"', 'status="proposed" by="model:x"'), encoding="utf-8")
    assert any("does not re-derive" in e for e in _patch_errors(tmp_path, doc))


def test_structure_no_patch_set_is_refused(tmp_path):
    a = _asked(tmp_path)
    _file(tmp_path, a, DIALOGUE)
    doc, _ = gen.build("1-021", tmp_path)
    forged = doc.replace(f' resp="#llm" source="patches/{a["first"]}.xml"', "")
    assert any("structure no patch set" in e for e in _patch_errors(tmp_path, forged))
