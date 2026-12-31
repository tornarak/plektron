"""Every repo-relative path a document names must resolve on disk.

It checks that a path exists, not that what the document says about it is true.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness.rulings_db import TABLES

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"
WORKSPACE = PROJECT.parent
#: Every text in the workspace. A text-relative path need exist under only one:
#: `edition/informants.json` belongs to a text of recorded folklore.
TEXTS = sorted(p.parent for p in WORKSPACE.glob("*/project.json"))

# Documents whose business is pointing at other files. Every entry in `CLAUDE.md`'s
# routing table belongs here.
DOCS = [
    "CLAUDE.md",
    "keying_spec.md",
    "harness/README.md",
    ".claude/skills/rebuild-groundtruth/SKILL.md",
    "docs/segmentation.md",
    "docs/pipeline.md",
    "docs/apparatus.md",
    "docs/rasters.md",
    "docs/decisions.md",
    "docs/edition.md",
    "harness/VERBS.md",
    "concordance.md",
    "README.md",
    ".claude/skills/train-zones/SKILL.md",
    ".claude/skills/train-figures/SKILL.md",
    ".claude/skills/train-ocr/SKILL.md",
    ".claude/skills/read-moll-page/SKILL.md",
    ".claude/skills/rebuild-groundtruth/dispatch.md",
    ".claude/agents/structure-patcher.md",
    ".claude/agents/groundtruth-reader.md",
    ".claude/rules/zones.md",
    "docs/text.md",
    "docs/multitext.md",
    "docs/rendition.md",
    "jesup/config/zoning.md",
    ".claude/agents/leaf-reader.md",
    ".claude/agents/apparatus-reader.md",
    ".claude/skills/read-apparatus/dispatch.md",
    ".claude/agents/materials-reader.md",
    ".claude/agents/page-reader.md",
    ".claude/skills/read-pages/dispatch.md",
    ".claude/agents/english-editor.md",
    ".claude/agents/translator.md",
    ".claude/agents/layout-agent.md",
    ".claude/agents/word-agent.md",
    ".claude/agents/zones-reviewer.md",
    ".claude/skills/curate-entities/SKILL.md",
    ".claude/skills/read-b1937-page/SKILL.md",
    ".claude/skills/read-leaves/SKILL.md",
    ".claude/skills/read-materials-page/SKILL.md",
    ".claude/skills/review-zones/SKILL.md",
    ".claude/skills/rule-pages/SKILL.md",
    ".claude/skills/take-on-a-volume/SKILL.md",
    ".claude/skills/translate/SKILL.md",
    ".claude/skills/translate/dispatch.md",
    "jesup/bogoras-materials/config/translating.md",
]

# A repo-relative path inside backticks. It must contain a directory separator: a bare
# `normalize.py` in prose names the module, not a file at the repo root.
PATH_RE = re.compile(r"`((?:[\w.\-]+/)+[\w.\-]+)`")

# A directory, `gt/seg/`, which the pattern above cannot see. Two components at least:
# a bare `crops/` in prose is a name used relatively.
DIR_RE = re.compile(r"`((?:[\w.\-]+/){2,})`")

#: Suffixes this repo stores things under, to tell a file from a code citation:
#: `web/edition.figref_rows` names a module attribute. A suffix missing here means
#: files of that kind go unchecked.
KNOWN_SUFFIXES = frozenset(
    ".py .md .json .xml .png .jpg .lst .rng .jsonl .txt .toml .lock .js .html "
    ".css .yaml .yml .sh .csv .tsv .mlmodel .pdf .svg .geojson "
    ".safetensors".split()
)

# Named but absent on purpose, or not there yet; each entry says which.
EXPECTED_ABSENT = {
    # Unreviewed work: empty until a reading is accepted, or a text carries the ruling.
    "llm/ocr",
    "llm/zones",
    "llm/fig",
    # Derived stores, regenerable and gitignored.
    "tei/.rulings.json",
    *(f"mz/{n}.json" for n in ("census", "page_names", "folios", "plates", "figures")),
    "scans/chukchi-PP-NNN.png",
    "gt/fig/chukchi-PP-NNN.xml",
    "ocr/chukchi-PP-NNN.xml",
    "tei/chukchi-PP-NNN.xml",
    "tei/STEM.pdf",
    "gt/zones/_ink_cache.json",
    # An agent's own batch, in git-ignored scratch.
    "scratch/pages",
    "scratch/leaves",
    # Two readers' copies, and what they made of a list, by the list's name.
    "scratch/apparatus-LIST-1",
    "review/_apparatus", "review/_apparatus/LIST.json",
    "review/_apparatus/LIST_answers.json", "review/_apparatus/LIST_made.json", "review/_apparatus/letters.html",
    "scratch/zones",
    "scratch/rulings/ROUND-layout-KK.md",
    "scratch/rulings/ROUND-word-KK.md",
    "scratch/rulings/ROUND-word-KK-change.md",
    # Retired: the store of generated drafts (`docs/decisions.md`, "The TEI is a
    # join") and the collation contract.
    "mz/tei",
    ".claude/agents/collator.md",
    # Retired with the order rulings ("A checked page's order is its file's").
    "gt/zones/_columns.json",
    "gt/zones/_order.json",
    "gt/lines/chukchi-1-097.xml",
    # Agents' line fixes: no page of either book has one yet.
    "llm/lines", "llm/lines/PAGE.json", "gt/lines/PAGE.json",
    # Retired ("The rulings are a database, and Dolt tracks it").
    "rulings/languages",
    "config/marks_exempt.json", "edition/figure_numbers.json", "edition/editorial",
    *(f"rulings/{t}.md" for t in ("hyphens", "notes", "blocks", "seams", "errata",
                                  "transpositions", "occurrences")),
    # Placeholders in worked examples, not files.
    "mz_1-147_l8/Toy",
    "review/PP-NNN/proposal.json",
    "review/PP-NNN/decision.json",
    "tei/chukchi-1-100.xml",
    # Not there yet: no recognizer has been trained. Remove with the first run.
    "models/text-rec",
    # Not there yet: remove with the first touched-up picture.
    "edition/fig-img",
    # Written by `reading queue`, `zones queue` and `leaf queue`; there only while a batch
    # is out.
    "review/_queue.txt",
    "review/_zones_queue.txt",
    "review/_leaf_queue.txt",
    "review/_leaf_claims",
    "review/_rounds",
    "scratch/rulings/ROUND-review-NN.md",
    "scratch/translation",
    "scratch/translation/ROUND-BATCH.given.md",
    "scratch/translation/ROUND-BATCH.md",
    "scratch/translation/ROUND-BATCH.read.md",
    # A round over the finished edition: its batches, its agents' files, the copy read in full,
    # and how a batch is named.
    "review/_rounds/issues",
    "scratch/issues",
    "scratch/issues/ROUND-BATCH.good.md",
    "scratch/issues-twice",
    "r1/pages-02",
    # Written by `ruling twice` once a first word has been ruled twice.
    "data/rulings_twice.json",
    # Written the first time an editor says of a leaf that it is text, or has no picture.
    "gt/zones/_text.lst",
    "gt/zones/_questions.json",
    "llm/zones/_questions.json",
    "gt/fig/_none.lst",
    "review/_zones_claims",
    # Removed on purpose: a committed METS manifest is a second copy of its store's
    # shape, and goes stale. `corpus mets STORE --out DIR` builds one on demand.
    "gt/fig/METS.xml",
    "gt/ocr/METS.xml",
    # The first segmentation attempt, deleted (`docs/segmentation.md`).
    "gt/seg",
    # Declared, not yet trained.
    "models/fig-seg",
    # Derived and gitignored.
    "mz/fig",
    # Replaced by `harness scans extract` and `harness scans swap`.
    "tools/extract_scans.py",
    "tools/migrate_to_master.py",
    # A placeholder.
    "edition/entities/disambig/SLUG.md",
    # The 1937 dictionary's own files, named relative to `scratch/chukchi/`, which git
    # does not carry.
    "b1937-md/_order_exempt.md",
    "b1937-md/en/b1937-NNN.en.md",
    "b1937-md/translation-conventions.md",
    # Derived raster farms: `lines blot`'s output and the line editor's copy.
    "scans/w-blotted",
    # Named relative to the web root; the file is under `harness/web/`.
    "static/js/edition.js",
    # Prose, not a path, and no pattern tells it from `gt/seg`.
    "ref/key",
}


def named_paths(doc: str) -> set[str]:
    text = (REPO / doc).read_text(encoding="utf-8")
    toks = ({m.group(1) for m in PATH_RE.finditer(text)}
            | {m.group(1).rstrip("/") for m in DIR_RE.finditer(text)})
    return {t for t in toks if _looks_like_a_path(t)}


def _looks_like_a_path(tok: str) -> bool:
    """Drops the classes of token that have a slash and are not paths. A single token
    no class covers goes in `EXPECTED_ABSENT` instead."""
    if tok in {f"rulings/{t}" for t in TABLES}:
        return False  # a table of the rulings database
    if not any("a" <= c.lower() <= "z" for c in tok):
        return False  # an accession number, `70/7867`, or Cyrillic, `-аго/-яго`
    if "." in tok.split("/", 1)[0]:
        return False  # a domain, not a directory
    parts = tok.split("/")
    # A CLI metavariable: `DIR/METS.xml`.
    if any(re.fullmatch(r"[A-Z][A-Z0-9_]*", p) for p in parts):
        return False
    # A ratio: `chars/4`.
    if parts[-1].isdigit():
        return False
    # An element path inside ALTO: `Shape/Polygon`.
    if all(re.fullmatch(r"[A-Z][a-zA-Z]*", p) for p in parts):
        return False
    # A code citation: `web/edition.figref_rows`.
    if "." in parts[-1] and not any(parts[-1].endswith(s) for s in KNOWN_SUFFIXES):
        return False
    return True


@pytest.mark.parametrize("doc", DOCS)
def test_the_document_itself_exists(doc):
    assert (REPO / doc).exists(), f"{doc} is in DOCS but not on disk"


@pytest.mark.parametrize("doc", DOCS)
def test_every_path_it_names_resolves(doc):
    missing = sorted(
        p
        for p in named_paths(doc)
        if p not in EXPECTED_ABSENT and "PP-NNN" not in p and not (REPO / p).exists()
        and not any((t / p).exists() for t in TEXTS) and not (WORKSPACE / p).exists()
    )
    assert not missing, (
        f"{doc} names paths that do not exist: {missing}. Either the file moved "
        "and the reference did not, or it never existed. If it is deliberately "
        "absent, add it to EXPECTED_ABSENT with a reason."
    )


def test_the_deleted_collation_doc_is_named_nowhere():
    """A bare filename, which `PATH_RE` does not match."""
    offenders = [
        d
        for d in DOCS
        if "transcriber_harness.md" in (REPO / d).read_text(encoding="utf-8")
    ]
    assert not offenders, f"transcriber_harness.md still cited in {offenders}"


def test_the_corpus_header_names_a_real_skill():
    """The header says where the output contract is documented, and nothing else checks
    that string."""
    text = (PROJECT / "tei" / "corpus-header.xml").read_text(encoding="utf-8")
    assert "transcriber_harness.md" not in text
    assert ".claude/agents/structure-patcher.md" in text
    assert (REPO / ".claude/agents/structure-patcher.md").exists()
