"""`harness translation` — the edition's English translation of a text whose prose
is not English: the translator's input, the work still to do, and the gate.

The group's domain is `edition/translations/` (`harness/translation.py`). Nothing
but `put` writes it, from a translator's draft, and `check` is the gate.
"""
from __future__ import annotations

from .. import translation
from ..parallel import ptrack
from ..render import progress
from ._common import action, arg, group, opt, out, page_refs, refs_arg


def register(cli):
    g = group(cli, "translation", "the English translation of a non-English "
              "text: the translator's input, what is left to translate, and the "
              "gate on edition/translations/", section="The passes")

    p = action(g, "units", run_units,
               help="the translator's input: each translatable block of a page's "
               "TEI as `src` (the digest the English is filed under), `kind`, "
               "`text` with the printed line breaks, and `native` — the forms "
               "that must reach the English verbatim. The page's last unit before "
               "and first after are its neighbours' (`context`), for the sense of "
               "a block the page seam cuts")
    refs_arg(p, all_="every page in tei/")

    p = action(g, "pending", run_pending,
               help="the pages with units not yet translated or translated from "
               "text since changed, as runs of consecutive pages — what a batch of "
               "translators is dispatched over. Measurement: always exit 0, and "
               "writes nothing")
    refs_arg(p, all_="every page in tei/")

    p = action(g, "check", run_check,
               help="the gate on edition/translations/. Exit 1 on any error: a "
               "file that is not NFD, a resp other than #llm, a producer not "
               "recorded, an empty unit, a native form in the source missing "
               "from the English verbatim, or an entity mention of the source "
               "the English does not mark. Units translated from text since "
               "changed (`stale`) and units still to do (`missing`) are counted, "
               "never failed")
    refs_arg(p, all_="every page in tei/")
    opt(p, "--breaks-only", "breaks_only", metavar="REV", default=None,
        help="the gate on a pass that only paragraphs: every unit's English must "
        "have the same words as at commit REV, whitespace aside, and no unit may "
        "be added or dropped")
    opt(p, "--marks-only", "marks_only", metavar="REV", default=None,
        help="the gate on a pass that only places entity markers: every unit's "
        "English must have the same words as at commit REV with its markers "
        "reduced to their English, and no unit may be added or dropped")

    p = action(g, "put", run_put,
               help="install a page's draft, review/PP-NNN/translation.json, in "
               "edition/translations/: each `{key}` in it made the form it names, then "
               "the gate `translation check` runs. Exit 1, and nothing written for that "
               "page, on a form typed outright, a name that reaches nothing or any "
               "error of the gate. The draft is removed once installed. Report by "
               "default")
    refs_arg(p)
    opt(p, "--commit", is_flag=True, help="write edition/translations/; report otherwise")
    opt(p, "--breaks-only", "breaks_only", metavar="REV", default=None,
        help="install only if every unit has the same words as at commit REV, "
        "whitespace aside")
    opt(p, "--marks-only", "marks_only", metavar="REV", default=None,
        help="the same, with entity markers reduced to their English on both sides")

    p = action(g, "note", run_note,
               help="add an editor's note to one unit's English, inline after a "
               "phrase of it, in the rulings database: `ratified` as `ed`, "
               "`proposed` as a model. The translation file is untouched, so no "
               "revision of the English drops the note. Report by default")
    arg(p, "ref", metavar="PP-NNN")
    opt(p, "--unit", "src", required=True, metavar="SRC",
        help="the unit's digest, as `translation units` gives it")
    opt(p, "--after", default="", metavar="TEXT",
        help="the English the note follows; it must be in the unit's English now "
             "[the unit's end]")
    opt(p, "--note", "text", required=True, metavar="TEXT", help="the note's words")
    opt(p, "--by", required=True, metavar="WHO",
        help="`ed` for the editor's own, or `model:NAME` for a model's draft")
    opt(p, "--commit", is_flag=True,
        help="write the database and rulings/editorial_note.md; report otherwise")


def _pages(a) -> list[str]:
    from ..paths import all_refs
    refs = page_refs(a)
    if refs:
        return refs
    return sorted(all_refs(a.root, "tei"))


def _checked(a, refs: list[str], what: str, rev: str | None = None,
             marks_only: bool = False) -> list[dict]:
    with progress(what) as tick:
        return [translation.check(
                    a.root, ref, rev=rev or "",
                    before=translation.at_revision(a.root, ref, rev) if rev else None,
                    marks_only=marks_only)
                for ref in ptrack(refs, tick)]


def _verified(root, rev: str, flag: str = "--breaks-only") -> str:
    """`rev`, once git has said it names a commit; else a usage error, so a typo
    is not reported as every unit of every page changed."""
    import subprocess

    import click

    r = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet",
                        f"{rev}^{{commit}}"], capture_output=True, text=True)
    if r.returncode != 0:
        raise click.BadParameter(f"{rev!r} names no commit", param_hint=flag)
    return rev


def run_units(a) -> int:
    from ..web.stores import in_reading_order

    refs = _pages(a)
    order = in_reading_order(a.root)
    rows = []
    with progress("reading") as tick:
        for ref in ptrack(refs, tick):
            rows += _units_of(a, ref, order)
    out(a, rows)
    return 0


def _units_of(a, ref: str, order: list[str]) -> list[dict]:
    """One page's units, between its neighbours' edge units as `context`."""
    i = order.index(ref) if ref in order else -1
    prev_ = translation.units(a.root, order[i - 1]) if i > 0 else []
    next_ = translation.units(a.root, order[i + 1]) if 0 <= i < len(order) - 1 else []
    rows = []
    if prev_:
        rows.append({"ref": order[i - 1], "role": "context", **_row(a.root, prev_[-1])})
    rows += [{"ref": ref, "role": "translate", **_row(a.root, u)}
             for u in translation.units(a.root, ref)]
    if next_:
        rows.append({"ref": order[i + 1], "role": "context", **_row(a.root, next_[0])})
    return rows


def _row(root, u: dict) -> dict:
    # `mentions`: the printed words of each entity link the source carries, in
    # order, ` | ` between them, each to be marked `{{words|English}}`. Forms stand as
    # `{key}`, which is what the English takes; `native` says which form each is.
    from ..names import key_of, keyed
    return {"src": u["src"], "kind": u["kind"], "text": keyed(u["text"], root),
            "native": ", ".join(f"{f} {{{key_of(f, root)}}}" for f in u["native"]),
            "mentions": " | ".join(keyed(m, root) for m in u.get("mentions", []))}


def run_pending(a) -> int:
    from ..refs import parse_ref

    rows = [r for r in _checked(a, _pages(a), "measuring")
            if r["missing"] or r["stale"]]
    runs, cur = [], []
    for r in rows:
        if cur and (parse_ref(r["ref"])[0] != parse_ref(cur[-1]["ref"])[0]
                    or parse_ref(r["ref"])[1] - parse_ref(cur[-1]["ref"])[1] > 2):
            runs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        runs.append(cur)
    out(a, [{"first": run[0]["ref"], "last": run[-1]["ref"], "pages": len(run),
             "missing": sum(r["missing"] for r in run),
             "stale": sum(r["stale"] for r in run),
             "refs": " ".join(r["ref"] for r in run)} for run in runs])
    return 0


def _pass_rev(a) -> str | None:
    """The commit a pass that only paragraphs or marks is held to, or None."""
    import click
    if a.breaks_only and a.marks_only:
        raise click.UsageError("--breaks-only and --marks-only are two passes; name one")
    return (_verified(a.root, a.breaks_only) if a.breaks_only else
            _verified(a.root, a.marks_only, "--marks-only") if a.marks_only else None)


def run_put(a) -> int:
    rev = _pass_rev(a)
    with progress("installing") as tick:
        rows = [translation.put(
                    a.root, ref, a.commit, rev=rev or "", marks_only=bool(a.marks_only),
                    before=translation.at_revision(a.root, ref, rev) if rev else None)
                for ref in ptrack(page_refs(a), tick)]
    out(a, [{**r, "unprinted": len(r["unprinted"]), "errors": len(r["errors"])}
            for r in rows], name="pages")
    if said := [{"ref": r["ref"], "form": f} for r in rows for f in r["unprinted"]]:
        out(a, said, name="unprinted", heading=True)
    if bad := [{"ref": r["ref"], "error": e} for r in rows for e in r["errors"]]:
        out(a, bad, name="errors", heading=True)
    return 1 if bad else 0


def run_note(a) -> int:
    import click

    from .. import editorial
    from ..refs import norm_ref
    from ..rulings_db import Unlevel
    try:
        rep = editorial.add(a.root, norm_ref(a.ref), a.src, a.after, a.text, a.by,
                            a.commit)
    except Unlevel as e:
        out(a, [{"error": str(e)}], "errors", heading=True)
        return 1
    except ValueError as e:
        raise click.UsageError(str(e)) from e
    out(a, rep)
    return 0


def run_check(a) -> int:
    rev = _pass_rev(a)
    rows = _checked(a, _pages(a), "checking", rev, marks_only=bool(a.marks_only))
    errors = [{"ref": r["ref"], "error": e} for r in rows for e in r["errors"]]
    out(a, {"pages": len(rows),
             "translated": sum(r["translated"] for r in rows),
             "missing": sum(r["missing"] for r in rows),
             "stale": sum(r["stale"] for r in rows),
             "russian": sum(r["russian"] for r in rows),
             "errors": len(errors)}, name="summary")
    # The words themselves, so the editor can tell one Bogoras discusses as a word from one
    # a translator left unrendered.
    russian = [{"ref": r["ref"], **w} for r in rows for w in r["russian_words"]]
    if russian:
        out(a, russian, name="russian")
    # An editor's note whose phrase the English lost, or whose unit is gone: the
    # note still shows, and this is where the editor finds it to move it.
    moved = ([{"ref": r["ref"], "state": "unplaced", **n} for r in rows
              for n in r.get("ed_unplaced", [])]
             + [{"ref": r["ref"], "state": "orphaned", **n} for r in rows
                for n in r.get("ed_orphaned", [])])
    if moved:
        out(a, moved, name="editorial")
    if errors:
        out(a, errors, name="errors")
    return 1 if errors else 0
