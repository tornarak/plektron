"""The edition's English translation of a text whose prose is not English.

**A translation is apparatus, at `#llm`, and never more**: a model's English, which
nobody here can ratify against the source (`docs/multitext.md`, "The English
translation"). It lives in `edition/translations/<stem>-PP-NNN.json`, tracked, because
it is expensive and not deterministic; `translation check` gates it.

**A unit is keyed by its source text, not by its place**: by the digest of its letters
as printed (`key`). A corrected line changes the digest, so the old English stops
matching, the block shows its source marked untranslated, and `translation open` lists it
again. A translation cannot go stale in front of a reader.

**Every unit says three things of itself** (`WHO`): who translated it (`by`), who edited
it as English (`edited`, blank until somebody has) and who read that over (`review`, `mz`
until somebody has). None of them claims a check against the source, and none raises the
rank. `harness/english.py` is the one writer.

**Native forms pass through untouched.** Every native form in a unit's source must stand
verbatim in its translation; respelling one would carry a model's spelling of a Tier-1
form into the served edition (CLAUDE.md, Firewall). A gloss the source does not give is
the contract's to forbid (`.claude/agents/translator.md`); no rule can see one.

**The English may be paragraphed where the print is not**: a unit of prose (`kind` `p`)
may carry blank lines (`PARA`), each after the end of a sentence.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Set
from functools import lru_cache
from pathlib import Path

from lxml import etree

from .ns import TEI_NS, XML_LANG

#: The rank a translation carries. The gate refuses any other.
RESP = "#llm"
DIR = "edition/translations"
#: Who made a unit's English, who edited it, who read it over, in the rulings' words
#: (`rulings_db.MAKER`). A block somebody edited by hand (`ed`) no agent rewords.
WHO = ("by", "edited", "review")
#: Read over by nobody.
UNREAD = "mz"
#: What a unit's `note` may be: a doubt of the translator's, or something that looks wrong
#: with the source itself, a misprint or a misreading, for the coordinator.
NOTES = ("doubt", "source")

#: Elements whose text is not the block's own prose: a nested note is a unit of
#: its own, and a `<label>` is rendered by rule (a commentary note's `21 (стр.
#: 81).`, a heading the ToC's `title_en` covers).
_NOT_SOURCE = {"note", "label"}
#: **Except a band `rulings/band` rules a heading or a title**: no ToC entry covers
#: it, and it keeps the digest it had as a paragraph, so ruling it orphans no English.
_RULED_HEADS = {"heading", "title"}


def is_source(el) -> bool:
    name = _local(el)
    if name == "label":
        return el.get("type") in _RULED_HEADS
    return name not in _NOT_SOURCE

#: A word, for finding native forms. Quotation marks and punctuation stand
#: outside one; `’` does not, being this book's stem boundary (`marks.stem`).
#: Raised note markers stand outside a word too (1-221's `өккама́к’а¹)`), or the stem rule
#: could not see the ending.
_TOKEN = re.compile(r"[^\s«»„“”‘‚\"()\[\],.;:!?—–…⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_CYRILLIC = re.compile(r"[Ѐ-ԯ]")

#: A paragraph break of the English's own, inside one unit's `en`.
PARA = "\n\n"

#: **A translator's note, inline where it applies**: `⟦Tr. …⟧` in a unit's
#: English, after the word or phrase it is about (the editor, 2026-12-23).
#: Its words are the model's, as the English is. An editor's note is `⟦Ed. …⟧`
#: or, proposed, `⟦Ed? …⟧`, and is never in a translation file: it is a ruling, laid in
#: as the page is drawn (`editorial.lay`).
INLINE_NOTE = re.compile(r"⟦(Tr\.|Ed\.|Ed\?|See\??) (?:‹([^›]*)› )?(.+?)⟧", re.S)
TR_NOTE = re.compile(r"⟦Tr\. (.+?)⟧", re.S)


def _mark_errors(src: str, wanted: list[str], body: str, tnotes: list[str]) -> list[str]:
    """What is wrong with one unit's entity markers against its source's mentions.

    **Every mention placed once, and nothing else marked.** English may name two things in
    another order than the source; two mentions of the same printed words are taken in the
    source's. A mention the English has no marker for fails too (the editor, 2026-12-24),
    as when an alias was added since the English was made (`english.mark`)."""
    errs = []
    if any(MARK.search(n) for n in tnotes):
        errs.append(f"unit {src}: an entity marker inside a translator's note — a "
                    "note links what it names with [[class:slug]]")
    if re.search(r"\{\{|\}\}", MARK.sub("", body)):
        errs.append(f"unit {src}: a {{{{ or }}}} that is no entity marker — a marker "
                    "is {{printed Russian|English}}, with nothing nested in it")
    left = list(wanted)
    for m in MARK.finditer(body):
        if "\n" in m.group(0) or "⟦" in m.group(0):
            errs.append(f"unit {src}: {m.group(0)[:40]!r} — a marker's words stay on "
                        "one line and hold no note")
        printed = unicodedata.normalize("NFD", " ".join(m.group(1).split()))
        if printed in left:
            left.remove(printed)
        else:
            errs.append(f"unit {src}: {{{{{m.group(1)}|…}}}} marks no mention left "
                        "in the source — a marker names the printed words of one of "
                        "the unit's mentions, each once")
    errs += [f"unit {src}: the mention «{p}» is not marked in the English "
             "— place {{" + p + "|…}} around its English" for p in left]
    return errs


def _other_forms(root: Path) -> set[str]:
    """*The Chukchee*'s ratified native forms, NFD, which a translator's note may
    cite as that book prints them. Empty for a text with no counterpart table."""
    from . import counterpart
    t = counterpart.table(root)
    if t is None:
        return set()
    from .web.stores import native
    idx = native(t.other_root(root))
    return {unicodedata.normalize("NFD", f["form"])
            for b in idx["buckets"].values() for f in b["forms"].values()}


def split_notes(en: str) -> tuple[str, list[str]]:
    """A unit's English without its translator's notes, and the notes. The body is
    what the native-form and Cyrillic checks read; a note is held to its own."""
    return TR_NOTE.sub(" ", en), TR_NOTE.findall(en)


#: **An entity link carried from the source into the English**:
#: `{{таньгинскій|the Taˊn˙ñɪn lad}}`, the printed Russian words of one of the
#: unit's mentions (`mentions`), then the English words that render it (the editor,
#: 2026-12-24). Keyed by the printed words, not a number, so a mention added or gone
#: elsewhere moves no other marker. The translator places it; the identity is always the
#: source's, and the English is never matched against the alias store.
MARK = re.compile(r"\{\{([^{}|]+)\|([^{}]+)\}\}")


def unmark(en: str) -> str:
    """The English with its entity markers reduced to their English words."""
    return MARK.sub(lambda m: m.group(2), en)


def end_of(en: str, phrase: str) -> int:
    """Where in the marked English the first occurrence of `phrase` ends, the
    phrase read as the reader reads it (`unmark`); -1 where it is not there. **Never
    inside a marker**: a phrase ending within one ends after it."""
    at: list[int] = []                  # each unmarked character's index in `en`
    pos = 0
    for m in MARK.finditer(en):
        at += range(pos, m.start())
        at += range(m.start(2), m.end(2))
        pos = m.end()
    at += range(pos, len(en))
    hit = "".join(en[i] for i in at).find(phrase) if phrase else -1
    if hit < 0:
        return -1
    end = at[hit + len(phrase) - 1] + 1
    for m in MARK.finditer(en):
        if m.start() < end < m.end():
            return m.end()
    return end


def mentions(el) -> list[dict]:
    """`[{printed, ref, resp}]`: the block's entity links as the source carries
    them, `<rs ref>` and a place's or a river's `<name ref>`, in order, read as `_walk`
    reads the block's text, so a mention in a nested note is that note's, not this
    block's, and a misprint is its correction."""
    out: list[dict] = []

    def walk(e, top: bool) -> None:
        if not top and _local(e) in ("rs", "name") and e.get("ref"):
            out.append({"printed": unicodedata.normalize(
                            "NFD", " ".join("".join(_walk(e)).split())),
                        "ref": e.get("ref"), "resp": e.get("resp") or ""})
            return
        for kid in e:
            if isinstance(kid.tag, str) and is_source(kid):
                walk(kid, False)

    walk(el, True)
    return out
#: What the English before a break must end with: a sentence's last mark, then
#: any closing quotes, brackets and raised note markers.
_SENTENCE_END = re.compile(r"[.!?…][”’\")\]⁰¹²³⁴⁵⁶⁷⁸⁹]*$")


def _local(el) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _walk(el, top: bool = True, erratum: str = "corr"):
    """The text of `el`, an erratum read as its correction (`erratum="sic"`: as the
    print), leaving out what is not source (`is_source`) and every comment,
    tails kept. Comments are skipped by hand: `itertext` would read the
    generator's questions to the reviewer as part of the prose."""
    if el.text and (top or is_source(el)):
        yield el.text
    other = "sic" if erratum == "corr" else "corr"
    for kid in el:
        if _local(kid) == other and _local(el) == "choice":
            continue
        if isinstance(kid.tag, str) and is_source(kid):
            yield from _walk(kid, False, erratum)
        if kid.tail:
            yield kid.tail


def source_text(el) -> str:
    """The block's own prose as it reads, whitespace collapsed, NFD."""
    return unicodedata.normalize("NFD", " ".join("".join(_walk(el)).split()))


def source_lines(el, erratum: str = "corr") -> str:
    """The same text with the printed line breaks kept, for the translator."""
    text = "".join(_walk(el, erratum=erratum))
    return unicodedata.normalize(
        "NFD", "\n".join(" ".join(ln.split()) for ln in text.split("\n") if ln.strip()))


def digest(text: str) -> str:
    """The digest of a text's **letters**: spaces and hyphens left out, so settling a
    line-end hyphen does not take the English down. Any other change does."""
    return hashlib.sha256(re.sub(r"[-\s]", "", unicodedata.normalize("NFD", text))
                          .encode("utf-8")).hexdigest()[:16]


def key(el) -> str:
    """What a block's English is filed under: the digest of the text **as printed**, so
    an erratum corrects the source and leaves the English up (the editor,
    2026-12-26). `""` for a block with no text."""
    text = "".join(_walk(el, erratum="sic")).strip()
    return digest(text) if text else ""


def kind(el) -> str:
    """What a unit is: `commentary`, `footnote`, a patch's own element, `quote` or `p`."""
    name = _local(el)
    if name == "note":
        return "commentary" if el.get("type") == "commentary" else "footnote"
    if name in PATCH_UNITS:
        return name
    parent = el.getparent()
    if parent is not None and _local(parent) == "quote":
        return "quote"
    return "p"


def blocks(page: Path) -> list:
    """The page's translatable elements in document order: every `<p>` and every
    `<note>`, and a closer's `<signed>` and `<dateline>`, which a patch sets
    where the band was a paragraph and keep the digest it had as one. Whether one
    is a *unit* is `units`' question."""
    body = etree.parse(str(page)).getroot().find(f".//{{{TEI_NS}}}body")
    return [] if body is None else blocks_of(body)


def blocks_of(body) -> list:
    """`blocks`, of a page read already."""
    els = list(body.iter(*(f"{{{TEI_NS}}}{n}" for n in
                           ("p", "note", "signed", "dateline", *PATCH_UNITS))))
    return [el for el in els if not holds_unit(el)]


#: A structure patch's text: a table's cells and its head, a list's items, a
#: verse line. Each is a unit of its own, kind its element's name, so a cell's
#: Russian (`1-202`'s «Въ женскомъ произношеніи.») is translated like a paragraph's.
PATCH_UNITS = ("cell", "item", "head", "l")


def holds_unit(el) -> bool:
    """Is `el` a patch element holding another (an item with a nested list), or a note a
    patch divides (`1-048`'s two documents)? Then it is a container, and its text is its
    parts', not a unit of its own."""
    if _local(el) == "note":
        return not any((t or "").strip() for t in (el.text, *(k.tail for k in el))) and any(
            _local(d) in ("p", *PATCH_UNITS) for d in el.iterdescendants())
    return _local(el) in PATCH_UNITS and any(
        _local(d) in PATCH_UNITS for d in el.iterdescendants())


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(unicodedata.normalize("NFD", text))


def native_forms(text: str, rules, listed: set[str]) -> list[str]:
    """The native forms in `text`: tokens that bear an inventory glyph as
    notation, and tokens the page's reader listed as native (which catches the
    forms no glyph marks, `терк-арм`). In order, without repeats."""
    from .detectors import bears_inventory

    out: list[str] = []
    for tok in _TOKEN.findall(text):
        if (bears_inventory(tok, rules) or tok in listed) and tok not in out:
            out.append(tok)
    return out


def listed_native(root: Path, ref: str) -> set[str]:
    """Every form the page's reader listed as native (`review/PP-NNN/proposal.json`
    `lines.*.native`, space-separated), NFD. Empty where there is no proposal."""
    p = root / "review" / ref / "proposal.json"
    if not p.exists():
        return set()
    try:
        lines = json.loads(p.read_text(encoding="utf-8")).get("lines") or {}
    except (OSError, json.JSONDecodeError):
        return set()
    out: set[str] = set()
    for row in lines.values():
        for f in (row.get("native") or "").split():
            out.add(unicodedata.normalize("NFD", f))
    return out


#: The endings of a Russian possessive made on a name (`Эмэмку́това`), which a declension
#: table does not hold.
_POSSESSIVE = ("ово", "ова", "овъ", "ову", "овой", "евъ", "ево", "ева", "еву", "евой")


def plain(form: str, root: Path) -> str:
    """The printed form a Russian case was put on (`Мээ́мђына` is `Мээ́мђын`), `""` where
    there is none: one the dictionary makes the same word, that differs by a Russian
    ending alone. The English may give a name so, and nothing is spelled that no page
    prints."""
    return plains(root).get(form, "")


def plains(root: Path) -> dict[str, str]:
    """`plain` of every form that has one, for a caller with many to ask of."""
    from .rulings_db import digest
    return _plain(Path(root).resolve(), digest(root, "dictionary"))


@lru_cache(maxsize=8)
def _plain(root: Path, _key) -> dict[str, str]:
    from .rulings import dictionary
    from .russian import variants

    words: dict[str, set[str]] = {}
    for f, m in dictionary(root).items():
        words.setdefault(m.word or f, {m.word or f}).add(f)
    out: dict[str, str] = {}
    for word, forms in words.items():
        # A name stands plain on a consonant, its hard sign or `й`; any other only where
        # the dictionary heads the word with it.
        bases = [word, *sorted(f for f in forms if f != word and f[-1] in "ъ\u0306")]
        for base in sorted(bases, key=len):
            if base in out:
                continue
            stem_ = re.sub("(ъ|и\u0306)$", "", base)
            cases = {v for v in variants(base) if v.startswith(stem_)}
            cases |= {stem_ + e for e in _POSSESSIVE}
            for f in forms - {base, *out}:
                if f in cases:
                    out[f] = base
    return out


def in_plain_letters(form: str, root: Path) -> bool:
    """Is a listed form (`Утэль`, a dog's name) in ordinary letters alone, and nowhere
    ruled native? English may put it in Latin letters: nothing of the notation is lost.
    A Latin letter among Cyrillic ones (`ваlкоl`) is the notation."""
    from .names import ordinary
    from .rulings import languages
    mixed = _CYRILLIC.search(form) and re.search("[A-Za-z]", form)
    return not mixed and ordinary(form, root) and form not in languages(root)


def _has_prose(text: str, native: list[str]) -> bool:
    """Is there a letter left once the native forms are taken out?"""
    rest = text
    for f in native:
        rest = rest.replace(f, " ")
    return any(c.isalpha() for c in rest)


def _not_native(root: Path) -> frozenset[str]:
    """The forms `rulings/language` rules `none`: not native, whatever their
    glyphs (`бо̀льшимъ`, an accent on a Russian word)."""
    from .rulings_db import digest
    return _ruled_none(Path(root).resolve(), digest(root, "language"))


@lru_cache(maxsize=8)
def _ruled_none(root: Path, _key) -> frozenset[str]:
    from .rulings import NOT_FOREIGN, languages
    return frozenset(f for f, (lang, _) in languages(root).items() if lang == NOT_FOREIGN)


def units(root: Path, ref: str, page: Path | None = None) -> list[dict]:
    """`[{src, kind, text, native}]` — the page's units, in order.

    A block is a unit when its source text holds a letter outside its native
    forms: a line that is all native form (the Chukchi title above a Section I
    text) has nothing to translate and renders as it is.
    """
    from . import keying
    from .tei_html import page_source

    if page is None:
        page, _ = page_source(ref, root)
    if page is None:
        return []
    from .layout import lang

    rules = keying.rules(root)
    listed = listed_native(root, ref)
    prose = lang(root)
    out = []
    for el in blocks(page):
        text = source_text(el)
        if not text:
            continue
        # A form the language store rules the text's own prose language is prose, and is
        # translated like the words around it: a detector hit (`ёкнуло`'s diaeresis,
        # 1-396) is only a candidate, and the ruling is the answer.
        ruled = {unicodedata.normalize("NFD", "".join(f.itertext())).strip()
                 for f in el.iter(f"{{{TEI_NS}}}foreign")
                 if (f.get(XML_LANG) or "").split("-")[0] == prose}
        native = [n for n in native_forms(text, rules, listed)
                  if n not in ruled and n not in _not_native(root)]
        if not _has_prose(text, native):
            continue
        out.append({"src": key(el), "kind": kind(el),
                    "text": source_lines(el), "printed": source_lines(el, "sic"),
                    "native": native,
                    "mentions": [m["printed"] for m in mentions(el)]})
    return out


def progress(root: Path, ref: str) -> dict[str, int]:
    """`{units, translated, missing, stale}` for one page, counted as `check`
    counts them and without its gate: `corpus state`'s English column. Stale is English
    held for a source the page does not set."""
    want = units(root, ref)
    have = {u["src"]: u["en"] for u in load(root, ref).get("units") or []
            if isinstance(u, dict) and u.get("src") and isinstance(u.get("en"), str)}
    srcs = {u["src"] for u in want}
    return {"units": len(want),
            "translated": sum(1 for s, en in have.items() if s in srcs and en.strip()),
            "missing": sum(1 for u in want if u["src"] not in have),
            "stale": sum(1 for s in have if s not in srcs)}


def path_for(root: Path, ref: str) -> Path:
    from .layout import stem_for
    return root / DIR / f"{stem_for(ref, root)}.json"


def load(root: Path, ref: str) -> dict:
    """The page's translation file, or {} where there is none."""
    p = path_for(root, ref)
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def lookup(root: Path, ref: str) -> dict[str, str] | None:
    """`{src digest: English}` for the renderer, or None where the text keeps no
    translations at all."""
    if not (root / DIR).is_dir():
        return None
    doc = load(root, ref)
    return {u["src"]: u["en"] for u in doc.get("units") or []
            if u.get("src") and u.get("en")}


def has_store(root: Path) -> bool:
    return (root / DIR).is_dir()


def models(root: Path) -> list[str]:
    """Every model that translated or edited a unit of the store, sorted: what the
    disclaimer names, so it can never name a model that did not do the work."""
    d = root / DIR
    seen: set[str] = set()
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            units_ = json.loads(p.read_text(encoding="utf-8")).get("units") or []
        except (OSError, json.JSONDecodeError):
            continue
        seen |= {str(u.get(k) or "") for u in units_ if isinstance(u, dict)
                 for k in ("by", "edited")}
    return sorted({m.removeprefix("model:").partition("/")[0]      # `NAME/reads` is NAME
                   for m in seen if m.startswith("model:")})


def model_name(model: str) -> str:
    """`claude-opus-5-5` → `Claude Opus 5.5`: words capitalised, the version's
    numbers joined by points. Mechanical, so the name shown is the id recorded."""
    words, nums = [], []
    for part in model.split("-"):
        (nums if part.isdigit() else words).append(part)
    return " ".join([w.capitalize() for w in words] + ([".".join(nums)] if nums else []))


def disclaimer_models(root: Path) -> list[str] | None:
    """The display names of every model the store records, or None for
    a text that keeps no translation store (and so shows no disclaimer)."""
    if not has_store(root):
        return None
    return [model_name(m) for m in models(root)]


def _paragraph_errors(src: str, kind: str, en: str) -> list[str]:
    """What is wrong with the paragraph breaks in one unit's English (`PARA`)."""
    if PARA not in en:
        return []
    if kind != "p":
        return [f"unit {src}: a paragraph break in a {kind} — the English is "
                "paragraphed only in a block of prose (kind p)"]
    errs = []
    parts = en.split(PARA)
    if any(not p.strip() or p != p.strip() for p in parts):
        errs.append(f"unit {src}: a paragraph break is exactly one blank line, "
                    "between two paragraphs with text in both")
    for p in parts[:-1]:
        if p.strip() and not _SENTENCE_END.search(p.strip()):
            errs.append(f"unit {src}: a paragraph break after {p.strip()[-40:]!r}, "
                        "which does not end a sentence")
    return errs


def _who_errors(u: dict) -> list[str]:
    from .rulings_db import MAKER
    ok = {"by": lambda v: MAKER.fullmatch(v), "edited": lambda v: not v or MAKER.fullmatch(v),
          "review": lambda v: v == UNREAD or MAKER.fullmatch(v)}
    return [f"unit {u['src']}: {k} is {u.get(k)!r} — `ed` or `model:NAME`" + {
                "by": "", "edited": ", or blank", "review": ", or `mz`"}[k]
            for k in WHO if not isinstance(u.get(k), str) or not ok[k](u[k])]


def _note_errors(u: dict) -> list[str]:
    n = u.get("note")
    if n is None or (isinstance(n, dict) and n.get("class") in NOTES
                     and isinstance(n.get("text"), str) and n["text"].strip()):
        return []
    return [f'unit {u["src"]}: a note is {{"class": "doubt" or "source", "text": "…"}}']


def check(root: Path, ref: str, data: dict | None = None) -> dict:
    """One page's file against the gate. `{ref, errors, translated, missing,
    stale}` — errors fail the gate, each opening with the unit it is of; the counts are
    measurement.

    `data` is a file's content not yet installed (`english.put`), judged in its place."""
    from .detectors import bears_inventory
    from .keying import rules as keying_rules
    from .marks import stemmer
    from .rulings import dictionary

    rules, plain_of, stem = keying_rules(root), plains(root), stemmer(root)
    # The word as another book prints it, where the dictionary makes the two one: a text's
    # conventions may ask for it (`та́ньга`, set as *The Chukchee*'s people).
    theirs = {f: m.there.form for f, m in dictionary(root).items() if m.there}
    row = {"ref": ref, "errors": [], "units": 0, "translated": 0,
           "missing": 0, "stale": 0, "russian": 0, "russian_words": []}
    want = units(root, ref)
    row["units"] = len(want)
    p = path_for(root, ref)
    if data is None and not p.exists():
        row["missing"] = len(want)
        return row
    if data is None:
        raw = p.read_text(encoding="utf-8")
        if unicodedata.normalize("NFD", raw) != raw:
            row["errors"].append(
                "the file is not NFD — run `harness corpus normalize --commit`")
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError as e:
            row["errors"].append(f"not JSON: {e}")
            return row
    else:
        doc = data
    if doc.get("ref") != ref:
        row["errors"].append(f"ref is {doc.get('ref')!r}, not {ref!r}")
    if doc.get("resp") != RESP:
        row["errors"].append(f"resp is {doc.get('resp')!r}: a translation is "
                             f"{RESP}, and no other rank may be claimed for it")
    # Every word the page prints, for what a translator's note may quote: a misprint
    # an erratum corrects among them.
    page_printed = {t for u in want for t in _TOKEN.findall(
        unicodedata.normalize("NFD", u["text"] + "\n" + u["printed"]))}
    page_printed |= {stem(t) for t in page_printed}
    other = None                         # The Chukchee's forms, read once if needed
    have = {}
    for i, u in enumerate(doc.get("units") or []):
        if not isinstance(u, dict) or not u.get("src") or not isinstance(u.get("en"), str):
            row["errors"].append(f"unit {i} needs src and en")
            continue
        have[u["src"]] = unicodedata.normalize("NFD", u["en"])
        row["errors"] += _who_errors(u) + _note_errors(u)
    by_src = {u["src"]: u for u in want}
    for src, en in have.items():
        u = by_src.get(src)
        if u is None:
            row["stale"] += 1
            continue
        if not en.strip():
            row["errors"].append(f"unit {src}: empty English")
            continue
        row["translated"] += 1
        row["errors"] += _paragraph_errors(src, u["kind"], unmark(en))
        body, tnotes = split_notes(en)
        if "⟦" in body or "⟧" in body:
            row["errors"].append(f"unit {src}: a ⟦ or ⟧ outside a translator's note — "
                                 "a note is ⟦Tr. …⟧, and an editor's is never yours")
        for note in tnotes:
            if not note.strip() or "\n" in note:
                row["errors"].append(f"unit {src}: a translator's note is one line "
                                     "of words, inline where it applies")
            for tok in _TOKEN.findall(note):
                word = re.split("[’']", tok)[0]
                if _CYRILLIC.search(word) and word not in page_printed \
                        and tok not in page_printed:
                    row["errors"].append(
                        f"unit {src}: the note quotes {word!r}, which this page does "
                        "not print — a note quotes the Russian, it does not supply it")
                elif not _CYRILLIC.search(word) and bears_inventory(word, rules) \
                        and word not in page_printed:
                    # The firewall: a note may cite how *The Chukchee* prints a word,
                    # and may never write one itself.
                    if other is None:
                        other = _other_forms(root)
                    if word not in other:
                        row["errors"].append(
                            f"unit {src}: the note cites {word!r}, which neither this "
                            "page nor The Chukchee prints — cite a form as printed")
        row["errors"] += _mark_errors(src, u.get("mentions", []), body, tnotes)
        en = unmark(body)
        for form in u["native"]:
            if in_plain_letters(form, root):
                continue
            s = stem(form)
            if not any(f in en for f in (s, plain_of.get(s, s), theirs.get(s, s))):
                row["errors"].append(
                    f"unit {src}: the native form {s!r} is not in the English "
                    "verbatim — copy it exactly as the source prints it")
        # **The other direction: nothing in Cyrillic the page does not print**, such as
        # `Роровальгин` cut out of the printed `Роровальгинѣ`. A token passes as a
        # printed word, or as the stem a printed `’` marks off (`marks.stem`), and in no
        # other way.
        printed = set(_TOKEN.findall(unicodedata.normalize("NFD", u["text"])))
        printed |= {stem(t) for t in printed}
        printed |= {plain_of[t] for t in printed & plain_of.keys()}
        # A native form the reader listed is native, marked by the notation or
        # not (`терк-арм` is all Russian letters): the list says so, not the glyphs.
        listed = {p for f in u["native"] for s in (f, stem(f))
                  for p in (s, *s.split("-")) if p}
        for tok in _TOKEN.findall(en):
            # An English possessive, either apostrophe, is not part of the word.
            word = re.split("[’']", tok)[0]
            # **Counted, never failed: a word in plain Russian spelling** left in the
            # English (`Айванъ`), which the contract romanizes or translates. A word
            # Bogoras discusses as a word (`зимушка`) rightly stays as printed.
            if (_CYRILLIC.search(word) and not bears_inventory(word, rules)
                    and word not in listed):
                row["russian"] += 1
                row["russian_words"].append({"src": src, "word": word})
            if _CYRILLIC.search(word) and word not in printed and tok not in printed:
                row["errors"].append(
                    f"unit {src}: {word!r} is in the English but not printed in "
                    "the source — copy a Cyrillic word whole, as printed, or "
                    "translate it")
    row["missing"] = sum(1 for u in want if u["src"] not in have)
    # A note's explicit `[[class:slug]]` links are checked, as `entity check` holds a
    # description's.
    from .entities import WIKILINK
    linked = [(src, t) for src, en in have.items() for n in split_notes(en)[1]
              for t in WIKILINK.findall(n)]
    if linked:
        from .entities import load as load_entities
        store = load_entities(root)
        for src, t in linked:
            if t not in store:
                row["errors"].append(f"unit {src}: a note's [[{t}]] resolves to "
                                     "nothing in the entity store")
    return row


def paragraphs(en: str, of: str) -> list[str]:
    """The paragraphs a unit's English is set in (`PARA`), each `reflowed`: a lone line break in prose is the
    print's line end, copied, and is a space. Verse keeps them, and so does a footnote, where
    Bogoras prints a document line for line (1-048)."""
    return [reflowed(p, of) for p in en.split(PARA)]


def reflowed(en: str, of: str) -> str:
    return re.sub(r"[ \t]*\n[ \t]*", " ", en) if of == "p" else en


def forms_of(el, native: Set[str], stem, plain) -> dict[str, str]:
    """`form -> language tag`, the native forms of block `el` as its English carries them
    (the stem before `’`, which the gate holds the English to, or without its Russian case),
    longest first. A nested note is a unit of its own and is left to it."""
    from .langs import is_tier1
    from .ns import XML_LANG
    out: dict[str, str] = {}
    for f in el.iter(f"{{{TEI_NS}}}foreign"):
        if not is_tier1(f.get(XML_LANG), native):
            continue
        a, nested = f.getparent(), False
        while a is not None and a is not el:
            nested = nested or _local(a) == "note"
            a = a.getparent()
        if nested:
            continue
        s = stem(unicodedata.normalize("NFD", "".join(f.itertext())).strip())
        for form in (s, plain(s)):
            if form:
                out.setdefault(form, f.get(XML_LANG))
    return dict(sorted(out.items(), key=lambda x: -len(x[0])))


def text_of(doc: dict) -> str:
    """The file as it is stored: NFD, a unit to a line, so a diff shows units."""
    def line(v) -> str:
        return json.dumps(v, ensure_ascii=False)
    head = [f'"{k}": {line(v)}' for k, v in doc.items() if k != "units"]
    body = ",\n  ".join(line(u) for u in doc["units"])
    return unicodedata.normalize(
        "NFD", "{" + ",\n ".join([*head, f'"units": [\n  {body}\n ]']) + "}\n")
