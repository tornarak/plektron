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

**A file edited by hand keeps the key**: a stored copy of the form could be
garbled by whoever edits beside it, and would outlive a correction of the page. The store's
parser reads it through `read`, its writers write through `stored`, and `loose` is its
gate's. In such a file a name is taken word by word, and an unqualified one is a word of
the store's own book (`layout.store_text`), whichever is being built.

Reading a page is `harness/lookup.py`'s, and offers the ground truth alone; the words here
are the text's, a page published unreviewed included.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import keying, layout
from .detectors import EDGE_PUNCT
from .kept import gathered
from .marks import MARK_TOKENS, form_from_key, handle_key, handle_table, reduction
from .refs import NTH, norm_ref

#: Russian prose, the letters dropped in 1918 included.
_RU = "абвгдежзиклмнопрстуфхцчшщъыьэюяіѣѳѵ"
RUSSIAN = frozenset(_RU + _RU.upper())
#: The two Russian letters NFD takes apart; no form of either book sets a ё of its own.
_TWO_PART = frozenset(unicodedata.normalize("NFD", c) for c in "йЙёЁ")
_PUNCT = "".join(c for c in EDGE_PUNCT if c not in "-!")
_NAME = re.compile(r"\{([^{}|\n]*)\}")
_MARKER = re.compile(r"\{\{[^{}|]+\|[^{}]+\}\}")
#: The words of a book's text by name, kept because gathering them reads every page.
WORDS = "mz/names.json"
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


def _whole(root: Path) -> Path:
    root = Path(root)
    return root if root.is_absolute() else root.resolve()


def _script(root: Path) -> _Script:
    return _script_at(_whole(root))


def ordinary(text: str, root: Path) -> bool:
    """Is every character one a model may type: English, plain Russian, punctuation?"""
    return _script(root).ordinary(_nfd(text))


def key_of(form: str, root: Path) -> str:
    """The name of a form: its key, or itself where it is ordinary letters no key spells
    (`don’t`). `""` where it can have none."""
    form, nth = _nth(_nfd(form))
    key = _script(root).key(form)
    return key and key + nth


def _nth(name: str) -> tuple[str, str]:
    """A name, and which copy of it on its line is meant (`refs.NTH`)."""
    at = NTH.search(name)
    return (name[:at.start()], at[0]) if at else (name, "")


def _names(form: str, root: Path) -> set[str]:
    return _script(root).names(form)


def _segments(text: str, root: Path) -> list[tuple[int, int]]:
    return _script(root).segments(text)


def _pieces(word: str, root: Path) -> set[str]:
    return _script(root).pieces(word)


#: `{root: (the glance they were last good for, what `gathered` gave, the words)}`.
_KEPT: dict[Path, tuple[str, dict, dict[str, set[str]]]] = {}
_LOOKED: ContextVar[dict[tuple, Any] | None] = ContextVar("_LOOKED", default=None)


@contextmanager
def one_look(looked: dict[tuple, Any] | None = None) -> Iterator[None]:
    """Look once at whether a book's text has changed, until the block exits: a store holds
    hundreds of keys. This thread's or request's alone, unlike `text.held`. A screen that
    writes the text line by line hands the same `looked` to every block, and goes by the
    book as it first found it."""
    if _LOOKED.get() is not None:
        yield
        return
    token = _LOOKED.set({} if looked is None else looked)
    try:
        yield
    finally:
        _LOOKED.reset(token)


def glance(root: Path) -> str:
    """`text.glance`, once within `one_look`."""
    from . import text
    return _once(text.glance, _whole(root))


def _once(fn: Callable, *args: Any) -> Any:
    looked = _LOOKED.get()
    if looked is None:
        return fn(*args)
    if (at := (fn, *args)) not in looked:
        looked[at] = fn(*args)
    return looked[at]


def _vocabulary(root: Path) -> dict[str, set[str]]:
    """`{name: forms}` over every word of the book's text and captions, gathered again when
    the text has changed, or the code that builds it. `text.glance` answers for most calls;
    where it moves, `WORDS` still holds if what it was gathered from does."""
    root = _whole(root)
    seen = glance(root)
    if (had := _KEPT.get(root)) and had[0] == seen:
        return had[2]
    of = gathered(root, WORDS, seen, "harness.names", "the book's words by name",
                  lambda: {n: sorted(f) for n, f in sorted(_gathered(root).items())})
    words = had[2] if had and had[1] is of else {n: set(f) for n, f in of.items()}
    _KEPT[root] = seen, of, words
    return words


def _gathered(root: Path) -> dict[str, set[str]]:
    from .text import book
    s = _script(root)
    words = {t for _, ws in _runs(book(root)) for t in ws}
    out: dict[str, set[str]] = {}
    for form in {f for w in words for f in s.pieces(w)}:
        for n in s.names(form):
            out.setdefault(n, set()).add(form)
    return out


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
    if "runs" not in b.__dict__:
        b.__dict__["runs"] = [
            *((ref, [_nfd(w["text"]) for w in block["words"]])
              for ref in b.refs for block in b.page(ref)["blocks"]
              if block["kind"] != "caption"),
            *caption_runs(b)]
    return b.__dict__["runs"]


def caption_runs(b) -> list[tuple[str, list[str]]]:
    """Each caption's words with its leaf, a plate's among them."""
    from .paths import all_refs
    leaves = {*b.refs, *all_refs(b.root, "gt/fig"), *all_refs(b.root, "llm/fig")}
    return [(ref, [_nfd(w["text"]) for w in cap["words"]])
            for ref in sorted(leaves) for cap in b.captions(ref).values()]


def _whole_name(word: str, root: Path) -> str:
    """A word inside a run, its punctuation left on."""
    core = word.strip(EDGE_PUNCT)
    if ordinary(word, root) and word.isascii():
        return word
    k = key_of(core, root) if core else ""
    return word.replace(core, k, 1) if k else word


def _spelled(name: str, root: Path) -> list[str]:
    """A name's words. In a run, one left in plain Russian letters, as `keyed` shows it, or
    a Latin one spelled letter by letter, is put as `_whole_name` spells the book's."""
    words = name.split(" ")
    return words if len(words) == 1 else [
        _latin(w, root) if w.isascii() else _whole_name(w, root) for w in words]


def _latin(key: str, root: Path) -> str:
    """The Latin word a key spells in a book of another script (`S_0b_0`), else the key."""
    if "_" not in key:
        return key
    try:
        form = form_from_key(key.strip(_PUNCT), handle_table(root))
    except ValueError:
        return key
    return key.replace(key.strip(_PUNCT), form, 1) if form.isascii() else key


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
    return {" ".join([first, *middle, e]) for e in ends
            if name[-1] in _names(e, root) | {_whole_name(e, root)}}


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
    b, (whole, nth) = book(root), _nth(_unbraced(name))
    # One no key spells (`kin-ĭ-g’un`) is typed whole, and only as this line prints it.
    name = whole if whole and not key_of(whole, root) else _bare(whole, root)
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
    parts = _spelled(name, root)
    if len(parts) == 1:
        forms = {f for i in here for f in _pieces(texts[i], root)
                 if name in _names(f, root)}
    else:
        forms = {f for i in here for f in _match(texts, i, parts, root)}
    return _one(name, forms, f"on {ref} {line}") + nth


def anywhere(root: Path, name: str) -> str:
    """The form `name` names in the book, wherever it stands. One that can have no key, for
    the brackets in it, is its own name, as it is `on_line`."""
    from .detectors import EDGE_PUNCT
    from .text import book
    if (whole := _unbraced(name)) and not key_of(whole, root) and any(
            w.strip(EDGE_PUNCT) == whole for _, ws in _runs(book(root)) for w in ws):
        return whole
    name = _bare(name, root)
    where = layout.stem(root)
    forms = _fits(root, name)
    if " " in name:
        return _one(name, forms, where)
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
    if not forms and (shut := next((n for i, ch in enumerate(name) if ch == "-"
                                    and _fits(root, n := name[:i] + name[i + 1:])), "")):
        raise Unnamed(f"{{{name}}} names no word of {where}, which has {{{shut}}}: if its hyphen "
                      "was ruled the line's, that is its name")
    return _one(name, forms, where)


def _fits(root: Path, name: str) -> set[str]:
    """Every form of the book the name fits, a word or a run of them."""
    from .text import book
    if " " not in name:
        return _vocabulary(root).get(name, set())
    first, *_ = parts = _spelled(name, root)
    return {f for ws, i in _openings(book(root)).get(first, ())
            for f in _match(ws, i, parts, root)}


def every(root: Path, name: str) -> set[str]:
    """The forms a search for `name` means: all it fits, in this book or the one it says.
    None where the book has no such word."""
    name = _unbraced(name)
    if name.startswith("="):
        return {name[1:].strip()} - {""}
    return _fits(*_qualified(name, root)) if name else set()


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


def _bared(form: str, root: Path) -> str:
    from .lookup import bare
    table = _script(root).table
    return (reduction(form, table) if table.reduces else bare(key_of(form, root) or form)
            ).casefold()


_REDUCED: dict[Path, tuple[dict, dict[str, dict[str, str]]]] = {}


def _reduced(root: Path) -> dict[str, dict[str, str]]:
    """`{bare letters: {key: form}}` over the book's forms in the notation, for as long as
    the words are the same ones."""
    words = _vocabulary(root)
    if (had := _REDUCED.get(root)) and had[0] is words:
        return had[1]
    out: dict[str, dict[str, str]] = {}
    for n, forms in words.items():
        for f in forms:
            if n.isascii() and not ordinary(f, root):
                out.setdefault(_bared(f, root), {})[n] = f
    _REDUCED[root] = words, out
    return out


def _near(word: str, root: Path, old: frozenset[str] = frozenset()) -> str:
    """The key of a book form that `word` differs from in its marks alone, or `""`; never
    of one in `old`, which `word` may be there to correct. Compared by key where the table
    has no confusion classes: a small cap is its letter there, and no ASCII in the form."""
    want = _bared(word, root)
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
    got = [(n, f) for n, f in _reduced(_whole(root)).get(want, {}).items()
           if f not in old]
    return min(got, key=far)[0] if got else ""


def _printed(form: str, root: Path) -> bool:
    return any(form in _vocabulary(root).get(n, ()) for n in _names(form, root))


def _typed(form: str, root: Path) -> str:
    """Why a form typed outright is refused, or `""`."""
    for r in [root, *(r for r in _books(root).values() if layout.stem(r) != layout.stem(root))]:
        if _printed(form, r):
            k = key_of(form, r)
            if not k:
                return ""
            book_ = "" if layout.stem(r) == layout.stem(root) else layout.stem(r) + ":"
            return f"{form} is typed: write {{{book_}{k}}}"
    near = _near(form, root)
    return (f"{form} is typed, and no book here prints it"
            + (f"; the book has {{{near}}}" if near else
               f"; if it is a name from elsewhere write {{={form}}}"))


def _typed_in(text: str, root: Path, old: frozenset[str] = frozenset()) -> list[str]:
    """Why each form typed outright in `text` is refused, but for those in `old`."""
    out = []
    for a, b in _segments(text, root):
        form = text[a:b].strip("-!")
        if not ordinary(form, root) and form not in old and (
                why := _typed(form, root)):
            out.append(why)
    return out


def strange(typed: str, now: str, was: str, root: Path, keys: bool = True) -> list[str]:
    """What an answer's text holds that is likelier a slip of the hand than the print, a
    reason each: `typed` as it was given, `now` with its `{key}`s written out, `was` what
    stood there, whose words may be typed again.

    A native word close to one the book has or holding a letter no key spells, and with
    `keys` any typed outright; a word that mixes two alphabets, by the text's
    `tier2_scripts` and `script_folds`; a straight `'`."""
    rules, old, out = keying.rules(root), _forms_in(was, root), []
    typed = _NAME.sub("\0", _nfd(typed))
    for a, b in _segments(typed, root):
        form = typed[a:b].strip("-!")
        if ordinary(form, root) or form in old or not (why := _typed(form, root)):
            continue
        if _printed(form, root):
            if not keys:
                continue
        else:
            near = _near(form, root)
            if not (keys or near) and key_of(form, root):
                continue
            why = f"{form}: no page of the book has it" + (
                "" if not near else f"; the book has {{{near}}}" if keys
                else f"; the book has {anywhere(root, near)}")
        out.append(why)
    had = set(was.split())
    for word in now.split():
        if word in had:
            continue
        # What a word fold has left Latin stands alone past the ’, where no word tells it.
        left = any(c in f["pairs"] and any(keying.in_script(o, script) for o in word)
                   for script, f in rules.script_folds.items() for c in word)
        if left or rules.tier2(word) and any(
                unicodedata.name(c, "").startswith("LATIN") for c in word):
            out.append(f"{word} mixes two alphabets")
        if "'" in word and "'" not in was:
            out.append(f"{word} has a straight ', which no page prints")
    return list(dict.fromkeys(out))


def _bare_keys(typed: str, root: Path, allowed: str) -> list[str]:
    """Each key standing in prose without its braces, whatever hangs on it: a possessive, a
    plural, a quote mark, a hyphen and an English word. Only a key some form of the book
    has, so English holding an apostrophe or a colon is not one."""
    out, words = [], None
    for run in re.findall(r"[^\s\0{}|\[\]\"“”«»‘’`<>/…]+", typed):
        w = run.strip(EDGE_PUNCT)
        if not w.isascii() or w in allowed or not any(c in MARK_TOKENS + "_" for c in w):
            continue
        words = _vocabulary(root) if words is None else words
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
    if name not in _vocabulary(root) and name in _broken(root):
        return anywhere(root, name)         # refused there: no form of its own
    return _resolve(name, root)[0]


def _qualified(name: str, root: Path) -> tuple[Path, str]:
    """`chukchi:key` as that book and the key in it; any other name as this one's."""
    for stem, r in sorted(_once(_books, root).items(), key=lambda kv: -len(kv[0])):
        if name.startswith(stem + ":"):
            return r, name[len(stem) + 1:]
    return root, name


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
    book_, key = _qualified(name, root)
    if key != name:
        return anywhere(book_, key), False
    if line:
        return on_line(root, *line, name, printed=True), False
    if name not in _vocabulary(root) and (part := _broken(root).get(name)):
        return part, False                  # a line quoted as the page breaks it
    return anywhere(root, name), False


def expand(text: str, root: Path, allowed: str = "", markers: bool = False,
           line: tuple[str, str] | None = None) -> Expansion:
    """Prose with every name made its form, or why not.

    `allowed` is the text already stored where this goes: a form standing there may be kept
    as it is, and `{=…}` may correct one. `line` is a `(ref, line id)` the names are read
    off, as the print has it. `markers` lets the English's `{{printed|English}}` stand."""
    from .text import held
    with held():
        return _expand(text, root, allowed, markers, line)


@lru_cache(maxsize=64)
def _forms_in(text: str, root: Path) -> frozenset[str]:
    text = _nfd(text)
    return frozenset(text[a:b].strip("-!") for a, b in _segments(text, root))


def _expand(text: str, root: Path, allowed: str, markers: bool,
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
    refused += _typed_in(typed, root, old)
    refused += _bare_keys(typed, root, allowed)
    done = "".join(out)
    left = _MARKER.sub("", done) if markers else done
    if not refused and ("{" in left or "}" in left):
        refused.append("a brace that holds no name: a form is {key}")
    if refused:
        return Expansion(was, refused=list(dict.fromkeys(refused)))
    return Expansion(done, named, unprinted)


# ------------------------------------------------------------ files edited by hand

def naming(paths: Iterable[Path], root: Path, store: str) -> str:
    """What the names in a store's files stand for now: the part of a cache's key that the
    files themselves are not."""
    from .text import _digest
    said = []
    for p in paths:
        text = p.read_text(encoding="utf-8")
        if "{" in text:
            try:
                said.append(read(text, root, store, str(p)))
            except Unnamed as e:
                said.append(str(e))
    return _digest(said)


def plain(text: str) -> str:
    """`text` with `{=…}` as what it holds, and every other name left out."""
    return _NAME.sub(lambda m: _nfd(m[1][1:].strip()) if m[1].startswith("=") else "", text)


def read(text: str, root: Path, store: str, where: str = "") -> str:
    """A hand-edited file's text, each name in it made its form. `store` is the store's
    path under its text. Raises `Unnamed` with the line of every name that reaches no one
    word, and of a brace that holds none: a page shows neither."""
    if "{" not in text and "}" not in text:
        return text
    home, out, bad = _once(layout.store_text, root, store), [], []

    def form(m: re.Match) -> str:
        name = " ".join(m[1].split())
        if name.startswith("=") and name[1:].strip():
            return name[1:].strip()
        book_, key = _qualified(name, home)
        try:
            return " ".join([anywhere(book_, w) for w in key.split()] or [anywhere(book_, "")])
        except Unnamed as e:
            bad.append(f"{where}:{i}: {e}")
            return m[0]
    for i, line in enumerate(_nfd(text).split("\n"), 1):
        n = len(bad)
        out.append(_NAME.sub(form, line))
        left = _MARKER.sub("", out[-1])
        if len(bad) == n and ("{" in left or "}" in left):
            bad.append(f"{where}:{i}: a brace that holds no name: a form is {{key}}")
    if bad:
        raise Unnamed("; ".join(bad))
    return "\n".join(out)


def loose(text: str, root: Path, store: str, where: str = "") -> list[str]:
    """What a hand-edited file may not hold outside braces, by line: a rare form, and a key.
    A word a book prints and no key spells (`séance`) stands as printed; so does the title of
    a picture's file."""
    home = _once(layout.store_text, root, store)
    return [f"{where}:{i}: {why}"
            for i, line in enumerate(_nfd(text).split("\n"), 1)
            if not line.startswith("- image: ")
            for typed in (_NAME.sub("\0", line),)
            for why in (*(() if typed.isascii() else _typed_in(typed, home)),
                        *_bare_keys(typed, home, ""))]


def doubtful(text: str, root: Path, store: str, where: str = "") -> list[dict]:
    """Each `{=…}` that differs from a book's word in its marks alone, and is no book's
    word: a name from elsewhere, or a native word garbled."""
    if "{=" not in text:
        return []
    home = _once(layout.store_text, root, store)
    books = sorted(_books(home).items(), key=lambda kv: kv[1] != Path(home))
    out = []
    for i, line in enumerate(_nfd(text).split("\n"), 1):
        for m in _NAME.finditer(line):
            if not m[1].startswith("="):
                continue
            for a, b in _segments(m[1], home):
                w = m[1][a:b].strip("-!")
                if ordinary(w, home) or any(_printed(w, r) for _, r in books):
                    continue
                out += [{"at": f"{where}:{i}", "form": w, "like": f"{{{s}:{k}}}"}
                        for s, r in books if (k := _near(w, r))][:1]
    return out


def stored(text: str, root: Path, store: str) -> str:
    """`text` as a hand-edited file holds it: each rare form outside braces as the name
    `read` takes back to it, and what is in braces already as it stands."""
    home = _once(layout.store_text, root, store)
    others = {s: r for s, r in _books(home).items() if s != layout.stem(home)}

    def name(form: str) -> str:
        printed = False
        for pre, r in [("", home), *((s + ":", r) for s, r in others.items())]:
            k = key_of(form, r)
            if k and _vocabulary(r).get(k) == {form}:
                return f"{{{pre}{k}}}"
            printed = printed or _printed(form, r)
        parts = [p if ordinary(p, home) else name(p)
                 for p in (re.split("(-)", form) if "-" in form and not printed else ())]
        if parts and not any(p.startswith("{=") for p in parts):
            return "".join(parts)            # a compound of ours: `{ke'let}-folk`
        return form if printed else f"{{={form}}}"

    def keys(part: str) -> str:
        out, at = [], 0
        for a, b in _segments(part, home):
            form = part[a:b].strip("-!")
            if not ordinary(form, home):
                i = a + part[a:b].index(form)
                out += [part[at:i], name(form)]
                at = i + len(form)
        return "".join([*out, part[at:]])
    parts, at = [], 0
    for m in re.finditer(f"{_MARKER.pattern}|{_NAME.pattern}", text):
        parts += [keys(text[at:m.start()]), m[0]]
        at = m.end()
    return "".join([*parts, keys(text[at:])])
