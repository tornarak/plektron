"""The letters a book's key explains, and which character stands for each.

A reader proposes the character (`harness/apparatus_read.py`); **which one it is, the editor
rules, letter by letter**, looking at each cut from the scan (`sheet`). Until every letter has
their word nothing of it is in force and no page is dealt to a reader (`unready`): a file in
`config/` binds at once, and a page read under a wrong letter is wrong throughout.

`notation` is what the ruled letters change of the workspace's keying rules. A letter this book
prints may be one the workspace takes for a slip of another (`tier1_traps`), so it is taken out of
every table that says so, each with the reason `keying.rules` asks for.
"""
from __future__ import annotations

import base64
import html
import io
import json
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

from . import apparatus_read as A
from . import keying
from .atomic import write_atomic
from .paths import scan_for

NAME = "alphabet"
#: The tables that call a character a slip for another.
SLIPS = ("lookalikes", "tier1_traps", "lookalike_chars", "lookalike_greps")
SHEET = "letters.html"
#: How much of the page is shown round a letter, in page pixels at 300 dpi.
AROUND = (260, 60)


def chars(codes: list[str]) -> str:
    return "".join(chr(int(c[2:], 16)) for c in codes)


def names(codes: list[str]) -> str:
    return " + ".join(unicodedata.name(c, "no name") for c in chars(codes))


def waiting(root: Path = Path(".")) -> list[str]:
    """The printed letters nobody has ruled, `?` for one no reader could name."""
    if A.load(NAME, root) is None:
        return []
    a, b = A._sound(NAME, root)
    have, out = A.answers(NAME, root), []
    for i, j in A.pairs(NAME, a["entries"], b["entries"]):
        said = have.get(str(i + 1) if i is not None else f"+{j + 1}", {})
        if not A.ruled(said):
            out.append((a["entries"][i] if i is not None else b["entries"][j])["printed"])
    return out


def unready(root: Path = Path(".")) -> str:
    """Why no page of the book may be read yet, or nothing: a key was read and its letters are
    not in force."""
    if A.load(NAME, root) is None:
        return ""
    try:
        left, ruled = waiting(root), A.entries(NAME, root)
    except ValueError as e:                 # one reading, or answers to another
        return str(e)
    if left:
        return (f"{len(left)} of the letters the book's key explains wait for the editor "
                f"({' '.join(left)}). `harness apparatus letters` shows them")
    p = Path(root) / "edition" / A.STORE[NAME][0]
    stored = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if stored and (not (stored.get("source") or {}).get("resp")
                   or [s["codepoint"] for s in stored["sorts"]]
                   == [" ".join(e["codepoints"]) for e in ruled]):
        return ""
    return ("the book's letters are ruled and not in force. `harness apparatus accept "
            f"{NAME} --commit` puts them in")


def turned_down(root: Path = Path(".")) -> dict[str, str]:
    """`{character: the one ruled in its place}`, for a character a reader proposed and the
    editor did not take. What one reader saw there the next may type."""
    a, b = A._sound(NAME, root)
    have, out = A.answers(NAME, root), {}
    for i, j in A.pairs(NAME, a["entries"], b["entries"]):
        read = [d["entries"][k]["codepoints"] for d, k in ((a, i), (b, j)) if k is not None]
        said = have.get(str(i + 1) if i is not None else f"+{j + 1}", {})
        took = said.get("codepoints") or read[0]
        for codes in read:
            if len(codes) == len(took) and not said.get("gone"):    # a letter, and its marks
                out |= {chars([c]): chars([to]) for c, to in zip(codes, took, strict=True)
                        if c != to}
    return out


def notation(rows: list[dict], root: Path = Path("."),
             instead: dict[str, str] | None = None) -> dict:
    """The book's `config/keying.json` for these letters, laid over the workspace's; `{}` where
    they change nothing. `instead` is `turned_down`'s."""
    ws, out, why = keying.workspace_rules(root), {}, {}

    def put(table: str, *path: str, value, because: str) -> None:
        at = out.setdefault(table, {})
        for k in path[:-1]:
            at = at.setdefault(k, {})
        at[path[-1]] = value
        why[".".join((table, *path))] = because

    for e in rows:
        because = f"{e['ref']}: \"{e['gloss']}\", ruled by the editor"
        glyphs = unicodedata.normalize("NFD", chars(e["codepoints"]))
        for c in glyphs:
            if c.isascii():
                continue
            if c not in ws.inventory:
                put("inventory", c, value=unicodedata.name(c, "no name"), because=because)
            for table in SLIPS:
                if c in getattr(ws, table):
                    put(table, c, value={"_delete": "a letter of this notation"},
                        because=because)
        base = ""
        for c in glyphs:
            if not unicodedata.combining(c):
                base = c
                continue
            if base in ws.orthographic_bases.get(c, ""):
                put("orthographic_bases", c, base, because=because,
                    value={"_delete": "a letter of this notation"})
            if c in ws.mark_license and base not in ws.mark_license[c]:
                put("mark_license", c, base, value=f"{base}{c}, a letter of the key",
                    because=because)
    own = {c for e in rows for c in chars(e["codepoints"])}
    for c, to in (instead or {}).items():
        # One that is a letter of the notation, here or in every book, is never a slip. Nor does
        # a plain character ruled in its place say what it is in a word: the workspace does.
        if (c.isascii() or to.isascii() or c in own or c in ws.inventory
                or ws.tier1_traps.get(c) == to):
            continue
        because = f"read by one reader for {to}, which the editor ruled"
        put("tier1_traps", c, value=to, because=because)
        put("lookalike_greps", c, value=f"U+{ord(c):04X} traps U+{ord(to):04X}", because=because)
    return {**out, "_why": why} if out else {}


def keys(rows: list[dict], root: Path = Path(".")) -> dict:
    """The book's `config/handle.json` where these letters need one: the workspace's table
    whole, since that file is never read in part, and a token for each letter it lacks. `{}`
    where every letter has its key.

    **It goes in with the notation, never after**: a text whose inventory has a letter with no
    token stops every command that reads the workspace's books. A small capital's token is its
    letter and `_`, as the others' are; any other's is the first letter of what the key says of
    it, and a digit. The editor may put a better one in the file."""
    from .layout import shared
    from .marks import HANDLE, MARK_TOKENS
    doc = json.loads(shared(Path(root), HANDLE).read_text(encoding="utf-8"))
    ws, tokens, new = keying.workspace_rules(root), dict(doc["tokens"]), {}
    for e in rows:
        for c in unicodedata.normalize("NFD", chars(e["codepoints"])):
            if c.isascii() or c in tokens or c in ws.inventory:
                continue
            small = re.fullmatch(r"LATIN LETTER SMALL CAPITAL ([A-Z])", unicodedata.name(c, ""))
            if unicodedata.category(c).startswith("M"):
                free = list(MARK_TOKENS)
            else:
                stems = dict.fromkeys(re.findall(r"[a-z]", (e["gloss"] or "").lower()
                                                 + "abcdefghijklmnopqrstuvwxyz"))
                free = [f"{small[1].lower()}_"] if small else []
                free += [f"{x}_{n}" for x in stems for n in range(1, 10)]
            tokens[c] = new[c] = next((t for t in free if t not in tokens.values()), "")
            if not new[c]:
                raise ValueError(
                    f"U+{ord(c):04X} {unicodedata.name(c, '')} can have no key: a mark's is one "
                    f"character, and all of {MARK_TOKENS} are taken. The keys need another "
                    "(marks.MARK_TOKENS) before this mark goes in; nothing is written")
    if not new:
        return {}
    return {**doc, "_about": "The lexicon key of this book: the workspace's table whole "
                             "(jesup/config/handle.json has what each part means), with a token "
                             f"for the letters its own key adds: {' '.join(new)}.",
            "tokens": tokens}


def loads(root: Path, keyed: dict, table: dict) -> None:
    """Refuse a notation the book, and so every book beside it, would not load with: it is
    tried whole on a copy of the settings before a file is written."""
    from .layout import workspace_root
    from .marks import handle_table
    root = Path(root).resolve()
    ws = workspace_root(root)
    with tempfile.TemporaryDirectory() as d:
        book = Path(d) / "ws" / root.name
        book.mkdir(parents=True)
        if ws:
            shutil.copyfile(Path(ws) / "workspace.json", book.parent / "workspace.json")
            shutil.copytree(Path(ws) / "config", book.parent / "config")
        shutil.copyfile(root / "project.json", book / "project.json")
        if (root / "config").exists():
            shutil.copytree(root / "config", book / "config")
        (book / "config").mkdir(exist_ok=True)
        for name, doc in (("keying.json", keyed), ("handle.json", table)):
            if doc:
                (book / "config" / name).write_text(json.dumps(doc), encoding="utf-8")
        try:
            keying.rules(book)
            handle_table(book)
        except ValueError as e:
            raise ValueError(f"the letters cannot go in, and nothing is written: "
                             f"{str(e).replace(d + '/', '')}") from None


def now(codes: list[str], root: Path = Path(".")) -> str:
    """What the workspace makes of these characters today, in a sentence."""
    ws, out = keying.workspace_rules(root), []
    glyphs = unicodedata.normalize("NFD", chars(codes))
    for c in glyphs:
        if (to := ws.tier1_traps.get(c)) is not None:
            out.append(f"{c} is taken for a slip of {to}")
        elif c in ws.lookalikes or c in ws.lookalike_chars:
            out.append(f"{c} is taken for a slip")
        elif not c.isascii() and c not in ws.inventory:
            out.append(f"{c} is new")
    if len(glyphs) > 1 and glyphs[0] in ws.orthographic_bases.get(glyphs[1], ""):
        out.append(f"{glyphs} is known only in European names")
    return "; ".join(out) or ("a plain letter" if glyphs.isascii() else "a letter already")


def _cut(e: dict, root: Path) -> str:
    """The letter where it stands in its line, ringed, as a data URL."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = e["box"]
    with Image.open(scan_for(e["ref"], root)) as im:
        im = im.convert("RGB")
        box = (max(0, x0 - AROUND[0]), max(0, y0 - AROUND[1]),
               min(im.width, x1 + AROUND[0]), min(im.height, y1 + AROUND[1]))
        cut = im.crop(box)
    ImageDraw.Draw(cut).rectangle((x0 - box[0] - 4, y0 - box[1] - 4, x1 - box[0] + 4,
                                   y1 - box[1] + 4), outline=(210, 30, 20), width=3)
    cut = cut.resize((cut.width * 2, cut.height * 2), Image.NEAREST)
    buf = io.BytesIO()
    cut.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


_PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><title>Letters to rule</title>
<style>:root{color-scheme:light}body{font:17px/1.45 system-ui,sans-serif;margin:32px auto;
max-width:1240px;padding:0 20px;color:#000;background:#fff}table{border-collapse:collapse;width:100%}
td,th{border:1px solid #000;padding:10px 12px;text-align:left;vertical-align:top}
img{display:block;max-width:560px}.c{font-size:48px;line-height:1.2;font-family:"Charis SIL",
"Gentium Plus","Noto Serif",serif}.n{font-size:14px}</style><h1>Letters to rule</h1>"""


def sheet(root: Path = Path(".")) -> Path:
    """Every letter of the key, cut from the scan beside the character proposed for it."""
    a, b = A._sound(NAME, root)
    have, esc, rows = A.answers(NAME, root), html.escape, []
    for i, j in A.pairs(NAME, a["entries"], b["entries"]):
        item = str(i + 1) if i is not None else f"+{j + 1}"
        read = [d["entries"][k] for d, k in ((a, i), (b, j)) if k is not None]
        said = have.get(item, {})
        shown = []
        for e in {tuple(e["codepoints"]): e for e in read}.values():
            codes = e["codepoints"]
            shown.append(
                f'<div class="c">{esc(chars(codes)) or "?"}</div><div class="n">'
                f'{" ".join(codes) or "no character proposed"}<br>{esc(names(codes))}'
                f'<br>Now: {esc(now(codes, root)) if codes else ""}</div>')
        state = ("no such letter" if said.get("gone") else
                 " ".join(said["codepoints"]) if said.get("codepoints") else
                 "right as proposed" if said.get("right") else "<b>to rule</b>")
        rows.append(f'<tr><td>{item}</td><td><img src="{_cut(read[0], root)}" alt=""></td>'
                    f'<td>{"<hr>".join(shown)}</td><td>{esc(read[0]["gloss"] or "")}</td>'
                    f"<td>{state}</td></tr>")
    says = "".join(f"<p>{esc(s['text'])} <small>({s['ref']})</small></p>" for s in a["says"])
    p = Path(root) / A.DIR / SHEET
    write_atomic(p, f"{_PAGE}{says}<table><tr><th>No.<th>On the page<th>Proposed<th>What the key "
                    f"says<th>Ruled</tr>{''.join(rows)}</table></html>\n")
    return p
