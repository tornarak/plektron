"""The names a book prints that no entry covers for it, each asked about once.

Four rules find them, and none decides anything: a capital that opens no sentence, on words
the book never prints small; a Latin name of two words; a spelling an entry has for another
book alone; and a word whose dictionary row calls it a place, a people, an animal or a plant,
or means what an entry is called, or is an entry's name but for its marks. A name the book
spells like any other word (`Wolf` for a man, `wolverene` the animal) is found by none of
them.

Every rule reads the finished text (`text.Book`), so a corrected misprint reads as corrected.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from . import entities, russian
from .detectors import (
    _POSSESSIVE,
    EDGE_PUNCT,
    _base_lexicon,
    _ruled_english,
    opens_sentence,
    whole,
)

#: What a dictionary row's description may call a word that an entry could stand for.
CALLED = frozenset("""village town settlement fort camp river stream creek lake bay gulf strait
lagoon sea cape peninsula spit island islands mountain mountains hill crag tundra country
people tribe clan nation fish bird plant berry shrub tree root grass lichen mushroom animal
beast seal whale insect shell mollusk star constellation""".split())
#: Where the noun a description opens with ends.
_NOUN_ENDS = re.compile(r"[,;:(.]| (?:of|on|in|at|for|to|that|who|where|which|with|from|whose|"
                        r"called|given|by|used|opposite|between|as|said|near|made) ")
_ARTICLE = re.compile(r"^(?:a|an|the|any) ", re.I)
_WORD = re.compile(r"\S+")
#: A mark after which the next capital is no part of the same name.
_PARTS = re.compile(r"[,;:!?)\]”»’][.,¹²³⁴-⁹⁰]*$")
#: The classes whose names never stand without their capital.
_PROPER = {c for c, kind in entities.ENTITY_CLASSES.items()
           if kind in ("anthroponym", "toponym", "hydronym")}
_SUP = "¹²³⁰⁴⁵⁶⁷⁸⁹"
_BRACKET = re.compile(r"[(\[“„«]")
#: What makes a Russian word speech and no name (`обыскалъ-ли`), and a cry in any (`Га-га-га`).
_SPEECH = re.compile(r".*-(?:же|ли|ка|то|бы|таки)|(\w{1,3})(?:-\1\w{0,2})+", re.I)
#: A mark that opens speech or a remark, whose first word has a capital of its own.
_OPENS = re.compile(r"[(\[;:“„«,—–-]\s*$")
_CYRILLIC = re.compile(r"[Ѐ-ӿ]")
_NUMBER = re.compile(r"[\dIVXLCDM]+[a-z]?|№")
_INITIAL = re.compile(r"[^\W\d_]\.")
_GENUS, _SPECIES = re.compile(r"[A-ZÆŒ][a-zæœë]+"), re.compile(
    r"[a-zæœëäöü]+(?:us|a|um|is|ii|ae|æ|ns|ops|ix|ax)")


class Block(NamedTuple):
    ref: str
    caption: bool
    text: str
    lines: tuple[tuple[int, str], ...]      # where each word starts, and its line

    def line(self, at: int) -> str:
        return next((ln for s, ln in reversed(self.lines) if s <= at), "")


def _blocks(root: Path) -> list[Block]:
    from .paths import all_refs
    from .text import book
    b, out = book(root), []
    for ref in b.refs:
        for block in b.page(ref)["blocks"]:
            starts, at, words = [], 0, [w for w in block["words"] if w["text"]]
            for w in words:
                if w["at"]:                                  # none on a word a ruling put in
                    starts.append((at, w["at"][0][0]))
                at += len(w["text"]) + 1
            caption = block["kind"] == "caption"
            if caption:
                starts = [(0, f"fig:{ref}/{block['zone']}")]
            out.append(Block(ref, caption, " ".join(w["text"] for w in words), tuple(starts)))
    for ref in sorted({*all_refs(root, "gt/fig")} - {*b.refs}):      # plates
        out += [Block(ref, True, c["text"], ((0, f"fig:{ref}/{z}"),))
                for z, c in b.captions(ref).items()]
    return out


def _core(token: str) -> str:
    return _POSSESSIVE.sub("", token.strip(EDGE_PUNCT))


@lru_cache(maxsize=65536)
def _key(word: str) -> str:
    return russian.lemma(word)[0].lower()


class _Words(NamedTuple):
    small: set[str]                 # what the book prints without a capital, anywhere
    native: frozenset[str]
    known: set[str]                 # the English dictionary's words

    def ordinary(self, word: str) -> bool:
        return _key(word) in self.small

    def unknown(self, word: str) -> bool:
        """Is it a word no dictionary has, so that a sentence's head is no reason to doubt it?
        Never a Russian one, whose dictionary has too few of a verb's forms."""
        return not self.ordinary(word) and not russian.is_prose(word) and not any(
            p.lower() in self.known for p in re.split(r"[-'’]", word))


class _Token(NamedTuple):
    at: int                         # where its core starts and ends
    end: int
    printed: str
    core: str


def _tokens(text: str) -> Iterator[_Token]:
    for m in _WORD.finditer(text):
        core = _core(m.group())
        at = m.start() + m.group().find(core)
        yield _Token(at, at + len(core), m.group(), core)


def _names(b: Block, hits: list[tuple[int, int]], w: _Words) -> Iterator[tuple[str, int, bool, str]]:
    """The names one block prints outside `hits`: `(name, where, sure, why)`. One that is
    not `sure` stands only where any word would have a capital."""
    run: list[_Token] = []
    tokens = [*_tokens(b.text), _Token(len(b.text), len(b.text), "", "")]
    for t, then in zip(tokens, [*tokens[1:], None], strict=True):
        covered = any(t.at < z and a < t.end for a, z in hits)
        capital = len(t.core) > 1 and t.core[0].isupper() and t.core[1:] != t.core[1:].upper()
        named = (capital or _initial(t)) and not covered and not _SPEECH.fullmatch(t.core) \
            and not {t.core, *t.core.split("’")[:1]} & w.native       # `Кука́lђон’а`, declined
        if named and run and (_BRACKET.match(t.printed)
                              or _russian(t.core) != _russian(run[-1].core)):
            yield from _name(b, run, "", None, w)
            run = []
        if named:
            run.append(t)
            if not _ends(t, then, w):
                continue
            after = None
        else:
            after = None if covered else t
        yield from _name(b, run, after.core if after else "", after, w)
        run = []


def _russian(word: str) -> bool:
    return bool(_CYRILLIC.search(word))


def _ends(t: _Token, then: _Token, w: _Words) -> bool:
    """Is what comes after this capital no part of its name? A full stop ends one, but not a
    short word's, which may be an abbreviation, unless an ordinary word is next."""
    p = t.printed
    return bool(_PARTS.search(p)) or p[-1] in _SUP or (p.endswith(".") and (
        len(t.core) > 3 or (len(t.core) > 1 and not _initial(then) and w.ordinary(then.core))))


def _name(b: Block, name: list[_Token], follows: str, after: _Token | None, w: _Words
          ) -> Iterator[tuple[str, int, bool, str]]:
    """What a run of capitals names, if anything, given the word after it."""
    def heads(t: _Token) -> bool:
        before = re.sub(rf"[{_SUP}]+\s*$", "", b.text[:t.at])        # `America.⁵ The`, `¹ Even`
        return opens_sentence(before, len(before)) or bool(_OPENS.search(before))
    if after and len(name) == 1 and _SPECIES.fullmatch(follows) and (
            _initial(name[0]) or (name[0].printed.lstrip("([") == name[0].core
                                  and _GENUS.fullmatch(name[0].core)
                                  and not w.ordinary(name[0].core) and follows not in w.known)):
        yield b.text[name[0].at:after.end], name[0].at, True, "latin"
        return
    while name and w.ordinary(name[0].core) and (len(name[0].core) < 4 or heads(name[0])):
        name = name[1:]
    while name and _initial(name[-1]):
        name = name[:-1]
    ordinary, number = [w.ordinary(x.core) for x in name], _NUMBER.fullmatch(follows)
    if not name or (all(ordinary) and (len(name) == 1 or number)) \
            or (b.caption and any(ordinary)) \
            or (len(name) == 1 and name[0].printed.endswith(".") and number):
        return          # an ordinary word; a caption's title in capitals; `Vol. IV`
    yield (b.text[name[0].at:name[-1].end], name[0].at,
           len(name) > 1 or not heads(name[0]) or w.unknown(name[0].core), "text")


def _initial(t: _Token) -> bool:
    return bool(_INITIAL.fullmatch(t.printed.lstrip("(["))) and t.core.isupper()


def _of_other_books(root: Path) -> dict[str, list[dict]]:
    """An index of the spellings entries have for another book and not for this one."""
    from .layout import stem
    own, idx = stem(root), {}
    for p in sorted(entities.ent_dir(root).glob("*/*.md")):
        if p.parent.name == entities.DISAMBIG:
            continue
        rec = entities.parse(p.read_text(encoding="utf-8"), where=str(p), root=root)
        for t in rec["aliases"]:
            if t["text"] not in ("", own) and t["scope"] != entities.UNPRINTED:
                idx.setdefault(t["form"], []).append(
                    {"id": rec["id"], "lang": t["lang"], "auto": t["auto"],
                     "scope": t["scope"], "approved": entities.approved(rec), "word": "",
                     "lead": ""})
    return idx


def _said(root: Path, idx: dict[str, list[dict]]) -> Iterator[tuple[str, list[str], list[str]]]:
    """The dictionary's words that an entry could stand for and none does: each with its
    spellings, and the entries called what it means, or spelt like it but for its marks."""
    from .entity_batch import fold
    from .rulings import dictionary, headword
    said = dictionary(root)
    spelt = defaultdict(list)
    for f in said:
        spelt[headword(said, f)].append(f)
    called = defaultdict(set)
    for f, claims in idx.items():
        called[f.lower()] |= {c["id"] for c in claims}
    alike = defaultdict(set)
    for f, claims in idx.items():
        if f[:1].isupper() and len(fold(f)) > 3:
            alike[fold(f)] |= {c["id"] for c in claims}
    near = {f: alike[fold(f)] for f in said
            if f[:1].isupper() and f not in idx and fold(f) in alike}
    for head, forms in spelt.items():
        if head not in said or any(f in idx for f in forms):
            yield from ((f, [], sorted(near[f])) for f in forms if f in near)
            continue
        m = said[head]
        first = _ARTICLE.sub("", _NOUN_ENDS.split(m.description)[0].strip(' "“”')).lower()
        gloss = _ARTICLE.sub("", m.gloss.strip(" .,;")).lower()
        entries = sorted(called.get(gloss, set()) | called.get(first, set())
                         | {i for f in forms for i in near.get(f, ())})
        # "the root of the noun": a part of a word, where "an edible root" is a plant's.
        if entries or (first != "root" and (first.split() or [""])[-1] in CALLED):
            yield head, [f for f in forms if f != head], entries


def _together(names: dict[str, list]) -> dict[str, list[str]]:
    """`{name: its other cases}`: a Russian name's, by the declension that reaches most."""
    reach = {n: [v for v in russian.variants(n) if v != n and v in names] for n in names
             if all(russian.is_prose(w) for w in re.split(r"[ -]", n))}
    out, taken = {}, set()
    for n in sorted(names, key=lambda n: (-len(reach.get(n, ())), -len(names[n]))):
        if n not in taken:
            out[n] = [v for v in reach.get(n, ()) if v not in taken]
            taken |= {n, *out[n]}
    return out


def unlisted(root: Path, refs: list[str] | None = None) -> list[dict]:
    """The open questions, in the pages' order: `{form, ref, line, count, why, entries,
    spellings}`. `refs` says which pages are asked about; what is an ordinary word is the
    whole book's to say."""
    from .evidence import native_forms
    from .rulings import no_entry
    root = Path(root)
    blocks, none = _blocks(root), no_entry(root)
    idx = entities.alias_index(entities.load(root))
    others = _of_other_books(root)
    w = _Words({_key(c) for b in blocks for m in _WORD.finditer(b.text)
                if (c := _core(m.group()))[:1].islower()},
               native_forms(root),
               _base_lexicon(root) | _ruled_english(root))
    asked = [b for b in blocks if refs is None or b.ref in refs]
    found: dict[str, list[tuple[Block, int, bool, str]]] = defaultdict(list)
    entries: dict[str, set[str]] = defaultdict(set)
    printed: dict[str, str] = {}            # another book's spelling, as this one prints it
    where: dict[str, list[tuple[Block, int]]] = defaultdict(list)
    ours, theirs = entities.matcher(idx), entities.matcher(others)
    for b in asked:
        for m in _WORD.finditer(b.text):
            where[_core(m.group())].append((b, m.start()))
        hits = [(h["start"], h["end"]) for h in entities.match(b.text, idx, ours)]
        for h in entities.match(b.text, others, theirs):
            if h["form"][:1].isupper() and h["text"][:1].islower() \
                    and {entities.split_id(i)[0] for i in h["ids"]} <= _PROPER:
                continue                    # `Сухая`, a river there and "dry" here
            if not any(h["start"] < z and a < h["end"] for a, z in hits):
                name = printed.setdefault(h["form"], b.text[h["start"]:h["end"]])
                found[name].append((b, h["start"], True, "other book"))
                entries[name] |= {*h["ids"]}
                hits.append((h["start"], h["end"]))
        for name, at, sure, why in _names(b, hits, w):
            found[name].append((b, at, sure, why))

    rows = []

    def row(form: str, at: list, why: str, spellings: list[str]) -> None:
        if not {form, *spellings} & none:
            b, start = min(at, key=lambda x: x[0].ref)[:2]
            rows.append({"form": form, "ref": b.ref, "line": b.line(start), "count": len(at),
                         "why": why, "entries": " ".join(sorted(entries[form])),
                         "spellings": " · ".join(spellings)})
    for name, cases in _together(found).items():
        at = [x for n in (name, *cases) for x in found[n]]
        if any(x[2] for x in at):
            row(name, at, at[0][3], cases)
    for head, spellings, meant in _said(root, idx):
        at = [x for f in (head, *spellings) for x in
              (where.get(f, ()) if " " not in f else _phrase(f, asked))]
        if at and head not in found:
            entries[head] |= {*meant}
            row(head, at, "dictionary", spellings)
    return sorted(rows, key=lambda r: (r["ref"], r["form"]))


def _phrase(form: str, blocks: list[Block]) -> list[tuple[Block, int]]:
    rx = whole(form)
    return [(b, m.start()) for b in blocks for m in rx.finditer(b.text)]
