"""Accepting a reading: a page's proposal goes into the text, at `#llm`.

It goes into **`llm/ocr/`** and never `gt/ocr/`: every confirmed count, training split and
attestation names `gt/ocr/`, and would cite a model's reading in there as checked text.

**Nothing waits for a human, and nothing goes in with a question open.** `reading check`
asks a reader about a comma the draft lacks, a new word near a known one, a word changed
from the draft; a page whose reader has not answered is refused, by line. A line a human
has ruled on is laid over the reading.
"""
from __future__ import annotations

from collections.abc import Collection
from pathlib import Path

from .paths import all_refs, page_refs_under, proposal_path
from .readings import GT_STORE
from .refs import norm_ref


def waiting(root: Path = Path(".")) -> list[str]:
    """Every page with a reading and no checked text: what `accept --all` is over."""
    held = set(all_refs(root, GT_STORE))
    return [r for r in page_refs_under(root)
            if r not in held and proposal_path(r, root).exists()]


def questions(ref: str, root: Path = Path("."), cohort: Collection[str] = (),
              **indexes) -> list[dict]:
    """What `reading check` asks about this page and its reader has not answered.
    `cohort` and `indexes` are `proposal_check.check`'s."""
    from .proposal_check import DEFECT, check
    ref = norm_ref(ref)
    return [q for q in check(proposal_path(ref, root), ref, root, cohort or {ref}, **indexes)
            if q.get("severity", DEFECT) == DEFECT]


def accept(ref: str, root: Path = Path("."), store: str = "mz/ocr", commit: bool = False,
           cohort: Collection[str] = (), **indexes) -> dict:
    """Lay this page's reading into `llm/ocr/`: `review.restore`'s report, with `written`,
    which is False where the page already said exactly this. Raises where the page may not
    go in, naming the lines."""
    from .review import restore
    ref = norm_ref(ref)
    if not proposal_path(ref, root).exists():
        raise ValueError(f"{ref}: no reading to accept: review/{ref}/proposal.json is "
                         "not there")
    # The page's own refusals first: a line with no reading is worse than a question.
    rep = restore(ref, root, store, reading=True)
    if bad := rep["geometry_drift"] or rep["text_mismatch"]:
        raise ValueError(f"{ref}: does not read back as laid at {bad[:6]}")
    if asked := questions(ref, root, cohort, **indexes):
        said = "; ".join(f"line {q['line']}: {q['issue']}" for q in asked[:4])
        raise ValueError(f"{ref}: {len(asked)} question(s) `harness reading check {ref}` "
                         f"asks are not answered: {said}{'; …' if len(asked) > 4 else ''}")
    return restore(ref, root, store, commit=True, reading=True) if commit else rep
