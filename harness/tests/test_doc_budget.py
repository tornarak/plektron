"""CLAUDE.md stays a router, and the router stays total.

Every subagent inherits CLAUDE.md whole on every dispatch, so its size is gated. The
other two tests: every document is reached from its table (`test_doc_refs.py` checks
the converse, that every path a doc names resolves), and a phrase the code quotes from
CLAUDE.md still occurs there or under `docs/`.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchee"

# Bytes, not tokens, so no tokenizer is needed (about 0.35 tokens a byte here).
#
# Raise it only so that a pointer is right or a new store or document is listed, never
# to make room for material, which goes to the file that owns it. Raise it with some
# headroom: a cap so tight that a store's name costs a reword measures nothing.
CLAUDE_MD_MAX_BYTES = 20_000

CITE_RE = re.compile(r"CLAUDE\.md, [\"'“]([^\"'”)]{4,80})")


def test_claude_md_stays_under_budget():
    size = (REPO / "CLAUDE.md").stat().st_size
    assert size <= CLAUDE_MD_MAX_BYTES, (
        f"CLAUDE.md is {size} bytes against a {CLAUDE_MD_MAX_BYTES} cap. It is "
        "inherited whole by every subagent on every page; new material belongs "
        "in the file the precedence table says owns it, with a pointer here "
        "only if an agent that reads nothing else could violate it."
    )


def _routing_haystack() -> str:
    """CLAUDE.md, plus every document its precedence table routes to: an agent may be
    named only by the skill that dispatches it, as `moll-reader` is."""
    router = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    parts = [router]
    for p in sorted(REPO.glob(".claude/skills/*/*.md")) + \
            sorted((REPO / "docs").glob("*.md")):
        named = str(p.relative_to(REPO)) in router or \
            f"{p.parent.relative_to(REPO)}/" in router
        if named:
            parts.append(p.read_text(encoding="utf-8"))
    return "".join(parts)


def _routable():
    """A skill is named by its directory, every other document by its path."""
    for p in sorted((REPO / "docs").glob("*.md")):
        yield str(p.relative_to(REPO))
    for p in sorted(REPO.glob(".claude/skills/*/SKILL.md")):
        yield f"{p.parent.relative_to(REPO)}/"
    for pat in (".claude/agents/*.md", ".claude/rules/*.md"):
        for p in sorted(REPO.glob(pat)):
            yield str(p.relative_to(REPO))


def test_every_doc_is_named_by_the_router():
    haystack = _routing_haystack()
    orphans = sorted(d for d in _routable() if d not in haystack)
    assert not orphans, (
        f"documents CLAUDE.md's precedence table does not reach: {orphans}. A "
        "doc nothing routes to is a doc nobody reads — add a row saying what it "
        "owns, name it from a document that already has one, or merge it into "
        "one that does."
    )


def test_no_code_citation_is_stranded():
    """A substring match, since citations quote mid-paragraph and may be cut by a string
    literal's end. The skills and agents are left out of the haystack: a passage that
    moved into one should be cited by that file's name."""
    haystack = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    for doc in (REPO / "docs").glob("*.md"):
        haystack += doc.read_text(encoding="utf-8")
    stranded = []
    for py in (REPO / "harness").rglob("*.py"):
        for line in py.read_text(encoding="utf-8").splitlines():
            for phrase in CITE_RE.findall(line):
                if phrase not in haystack:
                    stranded.append(f"{py.relative_to(REPO)}: {phrase!r}")
    assert not stranded, (
        f"citations of CLAUDE.md quote phrases that occur neither there nor "
        f"under docs/: {stranded}. Either the passage moved somewhere the "
        "router does not reach, or the citation should name the file that now "
        "holds it."
    )
