"""What made an `mz/` file, written so a machine can read it back.

**Imports nothing from this package** but `ns.py`, itself a leaf, so any module may take it
at module scope (`refs.py`'s docstring; checked by `test_leaf_modules.py`).

The one writer and the one reader of this record. Every store carries the same fields, so
that `census` can count them.

**`kind` is the load-bearing field.** A `mz/fig/` page from `fig propose` is a *rule*'s
output, derived from the scanner's own MRC segmentation; one from `fig predict` is a
*model*'s guess. Both are proposals and neither outranks a human, but they are different
kinds of witness, and a report on a model must not be answered from a rule's files.

**A machine-readable block declares itself.** `processingStepSettings` opens with
`harness: 1`; a block without it is free text, and `read_producer` returns `None` for it
rather than scraping `model:` out of prose. Such a file counts as *unwitnessed*.

**Nothing here writes the output's own hash.** `sha256` is the *model file's*, which is what
makes two runs comparable; a digest of the file it sits in would witness nothing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .ns import ALTO_NS, TEI_NS

#: Bumped when the settings vocabulary changes in a way a reader must notice.
#: Its presence is also the discriminator — see the module docstring.
SCHEMA = "1"

#: The two kinds of witness. A `rule` derives its output from a stated input by a
#: deterministic procedure and is reproducible from that input; a `model` inferred it from
#: a raster and is reproducible only from its checkpoint. Both write `#mz`.
KINDS = ("model", "rule")

#: What separates fields in the settings string. A value holding one is refused at
#: serialization, not escaped.
_FORBIDDEN = ("; ", "\n", "\r")

_IN = "in."


@dataclass(frozen=True)
class Producer:
    """One act that produced one file. Two of these where two acts did.

    `step` is the invocation as a human would type it, **including any flag that
    changes the output**, defaults included: `harness zones predict --decode raw` and
    `--decode dp` are different producers, and a file that names no decoder hides which
    one replaced the other.
    """

    step: str                       # "harness zones predict --decode dp"
    label: str                      # "region segmentation"
    kind: str                       # "model" | "rule"
    version: str                    # kraken's, or the generator's own
    model: str | None = None        # repo-relative path; None for a rule
    sha256: str | None = None       # of the model file, never of the output
    device: str | None = None
    inputs: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        # Strings on construction, not at serialization, so a record built with
        # `paragraph_cuts=3` equals the same record read off disk.
        object.__setattr__(self, "inputs",
                           {str(k): str(v) for k, v in (self.inputs or {}).items()})
        if self.kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}, not {self.kind!r}")
        if not self.step or not self.label or not self.version:
            raise ValueError("step, label and version are all required — a "
                             "producer that does not name itself witnesses "
                             "nothing")
        if self.kind == "model":
            # `sha256: ""` would say nothing and read as recorded, worse than absent.
            if not self.model or not self.sha256:
                raise ValueError(
                    f"{self.step}: kind='model' needs both model and sha256 — a "
                    "prediction whose provenance field is empty cannot be told "
                    "from one that was checked")
        elif self.model or self.sha256:
            raise ValueError(
                f"{self.step}: kind='rule' must name no model and no sha256. A "
                "rule that carries a checkpoint path is the confusion this "
                "field exists to prevent")

    @property
    def description(self) -> str:
        """The human sentence."""
        return f"{self.label}, {self.step}"

    def settings(self) -> dict[str, str]:
        """The flat `k: v` map both serializations carry. Order is the wire order."""
        out = {"harness": SCHEMA, "kind": self.kind, "step": self.step,
               "label": self.label, "version": self.version}
        if self.model:
            out["model"] = self.model
        if self.sha256:
            out["sha256"] = self.sha256
        if self.device:
            out["device"] = self.device
        for k, v in self.inputs.items():
            out[f"{_IN}{k}"] = str(v)
        for k, v in out.items():
            if any(bad in v for bad in _FORBIDDEN):
                raise ValueError(
                    f"{k}={v!r} contains a field separator {_FORBIDDEN}. The "
                    "settings string is `k: v` joined by '; ' — a value holding "
                    "one would parse back as two fields, and provenance that "
                    "reads back wrong is worse than none")
        return out


def _encode(p: Producer) -> str:
    return "; ".join(f"{k}: {v}" for k, v in p.settings().items())


def _decode(text: str) -> Producer | None:
    """The settings string back to a record, or `None` if it is not one of ours."""
    fields: dict[str, str] = {}
    for part in (text or "").split("; "):
        k, sep, v = part.partition(": ")
        if sep:
            fields[k.strip()] = v.strip()
    if fields.get("harness") != SCHEMA:
        return None
    try:
        return Producer(
            step=fields["step"], label=fields["label"], kind=fields["kind"],
            version=fields["version"], model=fields.get("model"),
            sha256=fields.get("sha256"), device=fields.get("device"),
            inputs={k[len(_IN):]: v for k, v in fields.items()
                    if k.startswith(_IN)})
    except (KeyError, ValueError):
        # Our marker, but corrupt: unwitnessed too, since the census counts what can be
        # *read*.
        return None


# --------------------------------------------------------------- ALTO


def kraken_version() -> str:
    """The installed recognizer/segmenter version, never a constant.

    From the distribution's metadata, not `kraken.__version__`, which the package does not
    define: a `getattr(..., 'unknown')` would read `unknown` forever.
    """
    from importlib.metadata import PackageNotFoundError, version

    try:
        return f"kraken {version('kraken')}"
    except PackageNotFoundError:              # pragma: no cover - not installed
        return "kraken (not installed)"


def alto_processing(p: Producer, ident: str = "OCR_0"):
    """`<Processing>` for a hand-built ALTO tree. Caller appends to `<Description>`.

    Matches kraken's own ALTO template field for field, so `read_producer` needs one
    parser for this and `kraken_step`.
    """
    from lxml import etree

    proc = etree.Element(f"{{{ALTO_NS}}}Processing", {"ID": ident})
    etree.SubElement(proc, f"{{{ALTO_NS}}}processingStepDescription").text = \
        p.description
    etree.SubElement(proc, f"{{{ALTO_NS}}}processingStepSettings").text = _encode(p)
    soft = etree.SubElement(proc, f"{{{ALTO_NS}}}processingSoftware")
    etree.SubElement(soft, f"{{{ALTO_NS}}}softwareName").text = "harness"
    return proc


def kraken_step(p: Producer, ident: str | None = None):
    """The same record as a `kraken.containers.ProcessingStep`.

    For the writers that go through `kraken.serialization.serialize`, whose ALTO template
    renders `settings` as `k: v` joined by `'; '`, identical to `alto_processing`.
    """
    from kraken.containers import ProcessingStep

    return ProcessingStep(
        id=ident or p.step.replace(" ", "-").replace("--", ""),
        category="processing", description=p.description, settings=p.settings())


# --------------------------------------------------------------- TEI


def tei_appinfo(p: Producer):
    """`<appInfo>` for a TEI `<encodingDesc>`. Caller appends or serializes it.

    Never an XML comment, which no XPath reaches and no schema constrains.
    """
    from lxml import etree

    # `nsmap` so this serializes with TEI as the *default* namespace, not under a
    # generated `ns0:` prefix.
    info = etree.Element(f"{{{TEI_NS}}}appInfo", nsmap={None: TEI_NS})
    app = etree.SubElement(info, f"{{{TEI_NS}}}application", {
        "ident": p.step.replace(" ", "-"), "version": p.version})
    # `<label>` then `<p>`, TEI's content model for `application`; a `<note>` is not
    # admitted here.
    etree.SubElement(app, f"{{{TEI_NS}}}label").text = p.description
    etree.SubElement(app, f"{{{TEI_NS}}}p").text = _encode(p)
    return info


def encode(p: Producer) -> str:
    """The producer as the flat `k: v; …` string every carrier holds: ALTO, TEI, and a
    raster's PNG `tEXt` chunk (`png_meta`), since a raster copied out of the tree must
    still say what made it."""
    return _encode(p)


def decode(text: str) -> Producer | None:
    """`encode`'s inverse, or `None` if the string is not one of ours."""
    return _decode(text)


# --------------------------------------------------------------- reading


#: The PNG `tEXt` keyword a raster's producer is written under. PNG keywords are Latin-1
#: and at most 79 characters.
PNG_KEY = "harness"


def png_meta(p: Producer):
    """The producer as a PNG `tEXt` chunk: one encoded string under one keyword.

    One chunk rather than one per field, so `decode` reads a raster and an ALTO alike.
    Every raster store stamps through here: `scans/`, the painted farms, the review images.
    PIL is imported here so that importing this leaf module does not cost an image library.
    """
    from PIL.PngImagePlugin import PngInfo

    meta = PngInfo()
    meta.add_text(PNG_KEY, encode(p))
    return meta


def digest(path: str | Path) -> str:
    """SHA-256 of a file, read in blocks: the PDF a raster was cut from, or the master a
    derived farm was painted from."""
    import hashlib

    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_producers(path: str | Path) -> list[Producer]:
    """Every machine-readable producer in one file, in wire order.

    A page carries more than one where more than one act made it: `ocr predict` segments
    and then recognizes, with a different model in each. Free-text blocks are absent from
    this list (see the module docstring), and so is everything in an unreadable file.

    Three carriers: ALTO's `processingStepSettings`, TEI's `appInfo`, and a PNG `tEXt`
    chunk, which holds exactly one producer.
    """
    from lxml import etree

    path = Path(path)
    if path.suffix.lower() == ".png":
        from PIL import Image
        try:
            with Image.open(path) as im:
                got = decode(str((im.info or {}).get(PNG_KEY, "")))
        except OSError:
            return []
        return [got] if got else []
    try:
        root = etree.parse(str(path)).getroot()
    except (OSError, etree.XMLSyntaxError):
        return []
    texts = [(e.text or "") for e in
             root.iter(f"{{{ALTO_NS}}}processingStepSettings")]
    texts += [(e.text or "") for e in root.iter(f"{{{TEI_NS}}}p")
              if e.getparent() is not None
              and e.getparent().tag == f"{{{TEI_NS}}}application"]
    return [p for p in (_decode(t) for t in texts) if p is not None]


def read_producer(path: str | Path) -> Producer | None:
    """The **last** producer in the file, or `None`.

    Acts are written in the order they happened, so on an `ocr predict` page this is the
    recognizer, not the segmenter. Ask `read_producers` where both matter.
    """
    got = read_producers(path)
    return got[-1] if got else None


def witnessed(path: str | Path) -> bool:
    """Whether the file says what made it. The census's one predicate."""
    return bool(read_producers(path))


# --------------------------------------------------------------- the census

#: Each `#mz` store as `(row, glob)`: the name the census reports it under, and one glob
#: relative to the root given to `census`. A glob and not a directory, because the review
#: stores are one directory per ref. The authored stores are not here: a human's own file
#: is witnessed by `@resp`.
MZ_STORES = (("mz/zones", "mz/zones/*.xml"), ("mz/ocr", "mz/ocr/*.xml"),
             ("mz/fig", "mz/fig/*.xml"),
             # The edition itself: a rule's join, rebuilt on every run, so it
             # names its producer like any derived store (`generate._producer`).
             ("tei", "tei/*-[0-9]*-[0-9]*.xml"),
             # `scans/` is `#mz` though not under `mz/`: a rule's output, cut from the
             # PDFs' own layers. Top-level glob, so the farms under it are not walked
             # twice.
             ("scans", "scans/*.png"),
             # The painted and cut farms, real files that no master's chunk describes.
             # Never the link farms (`w-ocr/`, `w-figs/`, the leaf kinds): a symlink
             # resolves to its master and would count one witness twice.
             ("scans/w-blotted", "scans/w-blotted/*.png"),
             ("scans/w-blotted-edit", "scans/w-blotted-edit/*.png"),
             ("scans/w-figs-blotted", "scans/w-figs-blotted/*.png"),
             ("scans/fig-crops", "scans/fig-crops/*.png"),
             # The review images are swept by `ocr clean`, so these rows often read 0.
             # Counted anyway: they are full exactly when a human is ratifying off them.
             ("review/*/crops", "review/*/crops/*.png"),
             ("review/*/sheets", "review/*/sheets/*.png"),
             ("review/*/zoom", "review/*/zoom/*.png"),
             ("review/captions/zoom", "review/captions/zoom/*.png"),
             ("review/*/numbered.png", "review/*/numbered.png"),
             ("review/captions/sheets", "review/captions/sheets/*.png"))


def census(root: str | Path = ".", stores=MZ_STORES) -> list[dict]:
    """Per store: how many files, how many say what made them, and by what.

    **Measurement: this never gates.** An unwitnessed file is one whose provenance cannot be
    *read*, a free-text block included.

    `producers` is the distinct set seen, so a store part-written by two versions of one
    command says so. A symlink is followed, which is why no link farm is in `MZ_STORES`.
    """
    root = Path(root)
    rows = []
    for store, pattern in stores:
        files = sorted(root.glob(pattern))
        seen: dict[str, int] = {}
        witnessed_n = 0
        for f in files:
            got = read_producers(f)
            if got:
                witnessed_n += 1
            for p in got:
                key = f"{p.step} [{p.kind}] {p.version}"
                seen[key] = seen.get(key, 0) + 1
        rows.append({
            "store": store, "files": len(files), "witnessed": witnessed_n,
            "unwitnessed": len(files) - witnessed_n,
            "producers": "; ".join(f"{k} x{v}" for k, v in sorted(seen.items())),
        })
    return rows
