"""The editor's own voice over the book: notices and supplements.

    notice      necessary retrospective context, or a correction. Renders
                **above** what it attaches to.
    supplement  further material, mostly on the web. Renders **below**.

**The class is the placement** (`ANNOTATION_CLASSES`): no field states it.

**Attachment is declared on the annotation and never on the target.** The authored order
of `attaches:` is the "attached to" list a reader sees.

**`status:` gates attachment, not the annotation's own page.** A `proposed` annotation
has a URL, where a reviewer reads it, and attaches to nothing: a notice is put in front
of a reader unasked, so an unratified one must never be.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from . import addresses, entities, langs, names, pictures
from .layout import native_langs, shared
from .refs import norm_ref

ANNDIR = "edition/annotations"

#: The classes, each mapped to where it renders relative to what it attaches to.
ANNOTATION_CLASSES = {"notice": "top", "supplement": "bottom"}

#: `annotation new` writes `proposed`, and only a human moves an entry on.
STATUSES = ("proposed", "ratified")

#: What an `attaches:` value may name. One namespaced field, not three, so that the
#: targets keep their authored order.
ATTACH_KINDS = ("page", "toc", "entity")

#: The authored sections, closed. `## full` and never `## page`: a page is a leaf of the
#: book everywhere here.
SUMMARY, FULL, LINKS = "summary", "full", "links"
SECTIONS = (SUMMARY, FULL, LINKS)

#: Every key `parse` reads. Any other is refused, or a typo'd `- attachs:` would attach
#: to less than its author wrote and pass every gate. There is no `link:` field: URLs go
#: in the `## links` table, which is checked.
KNOWN_FIELDS = frozenset({"status", "attaches",
                          "image", "image-source", "image-caption"})

LINK_FIELDS = ("alias", "url", "title", "note")

#: What `edition_ui._LINK` will accept. Held here so this module stays free of the web
#: layer; a test asserts it against the real thing.
LINK_SCHEMES = ("http://", "https://")

# `harness/entities.py` has private patterns of the same shape, and the two stores may
# diverge. `_FIELD`'s key must admit a hyphen: a narrower pattern silently discards a
# hyphenated field.
_HDR = re.compile(r"^#\s+([a-z]+):([a-z0-9][a-z0-9-]*)\s+—\s+(.+?)\s*$", re.M)
_FIELD = re.compile(r"^-\s+([a-z][a-z-]*):\s*(.*?)\s*$", re.M)
_SECTION = re.compile(r"^##\s+(\S+)\s*$", re.M)
_ROW = re.compile(r"^\|(.*)\|\s*$", re.M)

#: A links-table alias. **It may never contain a colon**, which is what tells
#: `[[people:mongoloids]]`, an entity (`entities.WIKILINK`), from `[[melodiya-1974]]`, a
#: row of this file's links table.
_ALIAS = re.compile(r"^[a-z0-9][a-z0-9-]*$")
LINKREF = re.compile(r"\[\[([a-z0-9][a-z0-9-]*)\]\]")

#: A ToC id as `edition/toc.json` spells one: `chII`, `chXIX.10`,
#: `front.authorities-quoted`. Shape only — that the id *exists* is `check`'s
#: question, because `parse` never reads a file.
_TOCID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")


class Malformed(ValueError):
    """A file the parser will not guess at. The message names the file and why.

    A `ValueError`, because `cli.main` nets that and no project class: a plain
    `Exception` would reach the user as a traceback.
    """


def ann_dir(root: Path = Path(".")) -> Path:
    return root / ANNDIR


def split_id(ann_id: str) -> tuple[str, str]:
    """`"notice:physical-anthropology"` → `("notice", "physical-anthropology")`.

    Every identity taken from outside goes through here.
    """
    cls, sep, slug = ann_id.partition(":")
    if not sep or not cls or not slug:
        raise ValueError(
            f"{ann_id!r}: an annotation's identity is `class:slug` — "
            f"`notice:physical-anthropology`, not a bare slug")
    if cls not in ANNOTATION_CLASSES:
        raise ValueError(
            f"{ann_id!r}: unknown class {cls!r}. One of: "
            f"{', '.join(sorted(ANNOTATION_CLASSES))} — and the class is also "
            f"the placement, `notice` above what it attaches to and "
            f"`supplement` below")
    return cls, slug


def path_for(ann_id: str, root: Path = Path(".")) -> Path:
    cls, slug = split_id(ann_id)
    return ann_dir(root) / cls / f"{slug}.md"


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_attach(raw: str, at: str = "") -> dict:
    """One `- attaches:` line → a typed target. Raises `Malformed` on anything else.

        - attaches: page:3-060                a leaf of the book
        - attaches: toc:chII.1                a section of the printed Contents
        - attaches: entity:people:mongoloids  an entry in the encyclopedia

    The split is on the *first* colon. **Shape only, and never the filesystem**: whether
    the target *exists* is `check`'s question.
    """
    kind, sep, value = raw.strip().partition(":")
    if not sep or not value:
        raise Malformed(
            f"{at}`attaches: {raw}` — a target is `kind:value`, one of "
            f"{', '.join(f'`{k}:`' for k in ATTACH_KINDS)}. "
            f"`attaches: 3-060` names no kind, and a bare ref could as easily "
            f"be a folio")
    if kind not in ATTACH_KINDS:
        raise Malformed(
            f"{at}`attaches: {raw}` — unknown kind {kind!r}. One of: "
            f"{', '.join(ATTACH_KINDS)}")

    if kind == "page":
        # So `page:1-55` and `page:1-055` are one attachment, and a bare integer is
        # refused.
        try:
            value = norm_ref(value)
        except ValueError as exc:
            raise Malformed(f"{at}`attaches: {raw}` — {exc}") from exc
    elif kind == "entity":
        try:
            entities.split_id(value)
        except ValueError as exc:
            raise Malformed(f"{at}`attaches: {raw}` — {exc}") from exc
    elif not _TOCID.match(value):
        raise Malformed(
            f"{at}`attaches: {raw}` — {value!r} is not a ToC id. They are "
            f"spelled `chII`, `chXIX.10`, `front.alphabet`, and "
            f"`edition/toc.json` is the list")

    return {"kind": kind, "value": value, "raw": f"{kind}:{value}"}


def _link_rows(text: str, at: str = "") -> list[dict]:
    """The `## links` table → rows. Raises `Malformed` on a row that cannot render.

    `expand_links` builds a markdown `[title](url)` out of every row, and
    `edition_ui._LINK` is `\\[([^\\]\\n]+)\\]\\(([^\\s()<>]+)\\)`: a `]` in a title or a
    space in a URL would leave raw brackets in the reader's prose.
    """
    rows: list[dict] = []
    aliases: set[str] = set()
    urls: set[str] = set()
    for row in _ROW.finditer(text):
        cells = _cells(row.group(1))
        if len(cells) < 2 or set("".join(cells)) <= set("-: "):
            continue                      # the header rule, or a blank row
        if cells[0].lower() == "alias":
            continue                      # the header row's own labels
        alias, url = cells[0], cells[1]
        title = cells[2] if len(cells) > 2 else ""
        note = cells[3] if len(cells) > 3 else ""

        if not _ALIAS.match(alias):
            raise Malformed(
                f"{at}link alias {alias!r}: an alias is lower-case letters, "
                f"digits and hyphens — and **never a colon**, which is what "
                f"tells `[[melodiya-1974]]` (a row of this table) from "
                f"`[[people:mongoloids]]` (an entity)")
        if alias in aliases:
            raise Malformed(f"{at}link alias {alias!r} listed twice in one file")
        aliases.add(alias)

        if not url.lower().startswith(LINK_SCHEMES):
            raise Malformed(
                f"{at}link {alias!r}: {url!r} is not an http or https URL. "
                f"Nothing else is rendered as a link, and a scheme that is not "
                f"on that list survives escaping untouched")
        if any(c in url for c in " \t()<>"):
            raise Malformed(
                f"{at}link {alias!r}: the URL holds a space, a parenthesis or "
                f"an angle bracket, so the markdown link built from this row "
                f"would not render as one")
        if url in urls:
            raise Malformed(
                f"{at}link {alias!r}: this URL is already on another row. One "
                f"target, one alias — two aliases for one URL would put the "
                f"same shelf entry in front of a reader twice")
        urls.add(url)

        if not title:
            raise Malformed(
                f"{at}link {alias!r}: no title. The title is what the prose "
                f"shows where the alias resolves, so a row without one renders "
                f"as an empty link")
        if "]" in title:
            raise Malformed(
                f"{at}link {alias!r}: the title holds a `]`, which would close "
                f"the markdown link early and leave brackets in the prose")

        rows.append({"alias": alias, "url": url, "title": title, "note": note})
    return rows


def parse(text: str, where: str = "", root: Path = Path(".")) -> dict:
    """One annotation file's text → its record. Raises `Malformed` on anything unclear.

    NFD on read, since the file is hand-maintained.
    """
    text = unicodedata.normalize("NFD", names.read(text, root, ANNDIR, where))
    at = f"{where}: " if where else ""
    m = _HDR.search(text)
    if not m:
        raise Malformed(
            f"{at}no heading. The first line is `# class:slug — Title`, and it "
            f"is where the identity and the display title live")
    cls, slug, title = m.group(1), m.group(2), m.group(3)
    if cls not in ANNOTATION_CLASSES:
        raise Malformed(
            f"{at}unknown class {cls!r} in the heading. One of: "
            f"{', '.join(sorted(ANNOTATION_CLASSES))}")

    # Fields are the lines above the first `##`; a `- attaches:` written inside
    # the prose is prose. `set_status` must draw the line the same way.
    first = _SECTION.search(text)
    head = text[:first.start()] if first else text
    fields: dict[str, list[str]] = {}
    for f in _FIELD.finditer(head):
        fields.setdefault(f.group(1), []).append(f.group(2))

    unknown = sorted(set(fields) - KNOWN_FIELDS)
    if unknown:
        raise Malformed(
            f"{at}unknown field{'s' if len(unknown) > 1 else ''} "
            f"{', '.join(f'`{u}:`' for u in unknown)} — one of "
            f"{', '.join(sorted(KNOWN_FIELDS))}. A field this store does not "
            f"read is a fact nothing carries")

    def one(key: str) -> str:
        v = fields.get(key, [])
        if len(v) > 1:
            raise Malformed(f"{at}`{key}:` given {len(v)} times; it takes one value")
        return v[0] if v else ""

    status = one("status")
    if status not in STATUSES:
        raise Malformed(f"{at}status {status!r} — one of {', '.join(STATUSES)}")

    # All three or none, and only a kept file: a Commons picture's credit is the entity
    # ledger's, which holds no row for an annotation.
    image, source, caption = one("image"), one("image-source"), one("image-caption")
    if image or source or caption:
        if not (image and source and caption):
            raise Malformed(
                f"{at}a picture is `image:`, `image-source:` and `image-caption:` "
                f"together — the block attributes only what the file says")
        if not pictures.is_file(image):
            raise Malformed(
                f"{at}`image: {image}` — an annotation's picture is `file:<path>`, "
                f"one the repository keeps")
        try:
            image = pictures.image_value(image)
        except ValueError as exc:
            raise Malformed(f"{at}{exc}") from exc
        if not source.lower().startswith(LINK_SCHEMES):
            raise Malformed(f"{at}`image-source: {source}` is not an http or https URL")

    attaches, seen = [], set()
    for raw in fields.get("attaches", []):
        target = parse_attach(raw, at)
        if target["raw"] in seen:
            raise Malformed(
                f"{at}`attaches: {target['raw']}` listed twice in one file; it "
                f"would render the annotation twice on the same thing")
        seen.add(target["raw"])
        attaches.append(target)

    # **An unknown section is refused**, unlike in the entity store: a mistyped
    # `## summary` would render as a blank banner across a page of the book.
    sections: dict[str, str] = {}
    marks = list(_SECTION.finditer(text))
    for i, s in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        name = s.group(1).strip().lower()
        if name not in SECTIONS:
            raise Malformed(
                f"{at}section `## {s.group(1)}` — the authored sections are "
                f"{', '.join(f'`## {s}`' for s in SECTIONS)}. The long text is "
                f"`## {FULL}` and not `## page`, because a page in this corpus "
                f"is a leaf of the book")
        sections[name] = text[s.end():end].strip("\n")

    summary = sections.get(SUMMARY, "").strip()
    if not summary:
        raise Malformed(
            f"{at}no `## {SUMMARY}`. It is what renders inline wherever this "
            f"annotation attaches, so an annotation without one would put an "
            f"empty block on a page")

    links = _link_rows(sections.get(LINKS, ""), at)
    defined = {r["alias"] for r in links}
    prose = f"{summary}\n{sections.get(FULL, '')}"
    used = set(LINKREF.findall(prose))
    if missing := sorted(used - defined):
        raise Malformed(
            f"{at}{', '.join(f'`[[{a}]]`' for a in missing)} resolves to no row "
            f"of `## {LINKS}`. A bracketed name with no colon is a link alias; "
            f"one with a colon is an entity")

    return {
        "id": f"{cls}:{slug}",
        "class": cls,
        "slug": slug,
        "title": title,
        "status": status,
        "placement": ANNOTATION_CLASSES[cls],
        "attaches": attaches,
        "image": image,
        "image_source": source,
        "image_caption": caption,
        "summary": summary,
        "full": sections.get(FULL, "").strip(),
        "links": links,
        # The aliases the prose actually reaches for, so `check` can report a
        # shelf entry nothing discusses without gating on it.
        "used_links": sorted(used),
    }


def expand_links(text: str, links: list[dict]) -> str:
    """`[[alias]]` → `[title](url)`, before any markup rule sees the text.

    Done here rather than in `edition_ui.inline_html`, whose safety rests on a closed rule
    set that knows one store: an ordinary markdown link goes through its `_LINK` rule and
    scheme allowlist.

    Runs before escaping, which is safe because `_link_rows` has validated every row; the
    title is escaped downstream like any other prose. An entity reference, which has a
    colon, is untouched.
    """
    by_alias = {r["alias"]: r for r in links}

    def sub(m: re.Match) -> str:
        row = by_alias.get(m.group(1))
        # An unresolved alias, which `parse` refuses, is left as written, never dropped.
        return f"[{row['title']}]({row['url']})" if row else m.group(0)

    return LINKREF.sub(sub, text)


def set_status(text: str, status: str, where: str = "") -> str:
    """Move an annotation's `status`, keyed off the line the parser reads.

    **Never a literal substring replace**: `_FIELD` accepts `- status:proposed` with no
    space, so the first literal match can sit in `## full`, and a ratification would be
    reported that did not happen.
    """
    if status not in STATUSES:
        raise ValueError(f"status {status!r} — one of {', '.join(STATUSES)}")
    at = f"{where}: " if where else ""
    first = _SECTION.search(text)
    head_end = first.start() if first else len(text)
    for f in _FIELD.finditer(text[:head_end]):
        if f.group(1) == "status":
            # `end(2)`: the field's `\s*$` runs on through the blank line where
            # this is the head's last field, and the next heading would join it.
            return f"{text[:f.start()]}- status: {status}{text[f.end(2):]}"
    raise Malformed(f"{at}no `- status:` line to move")


@names.one_look()
def load(root: Path = Path(".")) -> dict[str, dict]:
    """Every annotation, keyed by identity. An absent store is `{}`, never an error."""
    out: dict[str, dict] = {}
    base = ann_dir(root)
    if not base.is_dir():
        return out
    for path in sorted(base.glob("*/*.md")):
        rec = parse(path.read_text(encoding="utf-8"), str(path), root)
        rec |= {"dir_class": path.parent.name, "stem": path.stem, "path": path}
        out[rec["id"]] = rec
    return out


def renderable(store: dict[str, dict]) -> dict[str, dict]:
    """The subset that may attach to anything: the ratified ones.

    No route and no template may re-derive the rule. `proposed` records are still served
    at their own URL (module docstring).
    """
    return {k: v for k, v in store.items() if v["status"] == "ratified"}


def has_toc_attachments(store: dict[str, dict]) -> bool:
    """Does any ratified annotation attach to a ToC section?

    The reading view asks before printing its unwitnessed-folio sentence, which would
    otherwise explain the absence of something nobody has written.
    """
    return any(t["kind"] == "toc"
               for rec in renderable(store).values() for t in rec["attaches"])


def _placed(recs: list[dict]) -> dict[str, list[dict]]:
    """Records → `{"top": [...], "bottom": [...]}`, each sorted `(class, slug)`.

    Never ranked by importance: that would need an authored field.
    """
    out: dict[str, list[dict]] = {"top": [], "bottom": []}
    for rec in sorted(recs, key=lambda r: (r["class"], r["slug"])):
        out[rec["placement"]].append(rec)
    return out


def for_entity(store: dict[str, dict], ident: str) -> dict[str, list[dict]]:
    return _placed([r for r in renderable(store).values()
                    if any(t["kind"] == "entity" and t["value"] == ident
                           for t in r["attaches"])])


def for_toc(store: dict[str, dict], toc_id: str) -> dict[str, list[dict]]:
    return _placed([r for r in renderable(store).values()
                    if any(t["kind"] == "toc" and t["value"] == toc_id
                           for t in r["attaches"])])


def for_page(store: dict[str, dict], ref: str,
             toc_ids: list[str] | None = None) -> dict[str, list[dict]]:
    """What attaches to this leaf: named directly, or through a section of it.

    **`toc_ids` is passed in and never computed here.** Placing a leaf in a section runs
    `ref → folio → toc ids`, and many folios have no witness. Computed here, an empty
    result would mean both *no annotation attaches* and *we cannot say*; only the caller,
    who holds the folio, can tell a reader which.

    No `toc_ids` means *this leaf is placed in no section*, never *look them up for me*.
    """
    ref = norm_ref(ref)
    ids = set(toc_ids or ())
    hits = []
    for rec in renderable(store).values():
        for t in rec["attaches"]:
            if (t["kind"] == "page" and t["value"] == ref) or \
               (t["kind"] == "toc" and t["value"] in ids):
                hits.append(rec)
                break
    return _placed(hits)


@names.one_look()
def check(root: Path = Path("."), tick=None) -> dict:
    """The store gate: every file parses, and every target it names resolves.

    **Not checked: that a `page:` ref names a leaf the book has.** A clone holds no list
    of leaves (`scans/` is derived and ignored), so only the ref's shape is gated, and
    `reach` reports existence.
    """
    errors: list[str] = []
    store: dict[str, dict] = {}
    base = ann_dir(root)

    # A file directly under the store root is invisible to `glob("*/*.md")`.
    for stray in sorted(base.glob("*.md")) if base.is_dir() else []:
        errors.append(
            f"{stray}: a file directly under {ANNDIR}/ — an annotation lives in "
            f"its class's directory, {'/ or '.join(sorted(ANNOTATION_CLASSES))}/. "
            f"Nothing reads this file")

    doubtful: list[dict] = []
    for path in sorted(base.glob("*/*.md")) if base.is_dir() else []:
        if tick:
            tick()
        try:
            text = path.read_text(encoding="utf-8")
            rec = parse(text, str(path), root)
            errors += names.loose(text, root, ANNDIR, str(path))
            doubtful += names.doubtful(text, root, ANNDIR, str(path))
        except (Malformed, names.Unnamed) as exc:
            errors.append(str(exc))
            continue
        if rec["class"] != path.parent.name:
            errors.append(
                f"{path}: heading says `{rec['id']}` but the file sits in "
                f"{path.parent.name}/. The directory is the class")
            continue
        if rec["slug"] != path.stem:
            errors.append(
                f"{path}: heading says slug {rec['slug']!r} but the filename "
                f"says {path.stem!r}. The filename is the slug")
            continue
        if rec["id"] in store:
            errors.append(f"{path}: a second file claiming {rec['id']}")
            continue
        rec |= {"dir_class": path.parent.name, "stem": path.stem, "path": path}
        store[rec["id"]] = rec

    ents = entities.load(root)
    from .state import load_toc
    toc_ids = {e["id"] for e in load_toc(root)}

    unused: list[str] = []
    attested: frozenset[str] | None = None   # built on the first lexicon link
    for ident, rec in sorted(store.items()):
        where = rec["path"]
        if not rec["attaches"]:
            errors.append(
                f"{where}: attaches to nothing. An annotation with no target has "
                f"a URL and no way in — nothing on any page, card or section "
                f"leads to it")
        for t in rec["attaches"]:
            if t["kind"] == "entity" and t["value"] not in ents:
                errors.append(
                    f"{where}: `attaches: {t['raw']}` — no such entry in "
                    f"{entities.ENTDIR}/")
            elif t["kind"] == "toc" and t["value"] not in toc_ids:
                errors.append(
                    f"{where}: `attaches: {t['raw']}` — no such id in "
                    f"edition/toc.json")

        if rec["image"] and not shared(
                root, rec["image"][len(pictures.FILE_PREFIX):]).is_file():
            errors.append(f"{where}: `image: {rec['image']}` — no such file")

        prose = f"{rec['summary']}\n{rec['full']}"
        for target in entities.WIKILINK.findall(prose):
            cls = target.split(":", 1)[0]
            # `edition_ui._entity_link` would silently render an annotation reference
            # as a dangling entity.
            if cls in ANNOTATION_CLASSES:
                errors.append(
                    f"{where}: `[[{target}]]` — one annotation cannot reference "
                    f"another with brackets, because only the entity store is "
                    f"resolved there. Write a markdown link to "
                    f"`/edition/{addresses.annotation(target)}` instead")
            elif target not in ents:
                errors.append(f"{where}: `[[{target}]]` resolves to nothing")

        # `[form](#lang-ckt)` is a link into the lexicon, which holds only the
        # Tier-1 languages and only what `gt/ocr/` attests. Unrefused, either failure
        # renders: as literal markdown, or as an empty card.
        for form, code in langs.LANG_LINK.findall(prose):
            if not langs.is_tier1(code, native_langs(root)):
                errors.append(
                    f"{where}: `[{form}](#lang-{code})` — `{code}` is not a "
                    f"Tier-1 language, and the lexicon holds no other")
                continue
            if attested is None:
                attested = _attested(root)
            if unicodedata.normalize("NFD", form) not in attested:
                errors.append(
                    f"{where}: `[{form}](#lang-{code})` — no such form in "
                    f"gt/ocr/, so its lexicon card would be empty. Copy the form "
                    f"from the page (`text grep`), mark for mark")

        # A shelf may hold more than the summary discusses, so this is a row in
        # the report and never a gate.
        for row in rec["links"]:
            if row["alias"] not in rec["used_links"]:
                unused.append(f"{ident} {row['alias']}")

    proposed = sorted(k for k, v in store.items() if v["status"] != "ratified")
    return {
        "annotations": len(store),
        "notices": sum(1 for v in store.values() if v["class"] == "notice"),
        "supplements": sum(1 for v in store.values()
                           if v["class"] == "supplement"),
        "attachments": sum(len(v["attaches"]) for v in store.values()),
        "links": sum(len(v["links"]) for v in store.values()),
        "proposed": proposed,
        "unused_links": sorted(unused),
        "doubtful": doubtful,
        "errors": errors,
        "ok": not errors,
    }


def _attested(root: Path) -> frozenset[str]:
    """Every Tier-1 form `gt/ocr/` attests (`lookup.attested`), as NFD strings. A
    corpus walk, so `check` asks for it only when some prose links a form."""
    from . import lookup
    return frozenset(unicodedata.normalize("NFD", f["form"])
                     for f in lookup.attested(lookup.index(root)))


def reach(store: dict[str, dict], root: Path = Path("."),
          universe: str = "mz/ocr") -> dict:
    """Per annotation, which leaves it actually reaches, and by what route.

    `pages` are the leaves an annotation names directly, `via_section` those a `toc:`
    attachment reaches (`ref → folio → toc ids`, so only where something witnesses the
    folio), and `unknown` the `page:` attachments naming a leaf `universe` does not have.

    `unwitnessed` is **a bound, not a miss**: a leaf with no witnessed folio cannot be
    shown to fall inside the attached section *or* outside it. It is `0` for an
    annotation with no `toc:` attachment.

    `universe` is the store whose refs every count is against. `mz/ocr` by default: what
    the recognizer has read is what the reading view can show at all.
    """
    from . import paths
    from .apparatus import folio_index
    from .state import load_toc, toc_containing

    refs = paths.all_refs(root, universe)
    index = folio_index(root)
    folio_by_ref = {w["ref"]: folio for folio, ws in index.items() for w in ws}
    toc = load_toc(root)
    chains = {f: set(toc_containing(toc, f)) for f in index}

    known = set(refs)
    placed = {r: folio_by_ref[r] for r in refs if r in folio_by_ref}
    unwitnessed = sorted(known - set(placed))

    rows = []
    for ident, rec in sorted(store.items()):
        direct = sorted({t["value"] for t in rec["attaches"] if t["kind"] == "page"})
        sections = {t["value"] for t in rec["attaches"] if t["kind"] == "toc"}
        via = sorted({r for r, f in placed.items()
                      if chains.get(f, set()) & sections} - set(direct))
        rows.append({
            "id": ident,
            "class": rec["class"],
            "status": rec["status"],
            "pages": direct,
            "via_section": via,
            "sections": sorted(sections),
            "entities": sorted(t["value"] for t in rec["attaches"]
                               if t["kind"] == "entity"),
            "unwitnessed": len(unwitnessed) if sections else 0,
            "unknown": [r for r in direct if r not in known],
        })
    return {"universe": universe, "leaves": len(known),
            "witnessed": len(placed), "rows": rows}
