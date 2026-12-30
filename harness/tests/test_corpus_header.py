"""The corpus teiHeader against the ranks and classes the code enforces.

A page file is a fragment that defers to this header and declares no `respStmt`, so the
per-page gate cannot notice when the header stops declaring a rank.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from lxml import etree

from harness.entities import ENTITY_CLASSES
from harness.validate import CORPUS_HEADER, RESP_RANKS, check_corpus_header

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
TEI_NS = "http://www.tei-c.org/ns/1.0"

# Derived, so a new rank or class does not fail the tests about licences.
RANK_IDS = tuple(r.lstrip("#") for r in RESP_RANKS)
ALL_RANKS = "".join(f'<respStmt xml:id="{r}"/>' for r in RANK_IDS)
ALL_PREFIXES = "<encodingDesc><listPrefixDef>" + "".join(
    f'<prefixDef ident="{c}" matchPattern="(.+)" '
    f'replacementPattern="edition/entities/{c}/$1.md"/>' for c in ENTITY_CLASSES
) + "</listPrefixDef></encodingDesc>"


def header(tmp_path: Path, ranks=RANK_IDS, body=None) -> Path:
    stmts = "".join(
        f'<respStmt xml:id="{r}"><resp>{r}</resp><name>x</name></respStmt>'
        for r in ranks
    )
    text = body if body is not None else (
        f'<teiHeader xmlns="{TEI_NS}"><fileDesc>'
        f"<titleStmt><title>t</title>{stmts}</titleStmt>"
        f"<publicationStmt><p>p</p></publicationStmt>"
        f"<sourceDesc><p>s</p></sourceDesc>"
        f"</fileDesc></teiHeader>"
    )
    # The class prefixes go in unless a test is about them.
    if "<prefixDef" not in text:
        text = text.replace("</teiHeader>", ALL_PREFIXES + "</teiHeader>")
    p = tmp_path / CORPUS_HEADER
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


# --------------------------------------------------------- the live header


def test_the_committed_header_passes_its_own_gate():
    assert check_corpus_header(PROJECT).ok


def test_the_committed_header_declares_every_rank_validate_enforces():
    rep = check_corpus_header(PROJECT)
    assert rep.metrics["ranks"] == len(RESP_RANKS)


# --------------------------------------------------------- failure directions


def test_a_missing_header_is_an_error_not_an_absence(tmp_path):
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert "nothing to resolve against" in rep.errors[0]


def test_a_rank_the_gate_knows_but_the_header_omits(tmp_path):
    """Pages may emit '#mz' and it would resolve to nothing on assembly."""
    header(tmp_path, ranks=("ed", "llm"))
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert any("'#mz' is in RESP_RANKS" in e for e in rep.errors)


def test_a_rank_the_header_declares_but_the_gate_rejects(tmp_path):
    """The header would invite output that `validate` refuses."""
    header(tmp_path, ranks=(*RANK_IDS, "reviewer"))
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert any("RESP_RANKS does not know" in e for e in rep.errors)


def test_a_respStmt_with_no_xml_id_is_a_rank_nothing_can_point_at(tmp_path):
    header(
        tmp_path,
        body=(
            f'<teiHeader xmlns="{TEI_NS}"><fileDesc><titleStmt><title>t</title>'
            "<respStmt><resp>anonymous</resp></respStmt>"
            + ALL_RANKS +
            "</titleStmt><publicationStmt><p>p</p></publicationStmt>"
            "<sourceDesc><p>s</p></sourceDesc></fileDesc></teiHeader>"
        ),
    )
    rep = check_corpus_header(tmp_path)
    assert any("carries no xml:id" in e for e in rep.errors)


def test_duplicate_ids_make_resp_ambiguous(tmp_path):
    """lxml refuses a repeated xml:id while parsing. The report still names it, rather than
    sending someone to look for malformed XML."""
    header(tmp_path, ranks=("ed", "ed", "llm", "mz"))
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert any("same xml:id twice" in e for e in rep.errors)


def test_the_deferred_sections_must_exist(tmp_path):
    """Page fragments say "see corpus teiHeader" for these."""
    header(
        tmp_path,
        body=(
            f'<teiHeader xmlns="{TEI_NS}"><fileDesc><titleStmt><title>t</title>'
            + ALL_RANKS +
            "</titleStmt></fileDesc></teiHeader>"
        ),
    )
    rep = check_corpus_header(tmp_path)
    assert any("no <publicationStmt>" in e for e in rep.errors)
    assert any("no <sourceDesc>" in e for e in rep.errors)


def test_malformed_xml_is_reported_not_raised(tmp_path):
    header(tmp_path, body="<teiHeader><oops>")
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert "not well-formed" in rep.errors[0]


# --------------------------------------------------------- unsettled, not wrong


def test_the_committed_header_grants_both_licences():
    """The transcription of a 1904 book carries no fresh right; the apparatus does."""
    from lxml import etree

    doc = etree.parse(str(PROJECT / CORPUS_HEADER))
    targets = [c.get("target") for c in doc.getroot().iter(f"{{{TEI_NS}}}licence")]
    assert any("publicdomain/zero" in t for t in targets)
    assert any("licenses/by/4.0" in t for t in targets)


@pytest.mark.parametrize("path", sorted(REPO.glob("jesup/*/tei/corpus-header.xml")),
                         ids=lambda p: p.parent.parent.name)
def test_the_rights_are_written_for_a_reader(path):
    """The site, the EPUB and the PDF print these words. What a licence covers file by file is
    a comment's to say."""
    avail = etree.parse(str(path)).find(f".//{{{TEI_NS}}}availability")
    for ref in avail.iter(f"{{{TEI_NS}}}ref"):
        ref.text = ""
    said = " ".join(avail.xpath("string()").split())
    assert not re.findall(r"\w+/\w*|\w+\.(?:json|md|xml)\b|\b(?:geo|link|base|region|marine|langarea|watershed):", said)
    assert not re.findall(r"\bTEI\b|apparatus|unsettled|header|\bgloss\b|\brecords?\b", said)


def test_a_settled_status_granting_nothing_is_an_error(tmp_path):
    """The one licence state that reads as finished while saying nothing."""
    header(
        tmp_path,
        body=(
            f'<teiHeader xmlns="{TEI_NS}"><fileDesc><titleStmt><title>t</title>'
            + ALL_RANKS +
            "</titleStmt><publicationStmt>"
            '<availability status="free"><p>free!</p></availability>'
            "</publicationStmt><sourceDesc><p>s</p></sourceDesc>"
            "</fileDesc></teiHeader>"
        ),
    )
    rep = check_corpus_header(tmp_path)
    assert not rep.ok
    assert any("grants no <licence>" in e for e in rep.errors)


def test_an_unsettled_licence_is_a_worklist_line_not_a_failure(tmp_path):
    header(
        tmp_path,
        body=(
            f'<teiHeader xmlns="{TEI_NS}"><fileDesc><titleStmt><title>t</title>'
            + ALL_RANKS +
            "</titleStmt><publicationStmt>"
            '<availability status="unknown"><p>undecided</p></availability>'
            "</publicationStmt><sourceDesc><p>s</p></sourceDesc>"
            "</fileDesc></teiHeader>"
        ),
    )
    rep = check_corpus_header(tmp_path)
    assert rep.ok
    assert any("licence has not been chosen" in w for w in rep.worklist)
