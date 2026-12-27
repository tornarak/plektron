"""Seam state — what is true at the boundary between two pages.

Everything here is *derived*. `tei generate` writes each page's `<pb n>` and
milestones, and this module folds those facts forward. Three seam facts, three
producers, one table keyed by PP-NNN ref:

  folio        printed folio, from `tei/`'s <pb n>.
               None = page carries no printed folio (plate, blank, title).
  toc_window   the ToC entries *surrounding* this page's folio, each marked
               open / starts-here — a neighbourhood, not a resolution.
  boundary     whether an element runs across the gap *after* this page, read
               off `tei/`: the last top-level body element carries `@part` of I
               or M, or carries `@next`. Written by `tei generate` where the
               gap's two witnesses agree, and by a `ruling answer page_join` ruling where they
               do not.

               Three states. A mark says "open". Absence reads "closed" only where
               the *next* page exists too; else "unknown" (`build_ledger`).

NNN is a scan index, not a folio, and neither is derivable from the other (see
context.py), so a scan's folio is known only where someone read it off the page. Once
read, it predicts its successor's, which makes a drifting folio visible.

Two lookups here are not seam facts: `toc_search` (ToC entries whose title matches a
heading read off a page) and `foreign_terms_nearby` (foreign spans on the adjacent
pages). Both are recomputed on every call and strictly read-only reference: a term keyed
two ways is there to be *seen*, never harmonized.

Why a window and not a resolved set of open headings: the folio keying it is a
prediction, and the fold that marks entries `open` inherits every error upstream. A wrong
mark beside visible neighbours can be corrected off the page. Marks inform; they do not
decide.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from lxml import etree

from .ns import TEI_NS

# Folios either side of the target included in the window. Wide enough that a
# folio off by one or two still lands inside its true neighbourhood.
WINDOW = 4

# Scans either side of the target searched for already-transcribed foreign terms. In
# *scan* order, since the folio may not be known for either page.
NEARBY = 5


def _tei_facts(tei_path: Path) -> dict | None:
    """The folio, milestone ids and open-after mark of one TEI page file.

    None if the file is absent, does not parse, or has no <pb>: not transcribed, which is
    distinct from transcribed as unpaginated.
    """
    if not tei_path.exists():
        return None
    try:
        tree = etree.parse(str(tei_path))
    except (etree.XMLSyntaxError, OSError):
        return None
    pb = tree.find(f".//{{{TEI_NS}}}pb")
    if pb is None:
        return None
    n = pb.get("n")
    # The gap *after* this page, read off the page's own last top-level element.
    # Two spellings, because TEI's att.fragmentable covers <p> and <quote> but not
    # <list>/<table>: an element left open carries @part of I or M, or, where it is not
    # fragmentable, @next (1-100 ends in a run-on list).
    from .seam import flow_elements, part_bearer
    # The last *flow* element: a page's footnotes stand after its last paragraph.
    # Its seam is on its last `<p>` where it is a quotation (`seam.part_bearer`).
    els = flow_elements(tree.getroot())
    last = els[-1] if els else None
    bearer = part_bearer(last, "last")
    open_after = last is not None and (
        (bearer is not None and bearer.get("part") in ("I", "M"))
        or last.get("next") is not None)
    return {
        "folio": int(n) if n is not None and n.isdigit() else None,
        "folio_raw": n,
        "marked_open": open_after,
        "milestones": [ms.get("n") for ms in tree.iter(f"{{{TEI_NS}}}milestone")
                       if ms.get("n")],
    }


def _apply_milestones(open_h: dict[int, str], ids: list[str],
                      levels: dict[str, int]) -> dict[int, str]:
    """Fold a page's milestones into the believed-open heading set.

    A heading at level L closes everything deeper than L. Ids absent from the
    ToC are ignored here — the validator is what rejects them.
    """
    out = dict(open_h)
    for mid in ids:
        lvl = levels.get(mid)
        if lvl is None:
            continue
        out[lvl] = mid
        for deeper in [k for k in out if k > lvl]:
            del out[deeper]
    return out


def toc_window(toc: list[dict], folio: int | None, open_ids: list[str],
               span: int = WINDOW) -> list[dict]:
    """ToC entries surrounding `folio`, each marked rather than filtered.

    Membership is the union of two weak signals, neither trusted alone:
      - entries whose page_start falls within `span` folios of the target
      - entries the milestone fold believes open here (`open_ids`)

    A believed-open entry far from the window still appears: that distance is the
    discrepancy worth seeing. Marks:
      open        the fold believes this heading is open at this page
      starts_here page_start equals the target folio exactly
      distance    page_start - folio, or None when the folio is unknown
    """
    open_set = set(open_ids)
    out = []
    for e in toc:
        ps = _arabic(e.get("page_start"))
        near = folio is not None and ps is not None and abs(ps - folio) <= span
        if not (near or e.get("id") in open_set):
            continue
        out.append({
            "id": e.get("id"),
            "level": e.get("level"),
            "title": e.get("title"),
            "page_start": e.get("page_start"),
            "open": e.get("id") in open_set,
            "starts_here": folio is not None and ps == folio,
            "distance": (ps - folio) if (folio is not None and ps is not None) else None,
        })
    return sorted(out, key=lambda e: (_arabic(e["page_start"]) if _arabic(e["page_start"])
                                      is not None else 10**9, e["level"] or 0))


def _arabic(v) -> int | None:
    """A ToC `page_start` as an arabic folio, or None where it is not one.

    Front matter is roman (the 1900 *Materials* opens its Введеніе at `"I"`), has no
    distance from an arabic folio, and never contains one: None keeps it out of every
    comparison.
    """
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def build_ledger(root: Path = Path(".")) -> dict[str, dict]:
    """Fold every page in `tei/` into a per-ref seam record.

    Refs are folded in (part, scan index) order; the fold restarts at each part
    boundary, since heading state does not carry across a physical volume.
    """
    from .layout import stem_for
    from .paths import all_scans
    from .refs import parse_ref

    toc = load_toc(root)
    levels = {e["id"]: e.get("level", 0) for e in toc if e.get("id")}

    ledger: dict[str, dict] = {}
    open_h: dict[int, str] = {}
    prev_part = None

    for ref in all_scans(root):
        part, _ = parse_ref(ref)
        if part != prev_part:
            open_h = {}
            prev_part = part
        facts = _tei_facts(root / "tei" / f"{stem_for(ref, root)}.xml")
        entry = [open_h[k] for k in sorted(open_h)]
        if facts is not None:
            open_h = _apply_milestones(open_h, facts["milestones"], levels)
        ledger[ref] = {
            "folio": facts["folio"] if facts else None,
            "transcribed": facts is not None,
            "open_in": entry,
            "open_out": [open_h[k] for k in sorted(open_h)],
            "marked_open": bool(facts and facts["marked_open"]),
        }

    # Three states. *Absence* of a mark is equally "a clean break" and "nobody has looked",
    # so it must not read "closed" until somebody could have looked. A seam takes a
    # witness off each page, and `harness ruling answer page_join` refuses without both, so until both
    # pages exist the answer is "unknown". Once they do, "closed" also covers a gap the
    # witnesses leave unsettled and no ruling answers, which `ruling open --kind page_join` lists.
    for ref, row in ledger.items():
        nxt = _next_scan(ref, ledger)
        adjudicable = row["transcribed"] and nxt and ledger[nxt]["transcribed"]
        row["boundary"] = (
            "open" if row["marked_open"]
            else "closed" if adjudicable
            else "unknown")
        del row["marked_open"]
    return ledger


def _next_scan(ref: str, ledger: dict) -> str | None:
    """The following scan in the same part. Gaps never cross a part boundary."""
    from .refs import parse_ref
    part, idx = parse_ref(ref)
    nxt = f"{part}-{idx + 1:03d}"
    return nxt if nxt in ledger else None


def ledger_rows(root: Path = Path("."), part: int | None = None) -> list[dict]:
    """`build_ledger` flattened to uniform records, `ref` promoted to a field.

    The tabular encoder (see emit.py) collapses only records with identical key sets and
    no list-valued cell, so sequences of strings are joined.
    """
    from .refs import parse_ref

    rows = []
    for ref, v in build_ledger(root).items():
        if part is not None and parse_ref(ref)[0] != part:
            continue
        rows.append({
            "ref": ref,
            "folio": v["folio"],
            "transcribed": v["transcribed"],
            "open_in": "/".join(v["open_in"]),
            "open_out": "/".join(v["open_out"]),
            "boundary": v["boundary"],
        })
    return rows


def foreign_terms_nearby(ref: str, root: Path = Path("."),
                         span: int = NEARBY) -> list[dict]:
    """Foreign spans on the pages physically around `ref`.

    Recomputed from `tei/` on every call. Scope is the same part and `span` scans either
    side in `all_scans` order.

    An error-checking aid: it shows a term keyed two ways on neighbouring pages and never
    licenses harmonizing one to the other. Tier-1 content is reproduced from *this*
    page's `gt/ocr/`, and validate.py re-derives every `#gt` span from it.
    """
    from .layout import stem_for
    from .paths import all_scans
    from .refs import parse_ref

    part, _ = parse_ref(ref)
    refs = [r for r in all_scans(root) if parse_ref(r)[0] == part]
    if ref not in refs:
        return []
    i = refs.index(ref)
    neighbours = refs[max(0, i - span):i] + refs[i + 1:i + 1 + span]

    seen, out = set(), []
    for nref in neighbours:
        p = root / "tei" / f"{stem_for(nref, root)}.xml"
        if not p.exists():
            continue
        try:
            tree = etree.parse(str(p))
        except (etree.XMLSyntaxError, OSError):
            continue
        # <term> as well as <foreign>: a gloss list's headwords are Tier-1 too (1-100).
        from .ids import page_glossary
        glosses = {g["term"]: (g["gloss"], g["scope"]) for g in
                   page_glossary(tree.getroot(), nref, root)["pairs"]}
        for el in list(tree.iter(f"{{{TEI_NS}}}foreign")) + \
                  list(tree.iter(f"{{{TEI_NS}}}term")):
            term = " ".join("".join(el.itertext()).split())
            lang = el.get("{http://www.w3.org/XML/1998/namespace}lang") or ""
            # Dedup on the normalized form, emit the term verbatim: two spellings that
            # differ only by normal form look identical on screen.
            key = (unicodedata.normalize("NFD", term), lang)
            if not term or key in seen:
                continue
            seen.add(key)
            # The gloss where the page linked one, plus the frame the gloss list supplies
            # for all its entries ("white mixed with brown" does not say what is). As
            # unlicensed to copy from as the term. This record drops whether either was
            # supplied; `harness lexicon glosses` is the export that keeps it.
            gloss, scope = glosses.get(term, ("", ""))
            out.append({"term": term, "lang": lang, "gloss": gloss,
                        "scope": scope, "ref": nref})
    return out


def entry_state(ref: str, root: Path = Path(".")) -> dict:
    """What page `ref` needs to know about everything before it.

    `expected_folio` is a *prediction*, never an instruction: one past the last numbered
    predecessor's folio, and None wherever the chain of transcribed pages breaks (an
    untranscribed predecessor, or the first scan of a part). None means "read it off the
    image and don't guess".

    Never build this on `build_ledger`, which walks the whole corpus: `tei validate
    --all` calls this per page. It looks at nothing past `ref` and at no other part.
    """
    from .layout import stem_for
    from .paths import all_scans
    from .refs import parse_ref

    part, _ = parse_ref(ref)
    refs = [r for r in all_scans(root) if parse_ref(r)[0] == part]
    if ref not in refs:
        raise KeyError(f"{ref} has no scan under {root}")

    i = refs.index(ref)
    prior_ref = refs[i - 1] if i > 0 else None

    # Memoized for this call only, since the backward walk and the forward fold overlap.
    seen: dict[str, dict | None] = {}

    def facts(r: str) -> dict | None:
        if r not in seen:
            seen[r] = _tei_facts(root / "tei" / f"{stem_for(r, root)}.xml")
        return seen[r]

    expected = None
    prior_folio = None
    basis_ref = None
    basis_folio = None
    if prior_ref is not None and facts(prior_ref) is not None:
        prior_folio = facts(prior_ref)["folio"]
        # Walk back over unpaginated pages to the last numbered one. A plate does not
        # advance the printed count, hence +1 from the last numbered page, not +1 per
        # scan. **Stop at the first untranscribed page**: past that nothing is known.
        j = i - 1
        while j >= 0 and (f := facts(refs[j])) is not None:
            if f["folio"] is not None:
                expected = f["folio"] + 1
                basis_ref = refs[j]
                basis_folio = f["folio"]
                break
            j -= 1

    # The state *entering* the page, so its own milestones are not applied. An
    # untranscribed page passes the state through unchanged, as in `build_ledger`, and
    # the two folds must agree.
    levels = {e["id"]: e.get("level", 0) for e in load_toc(root) if e.get("id")}
    open_h: dict[int, str] = {}
    for r in refs[:i]:
        f = facts(r)
        if f is not None:
            open_h = _apply_milestones(open_h, f["milestones"], levels)

    return {
        "prior_ref": prior_ref,
        "prior_folio": prior_folio,
        # The last *numbered* page the prediction rests on — not necessarily the
        # immediate predecessor, if plates intervene.
        "basis_ref": basis_ref,
        "basis_folio": basis_folio,
        "expected_folio": expected,
        "believed_open": [open_h[k] for k in sorted(open_h)],
        # Whether the gap before this page is open is `context`'s `prev_tail`, not here.
    }


def toc_title_resp(root: Path = Path(".")) -> str | None:
    """The rank `toc.json` declares for its `title`s (`source.resp.title`), or None.

    None is the editor's apparatus (*The Chukchee*'s bare list). The 1900 *Materials*
    declares `#llm`: a model read its Contents, so a title there is no substitute for the
    heading a human keyed.
    """
    p = root / "edition/toc.json"
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        return None
    return ((doc.get("source") or {}).get("resp") or {}).get("title")


def load_toc(root: Path = Path(".")) -> list[dict]:
    """The ToC entries, from either of the file's two top-level shapes: a bare list
    (which has nowhere to put provenance), or `{"source": …, "entries": […]}`."""
    p = root / "edition/toc.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text(encoding="utf-8"))
    return doc if isinstance(doc, list) else doc.get("entries", [])


#: A word is a run of ASCII letters and digits **or Cyrillic letters** (the 1900
#: *Materials*' titles). Every other codepoint separates: the inventory's marks, modifier
#: letters, combining accents. Never `[^\W_]+`, which makes the stress mark `ˊ` (U+02CA, a
#: modifier *letter*) part of a word, so that `Pehiˊttin` misses its ToC's `Pehi'ttin`.
_WORD_RE = re.compile(r"[a-z0-9Ѐ-ԯ]+")


def _norm_words(s: str) -> set[str]:
    """Word set for mechanical title matching, independent of normal form.

    NFD first (the corpus form, keying spec section 1; never NFKC, which would rewrite
    the inventory): a combining mark separates words, so "señor" composed would not match
    itself decomposed.

    Never strip the combining marks instead. This *checks* a heading a model claims to
    have read, and a looser match manufactures confirmation.
    """
    return set(_WORD_RE.findall(unicodedata.normalize("NFD", s).lower()))


def toc_search(toc: list[dict], query: str, folio: int | None = None,
              span: int = WINDOW) -> list[dict]:
    """ToC entries whose title mechanically matches `query`'s words.

    A check on a heading the model has already read off a page, never a source of one:
    pure word-set containment (case and punctuation folded), nothing fuzzier. A match is
    any entry whose title's words are a subset of the query's, or the reverse, since a
    page heading may carry extra furniture. With `folio`, entries within `span` of it
    sort first, but nothing is filtered out by distance: a heading matching two chapters
    is worth seeing.
    """
    q = _norm_words(query)
    if not q:
        return []
    out = []
    for e in toc:
        title = e.get("title") or ""
        t = _norm_words(title)
        if not t or not (t <= q or q <= t):
            continue
        ps = _arabic(e.get("page_start"))
        dist = (ps - folio) if (folio is not None and ps is not None) else None
        out.append({
            "id": e.get("id"), "level": e.get("level"), "title": title,
            "page_start": e.get("page_start"), "distance": dist,
        })
    near = lambda r: r["distance"] is not None and abs(r["distance"]) <= span
    out.sort(key=lambda r: (0 if near(r) else 1,
                            abs(r["distance"]) if r["distance"] is not None else 10**9))
    return out


#: What each ToC level is called in `<milestone unit>`. Level 0, front matter, is absent on
#: purpose: it produces no milestone.
MILESTONE_UNITS = {1: "chapter", 2: "section", 3: "subsection", 4: "subsubsection"}

#: The printed footnote markers. Superscript digits and nothing else: the generated corpus
#: has no `*`, `†`, `‡` or `§`.
NOTE_MARKERS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

#: Where a printed head stops and the prose begins. The book sets a run-in head as
#: `TITLE. — ` and a head standing alone on its line as `TITLE.`. The period is optional
#: and the dash may be either length, because the recognizer reads both.
#:
#: **The line end is one of the marks, so the caller must not have joined the lines.**
#: `1-096` prints `IV. — REINDEER-BREEDING.` on its own line and `GROUPS OF
#: REINDEER-BREEDERS. — The domestication …` on the next, set off by the break alone.
#:
#: Group 1, the punctuation, belongs to the head as printed; the dash is the separator and
#: stays out. It is a run because `1-213` prints `“GENUINE HOUSE.” — `.
#:
#: Group 2 is a footnote marker (`3-146`'s `… WITH THE RUSSIANS.¹`). It belongs to neither
#: head nor gap: the note anchors on it, so `printed_head` stops short of it, or
#: `_mark_notes` would have no site to find.
_SET_OFF = re.compile(rf"([.,;:”’\"')\]]*)([{NOTE_MARKERS}]*)"
                      r"[^\S\n]*(?:[—–][ \t\n]+|\n|$)")

#: A period and a space: the weaker mark, which ends every sentence in the book.
#: `2-129` prints `CEREMONIALS OF ASIATIC ESKIMO. Ceremonial of Kaˊcak. — Among`, a
#: section head running straight into its first subsection's. It sets a head off
#: only where another head follows it, and `_next_head` is what asks.
_RUN_ON = re.compile(r"(\.)()[ \t]+")

#: `_WORD_RE` asked of text that has not been lowercased, so offsets into the page's
#: own string stay usable and the head can be quoted back as the page prints it.
_WORD_I = re.compile(_WORD_RE.pattern, re.IGNORECASE)


def toc_starts(toc: list[dict], folio: int | None) -> list[dict]:
    """The ToC entries whose printed `page_start` is this folio, shallowest first.

    **`folio` must be a printed folio read off the page**, never `expected_folio`, which
    inherits every error upstream of it. An unknown folio returns nothing.

    Shallowest first because a chapter's own head precedes its first section's on
    the page that carries both, and `printed_head` consumes them in order.
    """
    if folio is None:
        return []
    return sorted((e for e in toc
                   if e.get("page_start") == folio
                   and (e.get("level") or 0) in MILESTONE_UNITS),
                  key=lambda e: (e.get("level") or 0, e.get("id") or ""))


def toc_containing(toc: list[dict], folio: int | None) -> list[str]:
    """The ToC ids open at a printed folio, shallowest first. `[]` for None.

    **This witness is the printed Contents and nothing else.** `page_start` is monotonic
    down the list, so this folds the entries that start at or before the folio, as
    `_apply_milestones` folds the headings a page prints.

    Not to be confused with `entry_state`'s `believed_open`, which folds the TEI's
    `<milestone>`s and says what the corpus witnesses. This is a navigation aid (what to
    open in a contents panel) and asserts nothing about any page. Nothing may write it to
    a store. An unknown folio returns nothing, never a nearest chapter.

    Level 0 is folded as level 1: left at its own level, the front matter's Alphabet
    would stay open under every chapter that follows it.
    """
    if folio is None:
        return []
    open_h: dict[int, str] = {}
    for e in toc:
        ps = _arabic(e.get("page_start"))
        if ps is None or ps > folio or not e.get("id"):
            continue
        lvl = max(e.get("level") or 0, 1)
        open_h[lvl] = e["id"]
        for deeper in [k for k in open_h if k > lvl]:
            del open_h[deeper]
    return [open_h[k] for k in sorted(open_h)]


def printed_head(text: str, entry: dict,
                 mark: re.Pattern = _SET_OFF) -> tuple[str, int] | None:
    """The head `text` prints for `entry` at its very front, and where it ends.

    Returns `(head, end)`: the printed head, and the offset past the mark that sets it
    off, or before a footnote marker there (`_SET_OFF`). `None` when this block does not
    open with this entry's title.

    **Anchored at the front, and set off by the printer's own mark.** Unanchored, a title
    would match its own mention in running prose; unmarked, the entry `The Sun` would
    match a sentence that begins "The Sun goes down every evening".

    The entry's own printed `number` may lead the title (`I. — NAMES AND HABITAT.`), so
    that reading is tried first.

    Matching is word-sequence equality, stricter than `toc_search`'s containment: this
    *finds* the heading with no witness but itself.
    """
    want = _WORD_RE.findall(unicodedata.normalize("NFD", entry.get("title") or "").lower())
    if not want:
        return None
    num = _WORD_RE.findall(unicodedata.normalize("NFD", entry.get("number") or "").lower())
    # Offsets are taken and sliced in NFD, the corpus's own form.
    nfd = unicodedata.normalize("NFD", text)
    words = [(m.group().lower(), m.end()) for m in _WORD_I.finditer(nfd)]
    for lead in ([num + want] if num else []) + [want]:
        if [w for w, _ in words[:len(lead)]] != lead:
            continue
        at = words[len(lead) - 1][1]
        found = mark.match(nfd, at)
        if found is None:
            continue
        return (nfd[:at + len(found.group(1))],
                found.start(2) if found.group(2) else found.end())
    return None


def _next_head(text: str, entries: list[dict]) -> tuple[dict, tuple[str, int]] | None:
    """The entry `text` opens with, and its `printed_head`.

    A head set off by the printer's own mark is taken at once. One set off only
    by a period (`_RUN_ON`) is taken **only if another of `entries` follows it**,
    and that one must in turn end in a mark or lead to one that does, so the entry `Wars`
    does not swallow a sentence that begins "Wars. They were frequent."
    """
    for e in entries:
        hit = printed_head(text, e)
        if hit is not None:
            return e, hit
    for e in entries:
        hit = printed_head(text, e, _RUN_ON)
        if hit is not None and _next_head(text[hit[1]:], [x for x in entries if x is not e]):
            return e, hit
    return None


def heads_on(text: str,
             entries: list[dict]) -> tuple[list[tuple[dict, str, int, int]], str]:
    """Walk the heads one block prints, front to back, against `entries`.

    Returns the matches and **what is left of the block after them**. A block with nothing
    left is only a heading, the one case where the ToC resolves `MainZone-Other`'s
    catch-all outright.

    One block can print several heads (`1-096`: a chapter's and its first section's).
    Each match consumes its head and the walk resumes after it, so every match is at the
    front of what is left, never loose in the prose.

    An entry matches at most once. Each match is `(entry, head, start, stop)`, the
    offsets into `text` (its NFD), so a caller marks the head where it stands and never
    searches for it again.
    """
    out, rest, left = [], unicodedata.normalize("NFD", text), list(entries)
    base = 0
    while True:
        found = _next_head(rest, left)
        if found is None:
            return out, rest
        e, (head, end) = found
        out.append((e, head, base, base + len(head)))
        left.remove(e)
        rest = rest[end:]
        base += end
