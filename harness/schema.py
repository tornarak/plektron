"""Is this actually TEI? — the conformance check, against a committed schema.

`validate.py` checks *project* rules: that a Tier-1 span declares a `@resp` rank,
that a `<figure>` names a number the page prints, that no whitespace precedes a
`<note>`. Every one of those is a statement about this edition, and a file can
satisfy all of them while using an attribute TEI has never defined. Nothing saw
that until now — docs/open-questions.md listed nine attribute usages nobody
checked.

**What it catches, concretely.** A hand-written `provenance="uncertain"` on
`<foreign>` is rejected; so is `version="stock"` on `<application>`, because
`teidata.versionNumber` is a pattern and "stock" does not match it — which is a
real defect this found in `tei/corpus-header.xml` on its first run, after that
file had been read by hand more than once. Datatype and content-model errors are
the kind a reader's eye slides over and a grammar cannot.

**What it cannot catch**, and why `validate.py` does not shrink: every project
rule above is expressible in conformant TEI, so the schema is silent on all of
them. The two checks are complementary and neither subsumes the other.

**`tei_all`, deliberately, and not `tei_lite`.** The smaller customizations are
*subsets*: valid `tei_lite` is a strict subset of valid TEI, so a document this
project legitimately writes could be rejected by one. A gate that fails correct
input teaches a reader to ignore it, which is worse than no gate — the same
reasoning that removed the verbatim firewall and the `misordered` column.

**The cost is the compile, not the check**, and only a refusal pays it. libxml2
takes ~12 s to compile `tei_all` (identically under `xmllint`, so it is the
schema's size and not lxml). A page is checked first against the grammar cut to
the elements it holds (`cut`), which compiles in milliseconds and validates in
~4 ms; what that refuses goes to the whole grammar, once per process.

**A page file is a complete TEI document and validates standalone.** docs/open-questions.md
said the opposite for a long time ("a page file is a fragment and will not
validate standalone"); that is true of `tei/corpus-header.xml`, which is a bare
`<teiHeader>`, and false of every page, which has a real `<TEI>` root and a
minimal but structurally complete header. The header is wrapped in a minimal
`<TEI>` in memory to be checked at all — never on disk, since inventing a
container there would settle the assembly scheme by accident.

**An `index=` handle fails here.** The generator writes one on every Tier-1
form no language ruling answers, and it is not a TEI attribute, so such a page
fails the schema as well as `validate`'s `foreign-lang`. Both name the same
open question.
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
    """The schema file. Raises rather than skipping if it is absent: a conformance
    gate that silently passes when its schema is missing is the fluent-nonsense
    shape — a PASS that means nothing was checked."""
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

    `tei_all` declares 594 and an edition's pages use under a hundred. The cut
    grows with what it meets, so a sweep compiles it a few times, at milliseconds."""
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

    `teiCorpus` requires at least one `TEI` child, so there is no conformant
    container for a header alone and none is written to disk. The wrapper is
    built here, in memory, from a deep copy — the caller's tree is never
    reparented, which lxml would otherwise do silently.
    """
    wrap = etree.Element(f"{{{TEI_NS}}}TEI")
    wrap.append(copy.deepcopy(header))
    text = etree.SubElement(wrap, f"{{{TEI_NS}}}text")
    body = etree.SubElement(text, f"{{{TEI_NS}}}body")
    etree.SubElement(body, f"{{{TEI_NS}}}p")
    return check(etree.ElementTree(wrap), root)
