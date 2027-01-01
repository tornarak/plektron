"""The one text of a book: every word once, built from the checked lines.

`docs/text.md` is the design. The keyed lines (`gt/ocr/`, `gt/fig/`) say what is
printed where; this says what the text reads, and nothing after it joins, corrects or
rereads a line. The steps, in order: load the lines, set aside what is not the text,
group the lines into blocks, cut the blocks into words, join the broken words, apply the
corrections.

A page is `{page, rank, blocks, furniture, turns, refused}`. A block is `{kind, label,
runs_on, words}`; `runs_on` says it goes on in the next page's. A word is:

    text    what it reads, punctuation and all: joined, and corrected
    at      where it is printed: `[line id, offset, the characters there]`, one per piece
    join    why a broken word reads as it does (`detectors.resolve_break_hyphens`' verdict)
    sic     what the print has, where an erratum corrected it
    moved   true on the words of two lines the print sets the wrong way round
    gloss   true on the words printed under a native row as its gloss (`glossed`)

**A word a page turn cuts belongs to the page it starts on**, its later piece carrying
that page's ref as a fourth member; the page it ends on says so in `turns`.

**`unaccounted` does not trust any of this.** It puts the pieces back and compares them
with the line, so a builder that loses, doubles or moves a character fails there.
"""
from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from copy import copy
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Any

from . import keying, look, rulings, rulings_db
from .columns import LEFT, RIGHT, places
from .detectors import (
    _BREAK_HYPHEN,
    _BREAK_RANGE,
    _ENDS_LETTER,
    _LEADS_HYPHEN,
    EDGE_PUNCT,
    _base_lexicon,
    _fold,
    bears_inventory,
    resolve_break_hyphens,
    tier2,
    written_names,
)
from .generate import (
    NOTES_ZONE,
    OTHER_ZONE,
    PROSE,
    RUNS_ON,
    _assign,
    _bands,
    _split_notes,
    flow_starts,
    margin_numbers,
    note_n,
    seam_verdict,
)
from .glossed import native_rows
from .kept import gathered
from .layout import hyphen_leads, interlinear, stem_for, two_columns
from .lines import page_lines
from .readings import text_refs, text_source, zone_source
from .refs import APPARATUS_ZONES, DISCARD_ZONES, norm_ref
from .while_held import WhileHeld
from .zones_config import generate_rules

FLOW = ("prose", "quote", "other")


def _word(line: str, at: int, chars: str) -> dict:
    return {"text": chars, "at": [[line, at, chars]]}


def _last(words: list[dict], side: str | None = None) -> dict | None:
    """The last word of a run, not counting what is printed under a word as its gloss; with
    `side`, of that column's."""
    return next((w for w in reversed(words) if not w.get("gloss")
                 and (side is None or w.get("side") == side)), None)


def _tokens(line: str, text: str, at: int = 0) -> list[dict]:
    return [_word(line, at + m.start(), m.group()) for m in re.finditer(r"\S+", text)]


class Book:
    """A text's stores, read once, and its pages as they are asked for."""

    #: What `_stamps` said its pages are cut from when `book` built it; "" where nothing did.
    cut_from = ""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.lead = hyphen_leads(self.root)
        self.joins = rulings.hyphen_joins(self.root)
        self.ruled = rulings.hyphens(self.root)
        self.seams = rulings.seams(self.root)
        self.attribution = generate_rules(self.root)["attribution"]
        self.runovers = rulings.note_runovers(self.root)
        self.rules = keying.rules(self.root)
        self.errata = self._errata()
        self.swaps: dict[str, list] = {}
        for key, t in rulings.transpositions(self.root).items():
            self.swaps.setdefault(key[0], []).append((key, t))
        self.lines = lru_cache(maxsize=None)(self._lines)
        self.cut = lru_cache(maxsize=None)(self._cut)
        self.turn = lru_cache(maxsize=None)(self._turn)
        self.bands = lru_cache(maxsize=None)(lambda ref: _bands(ref, self.root))
        self.gap = lru_cache(maxsize=None)(
            lambda ref: seam_verdict(ref, self.root, self)[0])
        self._made = frozenset(self.__dict__)

    @property
    def languages(self) -> dict[str, tuple[str, str]]:
        """`rulings.languages` as it stands now: a book outlives a ruling on a language,
        which cuts no word."""
        return _languages(self.root, rulings_db.digest(self.root, "language"))

    @property
    def languages_here(self) -> dict[tuple[str, str], tuple[str, str]]:
        return _languages_here(self.root, rulings_db.digest(self.root, "language_here"))

    def _errata(self) -> dict[str, list]:
        out: dict[str, list] = {}
        for key, e in rulings.errata(self.root).items():
            out.setdefault(key[0], []).append((key, e))
        return out

    #: What is worked out later from the pages as they are cut, and from nothing after.
    _CUT = frozenset({"_made", "opens", "flow", "refs", "_splits", "_having", "_before",
                      "census", "stem"})

    def recorrected(self) -> Book:
        """The same book under the misprints as they are now ruled and the names entries now
        have: what was cut into words stays cut, since a correction is made on the words
        (`_correct`) and a name only closes a hyphen (`_decide`). Whatever else was worked out
        of it, here or by another module, is worked out again."""
        new = copy(self)
        new.__dict__ = {k: v for k, v in self.__dict__.items() if k in self._made | self._CUT}
        new.errata = new._errata()
        return new

    @cached_property
    def opens(self) -> dict[str, dict]:
        """How each page's first line sits, as measured (`data/opens.json`)."""
        from .zones import load_opens
        return load_opens(self.root).get("pages", {})

    @cached_property
    def flow(self) -> frozenset[tuple[str, str]]:
        return flow_starts(rulings.blocks(self.root), rulings.patches(self.root))

    @cached_property
    def refs(self) -> list[str]:
        """The pages that have a text: lines and zones both, and no leaf ruled out."""
        from .zones import is_exempt
        return [r for r in text_refs(self.root)
                if not is_exempt(r, self.root, self._splits) and self._zoned(r)]

    @cached_property
    def _splits(self) -> dict[str, str]:
        from .zones import load_splits
        return load_splits(self.root)

    def _zoned(self, ref: str) -> bool:
        return (self.root / zone_source(ref, self.root)[0]
                / f"{stem_for(ref, self.root)}.xml").exists()

    def next(self, ref: str) -> str | None:
        """The page the text goes on to, past any leaf that is not text. `None` at a
        part's end, and before a page nobody has read."""
        from .refs import parse_ref
        from .zones import is_exempt
        part, i = parse_ref(ref)
        while True:
            i += 1
            nxt = f"{part}-{i:03d}"
            if not is_exempt(nxt, self.root, self._splits):
                return nxt if nxt in self._having else None

    def before(self, ref: str) -> str | None:
        """The page the text comes on from."""
        return self._before.get(ref)

    @cached_property
    def _having(self) -> frozenset[str]:
        return frozenset(self.refs)

    # ------------------------------------------------------- 1-4: lines to words

    def _lines(self, ref: str) -> list[dict]:
        return page_lines(text_source(ref, self.root)[0], self.root, ref=ref)

    def _cut(self, ref: str) -> dict:
        """The page's blocks with its broken words found and nothing decided: a word's
        `cuts` are the offsets of the hyphens a line end put in it."""
        recs = self.lines(ref)
        margins = margin_numbers(recs, self.root, ref)
        bands = self.bands(ref)
        blocks: list[dict] = []
        furniture: list[dict] = []
        notes: list[tuple[dict, str, int]] = []
        prose: dict | None = None        # the paragraph a `Continued` band goes on with

        def aside(rec: dict, kind: str, chars: str, at: int) -> None:
            furniture.append({"kind": kind, "at": [rec["line_id"], at, chars]})

        def rows(bucket: list[dict]) -> list[tuple[dict, str, int]]:
            """The bucket's lines as `(record, text, where that text starts)`."""
            out = []
            for r in bucket:
                text = r.get("text") or ""
                if r.get("in_figdesc"):
                    # A human's reading of the caption stands in `gt/fig/`.
                    aside(r, "caption", text, 0)
                    continue
                at = 0
                if r["index"] in margins:
                    n, left = margins[r["index"]]
                    # A lone number's line gives up all it has; a text line that took
                    # its number from one beside it gives up nothing.
                    if left != text:
                        at = text.rindex(left) if left else 0
                        where = text.index(n) if at or not left else text.rindex(n)
                        aside(r, "margin number", n, where)
                        text = left
                if text.strip():
                    out.append((r, text, at))
            return out

        # In a text glossed word by word, a native row goes on in the next native one, and
        # one set beside its translation in its own column.
        native = native_rows(self.root, ref)
        at_side = places(recs, ref, self.root) if two_columns(self.root, ref) else {}

        def words(rs) -> list[list[dict]]:
            out = [_tokens(r["line_id"], t, at) for r, t, at in rs]
            if native & {r["line_id"] for r, *_ in rs}:
                for (r, *_), row in zip(rs, out, strict=True):
                    for w in row if r["line_id"] not in native else ():
                        w["gloss"] = True
            for (r, *_), row in zip(rs, out, strict=True):
                if p := at_side.get(r["line_id"]):
                    for w in row:
                        w["side"] = p.side
                        if not p.pair and not p.opens:
                            w["goes_on"] = True
            return out

        buckets = _assign(recs, bands)
        for band, bucket in zip([*bands, None], buckets, strict=True):
            label = band["label"] if band else ""
            if label in APPARATUS_ZONES:
                for r in bucket:
                    if (r.get("text") or "").strip():
                        aside(r, label, r["text"], 0)
                continue
            if label in DISCARD_ZONES:
                blocks.append({"kind": "untranscribed", "label": label, "runs_on": False,
                               "lines": len(bucket), "words": []})
                prose = None
                continue
            rs = rows(bucket)
            if not rs:
                continue
            if label == NOTES_ZONE:
                notes += rs
                continue
            if label == "MainZone-Continued" and prose is not None:
                prose["rows"] += words(rs)
                continue
            kind = {"p": "prose", "quote": "quote"}.get(
                PROSE.get(label, ""), "other" if label == OTHER_ZONE else "outside")
            blocks.append({"kind": kind, "label": label, "runs_on": False,
                           "rows": words(rs)})
            prose = blocks[-1] if kind == "prose" else None
        blocks += self._notes(ref, notes)
        for b in blocks:
            if "rows" in b:
                b["words"] = self._joined(b.pop("rows"))
        blocks += self._captions(ref)
        return {"blocks": blocks, "furniture": furniture}

    def _notes(self, ref: str, rs: list[tuple[dict, str, int]]) -> list[dict]:
        """The page's notes, one block each, cut where the printer's numbers cut them.
        `continues` marks foot-text ruled to run over from the page before."""
        if not rs:
            return []
        paren = self.rules.on("footnote_paren_opener")
        out, pos = [], {}
        for marker, part in _split_notes([(k, t) for k, (_, t, _) in enumerate(rs)], paren):
            rows = []
            for k, piece in part:
                r, text, at = rs[k]
                i = text.index(piece, pos.get(k, 0))
                pos[k] = i + len(piece)
                rows.append(_tokens(r["line_id"], piece, at + i))
            out.append({"kind": "note", "label": NOTES_ZONE, "runs_on": False,
                        "n": note_n(marker),
                        "rows": rows})
            if not marker and (ref, rs[part[0][0]][0]["line_id"]) in self.runovers:
                out[-1]["continues"] = True
        return out

    def _captions(self, ref: str) -> list[dict]:
        """The captions `gt/fig/` holds, a block each. Its lines are its own."""
        from .figures import readings_for
        out = []
        for suffix, rec in sorted(readings_for(ref, self.root).items()):
            rows = [_tokens(f"fig:{suffix}:{k}", t) for k, t in enumerate(rec["lines"])]
            out.append({"kind": "caption", "label": "GraphicZone-FigDesc", "runs_on": False,
                        "zone": suffix, "rank": rec.get("resp", "#gt"),
                        "numbers": rec.get("numbers", []),
                        "words": self._joined(rows)})
        return out

    # ------------------------------------------------------------ 5: broken words

    def _join(self, a: dict, b: dict) -> bool:
        """Is `b`, the first word of the next line, the rest of `a`? If so `a` takes it."""
        stem, rest = a["text"], b["text"]
        if _BREAK_HYPHEN.search(stem):
            # Under `lead` a hyphen printed at both ends is one hyphen.
            twice = self.lead and _LEADS_HYPHEN.match(rest) is not None
            a.setdefault("cuts", []).append(len(stem) - 1)
            rest = rest[1:] if twice else rest
        elif _BREAK_RANGE.search(stem) and rest[:1].isdigit():
            a["join"] = "range"                     # the hyphen is the range's own
        elif not _ENDS_LETTER.search(stem):
            return False
        elif self.lead and _LEADS_HYPHEN.match(rest):
            a["join"] = "leads"
        else:
            glue = next((g for g in ("", "-") if _fold(stem + g + rest) in self.joins), None)
            if glue is None:
                return False
            a["join"], stem = "ruled-join", stem + glue
        a["text"] = stem + rest
        a["at"] += b["at"]
        return True

    def _joined(self, rows: list[list[dict]]) -> list[dict]:
        """One block's words, those a line end broke made one. A row of gloss (`gloss` on its
        words) is passed over: what it stands between is one line of the text."""
        out: list[dict] = []
        for row in rows:
            row = [dict(w, at=list(w["at"])) for w in row]
            if row and not row[0].get("gloss") and (end := _last(out)) \
                    and end.get("side") == row[0].get("side") and self._join(end, row[0]):
                row = row[1:]
            out += row
        return out

    def _flow(self, blocks: list[dict]) -> list[dict]:
        """The blocks the text runs on through at a page turn. Not a tale's attribution
        under the untranscribed stream (`Записано отъ …`): it belongs to the tale's end,
        and the page sets it there (`generate.build`'s `held`)."""
        out, before = [], None
        for b in blocks:
            if b["kind"] in FLOW and b["words"] and not (
                    self.attribution and before == "untranscribed" and b["kind"] == "other"
                    and re.match(self.attribution, " ".join(w["text"] for w in b["words"]))):
                out.append(b)
            before = b["kind"]
        return out

    def ends(self, ref: str) -> tuple[dict | None, dict | None]:
        """The first and last blocks of the page's running text, as printed: a word the
        page turn cuts is whole at the foot of the first page."""
        blocks = self._flow(self._printed(ref)[0])
        return (blocks[0], blocks[-1]) if blocks else (None, None)

    def _turn(self, ref: str) -> tuple[tuple[dict, dict], ...]:
        """The words broken between `ref` and the next page, each as `(its first part, its
        rest)`, where the text runs on and a word is broken: one at most, and of two columns
        one in each."""
        nxt = self.next(ref)
        if nxt is None or self.gap(nxt) == "fresh":
            return ()
        ends, opens = self._flow(self.cut(ref)["blocks"]), self._flow(self.cut(nxt)["blocks"])
        if not ends or not opens:
            return ()
        if ends[-1]["words"][0].get("side") and opens[0]["words"][0].get("side"):
            return tuple(t for side in (LEFT, RIGHT) if (t := self._turned(
                _last(ends[-1]["words"], side),
                next((w for w in opens[0]["words"] if w.get("side") == side), None))))
        a, b = _last(ends[-1]["words"]), opens[0]["words"][0]
        # Where no measurement settles the gap, the print and the editor do: a hyphen at
        # the foot, and a block labelled as going on.
        if self.gap(nxt) not in RUNS_ON and not (
                _BREAK_HYPHEN.search(a["text"]) and opens[0]["label"] == "MainZone-Continued"):
            return ()
        return tuple(t for t in [self._broken(a, b)] if t)

    def _broken(self, a: dict, b: dict) -> tuple[dict, dict] | None:
        """`(a, b)` where they are one word that a line end or a page turn broke."""
        trial = dict(a, at=list(a["at"]), cuts=list(a.get("cuts", ())))
        return (a, b) if self._join(trial, b) else None

    def _turned(self, a: dict | None, b: dict | None) -> tuple[dict, dict] | None:
        """The same of one column, whose first line on the page says whether it goes on."""
        return self._broken(a, b) if a and b and b.get("goes_on") else None

    @cached_property
    def census(self) -> dict[str, tuple[int, frozenset[str]]]:
        """`{form: (how often, up to two pages)}` over the words no line end or page turn
        cut: how the book spells a word where nothing forced its hand. **Checked pages
        only**, and a caption is no part of it. On disk, since one hyphen in one caption asks
        it, and under the state this book was built from, which the stores may have left."""
        if not self.cut_from:
            return self._count()
        return {form: (n, frozenset(refs)) for form, (n, refs) in gathered(
            self.root, "mz/census.json", glance(self.root), "harness.text",
            "how often the book spells each word",
            lambda: {form: [n, sorted(refs)] for form, (n, refs) in self._count().items()},
            also=self.cut_from).items()}

    def _count(self) -> dict[str, tuple[int, frozenset[str]]]:
        out: dict[str, tuple[int, frozenset[str]]] = {}
        halves = {id(w) for r in self.refs for t in self.turn(r) for w in t}
        for ref in self.refs:
            if text_source(ref, self.root)[1] != "#gt":
                continue
            for b in self.cut(ref)["blocks"]:
                if b["kind"] == "caption":
                    continue
                for w in b["words"]:
                    if w.get("cuts") or id(w) in halves or not (form := _fold(w["text"])):
                        continue
                    n, refs = out.get(form, (0, frozenset()))
                    out[form] = (n + 1, refs if len(refs) > 1 else refs | {ref})
        return out

    @cached_property
    def words(self) -> set[str]:
        """The English a break may close on, with the names the entity store writes in plain
        letters. **Not `_lexicon`'s**: that resolves the store's keys, which needs this
        text. A keyed name is a native word, which no list here may close."""
        return _base_lexicon(self.root) | written_names(self.root)

    def warm(self) -> None:
        """Work out now what the pages all ask of the whole book, for a caller about to
        fork: left to first use, every process walks the book for itself."""
        _ = self.census, self.words, self._before

    @cached_property
    def everything(self) -> list[str]:
        """Every leaf's `passages`, the plates' among them: what "does the book print this
        anywhere" is asked of."""
        from .paths import all_refs
        return [unicodedata.normalize("NFD", p)
                for r in sorted({*self.refs, *all_refs(self.root, "gt/fig")})
                for p in self.passages(r)]

    def _decide(self, w: dict, ref: str) -> dict | None:
        """Settle the hyphens a line end or page turn put in the word: the verdict."""
        cuts = w.pop("cuts", None)
        if not cuts:
            return None
        asked, at = self._meant(w, ref, cuts)
        row = self._row(asked)
        ruled = {_fold(asked): self.ruled[row]} if row else None
        whole, (v,) = resolve_break_hyphens(
            asked, at, ref, self.census, self.words, rules=self.rules, ruled=ruled)
        if whole != asked:
            w["text"] = "".join(c for i, c in enumerate(w["text"]) if i not in cuts)
        w["join"] = v["verdict"]
        return v

    def _meant(self, w: dict, ref: str, cuts: list[int]) -> tuple[str, list[int]]:
        """The broken word with its misprint put right, and where its hyphens are in it:
        whether `пастой-чиво` is one word is known of `настойчиво`. The print stays."""
        text = w["text"]
        for (_, line, printed), e in self.errata.get(ref, ()):
            if line not in {p[0] for p in w.get("at", ())} or text.count(printed) != 1:
                continue
            lo = text.index(printed)
            hi, longer = lo + len(printed), len(e.corrected) - len(printed)
            if not longer or not any(lo <= c < hi for c in cuts):
                text = text[:lo] + e.corrected + text[hi:]
                cuts = [c + longer * (c >= hi) for c in cuts]
        return (text, cuts) if all(text[c:c + 1] == "-" for c in cuts) else (w["text"], cuts)

    def _row(self, token: str) -> str | None:
        """The `rulings/hyphen` row for a broken word: its own, else its stem's, so a ruling
        on `Kereˊt-kun` holds for `Kereˊt-kun’s`."""
        return next((k for k in (_fold(token), _fold(self.stem(token.strip(EDGE_PUNCT))))
                     if k in self.ruled), None)

    @cached_property
    def stem(self) -> Callable[[str], str]:
        from .marks import stemmer
        return stemmer(self.root)

    # ------------------------------------------------------------- 6: corrections

    def _native(self, token: str) -> bool:
        """Does the notation's own glyph test take this word for a native form, with no
        ruling in `rulings/language` that it is not one?"""
        form = token.strip(EDGE_PUNCT)
        # A name is ruled without its Russian ending: `Kjelmann’у` by `Kjelmann`.
        ruled = self.languages.get(form) or self.languages.get(self.stem(form))
        return (not tier2(form, self.rules) and bears_inventory(form, self.rules)
                and not (ruled and ruled[0] == rulings.NOT_FOREIGN))

    def _correct(self, ref: str, blocks: list[dict]) -> dict[tuple, str]:
        """The page's errata, on the words they correct; `{row's key: why not}`. The
        print goes to `sic`. A native word is the editor's alone to correct, whole
        (`rulings.corrects_native`) or put together (`rulings.joins_native`), unless it stays as printed and only what is beside it is
        set right (`rulings.keeps_native`)."""
        refused = {}
        for key, e in self.errata.get(ref, ()):
            _, line, printed = key
            hits = []
            for b in blocks:
                # A caption is one line to a row, whatever lines it is printed on.
                ws = ([w for w in b["words"] if w["at"] and w["at"][0][0] == line]
                      if b["kind"] != "caption" else
                      b["words"] if line == f"fig:{ref}/{b['zone']}" else [])
                text, spans = "", []
                for w in ws:
                    text += " " if text else ""
                    spans.append((len(text), len(text) + len(w["text"]), w))
                    text += w["text"]
                hits += [(b, text, spans, m.start())
                         for m in re.finditer(re.escape(printed), text)]
            if len(hits) != 1:
                refused[key] = f"{printed!r} stands {len(hits)} times on the line"
                continue
            b, text, spans, at = hits[0]
            over = [(s, t, w) for s, t, w in spans if s < at + len(printed) and t > at]
            native = [self.stem(w["text"].strip(EDGE_PUNCT)) for _, _, w in over
                      if self._native(w["text"])]
            if native and rulings.keeps_native(e, native) is None and not (
                    rulings.joins_native(e, printed) or len(over) == 1 and rulings.corrects_native(
                        e, printed, self.stem(over[0][2]["text"].strip(EDGE_PUNCT)))):
                refused[key] = (f"{printed!r} touches a native form, which only the editor "
                                "may correct, one whole word for another")
                continue
            lo, hi = over[0][0], over[-1][1]
            new = (text[lo:at] + e.corrected + text[at + len(printed):hi]).split()
            old = [w for _, _, w in over]
            by = {"by": e.rank}
            if len(new) == len(old):
                for w, t in zip(old, new, strict=True):
                    if w["text"] != t:
                        w |= {"sic": w["text"], "text": t} | by
                continue
            # The correction joins or parts words: the first takes every printed piece.
            i = next(i for i, w in enumerate(b["words"]) if w is old[0])
            b["words"][i:i + len(old)] = [
                {"text": new[0], "at": [p for w in old for p in w["at"]],
                 "sic": text[lo:hi]} | by,
                *({"text": t, "at": []} | by for t in new[1:])]
        for key, _ in self.swaps.get(ref, ()):
            _, first, second = key
            for b in blocks:
                on = [w["at"][0][0] if w["at"] else "" for w in b["words"]]
                if first in on and second in on:
                    i, j = on.index(first), on.index(second)
                    k = j + on[j:].count(second)
                    if i < j and on[i:k] == [first] * (j - i) + [second] * (k - j):
                        ws = b["words"]
                        ws[i:k] = [w | {"moved": True} for w in ws[j:k] + ws[i:j]]
                        break
            else:
                refused[key] = "the two lines are not whole and consecutive in one block"
        return refused

    # ------------------------------------------------------------------- the page

    def _printed(self, ref: str) -> tuple[list[dict], list[dict], list[dict]]:
        """`(blocks, turns, verdicts)`: the page's words joined and not yet corrected."""
        cut = self.cut(ref)
        prev = self._before.get(ref)
        gone = [t[1] for t in self.turn(prev)] if prev else []
        turns = [{"from": prev, "at": p} for w in gone for p in w["at"]]
        mine = {id(a): b for a, b in self.turn(ref)}
        nxt = self.next(ref)
        blocks, verdicts = [], []
        for b in cut["blocks"]:
            ws = []
            for w in b["words"]:
                if any(w is g for g in gone):
                    continue
                new = dict(w, at=[list(p) for p in w["at"]])
                if "cuts" in w:
                    new["cuts"] = list(w["cuts"])
                if id(w) in mine:
                    self._join(new, mine[id(w)])
                    k = len(w["at"])
                    new["at"][k:] = [[*p, nxt] for p in new["at"][k:]]
                if v := self._decide(new, ref):
                    verdicts.append(v | {"at": new["at"][0][0]})
                ws.append(new)
            blocks.append(b | {"words": ws})
        if nxt and (mine or self.gap(nxt) in RUNS_ON):
            flow = self._flow(blocks)
            if flow:
                flow[-1]["runs_on"] = True
        if nxt and any(b.get("continues") for b in self.cut(nxt)["blocks"]):
            notes = [b for b in blocks if b["kind"] == "note"]
            if notes:
                notes[-1]["runs_on"] = True
        return blocks, turns, verdicts

    def page(self, ref: str) -> dict:
        """The page's text."""
        ref = norm_ref(ref)
        blocks, turns, _ = self._printed(ref)
        refused = self._correct(ref, blocks)
        return {"page": ref, "rank": text_source(ref, self.root)[1], "blocks": blocks,
                "furniture": self.cut(ref)["furniture"], "turns": turns,
                "refused": [{"line": k[1], "what": k[2], "why": v}
                            for k, v in refused.items()]}

    def rows(self, ref: str) -> tuple[list[tuple[dict | None, list[tuple[int, str]]]],
                                      list[dict]]:
        """The page as `generate.page_blocks` gives it: `(band, [(line index, text)])`
        per band, then the lines in no zone, and the hyphen verdicts by `line`.

        **As printed**: the page sets an erratum's two readings itself. A word stands on
        the line it starts on."""
        ref = norm_ref(ref)
        recs, bands = self.lines(ref), self.bands(ref)
        blocks, _, verdicts = self._printed(ref)
        index = {r["line_id"]: r["index"] for r in recs}
        text: dict[int, str] = {}
        ends: dict[int, int] = {}
        for b in blocks:
            if b["kind"] == "caption":
                continue
            for w in b["words"]:
                line, at, chars = w["at"][0][:3]
                i = index[line]
                gap = " " if i in text and at > ends[i] else ""
                text[i] = text.get(i, "") + gap + w["text"]
                ends[i] = at + len(chars)
        for r in recs:
            if r["zone"] in APPARATUS_ZONES and (r.get("text") or "").strip():
                text.setdefault(r["index"], r["text"])
        out = []
        for band, bucket in zip([*bands, None], _assign(recs, bands), strict=True):
            empties = band is not None and band["label"] in DISCARD_ZONES
            out.append((band, [(r["index"], text.get(r["index"], "")) for r in bucket
                               if not r.get("in_figdesc")
                               and (r["index"] in text or empties)]))
        return out, [{k: x for k, x in v.items() if k != "at"} | {"line": index[v["at"]]}
                     for v in verdicts if v["at"] in index]

    def reached(self, ref: str) -> set[str]:
        """The `rulings/hyphen` rows that decided a word of this page, as the table keys
        them. A row reaches the page its word starts on."""
        out = set()
        for b in self.cut(ref)["blocks"]:
            for w in b["words"]:
                if w.get("join") == "ruled-join":
                    out |= {k for k in self.joins if k in _fold(w["text"])}
        _, _, verdicts = self._printed(ref)
        return out | {self._row(v["token"]) for v in verdicts
                      if v["verdict"].startswith("ruled-")}

    def captions(self, ref: str) -> dict[str, dict]:
        """`{zone suffix: its caption block}`, broken words settled and misprints corrected;
        `text` the words in a row, `printed` the same as the print has them. For any leaf
        `gt/fig/` holds one on, a plate among them, which has no page of the text."""
        ref = norm_ref(ref)
        blocks = self._captions(ref)
        for b in blocks:
            for w in b["words"]:
                self._decide(w, ref)
            b["printed"] = " ".join(w["text"] for w in b["words"])
        self._correct(ref, blocks)
        return {b["zone"]: b | {"text": " ".join(w["text"] for w in b["words"])}
                for b in blocks}

    def passages(self, ref: str) -> list[str]:
        """The leaf's checked words, corrected and whole, a string for each block and
        caption: what a word list or a count reads. A plate has its captions alone."""
        ref = norm_ref(ref)
        checked = text_source(ref, self.root)
        out = []
        if checked[1] == "#gt" and checked[0].exists():
            out = [" ".join(w["text"] for w in b["words"]) for b in self.page(ref)["blocks"]
                   if b["kind"] != "caption" and b["words"]]
        return out + [c["text"] for c in self.captions(ref).values() if c["rank"] == "#gt"]

    def streams(self) -> list[list[tuple[str, str, dict]]]:
        """The book's blocks but its captions, each with its page and that page's rank, and
        those the text reads on through at a page turn in one list."""
        out: list[list[tuple[str, str, dict]]] = []
        going: dict[tuple[str, str], list] = {}       # what runs on, by kind and next page
        for ref in self.refs:
            page, nxt = self.page(ref), self.next(ref)
            flow = self._flow(page["blocks"])
            for b in page["blocks"]:
                if b["kind"] == "caption" or not b["words"]:
                    continue
                kind = "note" if b["kind"] == "note" else "flow"
                opens = b.get("continues") if kind == "note" else flow and b is flow[0]
                run = going.pop((kind, ref), None) if opens else None
                if run is None:
                    run = []
                    out.append(run)
                run.append((ref, page["rank"], b))
                if b["runs_on"] and nxt:
                    going[kind, nxt] = run
        return out

    def body(self, ref: str) -> list[tuple[int, str]]:
        """`rows` without the running heads, folios and quire marks: `(line index,
        text)`, as printed, in the lines' order."""
        return sorted((i, t) for band, rows in self.rows(ref)[0]
                      if (band["label"] if band else "") not in APPARATUS_ZONES
                      for i, t in rows if t.strip())

    def by_line(self, ref: str) -> list[tuple[int, list[dict]]]:
        """`(line index, the words that start on it)`, corrected, in reading order.
        Captions are not on a line of the page and are left out."""
        index = {r["line_id"]: r["index"] for r in self.lines(norm_ref(ref))}
        out: dict[int, list[dict]] = {}
        i = 0
        for b in self.page(ref)["blocks"]:
            if b["kind"] == "caption":
                continue
            for w in b["words"]:
                i = index[w["at"][0][0]] if w["at"] else i
                out.setdefault(i, []).append(w)
        return [(i, out[i]) for i in index.values() if i in out]

    @cached_property
    def _before(self) -> dict[str, str]:
        return {n: r for r in self.refs if (n := self.next(r))}


_BOOKS: dict[str, tuple[tuple[str, str], Book]] = {}
#: What a book's text is built from, under its root and its workspace's, but for the
#: rulings and the entity store's names.
_SOURCES = ("project.json", "gt/ocr", "gt/zones", "gt/fig", "gt/lines", "llm/ocr",
            "llm/zones", "llm/fig", "config", "data", "tei/patches")


def _files(root: Path) -> str:
    """The names, sizes and times of the files a text is built from. Not a `.tmp`, which is
    a file another request is writing and may be renamed before it is looked at."""
    from .layout import workspace_root
    seen = []
    for base in {root, workspace_root(root) or root}:
        # What a page's reader called native says which rows of a glossed text are.
        for pattern in (*_SOURCES, *(("review/*/proposal.json",) if base == root and interlinear(
                root) else ())):
            for at in base.glob(pattern):
                files = [at] if at.is_file() else os.scandir(at)
                seen += [(str(f.name), st.st_size, st.st_mtime_ns, str(at))
                         for f in files if not f.name.endswith(".tmp") and (st := f.stat())]
    return _digest(sorted(seen))


def _digest(of: object) -> str:
    return hashlib.sha256(repr(of).encode()).hexdigest()


#: The rulings a text is cut into words by. Beside them it reads the misprints, made on the
#: words, and which forms are ruled to be of no foreign language (`Book._native`); no other
#: ruling changes a word of it.
CUT_BY = ("band", "compound", "hyphen", "line_swap", "note_runover", "page_join",
          "reference_pattern")


@lru_cache(maxsize=4)
def _languages(root: Path, _seen: bytes) -> dict[str, tuple[str, str]]:
    return rulings.languages(root)


@lru_cache(maxsize=4)
def _languages_here(root: Path, _seen: bytes) -> dict[tuple[str, str], tuple[str, str]]:
    return rulings.languages_here(root)


def _stamps(root: Path) -> tuple[str, str]:
    """The state of all a text is built from: its files and the rulings it is cut by; and
    apart from them what is done to the words after, the corrections and the entity store's
    plain names, which may close a hyphen."""
    plain = sorted(f for f, (lang, _) in _languages(
        root, rulings_db.digest(root, "language")).items() if lang == rulings.NOT_FOREIGN)
    return (_digest((_files(root), [rulings_db.digest(root, t) for t in CUT_BY])),
            _digest((rulings_db.digest(root, "misprint"), plain,
                     _names_digest(frozenset(written_names(root))))))


def _stamp(root: Path) -> str:
    """`_stamps` as one."""
    return _digest(_stamps(root))


@lru_cache(maxsize=4)
def _names_digest(names: frozenset[str]) -> str:
    return _digest(sorted(names))


def glance(root: Path) -> str:
    """What cannot stay the same when `_stamp` changes, and is had without reading the
    rulings or an entry. It may change where `_stamp` does not."""
    from .detectors import _entities_stamp
    root = Path(root).resolve()
    return _once(("glance", root), lambda: _digest(
        (_files(root), rulings_db.token(root), _entities_stamp(root))))


#: What `held()` vouches for while it is open.
_HELD: WhileHeld[dict[object, Any]] = WhileHeld(dict)


def _once[T](key: object, compute: Callable[[], T]) -> T:
    """What `compute` gives, asked for once while `held()` is open, or in one `look`."""
    kept = _HELD.kept
    if kept is None:
        return look.once(("text", key), compute)
    if key not in kept:
        kept[key] = compute()
    return kept[key]


@contextmanager
def held() -> Iterator[None]:
    """Nothing `book` reads will change until the block exits: a sweep that writes no
    store, which then looks for a change once a book and not once a page."""
    from .rulings_db import pinned
    with _HELD(), pinned():
        yield


def book(root: Path = Path(".")) -> Book:
    """The root's `Book`, built once and again when what it reads has changed: all of it, or
    from its words on where nothing before them has."""
    root = Path(root).resolve()

    def built() -> Book:
        now = _stamps(root)
        had = _BOOKS.get(str(root))
        if had is None or had[0] != now:
            had = _BOOKS[str(root)] = now, (
                had[1].recorrected() if had and had[0][0] == now[0] else Book(root))
            had[1].cut_from = now[0]
        return had[1]
    return _once(root, built)


def unaccounted(page: dict, lines: dict[str, str], later: dict[str, str] | None = None
                ) -> list[str]:
    """What the page's pieces do not account for of the lines they were cut from.

    `lines` is `{line id: its characters}` read straight from the stores, never from the
    builder; `later` is the same for the next page, for a word that ends there. Every
    character but a space must be claimed by one piece and one only, and a word's
    letters must be its pieces' letters."""
    said, out = {k: [0] * len(t) for k, t in lines.items()}, []

    def claim(p: list) -> None:
        line, at, chars, *there = p
        text = ((later or {}) if there else lines).get(line)
        if text is None:
            out.append(f"{line}: no such line")
        elif text[at:at + len(chars)] != chars:
            out.append(f"{line}: {chars!r} is not printed at {at}")
        elif not there:
            for i in range(at, at + len(chars)):
                said[line][i] += 1

    def letters(s: str) -> str:
        return re.sub(r"[-\s]", "", unicodedata.normalize("NFD", s))

    order = {line: i for i, line in enumerate(lines)}
    for b in page["blocks"]:
        last = (-1, -1)
        for w in b["words"]:
            for p in w["at"]:
                claim(p)
            if w["at"] and letters(w.get("sic", w["text"])) != letters(
                    "".join(p[2] for p in w["at"])):
                out.append(f"{w['at'][0][0]}: {w['text']!r} is not what its pieces spell")
            if w["at"] and not w.get("moved"):
                here = (order.get(w["at"][0][0], -1), w["at"][0][1])
                if here <= last:
                    out.append(f"{w['at'][0][0]}: {w['text']!r} is out of order")
                last = here
    for f in page["furniture"]:
        claim(f["at"])
    for t in page["turns"]:
        claim(t["at"])
    for line, text in lines.items():
        for i, c in enumerate(text):
            if not c.isspace() and said[line][i] != 1:
                out.append(f"{line}: {c!r} at {i} is claimed {said[line][i]} times")
                break
    return out


def raw_lines(ref: str, root: Path) -> dict[str, str]:
    """`{line id: characters}` off the ALTO files themselves, in file order."""
    from lxml import etree

    from .figures import readings_for
    path, _ = text_source(ref, root)
    out = {}
    for tl in etree.parse(str(path)).iter("{*}TextLine"):
        out[tl.get("ID")] = " ".join(
            s.get("CONTENT") or "" for s in tl.iter("{*}String"))
    for suffix, rec in readings_for(ref, root).items():
        out |= {f"fig:{suffix}:{k}": t for k, t in enumerate(rec["lines"])}
    return out


def tally(pages: list[dict]) -> Counter:
    """How many words, pieces and verdicts the pages hold."""
    c: Counter = Counter()
    for p in pages:
        for b in p["blocks"]:
            c[f"{b['kind']} blocks"] += 1
            c["words"] += len(b["words"])
            for w in b["words"]:
                if "join" in w:
                    c[f"join {w['join']}"] += 1
                c["corrected"] += "sic" in w
                c["cut by a page turn"] += any(len(q) > 3 for q in w["at"])
        for f in p["furniture"]:
            c[f"aside {f['kind']}"] += 1
        c["refused"] += len(p["refused"])
    return c


__all__ = ["Book", "book", "raw_lines", "tally", "unaccounted"]
