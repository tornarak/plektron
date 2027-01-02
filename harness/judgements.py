"""What a reader judges about a line, beside the line and never in it.

The line's `text` is what the page prints, mistakes included. A judgement about it is a
field of its own in `proposal.json`, so that no check has to guess whether an odd spelling
was seen, and no later pass opens the scan again to find out:

- `misprint`   `{printed: corrected}`: the print is wrong, and what it should be;
- `as_printed` `{form: how known}`: it looks wrong and is meant;
- `doubt`      `{form: what else it may be}`: the scan was looked at and did not settle it;
- `swapped`    the next line's index, on the first of two lines printed the wrong way round;
- `broken`     a word this line and the next break with no hyphen printed, spelled whole;
- `language`, `meaning`, `breakdown`  `{form: …}`: what this page says of a native word —
  the language's code, the meaning in the page's own words, the literal breakdown.

`issues` holds each against the line; `reading check` prints what it finds. `rulings` gives
those that become rulings once the page is accepted.
"""
from __future__ import annotations

import contextlib
import json
import re
import unicodedata
from pathlib import Path

from .proposal_check import ADVISORY, issue

#: The fields that hold `{what the line prints: what is said of it}`.
PAIRS = ("misprint", "as_printed", "doubt", "language", "meaning", "breakdown")
#: Those that are about a native word.
OF_A_WORD = ("language", "meaning", "breakdown")
#: Those that name another line, or a word two lines share.
SINGLES = ("swapped", "broken")
FIELDS = (*PAIRS, *SINGLES)

_WORD = re.compile(r"\w+")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def parse(value: str) -> dict[str, str]:
    """`printed => corrected | printed => corrected` as the pairs it stands for, or the
    object a proposal holds them as, `{"printed": "corrected"}`."""
    if value.lstrip().startswith("{"):
        with contextlib.suppress(json.JSONDecodeError):     # a `{key}` opens with one too
            if isinstance(got := json.loads(value), dict):
                return got
    out = {}
    for part in value.split(" | ") if value.strip() else ():
        left, arrow, right = part.partition(" => ")
        if not arrow or not left.strip():
            raise ValueError(f"{part!r}: write each as `what the line prints => what you say "
                             "of it`, several with ` | ` between them")
        out[left.strip()] = right.strip()
    return out


def unpacked(lines: dict) -> list[tuple[str, str, str]]:
    """Every field of pairs that a reader wrote into the file as `reading set` takes it,
    `teh => the`, made the object the file holds, in place: `(line, field, as written)` of
    each. What does not read as pairs is left for `issues` to refuse."""
    out = []
    for idx, rec in lines.items():
        for f in PAIRS if isinstance(rec, dict) else ():
            if isinstance(said := rec.get(f), str):
                with contextlib.suppress(ValueError):
                    rec[f] = parse(said)
                    out.append((idx, f, said))
    return out


def _reads(lines: dict, idx: str, after: dict[str, str]) -> list[str]:
    """The line's text as a word broken at its end may be read: as it stands, and whole on
    this line with its hyphen and without."""
    text = _nfd(lines[idx].get("text") or "")
    tail = _nfd((lines.get(after.get(idx, "")) or {}).get("text") or "").split(maxsplit=1)
    if not (text.endswith("-") and tail):
        return [text]
    return [text, text[:-1] + tail[0], text + tail[0]]


def _following(lines: dict, order: list[int] | None) -> dict[str, str]:
    """Each line's next. In `order`, the page's own, where a line cut into two boxes has the
    right half numbered first; else by number."""
    idxs = ([str(i) for i in order if str(i) in lines] if order else
            sorted((i for i in lines if i.isdigit()), key=int))
    return dict(zip(idxs, idxs[1:], strict=False))


def _pairs(idx: str, rec: dict, field: str, reads: list[str], said: str,
           half: str = "") -> list[dict]:
    """The pairs of one field against the line: `said` is what the right side is, `half` the
    end of a word that the line before begins, which is that line's in the text."""
    pairs, out = rec[field], []
    if not isinstance(pairs, dict) or not all(isinstance(v, str) for v in pairs.values()):
        return [issue(idx, f"{field} is not a set of pairs",
                      detail=f'write {{"what the line prints": "{said}"}}')]
    for left, right in pairs.items():
        form = _nfd(left)
        times = max(r.count(form) for r in reads) if form else 0
        if not right:
            out.append(issue(idx, f"{field}: say {said}", token=left))
        if field != "misprint":
            if not times:
                out.append(issue(idx, f"{field}: the line does not print this", token=left))
        elif right and _nfd(right) == form:
            out.append(issue(idx, "misprint: corrected to itself", token=left))
        elif half and times == 1 and reads[0].startswith(form) and form.startswith(half):
            out.append(issue(idx, f"misprint: {half!r} is the end of a word", token=left,
                             detail="leave it out and quote what follows, or say it whole on "
                                    "the line that begins it"))
        elif not times and right and any(_nfd(right) in r for r in reads):
            out.append(issue(idx, "misprint: the line already says the correction", token=left,
                             detail=f"key what the page prints; {right!r} stays here"))
        elif times != 1:
            out.append(issue(idx, f"misprint: the line prints this {times} times", token=left,
                             detail="quote enough of the line to name one place"))
    return out


def issues(lines: dict, root: Path, order: list[int] | None = None) -> list[dict]:
    """Every judgement that does not fit the line it is beside. `order` is the page's lines
    as they are read."""
    out, page = [], None
    after = _following(lines, order)
    before = {b: a for a, b in after.items()}
    for idx, rec in lines.items():
        held = [f for f in FIELDS if rec.get(f)]
        if not held:
            continue
        reads = _reads(lines, idx, after)
        broken = _nfd((lines.get(before.get(idx, "")) or {}).get("text") or "").endswith("-")
        half = reads[0].split(maxsplit=1)[0] if broken and reads[0].strip() else ""
        said = {"misprint": "what it should be", "as_printed": "how it is known to be meant",
                "doubt": "what else it may be",
                "language": "the language's code", "meaning": "what the page says it means",
                "breakdown": "what the page says its parts are"}
        good = []
        for f in (f for f in PAIRS if f in held):
            got = _pairs(idx, rec, f, reads, said[f], half)
            out += got
            if not got:
                good.append(f)
        if {"misprint", "as_printed"} <= set(good):
            out += [issue(idx, "both a misprint and as printed: it is one or the other", token=t)
                    for t in rec["misprint"] if t in rec["as_printed"]]
        if "language" in good:
            from .layout import unlisted_langs
            out += [issue(idx, f"language: {code!r} is not one this book lists", token=form)
                    for form, codes in rec["language"].items()
                    for code in unlisted_langs(codes.split(), root)]
        for f in ("meaning", "breakdown"):
            if f not in good:
                continue
            if page is None:
                page = _page_words(lines, after)
            for form, words in rec[f].items():
                if gone := [w for w in _WORD.findall(_nfd(words).lower()) if w not in page]:
                    out.append(issue(idx, f"{f}: the page does not print {gone[0]!r}",
                                     token=form, severity=ADVISORY,
                                     detail="give it in the page's own words"))
        if "swapped" in held and str(rec["swapped"]) != after.get(idx):
            out.append(issue(idx, "swapped: name the next line, on the first of the two",
                             token=str(rec["swapped"]), detail=(
                                 f"the text already has {rec['swapped']} before {idx}: nothing "
                                 "to put right" if after.get(str(rec["swapped"])) == idx
                                 else "")))
        if "broken" in held:
            out += _broken(idx, rec, lines, after)
    return out


def _broken(idx: str, rec: dict, lines: dict, after: dict[str, str]) -> list[dict]:
    """Do the end of this line and the head of the next spell the word?"""
    here = _nfd(rec.get("text") or "").split()
    tail = _nfd((lines.get(after.get(idx, "")) or {}).get("text") or "").split()
    whole = _nfd(str(rec["broken"])).lower().replace("-", "")
    if here and tail and whole:
        halves = "".join(_WORD.findall((here[-1] + tail[0]).lower()))
        if whole in halves or "".join(_WORD.findall(whole)) in halves:
            return []
    return [issue(idx, "broken: this line's end and the next line's head do not spell it",
                  token=str(rec["broken"]))]


def _page_words(lines: dict, after: dict[str, str]) -> set[str]:
    """Every word the page prints, those a line end breaks whole."""
    out: set[str] = set()
    for idx, rec in lines.items():
        for text in (*_reads(lines, idx, after), _nfd(str(rec.get("broken") or ""))):
            out.update(_WORD.findall(text.lower()))
    return out


def is_native(printed: str, rec: dict, root: Path) -> bool:
    """Is it a native word: one that bears the notation, or that the reader lists?"""
    from . import keying
    from .detectors import EDGE_PUNCT, bears_inventory
    words = {w.strip(EDGE_PUNCT) for w in _nfd(printed).split()}
    return (bears_inventory(_nfd(printed), keying.rules(root))
            or bool(words & set(_nfd(rec.get("native") or "").split())))


def whole_word(printed: str, corrected: str, text: str) -> tuple[str, str]:
    """A misprint without the hyphen that breaks its word at the line's end: that is no part
    of the word, and goes once the word is closed."""
    p, c = _nfd(printed), _nfd(corrected)
    if p[:-1] and p.endswith("-") and c.endswith("-") and _nfd(text).rstrip().endswith(p):
        return p[:-1], c[:-1]
    return p, c


def keeps_a_mark(form: str, text: str) -> bool:
    """Is it kept only for the mark that ends its line (`were,`)? That answers
    `reading check`, and is no odd spelling."""
    from .proposal_check import TERMINAL_PUNCTUATION
    form = _nfd(form).rstrip()
    return form[-1:] in TERMINAL_PUNCTUATION and _nfd(text).rstrip().endswith(form)


def rulings(ref: str, root: Path, ids: dict[int, str]) -> tuple[dict[str, list[dict]], set]:
    """The page's judgements that are rulings, as rows for the database, and the
    `as_printed` ones a second reader told nothing read the same. `ids` are the page's
    lines. **Three wait**: a misprint in a native word and a word two readers read
    differently, for the editor (`doubts.asked`); and what the page says of a word, for
    whoever rules the word everywhere, except where it names another language than the word
    is ruled to be: that is so on this line."""
    from .review import load_proposal
    from .strips import kept
    seen = {(int(w["line"]), _nfd(w["form"])): w["agrees"] for w in kept(ref, root)}
    out: dict[str, list[dict]] = {}
    agreed = set()

    def row(table: str, **cells: str) -> None:
        out.setdefault(table, []).append(cells)
    for i, rec in load_proposal(ref, root).items():
        if i not in ids:
            continue
        at = ids[i]
        for printed, corrected in (rec.get("misprint") or {}).items():
            if not is_native(printed, rec, root):
                p, c = whole_word(printed, corrected, rec.get("text") or "")
                row("misprint", line=at, printed=p, corrected=c)
        for form, why in (rec.get("as_printed") or {}).items():
            f = _nfd(form)
            if keeps_a_mark(f, rec.get("text") or "") or seen.get((i, f)) is False:
                continue
            agrees, f = seen.get((i, f)), _as_the_text_has_it(root, at, f, rec.get("text") or "")
            row("as_printed", line=at, form=f, note=why)
            if agrees:
                agreed.add((at, f))
        if rec.get("swapped") and (after := ids.get(int(rec["swapped"]))):
            row("line_swap", first=at, second=after)
        if rec.get("broken"):
            row("hyphen", word=_nfd(str(rec["broken"])), ruling="join",
                note=f"broken after {at} with no hyphen printed")
        for form, code in (rec.get("language") or {}).items():
            if _another(root, _nfd(form), code):
                row("language_here", line=at, form=_nfd(form), lang=code,
                    note="the page names this language for it here")
    return out, agreed


def _as_the_text_has_it(root: Path, at: str, form: str, text: str) -> str:
    """A kept word the line breaks, which the reader wrote closed, with its hyphen where the
    text keeps that: `Peˊqulñeiˊ` for `Peˊqul-` / `ñeiˊ`."""
    from .detectors import EDGE_PUNCT
    from .rulings import stands
    half = (_nfd(text).split() or [""])[-1].lstrip(EDGE_PUNCT)
    if len(half) > 1 and half.endswith("-") and form.startswith(half[:-1]) and not stands(
            root, at, form):
        kept = half + form[len(half) - 1:]
        return kept if stands(root, at, kept) else form
    return form


def _another(root: Path, form: str, code: str) -> bool:
    """Is the word ruled to be of some other language than this?"""
    from .entities import alias_index, alias_langs, load
    from .rulings import UNDETERMINED, languages
    lang = languages(root).get(form, ("",))[0] or alias_langs(alias_index(load(root))).get(form)
    return bool(lang) and lang != UNDETERMINED and not set(code.split()) & set(lang.split())


def said_of_words(ref: str, root: Path) -> dict[tuple[str, str], dict[str, str]]:
    """`{(line @ID, form): {field: what}}`: what the page's reader recorded it as saying of
    each native word (`OF_A_WORD`)."""
    from .lines import page_lines
    from .paths import proposal_path
    from .readings import text_source
    from .review import load_proposal
    if not proposal_path(ref, root).exists():
        return {}
    said = {i: rec for i, rec in load_proposal(ref, root).items()
            if any(rec.get(f) for f in OF_A_WORD)}
    path = text_source(ref, root)[0]
    if not said or not path.exists():
        return {}
    ids = {r["index"]: r["line_id"] for r in page_lines(path, root, ref=ref)}
    out: dict[tuple[str, str], dict[str, str]] = {}
    for i, rec in said.items():
        for f in OF_A_WORD:
            for form, what in (rec.get(f) or {}).items():
                if i in ids:
                    out.setdefault((ids[i], _nfd(form)), {})[f] = what
    return out
