"""Name a book form by its key, so that nobody types its characters.

A key is the ASCII spelling of `config/handle.json`. Whatever writes after the ground
truth writes keys; what is stored and shown is the form. The design is
`docs/superpowers/specs/2026-12-26-process-and-rulings-design.md`, "Keys".

**Forwards only.** The words the book's text holds are keyed and compared with the name;
a key is never decoded into a form, which could be one the book does not print. (The one
exception is a single letter of the notation, named by itself.)

    {key}  {key key}     a word of this book, or a run of them
    {chukchi:key}        another book's, by its `stem`
    {=text}              these characters as they are: a name no book prints

Reading a page is `harness/lookup.py`'s, and offers the ground truth alone; the words here
are the text's, a page published unreviewed included.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import keying, layout
from .detectors import EDGE_PUNCT
from .marks import MARK_TOKENS, form_from_key, handle_key, handle_table, reduction
from .refs import norm_ref

#: Russian prose, the letters dropped in 1918 included.
_RU = "абвгдежзиклмнопрстуфхцчшщъыьэюяіѣѳѵ"
RUSSIAN = frozenset(_RU + _RU.upper())
#: The two Russian letters NFD takes apart; no form of either book sets a ё of its own.
_TWO_PART = frozenset(unicodedata.normalize("NFD", c) for c in "йЙёЁ")
_PUNCT = "".join(c for c in EDGE_PUNCT if c not in "-!")
_NAME = re.compile(r"\{([^{}|\n]*)\}")
_MARKER = re.compile(r"\{\{[^{}|]+\|[^{}]+\}\}")
#: Under this many bare letters, two words alike but for marks are chance.
_NEAR_MIN = 4


class Unnamed(ValueError):
    """Why a name reaches no one word."""


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _books(root: Path) -> dict[str, Path]:
    """`{stem: root}` for every text of the workspace."""
    ws = layout.workspace_root(root)
    if ws is None:
        return {layout.stem(root): Path(root)}
    return {layout.stem(p.parent): p.parent
            for p in sorted(ws.glob(f"*/{layout.PROJECT_JSON}"))}


class _Script:
    """One book's key table and what its workspace takes for ordinary spelling, read once
    for a walk over every word."""

    def __init__(self, root: Path):
        self.table = handle_table(root)
        self.tokens, self.bases = set(), {}
        for r in {Path(root), *_books(root).values()}:
            self.tokens |= set(handle_table(r).tokens)
            for mark, on in keying.rules(r).orthographic_bases.items():
                self.bases[mark] = self.bases.get(mark, frozenset()) | frozenset(on)
        marks = re.escape("".join(sorted(c for c in self.tokens if not c.isalnum())))
        self._segs = re.compile(
            f"(?:[-!0-9{marks}]|[^\\W_\u00b2\u00b3\u00b9\u2070-\u2079]|[\u0300-\u036f\u0483-\u0489])+")

    def ordinary(self, text: str) -> bool:
        if text.isascii():
            return True
        for i, c in enumerate(text):
            if c.isascii() or c in RUSSIAN or (i and (
                    text[i - 1] in self.bases.get(c, "") or text[i - 1:i + 1] in _TWO_PART)):
                continue
            if c in self.tokens or unicodedata.category(c)[0] in "LM":
                return False
        return True

    def key(self, form: str) -> str:
        try:
            return " ".join(handle_key(w, self.table) for w in form.split())
        except ValueError:
            return form if self.ordinary(form) else ""

    def names(self, form: str) -> set[str]:
        """Every way to name `form`: its key, and plain Russian as itself. A form with no
        key is typed exactly as printed."""
        k = self.key(form)
        return {k, form} if k and not form.isascii() and self.ordinary(form) \
            else {k or form}

    def segments(self, text: str) -> list[tuple[int, int]]:
        """The spans of `text` that could be a form: letters, marks, digits, `-` and `!`,
        cut at anything else. An apostrophe cuts, so an ending stands apart from its
        form, and so does a footnote's raised number."""
        return [m.span() for m in self._segs.finditer(text)]

    def pieces(self, word: str) -> set[str]:
        """What can be named in one printed word: itself without its punctuation, each part
        an apostrophe or a slash cuts off, with and without an edge hyphen, and any run of
        a compound's parts."""
        whole = {word.strip(_PUNCT), word.strip(EDGE_PUNCT)}
        for a, b in self.segments(word):
            seg = word[a:b]
            whole |= {seg, seg.strip("!"), seg.strip("-"), seg.strip("-!")}
            parts = seg.strip("-!").split("-")
            if len(parts) > 1:
                whole |= {"-".join(parts[i:j]) for i in range(len(parts))
                          for j in range(i + 1, len(parts) + 1)}
        return whole - {""}


@lru_cache(maxsize=16)
def _script_at(root: Path) -> _Script:
    return _Script(root)


def _script(root: Path) -> _Script:
    root = Path(root)
    return _script_at(root if root.is_absolute() else root.resolve())


def ordinary(text: str, root: Path) -> bool:
    """Is every character one a model may type: English, plain Russian, punctuation?"""
    return _script(root).ordinary(_nfd(text))


def key_of(form: str, root: Path) -> str:
    """The name of a form: its key, or itself where it is ordinary letters no key spells
    (`don’t`). `""` where it can have none."""
    return _script(root).key(_nfd(form))


def _names(form: str, root: Path) -> set[str]:
    return _script(root).names(form)


def _segments(text: str, root: Path) -> list[tuple[int, int]]:
    return _script(root).segments(text)


def _pieces(word: str, root: Path) -> set[str]:
    return _script(root).pieces(word)


def _vocabulary(root: Path) -> dict[str, set[str]]:
    """`{name: forms}` over every word of the book's text and captions. Kept on the
    `Book`, so it goes when the text changes."""
    from .text import book
    b = book(root)
    if "names" not in b.__dict__:
        s = _script(root)
        words = {t for _, ws in _runs(b) for t in ws}
        out: dict[str, set[str]] = {}
        for form in {f for w in words for f in s.pieces(w)}:
            for n in s.names(form):
                out.setdefault(n, set()).add(form)
        b.__dict__["names"] = out
    return b.__dict__["names"]


def _broken(root: Path) -> dict[str, str]:
    """`{name: part}` for each part of a word broken across lines that is no word itself.
    A listing shows the page's lines, so a quote copied from one names the parts."""
    from .text import book
    b = book(root)
    if "broken" not in b.__dict__:
        out: dict[str, str] = {}
        for ref in b.refs:
            for block in b.page(ref)["blocks"]:
                for w in block["words"]:
                    for _, _, chars, *_ in w["at"] if len(w["at"]) > 1 else ():
                        for part in _pieces(_nfd(chars), root):
                            if not ordinary(part, root) and (n := key_of(part, root)):
                                out.setdefault(n, part)
        b.__dict__["broken"] = {n: p for n, p in out.items() if n not in _vocabulary(root)}
    return b.__dict__["broken"]


def _runs(b) -> list[tuple[str, list[str]]]:
    """The book's words in order, a list for each block and caption, with its page."""
    from .paths import all_refs
    if "runs" not in b.__dict__:
        out = [(ref, [_nfd(w["text"]) for w in block["words"]])
               for ref in b.refs for block in b.page(ref)["blocks"]
               if block["kind"] != "caption"]
        leaves = {*b.refs, *all_refs(b.root, "gt/fig"), *all_refs(b.root, "llm/fig")}
        out += [(ref, [_nfd(w["text"]) for w in cap["words"]])
                for ref in sorted(leaves) for cap in b.captions(ref).values()]
        b.__dict__["runs"] = out
    return b.__dict__["runs"]


def _whole_name(word: str, root: Path) -> str:
    """A word inside a run, its punctuation left on."""
    core = word.strip(EDGE_PUNCT)
    if ordinary(word, root) and word.isascii():
        return word
    k = key_of(core, root) if core else ""
    return word.replace(core, k, 1) if k else word


def _match(words: list[str], at: int, name: list[str], root: Path) -> set[str]:
    """The forms a name of several words fits, starting at `words[at]`."""
    k = len(name)
    if at + k > len(words):
        return set()
    first, *middle, last = words[at:at + k]
    first = first.lstrip(_PUNCT)
    if _whole_name(first, root) != name[0] or any(
            _whole_name(w, root) != n for w, n in zip(middle, name[1:-1], strict=True)):
        return set()
    ends = {last.rstrip(_PUNCT), last.rstrip(EDGE_PUNCT)} | (
        {last[:b] for a, b in _segments(last, root)[:1] if a == 0})
    return {" ".join([first, *middle, e]) for e in ends if name[-1] in _names(e, root)}


def _openings(b) -> dict[str, list[tuple[list[str], int]]]:
    """`{name: [(words, at)]}`: where a run of words could start."""
    if "openings" not in b.__dict__:
        out: dict[str, list[tuple[list[str], int]]] = {}
        named: dict[str, str] = {}
        for _, ws in _runs(b):
            for i, w in enumerate(ws):
                if w not in named:
                    named[w] = _whole_name(w.lstrip(_PUNCT), b.root)
                out.setdefault(named[w], []).append((ws, i))
        b.__dict__["openings"] = out
    return b.__dict__["openings"]


def _unbraced(name: str) -> str:
    """A name out of its braces, which a field holding nothing but a form may omit. A run
    of words copied off a line has them round each: `{ke'let} {va'i_rg.i_n}`."""
    return " ".join(re.sub(r"[{}]", "", _nfd(name)).split())


def _bare(name: str, root: Path) -> str:
    """The name in a field, which may not be a form typed outright."""
    if not (name := _unbraced(name)):
        raise Unnamed("the form is empty")
    if why := _typed_in(name, root):
        raise Unnamed("; ".join(why))
    return name


def _one(name: str, forms: set[str], where: str) -> str:
    if not forms:
        raise Unnamed(f"{{{name}}} is not {where}" if where.startswith("on ")
                      else f"{{{name}}} names no word of {where}")
    if len(forms) > 1:
        raise Unnamed(f"{{{name}}} fits {' and '.join(sorted(forms))} {where}")
    return next(iter(forms))


def on_line(root: Path, ref: str, line: str, name: str, printed: bool = False) -> str:
    """The form `name` names on one line, `line` being its `@ID`, or a caption's zone after
    `fig:` (`fig:2-030/002`, or `fig:002` on a page in hand). A run of words may go on past the line. `printed` reads a corrected word as the
    print has it."""
    from .text import book
    b, whole = book(root), _unbraced(name)
    # One no key spells (`kin-ĭ-g’un`) is typed whole, and only as this line prints it.
    name = whole if whole and not key_of(whole, root) else _bare(name, root)
    ref = norm_ref(ref.removeprefix(layout.stem(root) + "-"))
    if line.startswith("fig:"):
        cap = b.captions(ref).get(line.removeprefix("fig:").rpartition("/")[2])
        words = [(line, w) for w in cap["words"]] if cap else []
    else:
        ids = {r["index"]: r["line_id"] for r in b.lines(ref)}
        words = [(ids[i], w) for i, ws in b.by_line(ref) for w in ws]
        if line not in ids.values():
            words = []
        elif line not in {lid for lid, _ in words}:
            raise Unnamed(f"{ref} {line} starts no word")
    if not words:
        raise Unnamed(f"{ref} has no line {line}")
    texts = [_nfd(w["sic"] if printed and w.get("sic") else w["text"]) for _, w in words]
    here = [i for i, (lid, _) in enumerate(words) if lid == line]
    parts = name.split(" ")
    if len(parts) == 1:
        forms = {f for i in here for f in _pieces(texts[i], root)
                 if name in _names(f, root)}
    else:
        forms = {f for i in here for f in _match(texts, i, parts, root)}
    return _one(name, forms, f"on {ref} {line}")


def anywhere(root: Path, name: str) -> str:
    """The form `name` names in the book, wherever it stands."""
    from .text import book
    name = _bare(name, root)
    parts = name.split(" ")
    where = layout.stem(root)
    if len(parts) > 1:
        return _one(name, {f for ws, i in _openings(book(root)).get(parts[0], ())
                           for f in _match(ws, i, parts, root)}, where)
    forms = _vocabulary(root).get(name, set())
    if not forms and name.isascii() and name:
        try:
            form = form_from_key(name, handle_table(root))
        except ValueError:
            form = ""
        letters = [c for c in form if not unicodedata.category(c).startswith("M")]
        if len(letters) == 1 and unicodedata.category(letters[0])[0] == "L":
            return form
    if not forms and name in _broken(root):
        raise Unnamed(f"{{{name}}} is part of a word broken at the end of a line: name the "
                      "whole word")
    return _one(name, forms, where)


def keyed(text: str, root: Path) -> str:
    """`text` with each form in the notation as `{key}`: how a line is shown to whoever
    will quote it. A form with no key stays as it is."""
    text = _nfd(text)
    out, at = [], 0
    for a, b in _segments(text, root):
        seg = text[a:b]
        if ordinary(seg, root):
            continue
        core = seg.strip("-!")
        if k := key_of(core, root):
            i = a + seg.index(core)
            out += [text[at:i], "{", k, "}"]
            at = i + len(core)
    return "".join([*out, text[at:]])


@dataclass(frozen=True)
class Expansion:
    """`text` with its names made forms. Where `refused` is not empty `text` is the input,
    and the caller writes nothing."""
    text: str
    named: list[tuple[str, str]] = field(default_factory=list)
    unprinted: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)


def _near(word: str, root: Path, old: frozenset[str] = frozenset()) -> str:
    """The key of a book form that `word` differs from in its marks alone, or `""`; never
    of one in `old`, which `word` may be there to correct. Compared by key where the table
    has no confusion classes: a small cap is its letter there, and no ASCII in the form."""
    from .lookup import bare
    from .text import book
    table = handle_table(root)

    def red(s: str) -> str:
        return (reduction(s, table) if table.reduces else bare(key_of(s, root) or s)
                ).casefold()
    kept = book(root).__dict__
    if "reduced" not in kept:
        kept["reduced"] = {}
        for n, forms in _vocabulary(root).items():
            for f in forms:
                if n.isascii() and not ordinary(f, root):
                    kept["reduced"].setdefault(red(f), {})[n] = f
    want = red(word)
    if len(want) < _NEAR_MIN:
        return ""

    def letters(s: str) -> str:
        return "".join(c for c in s if c.isascii() and c.isalpha())
    as_written = letters(key_of(word, root) or word)

    def far(hit: tuple[str, str]) -> tuple[bool, int]:
        """The word itself first, then the nearest in its capitals."""
        n, f = hit
        return f != word, sum(a.isupper() != b.isupper()
                              for a, b in zip(letters(n), as_written, strict=False))
    got = [(n, f) for n, f in kept["reduced"].get(want, {}).items() if f not in old]
    return min(got, key=far)[0] if got else ""


def _printed(form: str, root: Path) -> bool:
    return any(form in _vocabulary(root).get(n, ()) for n in _names(form, root))


def _typed(form: str, root: Path, printed_ok: bool) -> str:
    """Why a form typed outright is refused, or `""`."""
    for r in [root, *(r for r in _books(root).values() if layout.stem(r) != layout.stem(root))]:
        if _printed(form, r):
            k = key_of(form, r)
            if printed_ok or not k:
                return ""
            book_ = "" if layout.stem(r) == layout.stem(root) else layout.stem(r) + ":"
            return f"{form} is typed: write {{{book_}{k}}}"
    near = _near(form, root)
    return (f"{form} is typed, and no book here prints it"
            + (f"; the book has {{{near}}}" if near else
               f"; if it is a name from elsewhere write {{={form}}}"))


def _typed_in(text: str, root: Path, printed_ok: bool = False,
              old: frozenset[str] = frozenset()) -> list[str]:
    """Why each form typed outright in `text` is refused, but for those in `old`."""
    out = []
    for a, b in _segments(text, root):
        form = text[a:b].strip("-!")
        if not ordinary(form, root) and form not in old and (
                why := _typed(form, root, printed_ok)):
            out.append(why)
    return out


def _bare_keys(typed: str, root: Path, allowed: str) -> list[str]:
    """Each key standing in prose without its braces, whatever hangs on it: a possessive, a
    plural, a quote mark, a hyphen and an English word. Only a key some form of the book
    has, so English holding an apostrophe or a colon is not one."""
    out, words = [], _vocabulary(root)
    for run in re.findall(r"[^\s\0{}|\[\]\"“”«»‘’`<>/…]+", typed):
        w = run.strip(EDGE_PUNCT)
        if not w.isascii() or w in allowed or not any(c in MARK_TOKENS + "_" for c in w):
            continue
        core = w.strip("_'")
        tries = [w, core, core.removesuffix("'s"), core.removesuffix("s"), *core.split("-")]
        if k := next((t for t in tries if any(c in MARK_TOKENS + "_" for c in t)
                      and any(not ordinary(f, root) for f in words.get(t, ()))), ""):
            out.append(f"{k} is a key without its braces: write {{{k}}}")
    return out


def form(root: Path, name: str) -> str:
    """The form a field holds the name of: this book's, or `chukchi:key`, braces or none."""
    if not (name := _unbraced(name)):
        raise Unnamed("the form is empty")
    if name in _broken(root):
        return anywhere(root, name)         # refused there: no form of its own
    return _resolve(name, root)[0]


def _resolve(name: str, root: Path, old: frozenset[str] = frozenset(),
             line: tuple[str, str] | None = None) -> tuple[str, bool]:
    """`(form, is it unprinted)` for what stands between two braces."""
    if name.startswith("?"):
        raise Unnamed(f"{{{name}}}: a new word is spelled only when reading a page; here a "
                      "form is one the book prints")
    if name.startswith("="):
        text = _nfd(name[1:].strip())
        if not text:
            raise Unnamed("{=}: nothing after the =")
        if why := _bare_keys(text, root, ""):
            raise Unnamed(f"{{{name}}}: " + "; ".join(why))
        for a, b in _segments(text, root):
            seg = text[a:b].strip("-!")
            if not ordinary(seg, root) and (near := _near(seg, root, old)):
                raise Unnamed(f"{{{name}}}: the book has {{{near}}}, the same letters")
        return text, True
    for stem, r in sorted(_books(root).items(), key=lambda kv: -len(kv[0])):
        if name.startswith(stem + ":"):
            return anywhere(r, name[len(stem) + 1:]), False
    if line:
        return on_line(root, *line, name, printed=True), False
    if name not in _vocabulary(root) and (part := _broken(root).get(name)):
        return part, False                  # a line quoted as the page breaks it
    return anywhere(root, name), False


def expand(text: str, root: Path, allowed: str = "", markers: bool = False,
           in_place: bool = False, line: tuple[str, str] | None = None) -> Expansion:
    """Prose with every name made its form, or why not.

    `allowed` is the text already stored where this goes: a form standing there may be kept
    as it is, and `{=…}` may correct one. `line` is a `(ref, line id)` the names are read
    off, as the print has it. `markers` lets the English's `{{printed|English}}` stand. `in_place` is for a
    file edited where it lives, in which a form this wrote last time cannot be told from a
    typed one: a form some book prints exactly is let through."""
    from .text import held
    with held():
        return _expand(text, root, allowed, markers, in_place, line)


@lru_cache(maxsize=64)
def _forms_in(text: str, root: Path) -> frozenset[str]:
    text = _nfd(text)
    return frozenset(text[a:b].strip("-!") for a, b in _segments(text, root))


def _expand(text: str, root: Path, allowed: str, markers: bool, in_place: bool,
            line: tuple[str, str] | None) -> Expansion:
    was = text
    text = _nfd(text)
    old = _forms_in(allowed, root)
    refused: list[str] = []
    named: list[tuple[str, str]] = []
    unprinted: list[str] = []
    out: list[str] = []
    rest: list[str] = []                     # what was typed, names cut out
    at = 0
    for m in _NAME.finditer(text):
        out.append(text[at:m.start()])
        rest += [text[at:m.start()], "\0"]
        at = m.end()
        name = " ".join(m.group(1).split())
        try:
            form, foreign = _resolve(name, root, old, line)
        except Unnamed as e:
            refused.append(str(e))
            continue
        out.append(form)
        (unprinted.append(form) if foreign else named.append((m.group(0), form)))
    out.append(text[at:])
    rest.append(text[at:])
    typed = "".join(rest)
    refused += _typed_in(typed, root, in_place, old)
    refused += _bare_keys(typed, root, allowed)
    done = "".join(out)
    left = _MARKER.sub("", done) if markers else done
    if not refused and ("{" in left or "}" in left):
        refused.append("a brace that holds no name: a form is {key}")
    if refused:
        return Expansion(was, refused=list(dict.fromkeys(refused)))
    return Expansion(done, named, unprinted)
