"""The step skills: the index names every one, and none is written for one book."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SKILLS, AGENTS = REPO / ".claude/skills", REPO / ".claude/agents"
INDEX = SKILLS / "take-on-a-volume/SKILL.md"
#: No step of taking a book from its scans to an edition: the dictionaries' own passes.
BESIDE = {"take-on-a-volume", "read-moll-page", "read-b1937-page"}
#: Each step skill, and the agents it sends out.
STEPS = {
    "read-leaves": ("leaf-reader",),
    "read-apparatus": ("apparatus-reader",),
    "review-zones": ("zones-reviewer",),
    "rule-pages": ("layout-agent", "word-agent", "structure-patcher", "picture-agent"),
    "curate-entities": ("entry-agent",),
    "translate": ("translator", "english-editor"),
    "proofread-edition": ("list-reader", "proofreader"),
}
#: Still written for one book, by file, and which part of
#: `docs/superpowers/specs/2026-12-30-step-skills-design.md` mends it.
YET = {f"agents/{a}.md": "8. Rulings" for a in ("layout-agent", "word-agent", "picture-agent")}
_BOOK = re.compile(r"jesup/[a-z]+-[a-z]+")


def _files(skill: str) -> list[Path]:
    return [*sorted((SKILLS / skill).glob("*.md")),
            *(AGENTS / f"{a}.md" for a in STEPS[skill])]


def test_the_index_names_every_step_skill():
    index = INDEX.read_text(encoding="utf-8")
    there = {p.parent.name for p in SKILLS.glob("*/SKILL.md")} - BESIDE
    assert not sorted(s for s in there if f"/{s}`" not in index)


def test_every_step_skill_is_one():
    assert not [s for s in STEPS if not (SKILLS / s / "SKILL.md").exists()]
    assert not [p for s in STEPS for p in _files(s) if not p.exists()]


@pytest.mark.parametrize("path", sorted({p for s in STEPS for p in _files(s)}),
                         ids=lambda p: str(p.relative_to(REPO / ".claude")))
def test_a_step_skill_is_no_books(path):
    """A command with one book's folder in it is copied as it stands by whoever reads it."""
    named = [n for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if _BOOK.search(line) and "for example" not in line.lower()]
    name = str(path.relative_to(REPO / ".claude"))
    if name in YET:
        assert named, f"{name} names no book any more: take it out of YET"
        return
    assert not named, f"{name} names one book's folder on lines {named}"


def test_what_is_still_one_books_is_a_file_that_is_there():
    assert not [f for f in YET if not (REPO / ".claude" / f).exists()]
