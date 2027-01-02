"""Accepting a reading: a page's proposal goes into the text, at `#llm`.

It goes into **`llm/ocr/`** and never `gt/ocr/`: every confirmed count, training split and
attestation names `gt/ocr/`, and would cite a model's reading in there as checked text.

**Nothing waits for a human, and nothing goes in with a question open.** `reading check`
asks a reader about a comma the draft lacks, a new word near a known one, a word changed
from the draft; a page whose reader has not answered is refused, by line. A line the editor
has answered for (`doubts.answer`) is laid over the reading.

What the reader judged beside the lines becomes rulings with it (`land`), under the
reader's name: no later pass opens the scan again to find it out.
"""
from __future__ import annotations

import json
import unicodedata
from collections.abc import Collection
from pathlib import Path

from lxml import etree

from . import fixes, keying
from .atomic import tmp_for
from .line_order import lay_out, rekey
from .lines import alto_for_lines, missing_print, page_lines
from .paths import all_refs, page_refs_under, proposal_path, stem_for
from .readings import GT_STORE, LLM_STORE
from .refs import DISCARD_ZONES, norm_ref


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


def signed(ref: str, root: Path = Path(".")) -> str:
    """The model that made this page's reading, by its file; "" where it does not say."""
    from .review import _read
    p = proposal_path(ref, root)
    return _read(p).get("by", "") if p.exists() else ""


def sign(ref: str, root: Path, by: str) -> None:
    """Write in the reading whose it is. The first name stands."""
    from .proposal_check import _write_json
    p = proposal_path(ref, root)
    said = p.read_text(encoding="utf-8")
    doc = json.loads(said)
    if not doc.get("by"):
        at = {k: v for k, v in doc.items() if k != "lines"}
        _write_json(p, {**at, "by": by, "lines": doc["lines"]}, said,
                    {"verb": "reading accept", "by": by})


def accept(ref: str, root: Path = Path("."), store: str = "mz/ocr", commit: bool = False,
           cohort: Collection[str] = (), **indexes) -> dict:
    """Lay this page's reading into `llm/ocr/`: `_lay`'s report. Raises where the page may
    not go in, naming the lines."""
    ref = norm_ref(ref)
    # The page's own refusals first: a line with no reading is worse than a question.
    rep = _lay(ref, root, store, commit=False)
    if asked := questions(ref, root, cohort, **indexes):
        said = "; ".join(f"line {q['line']}: {q['issue']}" for q in asked[:4])
        raise ValueError(f"{ref}: {len(asked)} question(s) `harness reading check {ref}` "
                         f"asks are not answered: {said}{'; …' if len(asked) > 4 else ''}")
    return _lay(ref, root, store, commit=True) if commit else rep


def to_land(ref: str, root: Path = Path("."), store: str = "mz/ocr"
            ) -> tuple[dict[str, list[dict]], set]:
    """The rulings this page's reader made that are not in the database, and the
    `as_printed` ones among all of theirs that a second reader agrees with. A place already
    ruled on keeps its ruling, whatever this reader says."""
    from . import rulings_db as db
    from .judgements import rulings
    ref = norm_ref(ref)
    ids = {r["index"]: r["line_id"]
           for r in page_lines(alto_for_lines(ref, root, store), root, ref=ref)}
    rows, agreed = rulings(ref, root, ids)
    new = {}
    for table, said in rows.items():
        there = {db.key(table, r) for r in db.stored(root, table)}
        if fresh := {db.key(table, r): r for r in said if db.key(table, r) not in there}:
            new[table] = list(fresh.values())
    return new, agreed


def land(refs: list[str], root: Path, by: str, store: str = "mz/ocr") -> dict:
    """Put what the readers of these accepted pages judged into the rulings, under `by`:
    `{landed, left}`, the rows by table and why each of the rest could not go in. An
    `as_printed` a second reader agreed with is marked read over, `by` with `/blind` after
    it: another agent, told nothing, though it may be the same model."""
    from . import rulings_db as db
    rows: dict[str, dict] = {}
    left, agreed = [], set()
    for ref in refs:
        new, same = to_land(ref, root, store)
        agreed |= same
        for table, some in new.items():
            for r in some:
                if why := db.misplaced(root, table, r):
                    left.append({"ref": ref, "table": table, "why": why})
                else:
                    rows.setdefault(table, {})[db.key(table, r)] = r
    given = {t: list(rs.values()) for t, rs in rows.items()}
    if given and (bad := db.write(root, given, by)["errors"]):
        raise ValueError("no ruling went in: " + "; ".join(bad))
    names = [db.row_name(root, "as_printed", r) for r in db.stored(root, "as_printed")
             if (r["line"], r["form"]) in agreed and r["by"] == by and r["review"] == "mz"]
    if names:
        db.review(root, f"{by}/blind", "as_printed", names)
    return {"landed": {t: len(rs) for t, rs in given.items()}, "left": left}


def lost_print(ref: str, root: Path, store: str) -> str:
    """Where the scan shows print that none of the page's lines holds, or `""`."""
    if not (lost := missing_print(ref, root, store)):
        return ""
    at = ", ".join(f"y {b['vpos']} ({b['width']}x{b['height']} px)" for b in lost[:6])
    return (f"print no line holds, at {at}{', …' if len(lost) > 6 else ''}. A line may be "
            f"missing from the text: give it a box with `harness lines add {ref}`, or say what "
            "the mark is with `lines omit`")


def _lay(ref: str, root: Path, store: str, commit: bool, to: str = LLM_STORE,
         texts: dict[int, str] | None = None) -> dict:
    """Write the page's reading into `to`, keeping `store`'s geometry: every line has
    exactly one `String`, so this sets `@CONTENT` and no box moves. `texts` is a page read
    by hand (`hand.save`), which rests on no reading. The page is stored as it is read, since
    the order of a page in the text is its file's: `rekey` takes its answers along. Into
    `gt/ocr/` it takes the place of the unchecked text. The report is `{ref,
    lines, read, answered, written}`: `read` and `answered` name the lines that went in on
    the reader's word and on the editor's, and `written` is False where the page already said
    exactly this.

    Without `commit` every check still runs and no store changes. Refuses, never guesses,
    where `gt/ocr/` holds the page; a line has no reading; a reading names no line, or lies
    in a DiscardZone; the scan shows print no line holds, or there is no scan; or a mark
    stands on a base its licence does not cover (keying spec §2.6).
    """
    from .detectors import unlicensed_marks
    from .review import load_decisions, load_proposal
    stem = f"{stem_for(ref, root)}.xml"
    if (root / GT_STORE / stem).exists():
        raise ValueError(f"{ref}: gt/ocr/ holds this page, so it is built from "
                         "checked text and has no reading to accept")
    if texts is None and not proposal_path(ref, root).exists():
        raise ValueError(f"{ref}: no reading to accept: review/{ref}/proposal.json is "
                         "not there")
    answers = {i: v["text"] for i, v in load_decisions(ref, root).items()}
    if texts is None:
        texts = {i: v["text"] for i, v in load_proposal(ref, root).items() if "text" in v}
        read = sorted(set(texts) - set(answers))
        texts |= answers
    else:
        read = []

    src = alto_for_lines(ref, root, store)
    # With the page's fixes on them. `ref` is passed here and in the verification below: the
    # scratch file's stem parses as no ref, and would take none.
    recs = page_lines(src, root, ref=ref)

    # A line in a DiscardZone is written empty and asked for no reading: the edition does
    # not transcribe it (the 1900 *Materials*' Chukchi stream), and the zone records why.
    discarded = {r["index"] for r in recs if r["zone"] in DISCARD_ZONES}
    if keyed := sorted(i for i in discarded if texts.get(i, "").strip()):
        raise ValueError(
            f"{ref}: lines {keyed[:12]} lie in a DiscardZone, which is not transcribed, yet "
            f"carry text. Either the zone is wrong (`harness zones edit {ref}`) or the text "
            "is, and comes out")
    texts = {i: unicodedata.normalize("NFD", t)
             for i, t in (dict.fromkeys(discarded, "") | texts).items()}

    held = {r["index"] for r in recs}
    if missing := sorted(held - set(texts)):
        raise ValueError(f"{ref}: {len(missing)} of {len(recs)} lines have no reading "
                         f"(indices {missing[:12]}): text with holes is worse than none")
    # Would otherwise be dropped in silence: the write goes by the page's lines.
    if orphans := sorted(set(texts) - held):
        raise ValueError(
            f"{ref}: readings {orphans[:12]} name no line — the page holds {len(recs)} "
            f"(indices {min(held, default=0)}–{max(held, default=0)}). Print the machine "
            "missed gets a box with `harness lines add`; otherwise drop the key")

    # Nobody has looked for a line the segmenter missed, and the draft and the reading
    # lack it together.
    if why := lost_print(ref, root, store):
        raise ValueError(f"{ref}: {why}")

    rules = keying.rules(root)
    if bad := [f"line {i}: {h['mark']} on {h['base']} (licensed on {h['licensed_on']}) in "
               f"{h['context']!r}"
               for i in sorted(texts) for h in unlicensed_marks(texts[i], rules)]:
        raise ValueError(
            f"{ref}: {len(bad)} unlicensed mark(s). These are sequences the notation does "
            "not contain (keying spec 2.6), not readings to weigh, so key them again:\n  "
            + "\n  ".join(bad))

    # Its answers name the lines by the numbers they had while it was read; one a fix took
    # away since left its number to nobody.
    old: list[str | None] = [None] * (max(held, default=-1) + 1)
    for r in recs:
        old[r["index"]] = r["line_id"]
    keys = old, [r["line_id"] for r in recs]
    rekey(ref, root, *keys)
    tree = etree.parse(str(src))
    lay_out(tree, recs, {r["line_id"]: texts[r["index"]] for r in recs},
            {i for row, i in fixes.hits(ref, root) if row["op"] == "drop"})
    target = root / to / stem
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = tmp_for(target)
    tree.write(str(tmp), xml_declaration=True, encoding="UTF-8", standalone=None)
    try:
        # Read back rather than trusted: the same lines in the same places, saying what
        # the reading says.
        keep = ("line_id", "hpos", "vpos", "width", "height", "baseline", "points")
        want = [(*(r[k] for k in keep), texts[r["index"]]) for r in recs]
        got = [(*(r[k] for k in keep), r["text"]) for r in page_lines(tmp, root, ref=ref)]
        if got != want:
            raise ValueError(f"{ref}: the written page does not read back as laid; nothing "
                             "was written")
        # A page that already says this is left alone: a new date on it would mark the page
        # built from it out of date.
        write = commit and not (target.exists() and target.read_bytes() == tmp.read_bytes())
        if write:
            tmp.replace(target)
            rekey(ref, root, *keys, commit=True)
            if to == GT_STORE:
                (root / LLM_STORE / stem).unlink(missing_ok=True)
    finally:
        tmp.unlink(missing_ok=True)
    return {"ref": ref, "lines": len(recs), "read": read,
            "answered": sorted(answers), "written": write}
