"""What a ruling rests on: the places in the book that decide a row, for whoever reads it
over or answers its question. Read off the finished text (`search.passages`), so a word broken
over a line is whole and a corrected misprint reads as corrected."""
from __future__ import annotations

import re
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
            got = book(self.root).captions(ref_of_line(line)).get(line.removeprefix("fig:"))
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


def _at(h: dict) -> str:
    return f"{h['page']} l{h['line']}: {h['text']}"


def of(book: Book, table: str, r: dict) -> list[str]:
    """The places a row of `table` rests on, each with its page."""
    if table in ("language", "dictionary", "compound", "as_printed") and not r.get("line"):
        said = [_at(h) for h in book.quoted(r.get("note", ""))]
        said += [_at(h) for h in book.standing(r["form"])]
        if r.get("word"):
            said += [f"{r['word']}, {_at(h)}" for h in book.standing(r["word"], 1)]
        return list(dict.fromkeys(said))[:MOST + 1]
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
