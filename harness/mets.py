"""METS manifests over an ALTO store, for eScriptorium import.

The verb is `corpus mets STORE --out DIR`. **Imports nothing from this package**, like
`ns.py` and `atomic.py`, so it can join no import cycle.

**Never written into the store it describes**, where it would go stale unseen
(`docs/rasters.md`). A METS is `#mz`, re-derived from its store on every run; `--out` is
required so it cannot land in a store by omission.
"""
from __future__ import annotations

from pathlib import Path

METS_NS = "http://www.loc.gov/METS/"
XLINK_NS = "http://www.w3.org/1999/xlink"

# Every directory that holds page ALTOs, as `corpus mets` will accept them. Declared, so a
# typo is a usage error naming the alternatives and not an empty export. A store listed
# here may be absent from a clone (every `mz/` tree is derived).
#
# A combined export is an ordered pair, `gt/ocr,mz/ocr`: see `parse_stores`.
ALTO_STORES = (
    "gt/ocr", "gt/fig", "gt/zones", "gt/lines",
    "mz/ocr", "mz/fig", "mz/zones",
)


def parse_stores(spec: str) -> tuple[str, ...]:
    """`gt/ocr` or `gt/ocr,mz/ocr` as a tuple of stores, first winning.

    `ValueError`, which `main` renders as a usage error, for a name not in `ALTO_STORES` or
    a store named twice.
    """
    stores = tuple(s.strip() for s in spec.split(","))
    bad = [s for s in stores if s not in ALTO_STORES]
    if bad:
        raise ValueError(f"{', '.join(bad)}: not an ALTO store. One of "
                         f"{', '.join(ALTO_STORES)}, or an ordered pair such as "
                         "gt/ocr,mz/ocr")
    if len(set(stores)) != len(stores):
        raise ValueError(f"{spec}: a store named twice")
    return stores


def build_mets(names: list[str]) -> str:
    """A METS manifest over a list of ALTO filenames, for eScriptorium import.

    The shape eScriptorium itself exports: one `fileGrp USE="export"` listing the ALTOs,
    and a physical `structMap` with a `div TYPE="page"` each, in the order given. No image
    fileGrp: on import the pages match images already in the document.
    """
    from xml.sax.saxutils import quoteattr

    files, divs = [], []
    for i, name in enumerate(names, 1):
        fid = f"export{i}"
        files.append(f'        <file ID="{fid}">\n'
                     f"          <FLocat xlink:href={quoteattr(name)}/>\n"
                     f"        </file>")
        divs.append(f'      <div TYPE="page">\n'
                    f'        <fptr FILEID="{fid}"/>\n'
                    f"      </div>")
    nl = "\n"
    return (f'<mets xmlns="{METS_NS}" xmlns:xlink="{XLINK_NS}">\n'
            f"  <fileSec>\n"
            f'    <fileGrp USE="export">\n{nl.join(files)}\n'
            f"    </fileGrp>\n"
            f"  </fileSec>\n"
            f'  <structMap TYPE="physical">\n'
            f'    <div TYPE="document">\n{nl.join(divs)}\n'
            f"    </div>\n"
            f"  </structMap>\n"
            f"</mets>\n")


def write_mets(store: str | tuple[str, ...], out_dir: str | Path,
               root: Path = Path("."), *, stem: str) -> dict:
    """Write `METS.xml` for an ALTO store, or an ordered pair of them, into a
    directory the caller names.

    `store` is a path under `root`, not checked against `ALTO_STORES`, which is the CLI's
    list.

    **One store: manifest only.** The caller zips the store's files and this manifest
    together at the zip root. It is always `METS.xml`, the name eScriptorium looks for, so
    **two exports want two directories**: the second silently overwrites the first.

    **A pair: the files are copied too.** `("gt/ocr", "mz/ocr")` is every page either
    holds, the first store winning where both do, and the caller zips the directory. The
    report says how many came from each store. Refuses an out dir already holding page
    ALTOs, which would look like part of this export.
    """
    stores = (store,) if isinstance(store, str) else tuple(store)
    chosen: dict[str, Path] = {}
    for s in stores:                       # first store wins: later ones only fill
        for p in (root / s).glob(f"{stem}-*.xml"):
            chosen.setdefault(p.name, p)
    names = sorted(chosen)
    if not names:
        raise ValueError(f"no {stem}-*.xml under {', '.join(str(root / s) for s in stores)}")
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    rep = {"store": ",".join(stores), "path": str(d / "METS.xml"),
           "files": len(names), "first": names[0], "last": names[-1]}
    if len(stores) > 1:
        import shutil
        stale = sorted(p.name for p in d.glob(f"{stem}-*.xml"))
        if stale:
            raise ValueError(f"{d} already holds {len(stale)} page ALTO(s) "
                             f"({stale[0]} …); a combined export wants an empty "
                             "directory, or the leftovers would be manifested as "
                             "this run's")
        for name in names:
            shutil.copyfile(chosen[name], d / name)
        for s in stores:
            rep[f"from {s}"] = sum(1 for p in chosen.values()
                                   if p.parent == root / s)
    (d / "METS.xml").write_text(build_mets(names), encoding="utf-8")
    return rep
