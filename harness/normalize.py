"""Corpus normal-form and lookalike gate.

**NFD (`keying_spec.md` §1), and never NFKC.** NFKC has a compatibility decomposition for
two inventory glyphs and destroys them: U+1D4B folds to plain U+025B, U+02D9 to space +
combining dot. Name the form in every `normalize()` call.

The rules, all mechanical:

  nfd          blocks   every scoped file is NFD-conformant.
  marks        blocks   every combining mark sits on a base its licence covers (§2.6).
  folds        blocks   no codepoint or word the text's `folds` rewrite (`_fold_hits`).
  spacing      blocks   no run of 2+ spaces between non-space characters, no space
                        before `;`, `:`, `,`, `!`, or `?` (§2.9), and a footnote
                        marker's own spacing (§2.10).
  lookalikes   reports  no lookalike with no legitimate English use, and no straight
                        quote or apostrophe in keyed text.
  footnotes    reports  a page's footnote markers form a continuous run from 1, each
                        occurs at least twice (body reference + note opener), and no
                        line opens with a bare ASCII digit where a superscript was
                        meant.

**What blocks is an error; what reports is a question.** A lookalike needs a human ruling
on what the page prints (`keying_spec.md` §1), and a footnote run breaks legitimately at a
page seam, so either is only ever a worklist line. §2.9 has settled the spacing as a
typesetting artifact, and an unlicensed mark is a sequence the notation does not contain:
neither has a reading left to choose. See `detectors.MARK_LICENSE`.

**`convert` never fixes an unlicensed mark**: that means choosing a different glyph, which
is a human's act. The gate names the occurrence.

`lookalikes` is *unscoped*, unlike the ASCII policy: a caption in `gt/fig/` carries no
language markup, so nothing here can tell its English from its Chukchee. Its table
therefore holds only characters with no legitimate use in *either*. The curly quotes,
right in English and wrong in Tier-1, are checked against the TEI by `validate`, where the
language is known.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path

from . import keying
from .detectors import apostrophe_flags, footnote_report, unlicensed_marks, whole
from .keying import Rules
from .layout import workspace_root
from .parallel import ptrack
from .proposal_check import key_order

# §2.9: sentence-ending double space and thin space before ;/:/,/!/? are typesetting
# artifacts with no lexical content. A non-space neighbour is required on each side, so a
# line's leading indentation, and so a file's own JSON or XML layout, never matches.
#
# The punctuation here and in the spec are the same list, and neither may narrow without
# the other. A **run** of `!`/`?` must stay excluded: a caption writes an unknown figure
# number as `(??/???? ??/????)`, where the space before each `??` is notation.
#: Not the layout of a generated caption, which may open some spaces after its tag.
_MULTI_SPACE = re.compile(r"(?<=\S)(?<!<figDesc>) {2,}(?=\S)")
_SPACE_BEFORE_PUNCT = re.compile(r"[ \t]+([;:,]|[!?](?![!?]))")

# A necessary condition for any spacing pattern here, in one pass and without lookaround,
# which is faster. It answers "is there anything in this file at all", so it must be
# widened with them. A plain search for `"  "` would filter nothing: every indented JSON
# has one.
_SPACING_ANY = re.compile(r"\S {2,}\S|[ \t][;:,!?]|[ \t][¹²³⁴⁵⁶⁷⁸⁹]|\"[¹²³⁴⁵⁶⁷⁸⁹]\S")

# §2.10 marker spacing: **two rules with opposite signs**. A body reference sets tight
# against whatever precedes it (`mouth.¹`, `Steller,¹`); an opener sets marker, space,
# text (`¹ See, for instance`). Both are the print's own habit.
#
# **Position is read off the quote, not off a parse**, since `convert` rewrites raw source.
# JSON (`"text": "…`) and ALTO (`CONTENT="…`) both put the transcribed line immediately
# after a `"`, so a marker preceded by `"` is an opener and any other is a reference; the
# lookbehind excludes `"` to keep the two rules off one character.
#
# The few body references the print does space (`Kiˊhi ¹)`) are closed too. That costs the
# lexicon nothing: `detectors.EDGE_PUNCT` strips the marker, so `Kiˊhi¹)` tokenizes as
# `Kiˊhi`.
_MARKER_TIGHT = re.compile(r"(?<=[^\s\"])[ \t]+([¹²³⁴⁵⁶⁷⁸⁹])")
_MARKER_OPENER = re.compile(r"(?<=\")([¹²³⁴⁵⁶⁷⁸⁹])(?=\S)")

# **The body rule must not run on a line that opens a note.** Short notes are set run-in:
# `2-018` L33 prints `¹ Regarding … see Chapter XVII.` and then `² See p. 42.`, and the
# body rule would glue the second opener onto the first note's text. No local pattern
# tells the two apart (`XVII. ² See`, `mouth. ¹ The next`), but a body line never opens
# with a marker. What this gives up is tightening a body reference inside a footnote's own
# text, which the store does not attest.
_OPENER_LINE = re.compile(r"\"[¹²³⁴⁵⁶⁷⁸⁹]")

# A proposal's or decision's `note` and `resolved` are editorial commentary *about* the
# page, so §2.9 does not reach them. `convert` rewrites raw source and never parses, so the
# field is recognised by the shape of its line. Sound because `json.dump(indent=…)` writes
# these files, one field per physical line, any newline inside a value escaped.
_JSON_COMMENTARY = re.compile(r'^\s*"(?:note|resolved)":')


def _skip_line(line: str, commentary: bool) -> bool:
    """Lines no spacing rule applies to: `#` comments, and — in JSON — the two
    commentary fields. `commentary` is the caller saying "this file has them"."""
    return bool(line.lstrip().startswith("#")
                or (commentary and _JSON_COMMENTARY.match(line)))


def _fix_spacing(text: str, commentary: bool = False) -> str:
    """Fix §2.9 and §2.10 spacing, line by line, so that a `#`-comment line can be left
    alone: a comment may align with spaces."""
    out = []
    for line in text.split("\n"):
        if _skip_line(line, commentary):
            out.append(line)
            continue
        line = _MULTI_SPACE.sub(" ", line)
        line = _SPACE_BEFORE_PUNCT.sub(r"\1", line)
        if not _OPENER_LINE.search(line):
            line = _MARKER_TIGHT.sub(r"\1", line)
        line = _MARKER_OPENER.sub(r"\1 ", line)
        out.append(line)
    return "\n".join(out)


def _spacing_hits(text: str, commentary: bool = False) -> list[dict]:
    """Every spacing-drift occurrence, located. One record per match, not a tally."""
    # Whole-text probe first, since nearly every file is clean. A match still has to be
    # located line by line: one confined to skipped lines is not a hit.
    if not _SPACING_ANY.search(text):
        return []
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if _skip_line(line, commentary):
            continue
        pats = [(_MULTI_SPACE, "2+ spaces (§2.9 sentence spacing)"),
                (_SPACE_BEFORE_PUNCT, "space before ;/:/,/!/? (§2.9)"),
                (_MARKER_OPENER, "no space after a note opener (§2.10)")]
        if not _OPENER_LINE.search(line):
            pats.insert(2, (_MARKER_TIGHT, "space before a footnote marker (§2.10)"))
        for pat, label in pats:
            for m in pat.finditer(line):
                hits.append({"issue": label, "line": lineno,
                            "token": _token_at(line, m.start())})
    return hits

# The corpus. Prose that *quotes* glyph examples (CLAUDE.md, keying_spec.md, the skills)
# must stay out: it would fail a gate meant for the text itself. So must `mz/ocr/`, raw
# recognizer output, which this gate would block on.
#
# **When a store moves, its glob moves with it**: a glob left behind stops looking and
# says nothing. The file count `corpus normalize --all` reports must not change.
SCOPE_GLOBS = ("gt/ocr/*.xml", "llm/ocr/*.xml", "gt/fig/*.xml", "llm/fig/*.xml", "tei/*.xml",
               # NFD matters here because an alias spelled precomposed silently fails to
               # match the page. **The quote and apostrophe checks do not read this
               # store**: an entry is the editor's own voice, not the print, and holds
               # straight quotes a curly fold would corrupt (a `link:` value like
               # `wikipedia:Addison's_disease`, a romanization's soft sign,
               # `Medvezh'ya`).
               "edition/entities/*/*.md",
               "edition/*.json",
               # A model's English, whose Cyrillic arrives precomposed; `translation
               # check` refuses it until folded.
               "edition/translations/*.json",
               "config/*.json",
               "data/*.json",
               # The editor's answers. `save_decisions`
               # normalizes on write, so this is a regression check.
               "review/*/decision.json",
               # *The Chukchee*'s caption rulings and the reading they were made on, kept.
               "review/captions/proposal.json",
               "review/captions/decision.json")
# Not the rulings: `rulings_db.write` puts each row in NFD, and a ruling names the very marks
# it rules on, so nothing else here may touch one.

# `proposal.json` is a model's reading before adjudication, checked mid-pass by an explicit
# `--path` and never by the corpus walk: on a page already restored its worklist findings
# can never be resolved, and would be permanent noise.
PATH_ONLY_GLOBS = ("review/*/proposal.json",)


# The lookalike tables are the text's: `rules.lookalike_chars`, `rules.lookalike_seqs`, and
# `rules.lookalike_probes`, whose order (chars then sequences) is the report's row order.
# They hold codepoints with no legitimate use in English prose *or* in the transcription
# system, so never the curly quotes, which the book prints. Keep the messages in the idiom
# "X traps Y": X is what gets typed when Y was meant.
#
# U+2013 traps the HYPHEN, not the em dash: §2.11 has no en dash, and what gets typed as
# one is a numeric range (`1820–24`), a compound joiner. U+0131 traps ɪ (U+026A), the only
# licensed dotless small-cap sort (§2.3). g+U+0307, which U+0121 decomposes to, traps the
# canonical g+U+0323.


def _rel(p: Path, root: Path) -> str:
    """`p` as a report names it. A shared store's file sits above the text."""
    return os.path.relpath(p, root)


def scoped_files(root: Path = Path("."), include_path_only: bool = False) -> list[Path]:
    """Distinct corpus files, one entry per inode.

    Deduplicated by real path: where two globs reach one inode, `scan` would report the
    file twice and `convert` would skip it under its second name. Keep this even where no
    glob overlaps, since a store added later will not announce that it aliases another.
    The first name encountered wins, in SCOPE_GLOBS order.

    `include_path_only` adds `PATH_ONLY_GLOBS`; set it only when the caller was given an
    explicit `--path`.
    """
    out: list[Path] = []
    seen: set = set()
    globs = SCOPE_GLOBS + PATH_ONLY_GLOBS if include_path_only else SCOPE_GLOBS
    # What a text shares with its workspace is still this text's to gate.
    ws = workspace_root(root)
    for pat, base in [(pat, b) for pat in globs for b in (root, ws)
                      if b == root or (b is not None
                                       and pat.startswith("edition/"))]:
        for p in sorted(base.glob(pat)):
            # A directory can hold both `mets.xml` and `METS.xml`; neither is corpus,
            # and a manifest has no text to normalize. `tei/book.xml` is joined of the pages,
            # which are read themselves, and of what the edition says in its own voice.
            if not p.is_file() or p.name.lower() in ("mets.xml", "book.xml"):
                continue
            try:
                key = p.resolve()
            except OSError:  # broken symlink
                continue
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
    return out


def _lookalikes(text: str, rules: Rules) -> list[dict]:
    """Every lookalike occurrence, located. Assumes NFD input.

    One record per occurrence with the line and the containing token, since each needs a
    human ruling on what the page prints.
    """
    # Hits come out grouped by probe within a line; keep that order, or a worklist shows
    # churn in every diff.
    probes = rules.lookalike_probes
    if not any(probe in text for probe, _ in probes):
        return []
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for probe, msg in probes:
            start = 0
            while (pos := line.find(probe, start)) != -1:
                hits.append({"trap": msg, "line": lineno,
                             "token": _token_at(line, pos)})
                start = pos + len(probe)
    return hits


def _unruled(text: str, p: Path, root: Path) -> str:
    """`text` with each spelling ruled the print's own there (`rulings.meant`) blanked out,
    so that no question about its marks is asked. Only a form that is not ASCII can raise one."""
    from .refs import ref_of_line
    from .rulings import meant
    for form in meant(root, ref_of_line(p.stem) or ref_of_line(p.parent.name)):
        if not form.isascii():
            text = whole(form).sub(lambda m: " " * len(m[0]), text)
    return text


STRAIGHT_QUOTE_TRAP = "U+0022 traps curly “ ” — the book sets curly quotes throughout"


def _quote_hits(p: Path, root: Path) -> list[dict]:
    """Straight U+0022 inside keyed text: a proposal's or decision's `text` fields, and the
    `CONTENT` of an `ocr/` ALTO.

    Each file is parsed, since XML and JSON syntax is itself built from U+0022. `note` and
    `resolved` fields are **not scanned**: they are commentary about the page and may
    quote something verbatim (`1-151`'s cites `<pb n="115"/>`).

    Flags and never pairs or fixes: a printed gloss can wrap across lines, so which close
    belongs to which open would be a guess. One record per occurrence. XML hits are keyed
    by **ALTO order index**, not `TextLine/@ID`, so `harness reading zoom PP-NNN --only
    <index>` takes them directly.
    """
    rel = _rel(p, root)
    hits = []
    if p.suffix == ".json" and p.name in ("proposal.json", "decision.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return hits
        for idx, rec in sorted(data.get("lines", {}).items(), key=key_order):
            val = rec.get("text", "")
            start = 0
            while (pos := val.find('"', start)) != -1:
                hits.append({"path": rel, "trap": STRAIGHT_QUOTE_TRAP,
                            "line": idx, "token": f"text: {_token_at(val, pos)}"})
                start = pos + 1
    elif p.suffix == ".xml" and p.parent.name == "ocr":
        from lxml import etree
        try:
            root_el = etree.parse(str(p)).getroot()
        except (etree.XMLSyntaxError, OSError):
            return hits
        for i, tl in enumerate(root_el.iter("{*}TextLine")):
            for s in tl.findall("{*}String"):
                content = s.get("CONTENT") or ""
                start = 0
                while (pos := content.find('"', start)) != -1:
                    hits.append({"path": rel, "trap": STRAIGHT_QUOTE_TRAP,
                                "line": i, "token": _token_at(content, pos)})
                    start = pos + 1
    return hits


_APOSTROPHE_TRAPS = {
    "english": "U+0027 traps curly ’ — English prose sets curly apostrophes "
              "too (§1), same rule as the quote pair",
    "unlicensed": "U+0027 inside a Tier-1 form (§2.1: no licensed position) "
                 "— a mistyped stress mark U+02CA",
    "prose": "U+0027 traps curly ’ — this book prints the apostrophe, so a "
             "straight one is a slip for it (the text's keying rules)",
}


def _apostrophe_hits(p: Path, root: Path, rules: Rules) -> list[dict]:
    """Every straight U+0027 in keyed text, scoped as `_quote_hits` is.

    `detectors.apostrophe_flags` names the kind: an English token wants the curly ’ the
    book sets, and a Tier-1 token has no licensed position for the codepoint at all
    (§2.1), so both are defects.
    """
    rel = _rel(p, root)
    hits = []
    if p.suffix == ".json" and p.name in ("proposal.json", "decision.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return hits
        for idx, rec in sorted(data.get("lines", {}).items(), key=key_order):
            val = rec.get("text", "")
            for h in apostrophe_flags(val, rules):
                hits.append({"path": rel, "trap": _APOSTROPHE_TRAPS[h["kind"]],
                            "line": idx, "token": f"text: {h['token']}"})
    elif p.suffix == ".xml" and p.parent.name == "ocr":
        from lxml import etree
        try:
            root_el = etree.parse(str(p)).getroot()
        except (etree.XMLSyntaxError, OSError):
            return hits
        for i, tl in enumerate(root_el.iter("{*}TextLine")):
            for s in tl.findall("{*}String"):
                content = s.get("CONTENT") or ""
                for h in apostrophe_flags(content, rules):
                    hits.append({"path": rel, "trap": _APOSTROPHE_TRAPS[h["kind"]],
                                "line": i, "token": h["token"]})
    return hits


def _footnote_hits(p: Path, root: Path, paren_opener: bool = False) -> list[dict]:
    """Page-level footnote-marker consistency, per file (`detectors.footnote_report`).

    Scoped to OCR ALTO, proposals and decisions, the stores that hold a page's running text
    in line order. `gt/fig/` carries no `TextLine`, and in the `edition/` stores a marker
    is a citation, not a note anchor.

    **Report-only**: at a page seam a note's reference and its text fall on different
    pages, so a hit is a page to look at, not a proven defect.
    """
    rel = _rel(p, root)
    texts: list[str] = []
    if p.suffix == ".json" and p.name in ("proposal.json", "decision.json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        texts = [rec.get("text", "") for _, rec in
                 sorted(data.get("lines", {}).items(), key=key_order)]
    elif p.suffix == ".xml" and p.parent.name == "ocr":
        from lxml import etree
        try:
            root_el = etree.parse(str(p)).getroot()
        except (etree.XMLSyntaxError, OSError):
            return []
        texts = [" ".join(s.get("CONTENT") or "" for s in tl.findall("{*}String"))
                 for tl in root_el.iter("{*}TextLine")]
    else:
        return []

    rep = footnote_report(texts, paren_opener)
    hits = []
    if rep["gaps"]:
        hits.append({"path": rel, "trap": "marker run has gaps",
                     "line": "-", "token": f"missing {rep['gaps']} from 1..{max(rep['counts'])}"})
    if rep["singletons"]:
        hits.append({"path": rel, "trap": "marker printed twice, keyed once",
                     "line": "-", "token": f"{rep['singletons']} occurs once "
                                           "(body reference + note opener expected)"})
    for op in rep["ascii_openers"]:
        hits.append({"path": rel, "trap": "bare ASCII digit where a superscript was meant",
                     "line": op["line"], "token": op["text"]})
    return hits


def _token_at(line: str, pos: int) -> str:
    """The whitespace-delimited token containing `pos`, capped for display."""
    left = line.rfind(" ", 0, pos) + 1
    right = line.find(" ", pos)
    tok = line[left:right if right != -1 else len(line)]
    return tok[:48] if tok.strip() else repr(line[max(0, pos - 20):pos + 20])


def _precomposed(text: str) -> str:
    """Which characters NFD would decompose, and how many of each."""
    counts: dict[str, int] = {}
    for ch in text:
        if ord(ch) > 127 and unicodedata.decomposition(ch) \
                and not unicodedata.decomposition(ch).startswith("<"):
            counts[ch] = counts.get(ch, 0) + 1
    return " ".join(f"{c}(U+{ord(c):04X})×{n}"
                    for c, n in sorted(counts.items(), key=lambda kv: -kv[1]))


def _filter_scoped(universe: list[Path], paths: list[Path]) -> list[Path]:
    """Narrow `universe` to files matching `paths` — each entry either a file
    (exact match) or a directory (every scoped file resolving underneath it).

    Only narrows the corpus glob, never widens it: a path outside it contributes no files.
    """
    files = {p for p in paths if p.is_file()}
    dirs = [p.resolve() for p in paths if p.is_dir()]
    wanted_files = {p.resolve() for p in files}
    out = []
    for p in universe:
        rp = p.resolve()
        if rp in wanted_files or any(rp.is_relative_to(d) for d in dirs):
            out.append(p)
    return out


_TEXT_TABLE_HEAD = re.compile(r"^##\s+aliases:\s+(\S+)\s*$")


def _with_table_rules(lines: list[str], rules, root: Path):
    """Each line with the rules it is judged by. **A text's alias table is that
    text's**: a shared entity card is judged by the workspace's rules, as
    `keying.rules_for` says, except under `## aliases: STEM`, whose forms are
    the ones that text prints and are licensed by its table: the *Materials*'
    ў is a sort of that book's notation, and no mark The Chukchee licenses."""
    from .layout import PROJECT_JSON, stem, workspace_root
    roots: dict[str, Path] | None = None
    current = rules
    for line in lines:
        m = _TEXT_TABLE_HEAD.match(line)
        if m:
            if roots is None:
                ws = workspace_root(root)
                roots = ({stem(pj.parent): pj.parent for pj in ws.glob(f"*/{PROJECT_JSON}")}
                         if ws is not None else {})
            text = roots.get(m.group(1))
            current = keying.rules(text) if text is not None else rules
        elif line.startswith("## "):
            current = rules
        yield line, current


def scan(root: Path = Path("."), paths: list[Path] | None = None,
         tick=None) -> dict:
    """Per-file conformance, without writing anything.

    `delta` is the codepoint count NFD would add. `paths` narrows the walk to those files,
    or to every scoped file under those directories (`_filter_scoped`).
    """
    files, offenders, worklist, unlicensed, spacing, footnotes = 0, [], [], [], [], []
    folds: list[dict] = []
    universe = scoped_files(root, include_path_only=paths is not None)
    if paths is not None:
        universe = _filter_scoped(universe, paths)
    for p in ptrack(universe, tick):
        rel = _rel(p, root)
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            offenders.append({"path": rel, "delta": 0, "chars": f"unreadable: {e}"})
            continue
        files += 1
        nfd = unicodedata.normalize("NFD", text)
        if nfd != text:
            offenders.append({"path": rel, "delta": len(nfd) - len(text),
                              "chars": _precomposed(text)})
        # Checked against the NFD form, so a precomposed lookalike and its decomposed twin
        # report identically.
        rules = keying.rules_for(p, root)
        if _folds_apply(p, root):
            folds += _fold_hits(_mask_description(nfd, p), rel, rules)
        asked = _unruled(nfd, p, root)
        for h in _lookalikes(asked, rules):
            worklist.append({"path": rel, **h})
        worklist += _quote_hits(p, root)
        worklist += _apostrophe_hits(p, root, rules)
        # Over the masked text, as the folds are: an ALTO's processing description records
        # the fold table (`ď>ð`), which names a mark on a base no licence covers and is no
        # reading.
        for lineno, (line, line_rules) in enumerate(
                _with_table_rules(_mask_description(asked, p).splitlines(), rules, root),
                start=1):
            if '"title_en":' in line:    # the edition's own spelling: `Áttymlў`, `Ӈy̆rón`
                continue
            for h in unlicensed_marks(line, line_rules):
                unlicensed.append({"path": rel, "line": lineno, **h})
        for h in _spacing_hits(text, commentary=p.suffix == ".json"):
            spacing.append({"path": rel, **h})
        footnotes += _footnote_hits(p, root, rules.on("footnote_paren_opener"))
    return {"files": files, "nfd_offenders": offenders,
            "unlicensed_marks": unlicensed, "lookalikes": worklist,
            "spacing_offenders": spacing, "footnote_markers": footnotes,
            "fold_offenders": folds}


def _folds_apply(p: Path, root: Path) -> bool:
    """Not under `config/`: the rulings name the very codepoints they fold, and
    folding `keying.json` would rewrite a fold's own key into its target."""
    try:
        return Path(p).resolve().relative_to(Path(root).resolve()).parts[0] != "config"
    except ValueError:
        return True


#: An ALTO file's `<Description>` is provenance: `lines import` records there the folds it
#: applied, from and to, so **no fold may run over it**.
_ALTO_DESCRIPTION = re.compile(r"<Description>.*?</Description>", re.S)


def _fold_outside_description(text: str, p: Path, rules: Rules) -> str:
    """`rules.fold(text)`, except inside an ALTO file's `<Description>`."""
    if p.suffix != ".xml":
        return rules.fold(text)
    out, at = [], 0
    for m in _ALTO_DESCRIPTION.finditer(text):
        out += [rules.fold(text[at:m.start()]), m.group()]
        at = m.end()
    return "".join(out) + rules.fold(text[at:])


def _mask_description(text: str, p: Path) -> str:
    """`text` with an ALTO `<Description>` blanked, its newlines kept so that
    line numbers still point into the file."""
    if p.suffix != ".xml":
        return text
    return _ALTO_DESCRIPTION.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)


def _fold_hits(nfd: str, rel: str, rules: Rules) -> list[dict]:
    """Each codepoint the text's `folds` rewrite, and each word its word-level
    folds rewrite, located by line and token.

    A fold is a sort the editor has identified, or a lookalike the editor's rule
    names, so a hit has no reading left to adjudicate and blocks like NFD drift;
    `--commit` writes it.
    """
    if not rules.fold_spans(nfd):
        return []
    return [{"path": rel, "line": n, "token": _token_at(line, i),
             "from": a, "to": b}
            for n, line in enumerate(nfd.splitlines(), start=1)
            for i, a, b in rules.fold_spans(line)]


def convert(root: Path = Path("."), dry_run: bool = False,
            paths: list[Path] | None = None, tick=None) -> dict:
    """Rewrite non-conformant files: NFD, the text's folds, and the spacing rules
    (`_fix_spacing`). `paths` narrows as `scan`'s does.

    Operates on **raw file source, never a parsed tree**. XML syntax is ASCII and so
    NFD-invariant; a parse-and-serialize round trip would bury the real changes in
    cosmetic ones.

    Two checks, both able to fail (`NFD(before) == NFD(after)` could not):

      read-back   the file re-read equals what was meant, which catches an encoder or
                  filesystem failure.
      structure   the file's shape is unchanged (`_xml_shape`, `_json_shape`).

    A file with a structure check that **does not parse to begin with** is refused and
    reported, since nothing could then tell a rewrite from a corruption.

    A normalization pass must never share a run with a coordinate migration:
    `tools/migrate_coords.py`'s byte-exact `content_digest` cannot tell "corrupted" from
    "normalized".
    """
    changed, failed = [], []
    universe = scoped_files(root, include_path_only=paths is not None)
    if paths is not None:
        universe = _filter_scoped(universe, paths)
    for p in ptrack(universe, tick):
        try:
            before = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        nfd = unicodedata.normalize("NFD", before)
        if _folds_apply(p, root):
            nfd = _fold_outside_description(nfd, p, keying.rules_for(p, root))
        after = _fix_spacing(nfd, commentary=p.suffix == ".json")
        if after == before:
            continue

        fold = (keying.rules_for(p, root).fold if _folds_apply(p, root)
                else None)
        if p.suffix == ".xml":
            shape_before, shape_kind = _xml_shape(p), "XML"
        elif p.suffix == ".json":
            shape_before, shape_kind = _json_shape(p, fold), "JSON"
        else:
            shape_before, shape_kind = None, None
        # Not `shape_before is None`, which an ordinary store JSON also answers
        # (`_parses`).
        if shape_kind is not None and not _parses(p, shape_kind):
            failed.append({"path": _rel(p, root),
                           "note": f"REFUSED: {shape_kind} does not parse, so no "
                                   "shape check can witness the rewrite"})
            continue
        if dry_run:
            changed.append({"path": _rel(p, root),
                            "delta": len(after) - len(before)})
            continue

        p.write_text(after, encoding="utf-8")

        if p.read_text(encoding="utf-8") != after:
            failed.append({"path": _rel(p, root),
                           "note": "ABORTED: read-back does not match what was written"})
            continue
        if shape_before is not None:
            shape_after = (_xml_shape(p) if shape_kind == "XML"
                           else _json_shape(p, fold))
            if shape_after != shape_before:
                failed.append({"path": _rel(p, root),
                               "note": f"ABORTED: {shape_kind} shape moved "
                                       f"{shape_before} -> {shape_after}"})
                continue
        changed.append({"path": _rel(p, root),
                        "delta": len(after) - len(before)})
    return {"changed": changed, "failed": failed, "dry_run": dry_run}


def _parses(p: Path, kind: str) -> bool:
    """Does this file parse at all?

    **Not the same as a `_json_shape` of `None`**, which also means a file that parses and
    holds no `lines` key: every scoped JSON but a proposal or decision.
    """
    from lxml import etree
    try:
        if kind == "XML":
            etree.parse(str(p))
        else:
            json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, etree.XMLSyntaxError,
            json.JSONDecodeError):
        return False
    return True


def _json_shape(p: Path, fold: Callable[[str], str] | None = None) -> tuple | None:
    """(line-index set, per-line text after the folds). None if it will not parse or holds
    no `lines` object.

    The question is whether anything happened *other than* what `convert` may do, so each
    kind of change it is licensed to make is applied here before comparing, or a sound
    write is reported as an abort: NFD, runs of whitespace, `_fix_spacing` (which removes
    and adds single spaces), and the text's own `folds`, passed as `fold`. **A new kind of
    rewrite in `convert` needs its fold here.**
    """
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    lines = data.get("lines") if isinstance(data, dict) else None
    if not isinstance(lines, dict):
        return None
    def norm(s: str) -> str:
        s = unicodedata.normalize("NFD", re.sub(r"\s+", " ", s))
        return fold(s) if fold else s
    folded = {k: _fix_spacing(norm(v.get("text", "")), commentary=True).strip()
              for k, v in lines.items()}
    return (frozenset(lines.keys()), folded)


def _xml_shape(p: Path) -> tuple[int, int] | None:
    """(element count, String/@CONTENT count). None if it will not parse.

    Not a hash of the text: a digest of the string the normalizer produced would agree with
    it no matter what, where an independent parse can disagree.
    """
    from lxml import etree
    try:
        root_el = etree.parse(str(p)).getroot()
    except (etree.XMLSyntaxError, OSError):
        return None
    return (sum(1 for _ in root_el.iter()),
            sum(1 for s in root_el.iter("{*}String") if s.get("CONTENT") is not None))
