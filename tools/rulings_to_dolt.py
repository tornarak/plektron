"""The old language files into the rulings database, once, and the proof nothing was lost.

    uv run python tools/rulings_to_dolt.py WORKSPACE [--commit]

Reads `rulings/languages/{forms,overrides,compounds}.md`. Those files name no book for a
form, so a form goes to each book whose pages reach it, else to each whose text or captions
print it, else to the one book whose script it is in; what none of these settles is listed
and stops the run. Then every old row is made again out of the new ones and compared.

Kept until the old files are gone (`docs/superpowers/specs/`, the rulings design).
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

from harness import layout
from harness import rulings as old
from harness import rulings_db as db

MODEL = "model:unrecorded"
MAKER = {"llm": MODEL, "ed": "ed"}
RANK = {"llm": "proposed", "ed": "ratified"}
#: A model's row whose note cites this is the editor's own (the editor, 2026-12-26).
EDITORS = "editor's ruling"
#: Two languages the editor settled after the trial (2026-12-26): one changed, one kept.
RULED = {"kayuˊr": "ru", "Čawčuwaˊt": "ckt ypk"}
#: Meanings put right on the way, agreed with the editor the same day: form, then the cells.
MEANS = {
    "qlaˊul": {"gloss": "“man” … “twenty”",
               "description": "a man; also twenty, the count of a man's fingers and toes"},
    "Qlaˊul": {"description": "a man's name: the word for “man”"},
    "keiˊñɪn": {"description": "a dog's name: the word for “bear”"},
    "Мэwэ́тчы": {"description": "the name of a bear in a tale"},
}


def settled(r) -> tuple[str, str]:
    """A form row's language, and whose it is."""
    if lang := {unicodedata.normalize("NFD", f): v for f, v in RULED.items()}.get(r.form):
        return lang, "ed"
    return r.lang, "ed" if EDITORS in r.note else old.BY_OF[r.status]


def reach(root: Path) -> tuple[set[str], set[str]]:
    """The forms this book's pages ask the language rulings about, and every word or part
    of a word its text and captions print."""
    from harness.entities import load
    from harness.generate import captions_marked
    from harness.names import _vocabulary
    from harness.paths import all_refs
    from harness.readings import text_refs
    from harness.text import held
    with held():
        used, _ = old._consult(root, sorted(text_refs(root)))
        store = load(root)
        for ref in all_refs(root, "gt/fig"):
            captions_marked(ref, root, used, store)
        printed = {f for fs in _vocabulary(root).values() for f in fs}
    return set(used.forms), printed


def cyrillic(form: str) -> bool:
    return any("CYRILLIC" in unicodedata.name(c, "") for c in form)


def main(ws: Path, commit: bool) -> int:
    roots = {layout.stem(p.parent): p.parent for p in sorted(ws.glob("*/project.json"))}
    any_root = next(iter(roots.values()))
    d = old.lang_dir(any_root)
    forms = [r for _no, r in old._form_rows(d / old.LANG_FORMS)]
    overs = [r for _no, r in old._override_rows(d / old.LANG_OVERRIDES)]
    comps = [c for _no, c in old._rows(d / old.LANG_COMPOUNDS, 4)]
    seen = {b: reach(r) for b, r in roots.items()}
    how: dict[str, int] = {}

    def books(form: str) -> list[str]:
        for i, why in enumerate(("a page reaches it", "the text prints it")):
            if got := [b for b in roots if form in seen[b][i]]:
                how[why] = how.get(why, 0) + 1
                return got
        parts = form.split()
        if len(parts) > 1 and (got := [b for b in roots
                                       if all(p in seen[b][1] for p in parts)]):
            how["its words are printed"] = how.get("its words are printed", 0) + 1
            return got
        how["by script"] = how.get("by script", 0) + 1
        by_script.append(form)
        return ["chukchi-materials" if cyrillic(form) else "chukchi"]
    by_script: list[str] = []

    new: dict[tuple[str, str], list[dict]] = {}
    blanked, moved = [], []
    means_now = {unicodedata.normalize("NFD", f): {c: unicodedata.normalize("NFD", v)
                                                   for c, v in m.items()}
                 for f, m in MEANS.items()}
    where = {r.form: books(r.form) for r in forms}
    row = {r.form: r for r in forms}
    # A spelling needs its word in its own book.
    lent = [(r.form, r.word, b) for r in forms if r.word for b in where[r.form]
            if b not in where[r.word]]
    needed = {r.word for r in forms if r.word}

    def put(table: str, book: str, **cells: str) -> None:
        new.setdefault((table, book), []).append(
            {"book": book, **dict.fromkeys(db.columns(table), ""), **cells})

    for r in forms:
        lang, by = settled(r)
        note, remark = r.note, ""
        if m := re.search(r"; gloss: (.+)$", note):
            note, remark = note[:m.start()], m.group(1)
            moved.append((r.form, remark))
        gloss, description = r.gloss, r.gloss_note
        if r.word and gloss and gloss == row[r.word].gloss and description in (
                "", row[r.word].gloss_note):
            blanked.append((r.form, gloss, description))
            gloss = description = ""
        if fix := means_now.get(r.form):
            gloss, description = fix.get("gloss", gloss), fix["description"]
        for b in where[r.form]:
            put("language", b, form=r.form, lang=lang, by=MAKER[by], status=RANK[by], note=note)
            if r.word or gloss or description or r.form in needed:
                put("dictionary", b, form=r.form, word=r.word, gloss=gloss,
                    description=description, by=MODEL, status="proposed", note=remark)
    glossed: set[tuple[str, str]] = set()
    for o in overs:
        b = o["page"].rsplit("-", 2)[0]
        who = "ed" if EDITORS in o["note"] else o["by"]
        put("language_here", b, line=o["line"], form=o["form"], lang=o["lang"],
            by=MAKER[who], status=RANK[who], note=o["note"])
        if (o["gloss"] or o["gloss-note"]) and (b, o["form"]) not in glossed:
            glossed.add((b, o["form"]))
            put("dictionary", b, form=o["form"], gloss=o["gloss"],
                description=o["gloss-note"], by=MODEL, status="proposed")
    for form, part, by, note in comps:
        for b in books(form):
            put("compound", b, form=form, part=part, by=MAKER[by], status=RANK[by], note=note)

    print(f"forms {len(forms)}, placed: {how}; in two books: "
          f"{sum(len(v) > 1 for v in where.values())}")
    print(f"placed by script alone ({len(by_script)}): {', '.join(sorted(by_script))}")
    print(f"spellings whose word is not in their book: {lent}")
    print(f"gloss remarks moved: {moved}")
    said = [r.form for r in forms if old.BY_OF[r.status] == "llm" and "editor's ruling" in r.note]
    said += [f"{o['line']} {o['form']}" for o in overs
             if o["by"] == "llm" and "editor's ruling" in o["note"]]
    print(f"made the editor's, their notes citing the ruling ({len(said)}): {', '.join(said)}")
    if lost := sorted(set(means_now) - set(row)):
        bad_means = f"no row to put right: {lost}"
        print("STOPPED,", bad_means)
        return 1
    print({f"{b} {t}": len(v) for (t, b), v in sorted(new.items())})
    bad = [(t, b, r["form"], why) for (t, b), v in new.items() for r in v
           if (why := db._bad_row(t, r))]
    for (t, b), v in new.items():
        if t == "dictionary":
            keyed = {db._key(t, r): r for r in v}
            ruled = {r["form"] for u in ("language", "language_here") for r in new.get((u, b), [])}
            bad += [(t, b, *k, why) for k, why in db._bad_words(keyed, set(keyed), ruled).items()]
    if bad or lent:
        print("STOPPED, rows that cannot stand:", bad)
        return 1
    if not commit:
        return 0
    db.create(any_root)
    with db._alone(any_root) as at:
        sql = [s for t in db.TABLES for (u, _b), v in sorted(new.items()) if u == t
               for s in db._insert(t, v)]
        db._sql(at, db._commit(sql, "the old language files", "harness"))
    return proof(roots, forms, overs, comps, {b[0] for b in blanked}, means_now)


def proof(roots, forms, overs, comps, blanked, fixed) -> int:
    """Each old row out of the database's, field by field."""
    got = {t: [r for root in roots.values() for r in db.read(root, t)] for t in db.TABLES}
    lang, dic, comp = ({(r["book"], r["form"]): r for r in got[t]}
                       for t in ("language", "dictionary", "compound"))
    here = {(r["book"], r["line"], r["form"]): r for r in got["language_here"]}
    by_of = {"ed": "ed", MODEL: "llm"}
    off = []
    used: dict[str, set] = {t: set() for t in db.TABLES}

    def means(b: str, form: str) -> tuple[str, str, str, str]:
        used["dictionary"].add((b, form)) if (b, form) in dic else None
        r = dic.get((b, form))
        if r is None:
            return "", "", "", ""
        if form in blanked:
            w = dic[b, r["word"]]
            return r["word"], w["gloss"], "", r["note"]
        return r["word"], r["gloss"], r["description"], r["note"]
    for r in forms:
        rows = [(b, lang[b, r.form]) for b in roots if (b, r.form) in lang]
        if not rows:
            off.append(("lost", r.form))
        for b, n in rows:
            used["language"].add((b, r.form))
            word, gloss, description, remark = means(b, r.form)
            note = n["note"] + (f"; gloss: {remark}" if remark else "")
            fix = fixed.get(r.form, {})
            want = (*settled(r), r.word,
                    fix.get("gloss", r.gloss), fix.get("description") or (
                        "" if r.form in blanked else r.gloss_note), r.note)
            if fix and r.form in blanked:
                gloss, description = r.gloss, dic[b, r.form]["description"]
            have = (n["lang"], by_of[n["by"]], word, gloss, description, note)
            if want != have or (n["status"] == "ratified") != (n["by"] == "ed"):
                off.append((b, want, have))
    for o in overs:
        b = o["page"].rsplit("-", 2)[0]
        k = (b, o["line"], o["form"])
        n = here.get(k)
        used["language_here"].add(k)
        _w, gloss, description, _r = means(b, o["form"])
        # A form ruled everywhere too has its meaning from its own row.
        want = (o["lang"], "ed" if EDITORS in o["note"] else o["by"], o["note"]) + (
            (o["gloss"], o["gloss-note"]) if (b, o["form"]) not in lang else ())
        have = n and (n["lang"], by_of[n["by"]], n["note"]) + (
            (gloss, description) if (b, o["form"]) not in lang else ())
        if want != have:
            off.append((k, want, have))
    for form, part, by, note in comps:
        rows = [(b, comp[b, form]) for b in roots if (b, form) in comp]
        used["compound"] |= {(b, form) for b, _ in rows}
        if not rows or any((part, by, note) != (n["part"], by_of[n["by"]], n["note"])
                           for _b, n in rows):
            off.append(("compound", form))
    extra = {t: len(got[t]) - len(used[t]) for t in db.TABLES if len(got[t]) != len(used[t])}
    print(f"PROOF {len(forms)} + {len(overs)} + {len(comps)} old rows compared, "
          f"{len(off)} differ; rows nothing old accounts for: {extra or 0}")
    for o in off[:20]:
        print("  ", o)
    return 1 if off or extra else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--commit"]
    if len(args) != 1:
        sys.exit(__doc__)
    sys.exit(main(Path(args[0]).resolve(), "--commit" in sys.argv))
