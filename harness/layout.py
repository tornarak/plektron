"""Which text a store belongs to, and what its page files are called.

**One text, one stem, in kebab-case**: `chukchi`, `chukchi-mythology`. A page's files are
`<stem>-PP-NNN.*` in every store, and the stem is declared once, in the `project.json` at
the top of the text's stores. Nothing derives it from the folder and there is no default:
a store with no manifest refuses.

**Imports nothing from this package but the leaves `refs.py` and `langs.py`**, so it
cannot join a cycle. Everything that has to spell a file name comes here.

What else a manifest may declare, each with a default that fits *The Chukchee*:

- `lang`: the language the book's prose is in, which nothing on a page states.
- `dpi`: the resolution the source PDFs place their masters at, which `scans` refuses a
  page against and every raster-pixel threshold is scaled by.
- `read_twice`: the share of the pages a model reads that a second one reads too, told
  nothing of the first, which is what the book's error rate is measured on.
- `witnesses`: second copies of the book, never cut into `scans/`, read only as a second
  reading.
- `omit`: leaves the *digitizer* added (a QR code, a usage notice), never cut. A library's
  own cover or flyleaf is the copy's, and is `masterless` instead.

The keying rules are not named here: they are `config/keying.json`, `layered`.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any

from . import picture_names
from .langs import NOT_LANGUAGES, base, is_known
from .look import once
from .refs import REF_RE, norm_ref, parse_ref

#: The name of the manifest, and of what makes a directory a text's.
PROJECT_JSON = "project.json"
WORKSPACE_JSON = "workspace.json"

STEM_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z][a-z0-9]*)*$")

#: What a manifest may say about going public: `edition` publishes the text's
#: `tei/`, and absent keeps it off the site.
PUBLISH = frozenset({"edition", None})
#: An agent's name, its file under `.claude/agents/`. Whether a pass dispatches it is
#: `dispatch.reading_tracks`' question.
READER_RE = re.compile(r"^[a-z][a-z0-9-]*$")
DEFAULT_READER = "groundtruth-reader"

#: What a manifest that says nothing about these means.
DEFAULT_LANG = "en"
DEFAULT_DPI = 300

#: The share of a model-read book's pages that are read twice (`twice`).
DEFAULT_READ_TWICE = 0.05

#: A witness's id: one lowercase letter, as `--witness b` spells it.
WITNESS_ID_RE = re.compile(r"^[a-z]$")
#: Where a witness's PDF lives: under `pdfs/witness/`, so `scans`' non-recursive
#: glob of `pdfs/*.pdf` can never cut it into `scans/` by a substring match.
WITNESS_DIR = "pdfs/witness/"


def _refuse(p: Path, msg: str) -> None:
    raise ProjectError(f"{p}: {msg}")


def _check_texts_fields(p: Path, rec: dict) -> None:
    """The optional fields, each checked when present: here, because a manifest is read
    once and trusted everywhere after."""
    lang = rec.get("lang", DEFAULT_LANG)
    if not is_known(lang):
        _refuse(p, f"`lang` {lang!r} is not in langs.LANGS — add it there, with "
                   "the evidence, before a text may be written in it")
    prose = rec.get("prose_langs", [DEFAULT_LANG])
    if not (isinstance(prose, list) and all(isinstance(c, str) for c in prose)):
        _refuse(p, f"`prose_langs` is a list of language codes; got {prose!r}")
    native = rec.get("native_langs", [])
    if not (isinstance(native, list) and all(isinstance(c, str) for c in native)):
        _refuse(p, f"`native_langs` is a list of language codes; got {native!r}")
    for field, codes in (("prose_langs", prose), ("native_langs", native)):
        for c in codes:
            if not is_known(c) or c != base(c) or c in NOT_LANGUAGES:
                _refuse(p, f"`{field}` holds {c!r}, which is no language in langs.LANGS")
    if both := sorted(set(native) & {*prose, DEFAULT_LANG}):
        _refuse(p, f"{both} in both `prose_langs` and `native_langs`: a book's language is "
                   "its own prose or one it transcribes")
    if lang != DEFAULT_LANG and lang not in prose:
        _refuse(p, f"`lang` {lang!r} is not in `prose_langs`. A Tier-1 language is never "
                   "a book's base: it would exempt every unmarked span from the firewall")
    if "notation" in rec:
        _refuse(p, "`notation` is retired: a text's keying rules are its "
                   "config/keying.json laid over its workspace's, and a name for "
                   "them would say the same thing twice")
    dpi = rec.get("dpi", DEFAULT_DPI)
    if not isinstance(dpi, int) or isinstance(dpi, bool) or dpi <= 0:
        _refuse(p, f"`dpi` must be a positive integer; got {dpi!r}")
    for part in rec.get("parts", ()):
        at = part.get("scan_dpi", dpi)
        if not isinstance(at, int) or isinstance(at, bool) or at <= 0 or dpi % at:
            _refuse(p, f"part {part.get('n')}: `scan_dpi` is what that part's PDF was scanned "
                       f"at, going a whole number of times into the text's {dpi}, or absent "
                       f"where the two are one; got {at!r}")
    seen = set()
    for w in rec.get("witnesses", ()):
        if not (isinstance(w, dict) and isinstance(w.get("id"), str)
                and WITNESS_ID_RE.match(w["id"]) and isinstance(w.get("pdf"), str)
                and w["pdf"].startswith(WITNESS_DIR) and w["pdf"].endswith(".pdf")
                and isinstance(w.get("label"), str) and w["label"]):
            _refuse(p, f"a witness is {{\"id\": one letter, \"pdf\": "
                       f"\"{WITNESS_DIR}….pdf\", \"label\": …}}; got {w!r}")
        if w["id"] in seen:
            _refuse(p, f"witness id {w['id']!r} is declared twice")
        seen.add(w["id"])
        # The editor's pairings for pages the text alone cannot settle (`lines pair`):
        # a copy-A ref to the 1-based page of the witness PDF that is its reading.
        wmap = w.get("map", {})
        if not (isinstance(wmap, dict) and all(
                isinstance(k, str) and REF_RE.match(k) and isinstance(v, int)
                and not isinstance(v, bool) and v > 0 for k, v in wmap.items())):
            _refuse(p, f"witness {w['id']!r}: `map` is {{\"PP-NNN\": witness page}}; "
                       f"got {wmap!r}")
    if "zones_publish" in rec:
        _refuse(p, "`zones_publish` is retired: agents' zones go in with `harness zones "
                   "accept`, and the share reviewed twice is `read_twice`")
    rows = rec.get("interlinear", False)
    if not isinstance(rows, bool) and not (isinstance(rows, list) and rows and all(
            isinstance(r, str) and REF_RE.match(r) for r in rows)):
        _refuse(p, "`interlinear` is true where the book glosses its texts word by word, the "
                   f"pages that do where few of them do, or absent; got {rows!r}")
    cols = rec.get("two_columns", [])
    if not isinstance(cols, list) or not all(isinstance(r, str) and REF_RE.match(r) for r in cols):
        _refuse(p, "`two_columns` lists the pages that set a text beside its translation with a "
                   f"line between them, PP-NNN, or is absent; got {cols!r}")
    again = rec.get("read_twice", DEFAULT_READ_TWICE)
    if isinstance(again, bool) or not isinstance(again, (int, float)) or not 0 <= again <= 1:
        _refuse(p, "`read_twice` is the share of the pages a model reads that a second reader "
                   f"reads too, from 0 to 1, or absent for {DEFAULT_READ_TWICE}; got {again!r}")
    if not READER_RE.match(str(rec.get("reader", DEFAULT_READER))):
        _refuse(p, f"`reader` names the agent this text's reading pass dispatches, "
                   f"by its file's name, or absent for {DEFAULT_READER}; "
                   f"got {rec['reader']!r}")
    if "issues_before" in rec and not _is_before(rec["issues_before"]):
        _refuse(p, "`issues_before` is {\"n\": how many, \"until\": \"YYYY-MM-DD\", "
                   f"\"basis\": what it was worked out from}}; got {rec['issues_before']!r}")
    for field_ in ("masterless", "omit"):
        for ref in rec.get(field_, ()):
            if not (isinstance(ref, str) and REF_RE.match(ref)):
                _refuse(p, f"`{field_}` holds page refs, PP-NNN; got {ref!r}")
    both = set(rec.get("masterless", ())) & set(rec.get("omit", ()))
    if both:
        _refuse(p, f"{sorted(both)} in both `masterless` and `omit`: a leaf is either "
                   "the book's, taken at its own size, or the digitizer's, never cut")


class ProjectError(ValueError):
    """A manifest that is missing or says something it may not."""


@cache
def _project(path: str) -> dict:
    p = Path(path) / PROJECT_JSON
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ProjectError(f"no {PROJECT_JSON} at {path}: not a text's stores") from None
    except json.JSONDecodeError as e:
        raise ProjectError(f"{p}: not JSON: {e}") from None
    stem = rec.get("stem") if isinstance(rec, dict) else None
    if not isinstance(stem, str) or not STEM_RE.match(stem):
        raise ProjectError(f"{p}: `stem` must be kebab-case, e.g. `chukchi-mythology`; "
                           f"got {stem!r}")
    if rec.get("publish") not in PUBLISH:
        raise ProjectError(f"{p}: `publish` must be one of "
                           f"{sorted(k for k in PUBLISH if k)}, or absent; "
                           f"got {rec['publish']!r}")
    if not isinstance(rec.get("epub", False), bool):
        raise ProjectError(f"{p}: `epub` is true where the text offers an EPUB, or absent; "
                           f"got {rec['epub']!r}")
    if not isinstance(rec.get("pdf", False), bool | dict):
        raise ProjectError(f"{p}: `pdf` is true, or the shape of the page, where a PDF is "
                           f"made of the text, or absent; got {rec['pdf']!r}")
    if "image" in rec:
        try:
            picture_names.record(rec["image"], "`image`")
        except ValueError as e:
            raise ProjectError(f"{p}: {e}") from None
    if "cover" in rec:
        said = rec["cover"] if isinstance(rec["cover"], dict) else {}
        crop = said.get("crop")
        cut = (isinstance(crop, list) and len(crop) == 4
               and all(type(n) is int and n >= 0 for n in crop)
               and crop[0] < crop[2] and crop[1] < crop[3])
        if not said or set(said) - {"crop", "drawing"} or ("crop" in said and not cut) \
                or said.get("drawing", True) is not True:
            raise ProjectError(f"{p}: `cover` is {{\"crop\": [left, top, right, foot]}}, in "
                               "the pixels of the text's `image`, or {\"drawing\": true}, or "
                               f"both; got {rec['cover']!r}")
        if "image" not in rec:
            raise ProjectError(f"{p}: `cover` cuts the text's `image`, and it names none")
    if not isinstance(rec.get("hyphen_leads", False), bool):
        raise ProjectError(f"{p}: `hyphen_leads` is true or false, or absent; "
                           f"got {rec['hyphen_leads']!r}")
    _check_texts_fields(p, rec)
    return rec


def project(root: Path) -> dict:
    """The manifest of the text whose stores sit at `root`. An absolute root is looked
    up as spelled, since this is asked per file name and resolving is slow. A relative one
    means what the cwd makes it, and is resolved once a cwd."""
    root = Path(root)
    return _project(str(root) if root.is_absolute() else _resolved(str(root), os.getcwd()))


@cache
def _resolved(root: str, _cwd: str) -> str:
    return str(Path(root).resolve())


def stem(root: Path) -> str:
    """This text's file-name stem, without the joining hyphen."""
    return project(root)["stem"]


def lang(root: Path) -> str:
    """The language this text's prose is in, as `xml:lang` spells it."""
    return project(root).get("lang", DEFAULT_LANG)


def prose_langs(root: Path) -> frozenset[str]:
    """The languages this book is written and cited in. English always, being the
    edition's own."""
    return frozenset(project(root).get("prose_langs", ())) | {DEFAULT_LANG}


def native_langs(root: Path) -> frozenset[str]:
    """The languages this book transcribes: its Tier-1 (`langs.is_tier1`)."""
    return frozenset(project(root).get("native_langs", ()))


def unlisted_langs(codes: Iterable[str], root: Path) -> list[str]:
    """Those of `codes` the book's manifest lists neither as native nor as its prose."""
    listed = native_langs(root) | prose_langs(root) | NOT_LANGUAGES
    return sorted({c for c in codes if base(c) not in listed})


def hyphen_leads(root: Path) -> bool:
    """Does this book's compositor set a compound's hyphen at the head of the line
    it continues on (`тен` / `-ко́јӈын`, the *Materials* `1-091`)? Declared, because in
    *The Chukchee* a hyphen there opens a suffix (`the word` / `-ret`, `3-005`)."""
    return project(root).get("hyphen_leads", False)


def interlinear(root: Path, ref: str = "") -> bool:
    """Does this book, or this page of it, set a native text with its translation in small type
    under each word (`glossed.under`)? Declared, because rows of gloss look like any others to
    a rule: it takes an English line of a list of names for the gloss of the name above it, so
    a book with a few glossed pages names them."""
    pages = project(root).get("interlinear", False)
    return bool(pages) if pages is True or not pages or not ref else ref in pages


def two_columns(root: Path, ref: str) -> bool:
    """Does this page set a text beside its translation, a line printed between the two
    (`columns`)? Declared, because a table and a page of notes stand in columns too."""
    return ref in project(root).get("two_columns", ())


def reader(root: Path) -> str:
    """The agent this text's reading pass dispatches (`dispatch.reading_tracks`)."""
    return project(root).get("reader", DEFAULT_READER)


def read_twice(root: Path) -> float:
    """The share of this text's model-read pages that a second reader reads too."""
    return project(root).get("read_twice", DEFAULT_READ_TWICE)


def dpi(root: Path) -> int:
    """The resolution this text's masters are placed at in its PDFs."""
    return project(root).get("dpi", DEFAULT_DPI)


def repeat(root: Path, part: int) -> int:
    """How many times each pixel of this part's scan is shown, across and down, for the part
    to stand at the text's resolution: 1 but where the part was scanned coarser."""
    for p in project(root).get("parts", ()):
        if p["n"] == part:
            return dpi(root) // p.get("scan_dpi", dpi(root))
    return 1


def px(root: Path, n: int) -> int:
    """A raster-pixel threshold calibrated at 300 dpi, at this text's resolution.

    Every such constant was measured on *The Chukchee*'s 300-dpi masters and must be
    spelled through here at the use site, or at 600 dpi it is silently half the physical
    size it was tuned to.
    """
    return at_dpi(n, dpi(root))


def at_dpi(n: int, dpi: int, measured_at: int = DEFAULT_DPI) -> int:
    """`px` where the resolution is in hand and the root is not. `measured_at` is the
    scan the constant was read off, for the few that were not measured at 300."""
    return round(n * dpi / measured_at)


def witnesses(root: Path) -> list[dict]:
    """This text's second copies, `[{id, pdf, label, map?}]`, in manifest order."""
    return list(project(root).get("witnesses", ()))


def witness(root: Path, wid: str) -> dict:
    """One witness by its id, or an error naming the ones there are."""
    for w in witnesses(root):
        if w["id"] == wid:
            return w
    have = ", ".join(w["id"] for w in witnesses(root)) or "none"
    raise ProjectError(f"no witness {wid!r} in {PROJECT_JSON}; declared: {have}")


def stem_for(ref: str, root: Path) -> str:
    """The file-name stem of one page: `1-48` -> `chukchi-1-048`."""
    return f"{stem(root)}-{norm_ref(ref)}"


def ref_of(name: str, root: Path) -> str:
    """The page ref a file stem names, in this text. `chukchi-1-048` -> `1-048`.

    **Another text's stem is refused, not stripped**: `koryak-1-048` is not this book's
    1-048. A bare ref reads as this text's.
    """
    name = str(name).strip()
    if REF_RE.match(name):
        return norm_ref(name)
    own = f"{stem(root)}-"
    if name.startswith(own) and REF_RE.match(name[len(own):]):
        return norm_ref(name[len(own):])
    raise ValueError(f"{name!r} is not a page ref of `{stem(root)}`: expected "
                     f"{own}PP-NNN or a bare PP-NNN")


def page_files(directory: Path, suffix: str, root: Path) -> list[Path]:
    """The page files under `directory`, in (part, scan index) order.

    The whole name must be `<stem>-<ref><suffix>`, which a glob cannot say: a figure's
    crop `chukchi-1-048-a.png` and another text's `chukchi-mythology-1-048.png` both
    match `chukchi-*.png`. A directory that is not there holds no pages.
    """
    own = f"{stem(root)}-"
    found = []
    for p in Path(directory).glob(f"{own}*{suffix}"):
        rest = p.name[len(own):-len(suffix)] if suffix else p.name[len(own):]
        if REF_RE.match(rest):
            found.append((parse_ref(rest), p))
    return [p for _, p in sorted(found, key=lambda t: t[0])]


def repo_root() -> Path:
    """Where the code and its documents are, whichever text is being worked on."""
    return Path(__file__).resolve().parents[1]


def project_root(given: Path | None) -> Path:
    """The text's stores an invocation means.

    A directory named with `--root` is that text's or it is an error, **never a fallback
    to the cwd**: a mistyped root would write to the wrong book. Named nothing, the
    nearest of the cwd and its ancestors holding a manifest answers, spelled relative to
    the cwd so that what a run records is free of this machine's paths.
    """
    if given is not None:
        if not (Path(given) / PROJECT_JSON).is_file():
            raise ProjectError(f"--root {given}: no {PROJECT_JSON} there, so it is no "
                               "text's stores")
        return Path(given)
    cwd = Path.cwd()
    for d in (cwd, *cwd.parents):
        if (d / PROJECT_JSON).is_file():
            return Path(os.path.relpath(d, cwd))
    found = sorted(str(p.parent.relative_to(repo_root()))
                   for p in repo_root().glob(f"*/*/{PROJECT_JSON}"))
    raise ProjectError(f"not inside a text's stores: name one with --root, or cd into "
                       f"it. Found: {', '.join(found) or 'none'}")


def workspace_root(root: Path = Path(".")) -> Path | None:
    """The nearest ancestor holding a `workspace.json`, if the text is in one."""
    return once(("workspace", root), lambda: next(
        (d for d in Path(root).resolve().parents if (d / WORKSPACE_JSON).is_file()), None))


def shared(root: Path, rel: str | Path) -> Path:
    """Where a store a text shares with its workspace is, for reading and writing.

    `rel` under the text if it is there, else under the workspace; a text with no
    workspace has only itself. Writing through this lands in the workspace unless the text
    already holds the store, so a text cannot start shadowing a whole store by adding one
    entry to it.
    """
    own = Path(root) / rel
    if own.exists():
        return own
    ws = workspace_root(root)
    return own if ws is None else ws / rel


def store_text(root: Path, rel: str | Path) -> Path:
    """The text whose words an unqualified key names in the store at `rel`, whichever
    text is being built: the text that holds the store, else the one its workspace
    declares (`"text": STEM` in `workspace.json`), else the workspace's only one."""
    ws = workspace_root(root)
    if ws is None or (Path(root) / rel).exists():
        return Path(root)
    given = json.loads((ws / WORKSPACE_JSON).read_text(encoding="utf-8")).get("text")
    texts_ = workspace_texts(root)
    found = [p for p in texts_ if given in (None, stem(p))]
    if len(found) != 1:
        raise ProjectError(f"{ws / WORKSPACE_JSON}: `text` names the text an unqualified key "
                           f"in {rel}/ is a word of, one of {', '.join(map(stem, texts_))}; "
                           f"got {given!r}")
    return found[0]


#: Deletes, in a text's layer, a key the workspace's layer holds. An object rather than
#: `null` so it carries its reason: `{"_delete": "ө is a letter of this book's notation"}`.
DELETE = "_delete"


class LayerError(ValueError):
    """A layered store whose layers cannot be composed."""


def _merge(base: dict, over: dict, path: tuple, origin: dict, tier: str) -> dict:
    out = dict(base)
    for k, v in over.items():
        if k.startswith("_"):
            continue                    # each layer's own metadata, never inherited
        here = path + (k,)
        if isinstance(v, dict) and set(v) == {DELETE}:
            if not (isinstance(v[DELETE], str) and v[DELETE].strip()):
                raise LayerError(f"{'.'.join(here)}: a deletion carries its reason")
            out.pop(k, None)
            for p in [p for p in origin if p[:len(here)] == here]:
                del origin[p]
            origin[here] = f"{tier} (deleted)"
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v, here, origin, tier)
        else:
            out[k] = v
            for p in [p for p in origin if p[:len(here)] == here]:
                del origin[p]
            _mark(v, here, origin, tier)
    return out


def _mark(v, path: tuple, origin: dict, tier: str) -> None:
    if isinstance(v, dict):
        for k, x in v.items():
            if not k.startswith("_"):
                _mark(x, path + (k,), origin, tier)
    else:
        origin[path] = tier


def layered(root: Path, rel: str | Path, own: bool = True) -> tuple[dict, dict, dict]:
    """A store composed **key by key** over its workspace: `(merged, origin, why)`.

    `shared` picks a whole file; this composes the contents, and the text's layer names
    only what it changes. Objects merge recursively; a leaf the text names replaces the
    workspace's whole, so a list is restated and never appended to; `{"_delete": why}`
    removes an inherited key. Keys beginning `_` are a layer's own metadata and are never
    inherited.

    `origin` maps each leaf's key path to the tier that set it. `why` is the text layer's
    `_why` map, `{"dotted.key.path": attestation}`, returned for the caller to check for
    completeness, since only it knows which leaves are rulings.

    `own=False` leaves the text's layer out. A store the workspace shares
    (`edition/entities/`) is held to that, never to whichever text happened to ask.
    """
    ws = workspace_root(root)
    layers = []
    if ws is not None and (ws / rel).exists():
        layers.append(("workspace", ws / rel))
    mine = Path(root) / rel
    if own and mine.exists() and (ws is None or mine.resolve() != (ws / rel).resolve()):
        layers.append(("text", mine))
    merged: dict = {}
    origin: dict = {}
    why: dict = {}
    for tier, p in layers:
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise LayerError(f"{p}: not JSON: {e}") from None
        if not isinstance(doc, dict):
            raise LayerError(f"{p}: a layered store is a JSON object")
        merged = _merge(merged, doc, (), origin, tier)
        if tier == "text":
            why = doc.get("_why") or {}
    return merged, origin, why


def shared_rel(root: Path, rel: str | Path) -> str:
    """`shared`, spelled relative to the text, for a command printed to run there."""
    return os.path.relpath(shared(root, rel), root)


def recorded(root: Path, path: str | Path) -> str:
    """`path` as a tracked file may hold it: free of this machine's directories.

    A relative path stands as given. An absolute one is spelled relative to the text, or
    by its name alone where it is outside the repository.
    """
    if not Path(path).is_absolute():
        return str(path)
    p = Path(os.path.abspath(path))
    if not p.is_relative_to(workspace_root(root) or Path(root).resolve()) \
            and not p.is_relative_to(repo_root()):
        return p.name
    return os.path.relpath(p, Path(root).resolve())


def refuse_another_texts(manifest: Path, root: Path, verb: str = "install over") -> None:
    """Refuse to install over, or score, a workspace model fitted to another text.

    Installing would destroy the only record of what it was trained on; scoring would use
    an eval list naming pages this text does not have. Reading one is always allowed. The
    way out is this text's own `models/<track>/`, which `shared` then finds first.
    """
    if not manifest.exists():
        return
    text = json.loads(manifest.read_text(encoding="utf-8")).get("text")
    if text and text != stem(root):
        raise ValueError(
            f"{manifest} was fitted to `{text}`, and this is `{stem(root)}`: refusing to "
            f"{verb} it. Give this text its own `models/<track>/` to train into.")


#: A page ref standing alone in prose, which is not one inside a word, a URL or a
#: qualified citation.
BARE_REF_RE = re.compile(r"(?<![\w/.:-])(\d+-\d{3})(?![\w-])")
#: A page ref naming its book: `chukchi-1-044`, `chukchi-mythology-1-044`.
CITED_REF_RE = re.compile(r"(?<![\w/.:-])([a-z][a-z0-9]*(?:-[a-z][a-z0-9]*)*)-(\d+-\d{3})(?![\w-])")


def workspace_texts(root: Path) -> list[Path]:
    """Every text of this text's workspace. A text with no workspace has only itself."""
    ws = workspace_root(root)
    if ws is None:
        return [Path(root)]
    return [p.parent for p in sorted(ws.glob(f"*/{PROJECT_JSON}"))]


def workspace_stems(root: Path) -> list[str]:
    """Every text's stem in this text's workspace, one entry per text, so a stem two
    texts declare shows up twice."""
    return [stem(p) for p in workspace_texts(root)]


def citation_errors(text: str, root: Path) -> list[str]:
    """What is wrong with the page citations in a shared store's prose."""
    cited = CITED_REF_RE.findall(text)
    known = set(workspace_stems(root)) if cited else ()
    out = [f"{ref} is bare: in a shared store a citation names its book, as "
           f"`{stem(root)}-{ref}`" for ref in BARE_REF_RE.findall(text)]
    out += [f"{s}-{ref} names `{s}`, which no text here declares"
            for s, ref in cited if s not in known]
    return out


def texts(repo: Path) -> list[Path]:
    """Every text's stores under `repo`, in path order."""
    return sorted(p.parent for p in Path(repo).glob(f"*/*/{PROJECT_JSON}"))


def any_text() -> Path:
    """The text a server of the whole workspace starts on where none is named: the one its
    `workspace.json` declares, else the first. The workspace is the cwd's, else the only one
    there is; of several, one has to be named."""
    cwd = Path.cwd()
    ws = next((d for d in (cwd, *cwd.parents) if (d / WORKSPACE_JSON).is_file()), None)
    found = (sorted(p.parent for p in ws.glob(f"*/{PROJECT_JSON}")) if ws
             else texts(repo_root()))
    if len({p.parent for p in found}) != 1:
        raise ProjectError("name a text with --root, or cd into its workspace. Found: "
                           f"{', '.join(map(str, found)) or 'none'}")
    top = found[0].parent / WORKSPACE_JSON
    given = json.loads(top.read_text(encoding="utf-8")).get("text") if top.is_file() else None
    return Path(os.path.relpath(next((p for p in found if stem(p) == given), found[0]), cwd))


def publish(root: Path) -> str | None:
    """What the manifest says about putting this text on the public site. A text that
    says nothing stays off it."""
    return project(root).get("publish")


def _is_before(said: Any) -> bool:
    return (isinstance(said, dict) and set(said) == {"n", "until", "basis"}
            and type(said["n"]) is int and said["n"] > 0
            and re.fullmatch(r"\d{4}-\d\d-\d\d", str(said["until"])) is not None
            and isinstance(said["basis"], str) and bool(said["basis"].strip()))


def issues_before(root: Path) -> dict | None:
    """What the editor found in this text before there was a tracker to file it in, worked out
    once from the record: `{n, until, basis}`. The one count on the front page nothing
    recounts."""
    return project(root).get("issues_before")


def epub(root: Path) -> bool:
    """Does this text offer an EPUB of itself?"""
    return project(root).get("epub", False)


def pdf(root: Path) -> bool | dict:
    """Is a PDF made of this text, or what shape is its page (`pdf.shape`)? The site offers none."""
    return project(root).get("pdf", False)


def image(root: Path) -> dict | None:
    """The picture that stands for this text on the landing page, as a parsed record
    (`picture_names.record`). An editor's choice, never inferred."""
    given = project(root).get("image")
    return picture_names.record(given, "`image`") if given else None


def cover_crop(root: Path) -> list[int] | None:
    """The part of `image` an EPUB's cover shows, `[left, top, right, foot]`: the whole of it
    where the manifest does not say."""
    return project(root).get("cover", {}).get("crop")


def cover_drawing(root: Path) -> bool:
    """Whether the cover's picture is a line drawing, which stands on the cover's own paper."""
    return project(root).get("cover", {}).get("drawing", False)


def site_base(root: Path) -> str:
    """The path a text's site is served under, from its folders: `/jesup/bogoras-chukchee`."""
    here = Path(root).resolve()
    ws = workspace_root(root)
    return f"/{ws.name}/{here.name}" if ws else f"/{here.name}"
