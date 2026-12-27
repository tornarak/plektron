"""The edition's English translation of a text whose prose is not English.

**A translation is apparatus, at `#llm`, and never more**: a model's English, which
nobody here can ratify against the source (`docs/multitext.md`, "The English
translation"). It lives in `edition/translations/<stem>-PP-NNN.json`, tracked, because
it is expensive and not deterministic; `translation check` gates it.

**A unit is keyed by its source text, not by its place**: by the digest of its letters
as printed (`key`). A corrected line changes the digest, so the old English stops
matching, the block shows its source marked untranslated, and `translation pending`
lists it again. A translation cannot go stale in front of a reader.

**Native forms pass through untouched.** Every native form in a unit's source must stand
verbatim in its translation; respelling one would carry a model's spelling of a Tier-1
form into the served edition (CLAUDE.md, Firewall). A gloss the source does not give is
the contract's to forbid (`.claude/agents/translator.md`); no rule can see one.

**The English may be paragraphed where the print is not**: a unit of prose (`kind` `p`)
may carry blank lines (`PARA`), each after the end of a sentence. A pass that only
paragraphs is checked against the store as it stood before (`check(before=…)`), and only
the whitespace may differ.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from lxml import etree

from .ns import TEI_NS, XML_LANG

#: The rank a translation carries. The gate refuses any other.
RESP = "#llm"
DIR = "edition/translations"

#: Elements whose text is not the block's own prose: a nested note is a unit of
#: its own, and a `<label>` is rendered by rule (a commentary note's `21 (стр.
#: 81).`, a heading the ToC's `title_en` covers).
_NOT_SOURCE = {"note", "label"}
#: **Except a band `rulings/band.md` rules a heading or a title**: no ToC entry covers
#: it, and it keeps the digest it had as a paragraph, so ruling it orphans no English.
_RULED_HEADS = {"heading", "title"}


def _is_source(el) -> bool:
    name = _local(el)
    if name == "label":
        return el.get("type") in _RULED_HEADS
    return name not in _NOT_SOURCE

#: A word, for finding native forms. Quotation marks and punctuation stand
#: outside one; `’` does not, being this book's stem boundary (`marks.stem`).
#: Raised note markers stand outside a word too (1-221's `өккама́к’а¹)`), or the stem rule
#: could not see the ending.
_TOKEN = re.compile(r"[^\s«»„“”‘\"()\[\],.;:!?—–…⁰¹²³⁴⁵⁶⁷⁸⁹]+")
_CYRILLIC = re.compile(r"[Ѐ-ԯ]")

#: A paragraph break of the English's own, inside one unit's `en`.
PARA = "\n\n"

#: **A translator's note, inline where it applies**: `⟦Tr. …⟧` in a unit's
#: English, after the word or phrase it is about (the editor, 2026-12-23).
#: Its words are the model's, as the English is. An editor's note is `⟦Ed. …⟧`
#: or, proposed, `⟦Ed? …⟧`, and is never in a translation file: `editorial`
#: lays it into the English for the view, from a store of its own.
INLINE_NOTE = re.compile(r"⟦(Tr\.|Ed\.|Ed\?) (?:‹([^›]*)› )?(.+?)⟧", re.S)
TR_NOTE = re.compile(r"⟦Tr\. (.+?)⟧", re.S)


def _mark_errors(src: str, wanted: list[str], body: str, tnotes: list[str]) -> list[str]:
    """What is wrong with one unit's entity markers against its source's mentions.

    **Every mention placed once, in the source's order, and nothing else marked.**
    A mention the English has no marker for fails too (the editor, 2026-12-24), as when
    an alias was added since the English was made; an agent makes it good in place."""
    errs = []
    if any(MARK.search(n) for n in tnotes):
        errs.append(f"unit {src}: an entity marker inside a translator's note — a "
                    "note links what it names with [[class:slug]]")
    if re.search(r"\{\{|\}\}", MARK.sub("", body)):
        errs.append(f"unit {src}: a {{{{ or }}}} that is no entity marker — a marker "
                    "is {{printed Russian|English}}, with nothing nested in it")
    at = 0
    for m in MARK.finditer(body):
        if "\n" in m.group(0) or "⟦" in m.group(0):
            errs.append(f"unit {src}: {m.group(0)[:40]!r} — a marker's words stay on "
                        "one line and hold no note")
        printed = unicodedata.normalize("NFD", " ".join(m.group(1).split()))
        try:
            hit = wanted.index(printed, at)
        except ValueError:
            errs.append(f"unit {src}: {{{{{m.group(1)}|…}}}} marks no mention left "
                        "in the source, in its order — a marker names the printed "
                        "words of one of the unit's mentions, each once")
            continue
        for skipped in wanted[at:hit]:
            errs.append(f"unit {src}: the mention «{skipped}» is not marked in the "
                        "English — place {{" + skipped + "|…}} around its English")
        at = hit + 1
    for left in wanted[at:]:
        errs.append(f"unit {src}: the mention «{left}» is not marked in the English "
                    "— place {{" + left + "|…}} around its English")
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
    them, `<rs ref>`, in order, read as `_walk` reads the block's text, so a
    mention in a nested note is that note's, not this block's."""
    out: list[dict] = []

    def walk(e, top: bool) -> None:
        if not top and _local(e) == "rs" and e.get("ref"):
            out.append({"printed": unicodedata.normalize(
                            "NFD", " ".join("".join(e.itertext()).split())),
                        "ref": e.get("ref"), "resp": e.get("resp") or ""})
            return
        for kid in e:
            if isinstance(kid.tag, str) and _is_source(kid):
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
    print), leaving out what is not source (`_is_source`) and every comment,
    tails kept. Comments are skipped by hand: `itertext` would read the
    generator's questions to the reviewer as part of the prose."""
    if el.text and (top or _is_source(el)):
        yield el.text
    other = "sic" if erratum == "corr" else "corr"
    for kid in el:
        if _local(kid) == other and _local(el) == "choice":
            continue
        if isinstance(kid.tag, str) and _is_source(kid):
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


def _kind(el) -> str:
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
    root = etree.parse(str(page)).getroot()
    body = root.find(f".//{{{TEI_NS}}}body")
    if body is None:
        return []
    els = list(body.iter(*(f"{{{TEI_NS}}}{n}" for n in
                           ("p", "note", "signed", "dateline", *PATCH_UNITS))))
    return [el for el in els if not holds_unit(el)]


#: A structure patch's text: a table's cells and its head, a list's items, a
#: verse line. Each is a unit of its own, kind its element's name, so a cell's
#: Russian (`1-202`'s «Въ женскомъ произношеніи.») is translated like a paragraph's.
PATCH_UNITS = ("cell", "item", "head", "l")


def holds_unit(el) -> bool:
    """Is `el` a patch element holding another (an item with a nested list)? Then
    it is a container, and its text is its parts', not a unit of its own."""
    return _local(el) in PATCH_UNITS and any(
        _local(d) in PATCH_UNITS for d in el.iterdescendants())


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


def _has_prose(text: str, native: list[str]) -> bool:
    """Is there a letter left once the native forms are taken out?"""
    rest = text
    for f in native:
        rest = rest.replace(f, " ")
    return any(c.isalpha() for c in rest)


def _not_native(root: Path) -> frozenset[str]:
    """The forms `rulings/language.md` rules `none`: not native, whatever their
    glyphs (`бо̀льшимъ`, an accent on a Russian word)."""
    from .rulings_db import digest
    if (key := digest(root, "language")) is None:
        path = Path(root) / "rulings" / "language.md"
        st = path.stat() if path.exists() else None
        key = st and (st.st_mtime_ns, st.st_size)
    return _ruled_none(Path(root).resolve(), key)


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
        out.append({"src": key(el), "kind": _kind(el),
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


def lookup_noted(root: Path, ref: str) -> dict[str, str] | None:
    """`lookup`, with the editor's notes laid into the English where each
    applies (`editorial.lay`): what the view draws. The translation file never
    holds them, so a revision of the English cannot drop one."""
    english = lookup(root, ref)
    if not english:
        return english
    from . import editorial
    by_src: dict[str, list] = {}
    for n in editorial.load(root, ref):
        by_src.setdefault(n.src, []).append(n)
    return {src: editorial.lay(en, by_src.get(src, [])) for src, en in english.items()}


def has_store(root: Path) -> bool:
    return (root / DIR).is_dir()


def models(root: Path) -> list[str]:
    """Every model named in the store's producers, sorted: what the disclaimer
    names, so it can never name a model that did not do the work."""
    d = root / DIR
    seen: set[str] = set()
    for p in sorted(d.glob("*.json")) if d.is_dir() else []:
        try:
            m = (json.loads(p.read_text(encoding="utf-8")).get("producer") or {}).get("model")
        except (OSError, json.JSONDecodeError):
            continue
        if m:
            seen.add(m)
    return sorted(seen)


def model_name(model: str) -> str:
    """`claude-opus-5-5` → `Claude Opus 5.5`: words capitalised, the version's
    numbers joined by points. Mechanical, so the name shown is the id recorded."""
    words, nums = [], []
    for part in model.split("-"):
        (nums if part.isdigit() else words).append(part)
    return " ".join([w.capitalize() for w in words] + ([".".join(nums)] if nums else []))


def disclaimer_models(root: Path) -> list[str] | None:
    """The display names of every model the store's producers record, or None for
    a text that keeps no translation store (and so shows no disclaimer)."""
    if not has_store(root):
        return None
    return [model_name(m) for m in models(root)]


def at_revision(root: Path, ref: str, rev: str) -> dict[str, str]:
    """`{src: English}` of the page's file as committed at `rev`, NFD, or {} where
    the file did not exist there. `rev` is assumed to name a commit (the CLI
    verifies it once, so a typo is a usage error and not a page of errors)."""
    import subprocess

    rel = path_for(root, ref).relative_to(root)
    r = subprocess.run(["git", "-C", str(root), "show", f"{rev}:./{rel.as_posix()}"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        return {}
    doc = json.loads(r.stdout)
    return {u["src"]: unicodedata.normalize("NFD", u["en"])
            for u in doc.get("units") or [] if u.get("src") and isinstance(u.get("en"), str)}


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


def check(root: Path, ref: str, before: dict[str, str] | None = None,
          rev: str = "", marks_only: bool = False, data: dict | None = None) -> dict:
    """One page's file against the gate. `{ref, errors, translated, missing,
    stale}` — errors fail the gate; the counts are measurement.

    `before` is the page's English as it stood at `rev` (`at_revision`), for a
    pass that may only paragraph: then every unit must be one `before` holds, with
    the same words, and every unit `before` holds must still be there.

    `data` is a file's content not yet installed (`put`), judged in its place."""
    from .detectors import bears_inventory
    from .keying import rules as keying_rules
    from .marks import stem

    rules = keying_rules(root)
    row = {"ref": ref, "errors": [], "units": 0, "translated": 0,
           "missing": 0, "stale": 0, "russian": 0, "russian_words": []}
    want = units(root, ref)
    row["units"] = len(want)
    p = path_for(root, ref)
    if data is None and not p.exists():
        row["missing"] = len(want)
        if before:
            row["errors"].append(f"the file is gone, and it held {len(before)} "
                                 f"units at {rev}")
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
    prod = doc.get("producer") or {}
    for k in ("agent", "model", "date"):
        if not prod.get(k):
            row["errors"].append(f"producer.{k} is missing: provenance that cannot "
                                 "be read back counts as none")
    # Every word the page prints, for what a translator's note may quote: a misprint
    # an erratum corrects among them.
    page_printed = {t for u in want for t in _TOKEN.findall(
        unicodedata.normalize("NFD", u["text"] + "\n" + u["printed"]))}
    page_printed |= {stem(t, root) for t in page_printed}
    other = None                         # The Chukchee's forms, read once if needed
    have = {}
    for i, u in enumerate(doc.get("units") or []):
        if not isinstance(u, dict) or not u.get("src") or not isinstance(u.get("en"), str):
            row["errors"].append(f"unit {i} needs src and en")
            continue
        have[u["src"]] = unicodedata.normalize("NFD", u["en"])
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
            s = stem(form, root)
            if s not in en:
                row["errors"].append(
                    f"unit {src}: the native form {s!r} is not in the English "
                    "verbatim — copy it exactly as the source prints it")
        # **The other direction: nothing in Cyrillic the page does not print**, such as
        # `Роровальгин` cut out of the printed `Роровальгинѣ`. A token passes as a
        # printed word, or as the stem a printed `’` marks off (`marks.stem`), and in no
        # other way.
        printed = set(_TOKEN.findall(unicodedata.normalize("NFD", u["text"])))
        printed |= {stem(t, root) for t in printed}
        # A native form the reader listed is native, marked by the notation or
        # not (`терк-арм` is all Russian letters): the list says so, not the glyphs.
        listed = {p for f in u["native"] for s in (f, stem(f, root))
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
    # The editor's notes, against the English they sit in: reported, never failed
    # but where the file itself is malformed (`editorial`).
    from . import editorial
    from .rulings import Malformed
    try:
        ed = editorial.check(root, ref, have)
    except Malformed as e:
        row["errors"].append(str(e))
        ed = {"unplaced": [], "orphaned": []}
    row["ed_unplaced"], row["ed_orphaned"] = ed["unplaced"], ed["orphaned"]
    # A note's explicit `[[class:slug]]` links are checked, as `entity check` holds a
    # description's.
    from .entities import WIKILINK
    linked = [(src, t) for src, en in have.items() for n in split_notes(en)[1]
              for t in WIKILINK.findall(n)]
    try:
        linked += [(n.src, t) for n in editorial.load(root, ref)
                   for t in WIKILINK.findall(n.text)]
    except Malformed:
        pass                             # reported above
    if linked:
        from .entities import load as load_entities
        store = load_entities(root)
        for src, t in linked:
            if t not in store:
                row["errors"].append(f"unit {src}: a note's [[{t}]] resolves to "
                                     "nothing in the entity store")
    if before is not None:
        # Words compared, whitespace not: `split()` folds every run of it.
        for src, en in have.items():
            if src not in before:
                row["errors"].append(f"unit {src}: not in the English at {rev} — "
                                     "a pass that only paragraphs adds no unit")
            elif ((unmark(en) if marks_only else en).split()
                  != (unmark(before[src]) if marks_only else before[src]).split()):
                row["errors"].append(f"unit {src}: its English differs from {rev}'s "
                                     "in more than whitespace"
                                     + (" and entity markers" if marks_only else ""))
        for src in before.keys() - have.keys():
            row["errors"].append(f"unit {src}: in the English at {rev} and gone — "
                                 "a pass that only paragraphs drops no unit")
    return row


def draft_path(root: Path, ref: str) -> Path:
    return Path(root) / "review" / ref / "translation.json"


def _text_of(doc: dict) -> str:
    """The file as it is stored: NFD, a unit to a line, so a diff shows units."""
    def line(v) -> str:
        return json.dumps(v, ensure_ascii=False)
    head = [f'"{k}": {line(v)}' for k, v in doc.items() if k != "units"]
    body = ",\n  ".join(line(u) for u in doc["units"])
    return unicodedata.normalize(
        "NFD", "{" + ",\n ".join([*head, f'"units": [\n  {body}\n ]']) + "}\n")


def put(root: Path, ref: str, commit: bool = False, before: dict[str, str] | None = None,
        rev: str = "", marks_only: bool = False) -> dict:
    """Install the draft `review/PP-NNN/translation.json`, its forms named by key.

    Each unit's `en` and its note's `text` take `{key}` (`names.expand`); a form the stored
    unit of the same `src` already has may stand, so a correction can start from the stored
    English; but a draft is the whole page, and one that leaves out a stored unit the page
    still has is refused. `before`, `rev` and `marks_only` hold a pass that only
    paragraphs or marks to that, as `check` does. What comes out must pass `check`, or nothing is written. The draft goes once
    it is installed."""
    from .atomic import write_atomic
    from .names import expand
    draft = draft_path(root, ref)
    row = {"ref": ref, "units": 0, "named": 0, "unprinted": [], "errors": [],
           "committed": False}
    if not draft.exists():
        raise FileNotFoundError(f"no {draft}: a translator writes the page's draft there")
    try:
        doc = json.loads(draft.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return row | {"errors": [f"not JSON: {e}"]}
    if not isinstance(doc, dict) or not isinstance(doc.get("units"), list) or not all(
            isinstance(u, dict) and isinstance(u.get("en"), str) for u in doc["units"]):
        return row | {"errors": ["units must be a list of objects, each with src and en"]}
    try:
        stored = {u.get("src"): u for u in load(root, ref).get("units") or []}
    except json.JSONDecodeError:
        stored = {}                     # an interrupted write; the draft replaces it
    row["units"] = len(doc["units"])
    for u in doc["units"]:
        was = stored.get(u.get("src")) or {}
        note, old = u.get("note"), was.get("note")
        allowed = "\n".join([was.get("en") or "", (old.get("text") or "")
                             if isinstance(old, dict) else ""])
        holds = [(u, "en")]
        if isinstance(note, dict) and isinstance(note.get("text"), str):
            holds.append((note, "text"))
        elif note is not None:
            row["errors"].append(f"unit {u.get('src')}: a note is "
                                 '{"class": "doubt", "text": "…"}')
        for where, k in holds:
            e = expand(where[k], root, allowed=allowed, markers=k == "en")
            row["errors"] += [f"unit {u.get('src')}: {why}" for why in e.refused]
            row["named"] += len(e.named)
            row["unprinted"] += e.unprinted
            where[k] = e.text
    here = {u["src"] for u in units(root, ref)}
    left = [s for s in stored if s in here and s not in {u.get("src") for u in doc["units"]}]
    if left:
        row["errors"].append(
            "the draft leaves out units the stored file holds, and installing it would drop "
            f"their English: {', '.join(left)} — start from a copy of the stored file")
    if not row["errors"]:
        row["errors"] = check(root, ref, before, rev, marks_only, data=doc)["errors"]
    if commit and not row["errors"]:
        p = path_for(root, ref)
        p.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(p, _text_of(doc))
        draft.unlink()
        row["committed"] = True
    return row
