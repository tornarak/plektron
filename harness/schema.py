"""Is this actually TEI? — the conformance check, against a committed schema.

`validate.py` checks *project* rules (a `@resp` rank on a Tier-1 span, a `<figure>`'s
number), and a file can satisfy all of them while using an attribute TEI never defined.
This catches that, and datatype errors such as `version="stock"` on `<application>`; it
is silent on every project rule. Neither check subsumes the other.

**`tei_all`, and not `tei_lite`**: the smaller customizations are subsets, and would
reject documents this project legitimately writes.

**The cost is the compile**: libxml2 takes ~12 s over `tei_all`. So a page is checked
first against the grammar cut to the elements it holds (`cut`), which takes milliseconds,
and only what that refuses goes to the whole grammar, compiled once per process.

**A page file is a complete TEI document and validates standalone.** `tei/corpus-header.xml`
is a bare `<teiHeader>` and is wrapped in a minimal `<TEI>` in memory, never on disk: a
container there would settle the assembly scheme by accident.

**An `index=` handle fails here.** The generator writes one on every Tier-1 form no
language ruling answers, and it is not a TEI attribute, so such a page fails the schema
as well as `validate`'s `foreign-lang`.
"""
from __future__ import annotations

import copy
from pathlib import Path

from lxml import etree

from .layout import repo_root
from .ns import TEI_NS

# TEI P5 Version 4.12.0, revision 113e933e2, 2026-07-28, from
# https://www.tei-c.org/Vault/P5/4.12.0/ — committed rather than fetched, so the
# gate means the same thing on a fresh clone and after an upstream release. 1.1 MB.
SCHEMA = Path("data") / "tei_all.rng"

RNG_NS = "http://relaxng.org/ns/structure/1.0"

_cache: dict[Path, etree.RelaxNG] = {}


def _parsed(path: Path):
    """The schema file. Raises if it is absent, never skips: a PASS would mean nothing
    was checked."""
    if not path.exists():
        raise FileNotFoundError(
            f"no TEI schema at {path} — it is committed at {SCHEMA}; "
            "a conformance check with no schema would report a PASS that "
            "means nothing was checked")
    return etree.parse(str(path))


def load(root: Path = Path(".")) -> etree.RelaxNG:
    """The whole schema compiled, once per process: ~12 s."""
    path = (repo_root() / SCHEMA).resolve()
    if path not in _cache:
        _cache[path] = etree.RelaxNG(_parsed(path))
    return _cache[path]


#: Per schema file, the elements met so far and the grammar cut to them.
_cuts: dict[Path, tuple[frozenset[str], etree.RelaxNG]] = {}


def cut(doc, root: Path = Path(".")) -> etree.RelaxNG:
    """The grammar without the elements `doc` does not hold, which gives `doc` the
    whole grammar's verdict: a document could only have matched a definition by
    holding that element, and RELAX NG has no rule that asks for one's absence.

    The cut grows with what it meets, so a sweep compiles it only a few times."""
    path = (repo_root() / SCHEMA).resolve()
    names = {etree.QName(e).localname for e in doc.iter(etree.Element)}
    had, rng = _cuts.get(path, (frozenset(), None))
    if rng is None or not names <= had:
        had |= names
        tree = _parsed(path)
        for el in list(tree.iter(f"{{{RNG_NS}}}element")):
            # A class of names (`anyName`) carries no `@name`, and stays.
            if el.get("name") and el.get("name") not in had:
                el.getparent().replace(el, etree.Element(f"{{{RNG_NS}}}notAllowed"))
        rng = etree.RelaxNG(tree)
        _cuts[path] = had, rng
    return rng


def _messages(rng: etree.RelaxNG, doc) -> list[str]:
    if rng.validate(doc):
        return []
    return [f"not conformant TEI at line {e.line}: {e.message}"
            for e in rng.error_log]


def check(doc, root: Path = Path(".")) -> list[str]:
    """Conformance errors for one parsed page, empty if it is valid TEI. What the cut
    grammar refuses is put to the whole one, whose verdict and wording it is."""
    if cut(doc, root).validate(doc):
        return []
    return _messages(load(root), doc)


def check_header(header, root: Path = Path(".")) -> list[str]:
    """Conformance errors for a bare `<teiHeader>`, wrapped to be checkable.

    `teiCorpus` requires a `TEI` child, so no conformant container holds a header alone.
    The wrapper takes a deep copy: lxml would otherwise silently move the header out of
    the caller's tree.
    """
    wrap = etree.Element(f"{{{TEI_NS}}}TEI")
    wrap.append(copy.deepcopy(header))
    text = etree.SubElement(wrap, f"{{{TEI_NS}}}text")
    body = etree.SubElement(text, f"{{{TEI_NS}}}body")
    etree.SubElement(body, f"{{{TEI_NS}}}p")
    return check(etree.ElementTree(wrap), root)
