"""Assemble the per-page input contract: everything about a page that is not in
the page itself (`tei context`, and what `tei validate` reads back).

Everything here is deterministic. A reader consumes this; it never re-derives it.
Repo layout assumed:  scans/chukchi-PP-NNN.png   gt/fig/chukchi-PP-NNN.xml
                      gt/ocr/chukchi-PP-NNN.xml  tei/chukchi-PP-NNN.xml
                      edition/toc.json              gt/fig/ (captions)
                      config/lexicon_extra.txt

A page is identified by its **PP-NNN** ref and by nothing else (CLAUDE.md, "Source
rasters"). NNN is a scan index, *not* a printed folio, and neither is derivable from the
other; a folio comes from state.py, which knows it only because a transcribed page
recorded one.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from . import keying
from .detectors import detect_all
from .layout import stem_for
from .paths import scan_for
from .readings import text_source
from .refs import (
    _FOLIO_RE,
    APPARATUS_ZONES,
    DISCARD_ZONES,
    FOLIO_ZONES,
    _folio_in,
    _window_folio,
    norm_ref,
)
from .state import entry_state, foreign_terms_nearby, load_toc, toc_window

if TYPE_CHECKING:
    from .text import Book


def _running_title(recs: list[dict], ref: str, root: Path) -> dict | None:
    """The page's own statement of what page it is.

    `{text, folio, folio_from, bracketed, lines}`, or null where the page carries
    none of the three zones a folio can print in.

    **The folio is looked for in `FOLIO_ZONES` order, which is confidence, and
    `folio_from` says which zone answered.** A null `folio` means nothing parsed: read the
    number off the page, as with a null `expected_folio`.

    **`text` is the running title and only ever that**: the head line with any folio token
    taken out. `text` and `folio` are independent: `1-151`, a chapter opening, has no head
    and still yields a folio, from the quire marks.

    `tei generate` drops all three zones from the body as the printer's text, so this is
    where they are kept. The title and the number usually arrive as two lines, the
    segmenter splitting one printed line at its gap.
    """
    by_zone = {z: [r for r in recs if r.get("zone") == z] for z in FOLIO_ZONES}
    if not any(by_zone.values()):
        return None

    # Which of the three places this book prints its folio in
    # (`zones_config.GENERATE_DEFAULTS`). The *Materials* sets a signature in
    # `QuireMarksZone`, which read as a folio would be a confident wrong one: `1-177`
    # prints `16` at its foot and `121` in its head.
    from .zones_config import generate_rules
    rules = generate_rules(root)["folio"]
    zones = [z for z in FOLIO_ZONES
             if rules["quire_marks"] or z != "QuireMarksZone"]
    folio = bracketed = None
    source = ""
    for z in zones:
        hit = _folio_in(by_zone[z], edge=(z == "RunningTitleZone"
                                          and rules["running_title"] == "edge"))
        if hit:
            folio, bracketed = hit
            source = z
            break

    head = sorted(by_zone["RunningTitleZone"], key=lambda r: r.get("hpos") or 0)
    text = " ".join(t for t in ((r["text"] or "").strip() for r in head)
                    if t and not _FOLIO_RE.match(t))
    return {"text": text, "folio": folio, "folio_from": source or None,
            "bracketed": bracketed, "lines": sum(len(v) for v in by_zone.values())}




def _figures_on_page(ref: str, root: Path = Path(".")) -> list[dict]:
    """The figures the book prints on this page: its own number, and the caption.

    **`n` is the book's identity, not the store's**: the number the caption prints, unique
    across text-figures. No box count, because **the zone count is not the figure count in
    either direction**: `1-207` sets fig. 87 *a, b, c* in two boxes, and several boxes may
    tile one figure.

    **It is the generator's own source.** `figures.figure_boxes` gives both this list and
    the page's `<figure n>`, so `validate` checking one against the other is one witness,
    not two. Never derive the number from the caption here: `figure_boxes` also reads the
    editor's patches in `edition/figure_numbers.json`.

    `n` is null where the caption prints no number or there is no caption, and neither is
    an error: the build places such a figure by page. Plates restart their numbering, reach
    this list, and are never referenced from it.

    `caption` is the adjudicated text in `gt/fig/`. In *The Chukchee* it is empty only on
    `3-006` and `3-007`; empty captions elsewhere mean the store is being misread.
    """
    from .figures import figure_boxes
    return [{"n": f["n"], "caption": f["caption"]} for f in figure_boxes(ref, root)]




def _figure_line_warnings(recs: list[dict], ref: str,
                          root: Path = Path(".")) -> list[dict]:
    """Lines the segmenter ran across a figure boundary, and lines inside artwork.

      * `straddles_caption`: one `TextLine` spanning the end of a wrapped caption
        and the start of body text, with the caption's own reading attached.
      * `inside_graphic`: a line wholly inside a plain `GraphicZone`. Reported and
        never suppressed, since the zone is usually drawn too large: `3-006`'s
        `CONSANGUINITY.` is a real section heading.

    **The split is geometric, and only geometric.** ALTO here has one `String` per
    `TextLine` and no glyph boxes, so `caption_side` and `body_side` are two *boxes* and
    the text is handed over whole. Never split the string at a proportional index: that is
    a fabricated position.
    """
    from .figures import page_zones, readings_for, zone_suffix
    by_zone = {z["id"]: z for z in page_zones(ref, root)}
    try:
        texts = readings_for(ref, root)
    except (ValueError, OSError):
        texts = {}
    out = []
    for r in recs:
        zid = r.get("figdesc_straddle")
        if zid:
            z = by_zone.get(zid, {})
            cut = z.get("vpos")
            out.append({
                "kind": "straddles_caption", "index": r["index"],
                "line_id": r["line_id"], "zone_id": zid,
                "caption_side": f"{r['hpos']},{r['vpos']},{r['width']},"
                                f"{max(0, (cut or r['vpos']) - r['vpos'])}",
                "body_side": f"{r['hpos']},{cut},{r['width']},"
                             f"{max(0, r['vpos'] + r['height'] - (cut or r['vpos']))}",
                "caption": ((texts.get(zone_suffix(zid)) or {})
                            .get("text") or "")[:200],
            })
        elif r.get("in_graphic"):
            out.append({
                "kind": "inside_graphic", "index": r["index"],
                "line_id": r["line_id"], "zone_id": r["in_graphic"],
                "caption_side": "", "body_side": "", "caption": "",
            })
    return out


def _ocr_lines(ocr_path: Path, root: Path = Path("."),
               ref: str | None = None) -> list[dict]:
    """OCR lines by ALTO `index`, the targets an optional Tier-1 `@facs` cites.

    Read from the ALTO the page was built from; a pointer is resolved with
    `harness ocr zoom REF <index>`.

    **`APPARATUS_ZONES` are omitted**: `@facs` cites the line a Tier-1 span was read from,
    and a running head, a folio and a signature line are not in the body. A caption line
    stays: it leaves the body, but it is citable.

    `index` is an identity assigned by ALTO document order, never a position in this list,
    and is the key `ocr zoom` and `detector_flags` use. It does not resolve as a TEI URI:
    the corpus has no `<facsimile>`.
    """
    from .lines import page_lines
    return [{"index": r["index"], "text": r["text"]}
            for r in page_lines(ocr_path, root, ref=ref)
            if r["zone"] not in APPARATUS_ZONES]


def tier1_terms(ref: str, root: Path = Path("."), keys: bool = True,
                idx: dict | None = None, printed: bool = False,
                text: Book | None = None) -> list[dict]:
    """Tier-1 tokens a human has already keyed on this page, with a local handle.

    **The glyphs are never a model's to originate.** Anything that retypes `ɪᵋplɪˊlᴇ` can
    drop a U+0323 or read `ɪ` as `i`, and nothing downstream would disagree. So
    `tei generate` copies the token from here and stamps it `#gt`, and a reader names one
    by `index` or `key`.

    **`gt/` only, and never `mz/`**, whose recognizer reads none of the inventory. A page
    with no ground truth gets no list. **The one exception is a page published on its
    reading** (`readings.text_source`): its forms are a reader's off the raster, and the
    generator stamps them `#llm` and never `#gt`.

    **What counts as Tier-1** is an inventory glyph, a straight apostrophe where the text's
    rules read it as a mistyped stress mark (§2.1), or an override naming the occurrence.
    The list is a floor: a form made only of unmarked ASCII inventory members (`c` for
    English *sh*, plain `s`, `j`, `x`) is undetectable and gets no handle.

    **One token per handle**; no span in the corpus runs over several.

    `line` is the ALTO line index, the same identity `ocr_lines` and `detector_flags`
    carry, so a term resolves with `harness ocr zoom REF <line> --store gt`.

    **`keys=False` omits the `key` column, and with it the corpus walk that builds it**,
    which is nearly all of this function's cost. The column is then **absent** rather than
    empty: `key: ""` is a claim that no key resolves back to the form (`_with_keys`).

    `idx` is a prebuilt `lookup.index`, for a caller looping over pages; it
    changes nothing about the answer.
    """
    from .detectors import EDGE_PUNCT, TOKEN, bears_inventory, tier2
    from .text import book

    # **The words are the text's own** (`text.Book.rows`), so a form broken by a line end
    # or a page turn is one form, on the line it starts on. Its hyphen is whatever
    # `rulings/hyphens.md` says; where nobody has ruled, it stands as printed, and the
    # word's `join` says `tier1`: marking a word as native settles nothing about its hyphen
    # (the editor, 2026-12-26).
    text = text or book(root)
    keyed = text_source(ref, root)[0].exists()       # a plate has captions and no page
    ids = {r["index"]: r["line_id"] for r in text.lines(ref)} if keyed else {}
    out = []
    rules = keying.rules(root)
    # **What the print attached to a form is cut off**: English (`marks.prose_cut`,
    # `Kereˊtkun’s` is the handle `Kereˊtkun`, `keˊlᴇ-husband` the handle `keˊlᴇ`),
    # and the prose case ending a text's `stem_boundary` marks off
    # (`Ајӈан̀ва́т’омъ` is the handle `Ајӈан̀ва́т`). Always `marks.stemmer`, the cut the
    # lexicon's corpus walk makes, so page and lexicon agree on what a form is.
    # `printed` is the compound first pass's view, which wants the token as set.
    from .marks import stemmer
    cut = (lambda t: t) if printed else stemmer(root)
    # **An override selects its token, glyph or none.** `Toy`, `Mra` and `Q!x!` are
    # dog-driving calls (`1-147`) with no notation mark, and `Toy` is an English word
    # elsewhere, so no corpus-wide form row may name it. An override in
    # `rulings/languages/overrides.md` is one occurrence, by page, line `@ID` and form.
    page = stem_for(ref, root)
    overridden: dict[str, set[str]] = {}
    for (pg, line_id, f) in text.overrides:
        if pg == page:
            overridden.setdefault(line_id, set()).add(f)
    for index, line in text.body(ref) if keyed else ():
        for printed_tok in TOKEN.findall(line):
            tok = printed_tok.strip(EDGE_PUNCT)
            # `tier2` is `native_corpus`'s exclusion, shared so that page and frequency
            # tables agree. Russian `й` is и + U+0306 under NFD, an inventory member, so
            # `Чукотскій` (`1-031`) would otherwise pass for a Chukchee form.
            # `bears_inventory`, never a bare `INVENTORY_CHARS` scan: U+0308 is German's
            # commonest diacritic too (`Müller`). See `detectors.inventory_glyphs`.
            # A straight apostrophe makes a token Tier-1 only where the notation
            # reads it as a mistyped stress (`apostrophe_unlicensed`); a book that
            # prints the apostrophe holds it to be a slip for `’`, nothing more.
            # An override is one named occurrence and outranks both tests: the
            # glyph floor, and `tier2`, which takes «Гу-гук» (a fox's cry in a
            # Chukchi tale, 1-370) for Russian because its letters are.
            named = tok in overridden.get(ids[index], ())
            if (tok
                    and (named or (not tier2(tok, rules)
                                   and (bears_inventory(tok, rules)
                                        or ("'" in tok
                                            and rules.on("apostrophe_unlicensed")))))):
                tok = cut(tok)
                # **A suffix keeps the hyphen that says it is one** (`-teg̣ɪn`, `2-245`):
                # the form is the ending, in the span, its language row and its lexicon
                # card. **Except at the head of a line in a text that sets a break's
                # hyphen there** (`hyphen_leads`, the Materials' `-рэ́мкын`).
                at_head = line.lstrip().startswith(printed_tok)
                if (printed_tok.lstrip(EDGE_PUNCT.replace("-", "")).startswith("-" + tok)
                        and not (text.lead and at_head)):
                    tok = "-" + tok
                out.append({"index": len(out) + 1, "line": index,
                            "text": tok})
    # **A caption's forms follow the page's**, `line` naming the caption (`fig:` and its
    # zone) where a page's own names a line. The glyphs are `gt/fig/`'s.
    for zone, cap in text.captions(ref).items():
        for w in cap["words"]:
            tok = w["text"].strip(EDGE_PUNCT)
            if tok and not tier2(tok, rules) and bears_inventory(tok, rules):
                out.append({"index": len(out) + 1, "line": f"fig:{zone}", "text": cut(tok)})
    return _with_keys(out, root, idx) if keys else out


def _with_keys(rows: list[dict], root: Path,
               idx: dict | None = None) -> list[dict]:
    """Add the lexicon handle to each term, where one resolves back to it.

    **`index` addresses this page and `key` addresses the corpus.** `{key}` is what
    `entity alias` and `proposal set` expand, so a reader can name a form without keying a
    glyph of it.

    **A key is printed only where it resolves back to the very form beside it.** A bucket
    the book spells two ways refuses, and the cell is empty: "type this one".

    `min_pages=1`: a toponym printed once is still that toponym, and `1-359` is a gazetteer
    where nearly every form is a hapax.

    `lookup.index` walks the whole ground-truth corpus and is not cached, so a caller
    looping over pages should build it once and pass `idx`.

    A tree with no lexicon config has no keys, so every cell is empty and nothing raises.
    **The guard catches that config error and nothing wider**: "the index failed to build"
    must not reach a reader as the same empty column.
    """
    if not rows:
        return rows
    from .lookup import index, resolve
    from .marks import MarksConfigError, handle_key, handle_table

    try:
        idx = index(root) if idx is None else idx
    except MarksConfigError:
        return [{**r, "key": ""} for r in rows]
    table = handle_table(root)
    out = []
    for r in rows:
        key = ""
        try:
            cand = handle_key(r["text"], table)
        except ValueError:
            cand = ""
        if cand:
            form, _why = resolve(cand, root, min_pages=1, idx=idx)
            if form == r["text"]:
                key = cand
        out.append({**r, "key": key})
    return out


def entity_hits(ref: str, root: Path = Path("."),
                store: dict | None = None) -> list[dict]:
    """Every entity-alias hit on this page, linked or not.

    `store` is an `entities.load` a caller already holds; without it every entity file is
    parsed once per page.

    **The same matcher the generator ran**, over the same joined text, so the rows and the
    page agree by construction. `linked` is the generator's own bar: one ratified entity
    claims the form and its author marked it `auto: yes`.

    `ids` is every entity claiming the form. Several make the string ambiguous; one with
    `linked: false` is a form its author declared unsafe out of context. Both are the
    reader's to settle, never the tool's.
    """
    from .entities import alias_index, auto_forms, link_owner, load, match
    from .generate import page_blocks

    path, _ = text_source(ref, root)
    if not path.exists():
        return []
    store = load(root) if store is None else store
    idx = alias_index(store)
    if not idx:
        return []
    autos = auto_forms(idx)
    # The text joined and resolved exactly as the generator does it, so that a name linked
    # as `Chukchee` is not offered here as an open question about `Chuk-chee`.
    blocks, _ = page_blocks(ref, root)
    out = []
    for band, rows in blocks:
        if band is not None and band["label"] in APPARATUS_ZONES | DISCARD_ZONES:
            continue
        if not rows:
            continue
        # A hit's offset is resolved back to the line it *starts* on.
        starts, at = [], 0
        for _, t in rows:
            starts.append(at)
            at += len(t) + 1
        full = "\n".join(t for _, t in rows)
        for h in match(full, idx):
            line = next(ln for (ln, _), s in zip(reversed(rows),
                                                 reversed(starts), strict=True)
                        if s <= h["start"])
            out.append({"line": line, "form": h["form"],
                        "as_printed": " ".join(h["text"].split()),
                        "ids": " ".join(h["ids"]),
                        # The generator's own bar: a hyphenated spelling is never
                        # linked by rule, so it must not show as linked here.
                        "linked": link_owner(h, autos) is not None,
                        "status": h["status"] or "(several claim it)"})
    out.sort(key=lambda r: (r["line"], r["form"]))
    return out


def build_context(ref: str, root: Path = Path("."),
                  idx: dict | None = None,
                  store: dict | None = None) -> dict:
    """The whole per-page input contract, as one dict.

    Precomputed, since a reader that re-derived any of it could disagree with the validator
    that checks it.

    `idx` (a `lookup.index`) and `store` (an `entities.load`) are for a caller looping over
    pages to build once; neither changes a verdict.
    """
    from .generate import GENDIR  # local: `generate` imports this module
    from .seam import tail as seam_tail
    ref = norm_ref(ref)
    stem = stem_for(ref, root)
    # The text `tei generate` reads (`readings.text_source`): ground truth, or the
    # published reading where the text's ruling allows one.
    ocr, _ = text_source(ref, root)
    if not ocr.exists():
        raise FileNotFoundError(f"no {ocr} — {ref} has no ground truth yet; "
                                "the page is built only from gt/ocr/")

    state = entry_state(ref, root)
    from .lines import page_lines
    recs = page_lines(ocr, root)
    # **The flags fire over the body text alone** (`text.Book.body`): a caption is read in
    # `gt/fig/`, and the running head and signature line are the printer's. They are
    # excluded here and never in `ocr predict`, which would lose the OCR's only record of
    # the printed folio.
    #
    # Broken words are whole there, or `direc`/`tions` would be reported as words no
    # dictionary knows. A flag names the line its word starts on; a line left with no text
    # of its own is not there, so `_balance` sees one paragraph per page.
    from .text import book
    joined = [(t, str(i)) for i, t in book(root).body(ref)]
    detected = detect_all([t for t, _ in joined], root,
                          indices=[i for _, i in joined])
    figures = _figures_on_page(ref, root)
    # A term with a handle is not flagged too: the flag would invite a reader to read the
    # form instead of naming it. Suppressed on the pair of line and token, never on the
    # token alone, so the same form elsewhere stays flagged. The comparison holds only
    # because both sides cut `EDGE_PUNCT`. `t["line"]`, not `t["index"]`, which is the
    # page-local token handle.
    terms = tier1_terms(ref, root, idx=idx)
    ratified = {(str(t["line"]), t["text"]) for t in terms}
    detected["tokens"] = [f for f in detected["tokens"]
                          if (f["index"], f["token"]) not in ratified]

    running = _running_title(recs, ref, root)
    window_folio, window_witness = _window_folio(state["expected_folio"], running)

    return {
        # The validator's two fields: `root` for the full ToC id set, and `page_ref` to
        # re-read `tier1_terms` from the store and never from this dict, which would be
        # one witness twice.
        "page_ref": ref,
        "root": str(root),
        "page_image": str(scan_for(ref, root)),
        # The page itself, by path: never a second copy of its text.
        "generated": str(root / GENDIR / f"{stem}.xml"),
        # Folio is a prediction from the preceding transcribed page, or null.
        # Null is not a defect: it means read it off the image and don't guess.
        "expected_folio": state["expected_folio"],
        "folio_basis": {"prior_ref": state["prior_ref"],
                        "basis_ref": state["basis_ref"],
                        "basis_folio": state["basis_folio"]},
        # What the page itself says it is: an independent second witness to
        # `expected_folio`. The two disagreeing is the signal.
        "running_title": running,
        # A neighbourhood with marks, not a resolution. `open` is what the
        # milestone fold believes; it informs, it does not decide.
        "toc_window": toc_window(load_toc(root), window_folio,
                                 state["believed_open"]),
        # Which folio centred the window above, since an empty one has two causes.
        "toc_window_folio": {"folio": window_folio, "witness": window_witness},
        # The end of the previous page in `tei/`, so a reader can see whether this page
        # opens mid-element, as most do. Null when the predecessor has no page: then the
        # seam is unknown and `harness tei seam` refuses it too.
        "prev_tail": seam_tail(ref, root),
        "figures_on_page": figures,
        "figure_line_warnings": _figure_line_warnings(recs, ref, root),
        "ocr_lines": _ocr_lines(ocr, root, ref),
        "tier1_terms": terms,
        # Foreign spans on the neighbouring pages, for cross-checking a term keyed two
        # ways. Never a source to copy from: this page's `gt/ocr/` is the only source for
        # its Tier-1 content.
        "foreign_terms_nearby": foreign_terms_nearby(ref, root),
        # An aid to judgement, never an input to composition: the rows say what the store
        # claims about a string, and whether it is true *here* is the reader's to say.
        "entity_hits": entity_hits(ref, root, store),
        # Two tables, since the record shapes differ.
        "detector_flags": detected["tokens"],
        "balance_flags": detected["balance"],
    }
