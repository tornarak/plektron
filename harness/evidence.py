"""What a ruling rests on: the places in the book that decide a row, for whoever reads it
over or answers its question. Read off the finished text (`search.passages`), so a word broken
over a line is whole and a corrected misprint reads as corrected."""
from __future__ import annotations

import re
from functools import cached_property
from pathlib import Path

from .refs import ref_of_line

#: Places shown for one row, and characters of a block's text either end.
MOST, ENDS = 3, 300


class Book:
    """One book's text, read once for as many rows as are asked about."""

    def __init__(self, root: Path):
        from .search import passages
        self.root = Path(root)
        self.passages = passages(self.root)
        self._lines: dict[str, list[dict]] = {}
        self._words = None
        self._called: dict[str, list[dict]] | None = None

    @cached_property
    def hung(self):
        """What there is to say of the pictures (`picture_text.Hung`)."""
        from .picture_text import Hung
        return Hung(self.root)

    def lines(self, ref: str) -> list[dict]:
        if ref not in self._lines:
            from .rulings_db import _page
            self._lines[ref] = _page(self.root, ref)
        return self._lines[ref]

    def quoted(self, note: str) -> list[dict]:
        """Where the book prints the words a note quotes, one place for each quote."""
        from .rulings import quotes
        out = []
        for q in quotes(note):
            piece = max(re.split(r"\s*(?:…|\.\.\.)\s*|\s+/\s+", q), key=len, default="").strip()
            if piece:
                rx = re.compile(re.escape(piece), re.IGNORECASE)
                if hit := next((h for p in self.passages for h in self._hits(p, rx)), None):
                    out.append(hit)
        return out

    @staticmethod
    def _hits(p: dict, rx: re.Pattern):
        from .search import _hits
        return _hits(p, rx, "")

    def standing(self, form: str, most: int = MOST) -> list[dict]:
        from .search import standing
        return standing(self.passages, [form], ("", -1))[0]["hits"][:most]

    def round(self, line: str, by: int = 1) -> str:
        """A line and the ones either side of it, ` / ` where the print breaks."""
        if line.startswith("fig:"):
            from .text import book
            got = book(self.root).captions(ref_of_line(line)).get(line.rpartition("/")[2])
            return got["text"] if got else ""
        rows = self.lines(ref_of_line(line))
        at = next((i for i, r in enumerate(rows) if r.get("line_id") == line), None)
        return "" if at is None else _joined(rows[max(0, at - by):at + by + 1])

    def between(self, first: str, last: str) -> str:
        rows = self.lines(ref_of_line(first))
        ids = [r.get("line_id") for r in rows]
        if first not in ids or last not in ids:
            return ""
        text = _joined(rows[ids.index(first):ids.index(last) + 1])
        return text if len(text) <= 2 * ENDS else f"{text[:ENDS]} … {text[-ENDS:]}"

    def turn(self, page: str) -> list[str]:
        """The last lines of body text before a page and the first of it."""
        from .generate import text_neighbour
        prev = text_neighbour(page, self.root, -1)
        out = []
        if prev:
            out.append(f"{prev} ends: {_joined(self._body(prev)[-2:])}")
        return [*out, f"{page} opens: {_joined(self._body(page)[:2])}"]

    def broken(self, ref: str) -> dict[str, str]:
        """`{"stock- / ings": "stockings"}`: each word a line end breaks on the page, as
        `round` shows it, with what the text has settled it is."""
        from .detectors import EDGE_PUNCT
        from .text import book
        out = {}
        for w in (w for b in book(self.root).page(ref)["blocks"] for w in b["words"]):
            if w.get("join") and len(w["at"]) > 1:
                first, *_, last = (said for _, _, said in w["at"])
                out[f"{first.lstrip(EDGE_PUNCT)} / {last.rstrip(EDGE_PUNCT)}"] = \
                    w["text"].strip(EDGE_PUNCT)
        return out

    def called(self, *forms: str) -> list[dict]:
        """The quoted words the book sets beside any of these forms, anywhere (`called`):
        `{text, at}`, each once."""
        if self._called is None:
            self._called = called(self.passages, native_forms(self.root))
        out: dict[str, dict] = {}
        for f in forms:
            for x in self._called.get(f, ()):
                had = out.setdefault(x["text"].casefold().strip(" ,.;"), {**x, "at": []})
                had["at"] += [p for p in x["at"] if p not in had["at"]]
        return list(out.values())

    def phrases(self, *forms: str) -> list[dict]:
        """The phrases any of these forms stands in that the book translates whole:
        `{form, text, at}`."""
        self.called()
        return [{"form": f, **x} for f, said in (self._called or {}).items()
                if " " in f and {*forms} & {*f.split()} for x in said]

    def halves(self, word: str) -> list[str]:
        """How the books print the two halves of a hyphened word away from a line end."""
        from .hyphens import parts, printed
        if "-" not in word:
            return []
        if self._words is None:
            self._words = printed(self.root)
        return [f"{k.replace('_', ' ')}: {v}" for k, v in
                parts(*word.rsplit("-", 1), self._words).items() if v]

    def _body(self, ref: str) -> list[dict]:
        from .text import book
        return [r for r in book(self.root).lines(ref)
                if str(r.get("zone") or "").startswith("MainZone")]


def _joined(rows: list[dict]) -> str:
    return " / ".join(t for r in rows if (t := (r.get("text") or "").strip()))


def _calls(said: list[dict]) -> str:
    return " · ".join(f"“{x['text']}” {', '.join(dict.fromkeys(p for p, _ in x['at']))}"
                      for x in said)


def _at(h: dict) -> str:
    return f"{h['page']} l{h['line']}: {h['text']}"


def of(book: Book, table: str, r: dict) -> list[str]:
    """The places a row of `table` rests on, each with its page."""
    if table in ("language", "dictionary", "compound", "as_printed", "entity_link") and not r.get("line"):
        said = [f"the book calls it: {s}" for s in [_calls(book.called(r["form"]))]
                if s and table == "dictionary"]
        most = MOST + 1 + len(said)
        said += [_at(h) for h in book.quoted(r.get("note", ""))]
        said += [_at(h) for h in book.standing(r["form"])]
        if r.get("word"):
            said += [f"{r['word']}, {_at(h)}" for h in book.standing(r["word"], 1)]
        if r.get("same_as"):
            from .rulings_db import root_of
            stem, _, form = r["same_as"].partition(":")
            said.insert(0, f"{r['same_as']}, " + next((_at(h) for h in Book(
                root_of(book.root, stem)).standing(form, 1)), "which its book does not print"))
        return list(dict.fromkeys(said))[:most]
    if table == "picture_text":
        a = book.hung.about(r["picture"])
        return [f"{a['ref'] or a['entry']}: {a['caption'] or a['gloss'] or 'no caption'}",
                f"the picture: {a['look'] or 'not here'}"]
    if table == "hyphen":
        return [_at(h) for h in book.standing(r["word"])] + book.halves(r["word"])
    if table == "band":
        return [f"{ref_of_line(r['first'])}: {book.between(r['first'], r['last'])}"]
    if table == "page_join":
        return book.turn(r["page"])
    if table == "note_runover":
        ref = ref_of_line(r["line"])
        return [f"{ref}: {book.round(r['line'], 0)}"]
    line = r.get("line") or r.get("first") or ""
    return [f"{ref_of_line(line)}: {book.round(line)}"] if line else []


# --- what the book calls a word -------------------------------------------------------

_QUOTED = re.compile(r"[“„«]([^“”„«»]{1,160})[”“»]")
#: What may stand between a word and the quoted words that translate it.
_LINK = (r"(?:(?:literally|or|and|also|i\. e\.|that is|meaning|signif\w+|буквально|или|т\. е\.|"
         r"значитъ|то есть)[,:]?\s*)")
_AHEAD = re.compile(rf"[\s,;(\[—=–-]*{_LINK}*[(\[“„«]*$")
#: Speech, not a meaning: it opens after a colon or a full stop; or, a sentence with its own
#: mark, after a comma or a dash (`said Kele, “Go away!”`).
_SPOKEN = re.compile(r"(?::|(?<!i\. e)\w[\u0300-\u036f]*\.)\s*$")
_EXCLAIMED = re.compile(r"[!?…]$|[.!?…] \S")
_APART = re.compile(r"[,;—–]\s*$")
_AFTER = re.compile(r"[,.;]?\s*[(\[]\s*")


def native_forms(root: Path) -> frozenset[str]:
    """Every native form of the book: what its pages print, but what is ruled to be none."""
    from .detectors import EDGE_PUNCT, native_corpus_context
    from .langs import is_tier1
    from .layout import native_langs
    from .rulings import languages
    native = native_langs(root)
    lang = {f: any(is_tier1(c, native) for c in said.split())
            for f, (said, _) in languages(root).items()}
    return frozenset({f for r in native_corpus_context(root)
                      if lang.get(f := r["token"].strip(EDGE_PUNCT), True)}
                     | {f for f, yes in lang.items() if yes})


def called(passages: list[dict], native: frozenset[str]) -> dict[str, list[dict]]:
    """`{form: [{text, at}]}`: every quoted piece the book sets beside a native word, each
    once, `at` the places it stands at. Several native words running have it together, as
    the one phrase they are, and none of them has it alone.

    A floor: a meaning given without quotation marks is not found."""
    from bisect import bisect_right
    from itertools import accumulate

    from .detectors import EDGE_PUNCT
    out: dict[str, dict[str, dict]] = {}

    def run(words: list[str]) -> str:
        """The native words at the head of these, up to a mark that parts them."""
        got = []
        for w in words:
            if (form := w.strip(EDGE_PUNCT)) not in native:
                break
            got.append(form)
            if w.rstrip("’”“»)]*†‡¹²³⁴⁵⁶⁷⁸⁹")[-1:] in {*",;:.!?"} or w[-1:] in {*")]"}:
                break
        return " ".join(got)

    def ending(words: list[str]) -> str:
        """The native words these end with."""
        got: list[str] = []
        for w in reversed(words):
            form = w.strip(EDGE_PUNCT)
            if form not in native or (got and w[-1:] in {*",;:.!?)]”»"}):
                break
            got.append(form)
            if w[0] in "([":
                break
        return " ".join(reversed(got))

    for p in passages:
        text = " ".join(p["words"])
        if not _QUOTED.search(text):
            continue
        starts = [0, *accumulate(len(w) + 1 for w in p["words"])]
        ends = list(accumulate(n for *_, n in p["at"]))
        last, last_end = "", -1
        for m in _QUOTED.finditer(text):
            before = text[max(0, m.start() - 120):m.start()]
            said = m[1].strip()
            if all(w.strip(EDGE_PUNCT) in native for w in said.split()):
                continue                         # it is Chukchi itself
            head = _AHEAD.sub("", before)
            tail = _AFTER.match(text, m.end())
            follows = run(text[tail.end():tail.end() + 120].split()) if tail else ""
            # `“spirits” (keˊlet) or “voices” (…)`: what a word in brackets follows is its own.
            form = (ending(head.split()[-6:])
                    if not follows or before.rstrip()[-1:] in {*"(["} else follows)
            if not form and last and not re.sub(_LINK, "", text[last_end:m.start()]).strip(" ,;[(”“»"):
                form = last                      # `“people,” “folk”`
            if " " not in form and (_SPOKEN.search(before) or (
                    _EXCLAIMED.search(said) and _APART.search(before))):
                form = ""                        # one word, and somebody of that name speaks
            last, last_end = form, m.end()
            if not form:
                continue
            ref, line, *_ = p["at"][bisect_right(ends, bisect_right(starts, m.start()) - 1)]
            rec = out.setdefault(form, {}).setdefault(
                " ".join(re.findall(r"\w+", said.casefold())), {"text": said, "at": []})
            if [ref, line] not in rec["at"]:
                rec["at"].append([ref, line])
    return {f: list(v.values()) for f, v in out.items()}
