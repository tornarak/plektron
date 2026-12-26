"""The figure-caption reading pass: one flat proposal, one flat adjudication.

The unit of work is the **contact sheet**, not the page, as the census decides:

    captions per page   1 on 151 pages, 2 on 68, 3 on 16, 4 on 15
    printed lines       1: 198   2: 122   3: 54   4+: 21  (one 27-line outlier)
    characters          p50 66, p90 156, max 1164
    any Tier-1 glyph    34 of 395

So the store is one pair of files for the whole corpus, keyed `<ref>|<zone-suffix>`, the
key `gt/fig/` files each caption block under.

Saving keeps `review.save_decisions`' rules, for the reasons given there: every key's
**full text** is stored, `edited` is **computed here** and never taken from the client,
text is made **NFD** on the way in, an **empty payload is refused** unless
`withdraw=True`, and a save is temp-then-rename with one `.prev` and an append-only
`decision.jsonl`.

Every save here is cross-page, so `patch` carries the issue list's all-or-nothing guard
and prior-text check (`review.patch_decisions`).
"""
from __future__ import annotations

import json
import time
import unicodedata
from collections.abc import Callable
from pathlib import Path

from .atomic import tmp_for
from .parallel import ptrack
from .paths import CAPTIONS, decisions_path, proposal_path
from .refs import norm_ref

#: Adjudication keywords a decision may carry. `TERMINAL_KEYWORDS` close the question
#: (the page was re-examined); the rest mark work outstanding. Longest first, so a prefix
#: match cannot shadow a longer one. `figures.NOTE_KEYWORDS` is a separate copy.
NOTE_KEYWORDS = (
    "CONFLICT WITH THE LIST OF ILLUSTRATIONS",
    "KEYING REQUIRED",
    "ZONE TOO SMALL",
    "ZONE MISPLACED",
    "VERBATIM",
    "MISPRINT",
)
TERMINAL_KEYWORDS = ("VERBATIM", "MISPRINT")


def _nfd(s: str) -> str:
    """NFD, never NFKC — NFKC rewrites U+1D4B and U+02D9, both inventory glyphs."""
    return unicodedata.normalize("NFD", s)


def _fold(s: str) -> str:
    """NFD, and every printed line stripped of its own leading and trailing space.

    A caption's printed lines are stored apart so a wrap-hyphen stays recoverable, but how
    far in a line sits is the compositor's (`2-030`'s gloss list). Folded silently, since
    there is no ruling to make about it; left in, the indent after a JSON string's `\\n`
    escape would also read to `corpus normalize` as a §2.9 multi-space hit.
    """
    return "\n".join(ln.strip() for ln in _nfd(s).split("\n"))


def load_proposal(root: Path = Path(".")) -> dict[str, dict]:
    """`review/captions/proposal.json` -> `{"<ref>|<suffix>": record}`.

    A reading, never truth, and **never seeded from the caption already in `gt/fig/`**:
    its whole purpose is to be a second witness to that store (`docs/decisions.md` has
    the case of two files that shared an ancestor and corroborated its errors).

    Absence raises: there is exactly one of these, and without it the pass has not run.
    """
    p = proposal_path(CAPTIONS, root)
    if not p.exists():
        raise ValueError(
            f"no caption proposal at {p}. It is a reading of the contact sheets "
            f"`harness fig sheets` writes, authored in one pass by the "
            f"read-captions skill — never seeded from the store it is compared against, which "
            f"is the witness it exists to be compared against.")
    doc = json.loads(p.read_text(encoding="utf-8"))
    return dict(doc.get("lines", {}))


def proposal_is_blind(root: Path = Path(".")) -> bool | None:
    """Whether the reading session declared it did not open the old store: `True`,
    `False`, or `None` for a file that says nothing. A **declaration, not an
    enforcement**, so that a comparison against a contaminated read is visibly that."""
    p = proposal_path(CAPTIONS, root)
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    v = doc.get("blind")
    return v if isinstance(v, bool) else None


def load_decisions(root: Path = Path(".")) -> dict[str, dict]:
    """Adjudicated captions saved so far. Empty if none — nobody has ruled yet."""
    p = decisions_path(CAPTIONS, root)
    if not p.exists():
        return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    return dict(doc.get("lines", {}))


def save_decisions(blocks: dict, root: Path = Path("."),
                   stamp: str | None = None, withdraw: bool = False) -> dict:
    """Write adjudicated captions, recording for each whether it differs.

    `blocks` maps `<ref>|<suffix>` to a string or to `{text, note, keyword}`. The module
    docstring has the rules.
    """
    prop = load_proposal(root)
    before = load_decisions(root)
    if not blocks and before and not withdraw:
        raise ValueError(
            f"refusing to replace {len(before)} adjudicated caption(s) with "
            f"nothing. This is one file for the whole corpus, so an empty save is "
            f"not one page cleared — it is every ruling in the pass. A dropped key "
            f"or a careless probe looks exactly like this by the time it arrives "
            f"here. If it is really meant: `withdraw=True`.")

    stamp = stamp or time.strftime("%Y-%m-%dT%H:%M:%S%z")
    out: dict[str, dict] = {}
    for key, v in blocks.items():
        text = _fold(v if isinstance(v, str) else v.get("text", ""))
        proposed = _fold(prop[key]["text"]) if key in prop else None
        rec = {"text": text,
               "edited": proposed is not None and text != proposed}
        # The adjudicator's note, not the reader's, which is the proposal's. Stored only
        # when it says something.
        note = _nfd("" if isinstance(v, str) else (v.get("note") or "")).strip()
        if note:
            rec["note"] = note
        kw = "" if isinstance(v, str) else (v.get("keyword") or "")
        if kw:
            if kw not in NOTE_KEYWORDS:
                raise ValueError(
                    f"{key}: {kw!r} is not an adjudication keyword. The closed set "
                    f"is {', '.join(NOTE_KEYWORDS)} — a free-text ruling belongs in "
                    f"`note`, where nothing downstream will try to read it as a "
                    f"verdict.")
            rec["keyword"] = kw
        out[key] = rec

    changed = sorted(k for k, v in out.items()
                     if k in before and before[k]["text"] != v["text"])
    doc = {"proposal": proposal_path(CAPTIONS).as_posix(),
           "saved_at": stamp, "lines": out}

    p = decisions_path(CAPTIONS, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_suffix(".json.prev").write_bytes(p.read_bytes())
    tmp = tmp_for(p)
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)

    with p.with_suffix(".jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"saved_at": stamp, "changed": changed,
                             "edited": {k: v["text"] for k, v in out.items()
                                        if v["edited"]}},
                            ensure_ascii=False) + "\n")

    edited = sorted(k for k, v in out.items() if v["edited"])
    return {"path": str(p), "blocks": len(out),
            "edited": len(edited), "edited_blocks": edited,
            "changed": len(changed), "changed_blocks": changed}


def witness(root: Path = Path("."), source: dict | None = None) -> dict:
    """Compare the fresh reading against the caption in `gt/fig/`, block for block.

    **Measurement, never a gate.** Two ratified human readings disagreeing is a
    finding and not an error; which is right is a human's act in `harness fig review`,
    against the scan. The store must not be edited to match, or it stops being a witness.

      `agree`        NFD-identical, line breaks included.
      `lines_differ` same text, different printed-line division. The box's
                     height decides where a caption wraps, so this is a fact
                     about the segmentation rather than about the type.
      `differ`       a character differs. The class the exercise exists to find.
      `only_in_*`    a block one side keys and the other does not.

    **The header states whether the reading was blind**: a run whose reader had the old
    file open produces a table that looks exactly like this one and means nothing.

    `source` is a `figures.readings()` a caller already holds.
    """
    from .figures import readings

    # **Decisions overlay the reading; they never replace it whole**, since an adjudication
    # covers only the captions somebody has ruled on.
    ratified = load_decisions(root)
    new = {**load_proposal(root), **ratified}
    old = readings(root) if source is None else source

    rows, counts = [], {"agree": 0, "lines_differ": 0, "differ": 0}
    for key in sorted(set(new) | set(old)):
        if key not in old:
            rows.append({"key": key, "verdict": "only_in_reading",
                         "old": "", "new": new[key]["text"]})
            continue
        if key not in new:
            rows.append({"key": key, "verdict": "only_in_readings_md",
                         "old": old[key]["text"], "new": ""})
            continue
        a, b = _nfd(new[key]["text"]), _nfd(old[key]["lines"] and
                                            "\n".join(old[key]["lines"]) or "")
        if a == b:
            verdict = "agree"
        elif a.replace("\n", " ").split() == b.replace("\n", " ").split():
            verdict = "lines_differ"
        else:
            verdict = "differ"
        counts[verdict] += 1
        if verdict != "agree":
            rows.append({"key": key, "verdict": verdict, "old": b, "new": a})

    return {
        # First: the numbers mean nothing without it.
        "blind": proposal_is_blind(root),
        "adjudicated": bool(ratified),
        "compared": counts["agree"] + counts["lines_differ"] + counts["differ"],
        **counts,
        "only_in_reading": sum(1 for r in rows
                               if r["verdict"] == "only_in_reading"),
        "only_in_readings_md": sum(1 for r in rows
                                   if r["verdict"] == "only_in_readings_md"),
        "rows": rows,
    }


def restore(root: Path = Path("."), refs: list[str] | None = None,
            force: bool = False, commit: bool = False,
            tick: Callable | None = None) -> dict:
    """Write the captions into `gt/fig/`: the ruling where there is one, the reading
    otherwise. Without `commit` the full report comes back and nothing is written.

    Refused for the whole run:

      * a caption with **no decision and no reading**: `fig check` can see an absent
        block, but not an absent caption nobody expected.
      * an **unlicensed mark** on any caption (`detectors.MARK_LICENSE`, keying spec
        §2.6), which a human pass can miss.

    A page that **already holds text** is skipped and listed in `occupied`, unless
    `force`.
    """
    
    from lxml import etree

    from .detectors import unlicensed_marks as _um
    from .figures import FIGDESC, alto_for, block_text, fig_refs, zone_suffix, zones
    from .keying import rules as _rules
    rules = _rules(root)
    from .figures import save_caption_text as _write

    text_for = {**load_proposal(root), **load_decisions(root)}
    by_ref: dict[str, dict[str, list[str]]] = {}
    for key, rec in text_for.items():
        ref, _, suffix = key.partition("|")
        by_ref.setdefault(ref, {})[suffix] = _fold(rec["text"]).split("\n")

    wanted = [norm_ref(r) for r in refs] if refs else fig_refs(root)
    rows, marks, holes, occupied = [], [], [], []
    for ref in ptrack(wanted, tick):
        blocks = [b for b in zones(ref, root) if b["label"] == FIGDESC]
        if not blocks:
            continue
        have = by_ref.get(ref, {})
        missing = [zone_suffix(b["id"]) for b in blocks
                   if zone_suffix(b["id"]) not in have]
        if missing:
            holes += [f"{ref}|{s}" for s in missing]
            continue
        tree = etree.parse(str(alto_for(ref, root)))
        held = any(block_text(b) for b in tree.iter("{*}TextBlock"))
        if held and not force:
            occupied.append(ref)
            continue
        for suffix, lines in have.items():
            for m in _um("\n".join(lines), rules):
                marks.append(f"{ref}|{suffix}: {m}")
        rows.append((ref, {s: have[s] for s in
                           (zone_suffix(b["id"]) for b in blocks)}))

    if holes:
        raise ValueError(
            f"{len(holes)} caption block(s) have neither a ruling nor a reading — "
            f"{', '.join(holes[:6])}{'…' if len(holes) > 6 else ''}. A partial "
            f"restore leaves the store with holes nothing can see; read them "
            f"first with the read-captions skill.")
    if marks:
        raise ValueError(
            f"unlicensed mark(s) on {len(marks)} caption(s): "
            f"{'; '.join(marks[:4])}. A mark on a base its licence does not cover "
            f"is a sequence the notation does not contain, so there is no ruling "
            f"to make — key it, then restore.")

    written = 0
    if commit:
        for ref, payload in rows:
            written += _write(ref, root, payload)["written"]
    return {"pages": len(rows), "captions": sum(len(p) for _, p in rows),
            "skipped_holding_text": len(occupied),
            "occupied": occupied[:8],
            "committed": commit, "written": written,
            "note": "" if commit else "preview only — pass --commit to write"}


def key_for(ref: str, index: int) -> str:
    """`("1-049", 6)` -> `"1-049|006"`.

    **The issue list's key space must fit captions**: a zone id's last field is three
    zero-padded digits, so a caption's key is a ref and an integer, the pair
    `review.issues_context`, `review-issues.js` and `/issues/save` carry for a line. That
    is what lets this pass share that page and its save protocol.
    """
    return f"{norm_ref(ref)}|{int(index):03d}"


def _reader_note(rec: dict) -> str:
    """What the reader said about this caption, as one line: the note, and `resolved`,
    which on a Tier-1 caption is the substance of the disagreement (`1-049|006`'s
    possible dot below the g). The `class` is a badge of its own."""
    bits = []
    if rec.get("note"):
        bits.append(rec["note"])
    if rec.get("resolved"):
        bits.append(f"· resolved: {rec['resolved']}")
    return " ".join(bits)


def review_context(root: Path = Path("."), verdict: str = "differ",
                   crop_base: str = "", zoom: int = 2,
                   font: str | None = None, font_size: int | None = None,
                   box_lines: int | None = None) -> dict:
    """The disagreements, in `review.issues_context`'s block shape.

    Same keys, so `review/issues.html` and `review-issues.js` render this untouched, the
    prior-text guard included. `issue` and `before` both hold what the caption in
    `gt/fig/` reads: the question is which of the two is the page.

    `text` is the saved ruling, else the fresh reading, never the store's: the box opens
    on the witness that has *not* been ratified, so letting it stand is an act.
    """
    from .figures import caption_strips
    from .review import (
        DEFAULT_BOX_LINES,
        DEFAULT_FONT,
        DEFAULT_FONT_SIZE,
        codepoints,
        kbd_context,
    )

    rows = [r for r in witness(root)["rows"]
            if verdict == "all" or r["verdict"] == verdict]
    saved = load_decisions(root)
    # For the reader's notes: `witness` carries only the two strings.
    prop = load_proposal(root)

    by_ref: dict[str, list[str]] = {}
    for r in rows:
        by_ref.setdefault(r["key"].partition("|")[0], []).append(r["key"])

    sizes: dict[str, tuple[int, int]] = {}
    for ref, keys in by_ref.items():
        for key, strip, _ in caption_strips(ref, root, pad=0.15):
            if key in keys:
                sizes[key] = (strip.width * zoom, strip.height * zoom)

    blocks = []
    for r in rows:
        ref, _, suffix = r["key"].partition("|")
        text = _nfd((saved.get(r["key"]) or {}).get("text") or r["new"])
        w, h = sizes.get(r["key"], (900, 90))
        scale = min(1.0, 1040 / w)
        blocks.append({
            "ref": ref, "idx": int(suffix), "issue": r["old"],
            "field": f"{ref}:{int(suffix)}",
            "before": {"idx": "gt/fig", "text": r["old"]},
            "after": None,
            "text": text, "prior": text,
            "crop": f"{crop_base}/{r['key']}.png",
            "w": round(w * scale), "h": round(h * scale),
            "note": _reader_note(prop.get(r["key"]) or {}),
            # One of `proposal_check.NOTE_CLASSES`.
            "nclass": (prop.get(r["key"]) or {}).get("class", ""),
            "hnote": (saved.get(r["key"]) or {}).get("note", ""),
            "marks": codepoints("".join(
                dict.fromkeys(c for c in text if ord(c) > 127))),
        })
    return {"blocks": blocks, "missing": [], **kbd_context(root),
            "refs": list(dict.fromkeys(b["ref"] for b in blocks)),
            "count": len(blocks),
            "font": font or DEFAULT_FONT,
            "font_size": font_size or DEFAULT_FONT_SIZE,
            "box_lines": box_lines or DEFAULT_BOX_LINES}


def patch(edits: list[dict], root: Path = Path("."),
          stamp: str | None = None) -> dict:
    """Apply a form's worth of edits onto the saved adjudication, or none of them.

    Refused whole where an edit's key has no saved decision, or where the `prior` text
    it was filled against is not what the store holds: writing would overwrite a save
    nobody has seen.
    """
    saved = load_decisions(root)
    for e in edits:
        key = e["key"]
        if key not in saved:
            raise ValueError(
                f"{key} has no saved decision to patch. Adjudicate it in "
                f"`harness fig review` first; a patch edits a ruling and does not "
                f"make one.")
        have, prior = _nfd(saved[key]["text"]), _nfd(e.get("prior", ""))
        if have != prior:
            raise ValueError(
                f"{key} changed under this document since it was built. The store "
                f"holds {have!r}; the form was filled against {prior!r}. Nothing "
                f"was written — reload and redo this caption, rather than "
                f"overwriting a save you have not seen.")
    merged = {k: dict(v) for k, v in saved.items()}
    for e in edits:
        rec = merged[e["key"]]
        rec["text"] = e["text"]
        if "note" in e:
            rec["note"] = e["note"]
        if "keyword" in e:
            rec["keyword"] = e["keyword"]
    return save_decisions(merged, root, stamp)
