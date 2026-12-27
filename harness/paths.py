"""Which pages exist, and where the rebuild pass keeps a page's working set.

Finding pages (`all_refs`, `all_scans`, `with_context`) needs `farms.require` to tell an
unbuilt derived tree from an empty store, so it cannot move to `refs.py`, which must stay
a leaf. `farms` must never import this module back.

One directory per page — `review/<ref>/` — holding both what was authored and what
was generated:

    review/1-074/proposal.json     a reading. Authored. Never truth.
    review/1-074/proposal.jsonl    the append-only edit journal, both sides.
    review/1-074/decision.json     the adjudication. Authored.
    review/1-074/decision.jsonl    the append-only save journal.
    review/1-074/page.png          symlink to the raster. Ignored, never cleaned.
    review/1-074/sheets/           labelled contact sheets. Derived.
    review/1-074/crops/            one PNG per line. Derived.
    review/1-074/zoom/             magnified strips. Derived.
    review/1-074/blind/            the words a second reader looks at. Derived.

Three dispositions: **tracked** (the authored files), **derived** (`DERIVED` below:
ignored, and removed by `clean`), and **ignored but kept** — `*.prev`/`*.tmp`/`*.jsonl` but `calls.jsonl`,
recovery data for before a commit exists, and `page.png`. `.gitignore` spells the third
group with `review/*/*`-shaped patterns, which keeps it out of
`harness/tests/test_layout.py`'s `DERIVED == gitignored` check.

A file's role must stay in its *name*, never only in the directory holding it: a proposal
is not ground truth. Nothing here writes into `gt/`; `reading answer` does, a line at a time.
"""

import bisect
from collections.abc import Collection
from pathlib import Path

from . import farms
from .farms import SCANS
from .layout import ref_of, stem, stem_for
from .refs import norm_ref, parse_context, parse_ref


def _refs_under(root: Path, pattern: str) -> list[str]:
    """Every ref matching `pattern`, in (part, scan index) order.

    **Refuses when the directory is a registered derived tree that was never built**
    (`farms.require`), since `Path.glob()` on a missing directory is silently empty. A
    missing store, `mz/ocr/` say, truly holds nothing and answers so. `harness/farms.py`
    has the rule.
    """
    d, _, _ = pattern.rpartition("/")
    if d:
        farms.require(root, d)
    refs = []
    for p in root.glob(pattern):
        try:
            refs.append(ref_of(p.stem, root))
        except ValueError:
            continue
    return sorted(set(refs), key=parse_ref)


def all_refs(root: Path, store: str) -> list[str]:
    """Every ref with a page ALTO in `store`.

    **Never give `store` a default**: `gt/ocr/` is what a human has been through,
    `mz/ocr/` what the recognizer has read, `tei/` the edition's pages, and a number
    blended across ranks describes none of them.
    """
    return _refs_under(root, f"{store}/{stem(root)}-*.xml")


def all_scans(root: Path = Path(".")) -> list[str]:
    """Every ref that physically exists, in (part, scan index) order.

    Folio prediction must walk this, never `all_refs`: an OCR store may be sparse, and
    only physical adjacency licenses folio+1.
    """
    return _refs_under(root, f"scans/{stem(root)}-*.png")


def with_context(refs: list[str], spec: str,
                 root: Path = Path(".")) -> list[str]:
    """`refs` plus their neighbours by scan index, deduplicated and in page order.

    **Neighbours are drawn from `scans/`, never derived by arithmetic**, which would
    invent refs past a part's end and count a gap in the scans as a page. A window never
    crosses from one part into another.
    """
    behind, ahead = parse_context(spec)
    if not (behind or ahead):
        return [norm_ref(r) for r in refs]
    by_part: dict[int, list[int]] = {}
    for r in all_scans(root):
        p, i = parse_ref(r)
        by_part.setdefault(p, []).append(i)
    for idxs in by_part.values():
        idxs.sort()
    out: set[str] = set()
    for r in refs:
        part, idx = parse_ref(r)
        seq = by_part.get(part, [])
        at = bisect.bisect_left(seq, idx)
        lo = max(0, at - behind)
        hi = min(len(seq), at + ahead + 1)
        out.add(norm_ref(r))
        out.update(f"{part}-{i:03d}" for i in seq[lo:hi])
    return sorted(out, key=parse_ref)


def scan_for(ref: str, root: Path = Path(".")) -> Path:
    """The 300 dpi master for one page."""
    return root / SCANS / f"{stem_for(ref, root)}.png"

# Everything under `review/<ref>/` that any verb may recreate from the ALTO and the
# rasters, files and directories both. `.gitignore` must mirror it;
# `harness/tests/test_layout.py` holds the two to each other.
DERIVED = ("crops", "sheets", "zoom", "blind", "redrawn", "review.html", "numbered.png")


#: The one *working* directory under `review/` that is not a page (`LEAVES`, below,
#: holds derived images only). The caption pass has one proposal and one adjudication for
#: the whole corpus (`captions.py`), so `harness reading check captions` takes the word
#: where a page's takes a ref.
#:
#: **It is not a ref**: only `review_dir` knows the word, `norm_ref` refuses it and
#: `page_dirs` leaves it out.
CAPTIONS = "captions"


def review_dir(ref: str, root: Path = Path(".")) -> Path:
    if ref == CAPTIONS:
        return root / "review" / CAPTIONS
    return root / "review" / norm_ref(ref)


def page_dirs(root: Path = Path(".")) -> list[Path]:
    """Every child of `review/` that is a page, in (part, scan index) order.

    **Never glob `review/*` for pages**: the dispatch queue (`_queue.txt`, `_claims/`),
    `captions/` and `leaves/` sit there too. A directory is a page because its name is
    ref-shaped, never because of what it contains.
    """
    out = []
    for d in (root / "review").glob("*"):
        if not d.is_dir():
            continue
        try:
            out.append((parse_ref(d.name), d))
        except ValueError:
            continue
    return [d for _, d in sorted(out)]


def page_refs_under(root: Path = Path(".")) -> list[str]:
    """`page_dirs` as canonical refs."""
    return [norm_ref(d.name) for d in page_dirs(root)]


def proposal_path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "proposal.json"


def decisions_path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "decision.json"


def verdict_path(ref: str, root: Path = Path(".")) -> Path:
    """The zone review pass's verdict: an agent's edits against `mz/zones/`, `#llm`."""
    return review_dir(ref, root) / "zones.json"


def leaf_path(ref: str, root: Path = Path(".")) -> Path:
    """The leaf pass's verdict: what the leaf is, its pictures, its captions, `#llm`."""
    return review_dir(ref, root) / "leaf.json"


# The caption sheets. Derived, and covered by `.gitignore`'s `review/*/sheets/`.
# `harness fig sheets` rebuilds them.
def caption_sheets_dir(root: Path = Path(".")) -> Path:
    return review_dir(CAPTIONS, root) / "sheets"


#: Whole-leaf contact sheets, `harness scans sheet`: each spans many pages. Only images
#: live here, under `sheets/`, which the same ignore rule covers.
LEAVES = "leaves"


def leaf_sheets_dir(root: Path = Path(".")) -> Path:
    return root / "review" / LEAVES / "sheets"


def crops_dir(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "crops"


def sheets_dir(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "sheets"


def zoom_dir(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "zoom"


def blind_dir(ref: str, root: Path = Path(".")) -> Path:
    """The strips a second reader is shown, who may open nothing else."""
    return review_dir(ref, root) / "blind"


def redrawn_dir(ref: str, root: Path = Path(".")) -> Path:
    """Images drawn again from the log (`redraw`), a directory a call."""
    return review_dir(ref, root) / "redrawn"


def numbered_path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "numbered.png"


def html_path(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "review.html"


def page_link(ref: str, root: Path = Path(".")) -> Path:
    return review_dir(ref, root) / "page.png"


def ensure_page_link(ref: str, root: Path = Path(".")) -> Path | None:
    """Symlink the page's raster into its own review directory, for a human.

    **Ignored but not in `DERIVED`**, so `clean` leaves it. Never tracked:
    `scans/` is gitignored, so a committed link would dangle in every clone.

    The link is relative, so it survives the repo being moved. Returns the link path, or
    None if there was no raster to point at.
    """
    d = review_dir(ref, root)
    target = root / "scans" / f"{stem_for(ref, root)}.png"
    if not target.exists():
        return None
    link = page_link(ref, root)
    if link.is_symlink() or link.exists():
        return link
    d.mkdir(parents=True, exist_ok=True)
    # Relative to the link's own directory, not to `root`: `../../scans/…`.
    import os
    link.symlink_to(os.path.relpath(target.resolve(), link.parent.resolve()))
    return link


def clean(ref: str, root: Path = Path("."), keep: Collection[str] = ()) -> dict:
    """Remove a page's derived working images (`DERIVED`, but for `keep`), never an authored
    file. `redraw` brings one back."""
    import shutil
    d = review_dir(ref, root)
    removed = []
    for name in DERIVED:
        p = d / name
        if name in keep or not p.exists():
            continue
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
        removed.append(name)
    return {"ref": norm_ref(ref), "removed": removed}
