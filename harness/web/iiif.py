"""A book's scans as a IIIF Presentation 3.0 manifest, for a library's own viewer.

One canvas a leaf, in the binding's order, painted with the whole scan at `/page/PP-NNN.png`.
There is no image service: zoom tiles would be more files than the host's free plan takes, and
a viewer needs none.

**Nothing here is inferred.** A canvas is called what the edition calls its leaf
(`page_names`). The contents are the printed ones, each entry placed by `apparatus.locate`; one
it cannot place has no canvas, and goes if nothing under it has one either. The credit is the
header's.

Every id is an absolute address, so a text that is not published has no manifest.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

from .. import apparatus, layout
from ..paths import scan_for
from ..refs import norm_ref, parse_ref
from ..state import load_toc
from . import meta, stores

CONTEXT = "http://iiif.io/api/presentation/3/context.json"
#: What the scans are: pictures of a book out of copyright. IIIF wants the `http` spelling.
RIGHTS = "http://creativecommons.org/publicdomain/mark/1.0/"
#: The file's name in the text's folder.
NAME = "manifest.json"


def offered(root: Path) -> bool:
    """Whether this text has an address for a manifest to state."""
    return bool(layout.publish(root) and stores.work(root)["origin"])


def _en(text: str) -> dict:
    return {"en": [text]}


def _field(label: str, *values: str) -> dict:
    return {"label": _en(label), "value": {"none": list(values)}}


def _title(entry: dict, lang: str) -> dict:
    """A Contents entry's title as the book prints it, and its English where there is one."""
    number = f"{entry['number']}. " if entry.get("number") else ""
    out = {lang: [(number + entry["title"]).strip()]}
    if lang != "en" and entry.get("title_en"):
        out["en"] = [(number + entry["title_en"]).strip()]
    return out


def _starts(root: Path, toc: list[dict], known: set[str]) -> dict[str, str]:
    """`{toc id: ref}`, the leaf each entry of the printed Contents opens on: the first of the
    run that says it is that entry, as the index has it, else where its link leads."""
    index, among = stores.served_folios(root), stores.runs(root)
    heads, frags = stores.heads(root), stores.fragments(root)
    own = {r["toc_id"]: r["refs"][0] for r in among if r.get("toc_id") and r.get("refs")}
    out = {}
    for e in toc:
        if not e.get("id"):
            continue
        ref = own.get(e["id"]) or apparatus.locate(root, toc_id=e["id"], index=index, among=among, heads=heads,
                               frags=frags).get("ref")
        if ref and norm_ref(ref) in known:
            out[e["id"]] = norm_ref(ref)
    return out


def _ranges(root: Path, refs: list[str], at: str) -> list[dict]:
    """The printed Contents as nested ranges. An entry has the leaves from its own to the next
    entry's, that one too where its text runs on to it, and none past the end of the run it
    opens in."""
    toc, lang = load_toc(root), layout.lang(root)
    place = {r: i for i, r in enumerate(refs)}
    starts = _starts(root, toc, set(refs))
    runs, heads = stores.runs(root), stores.heads(root)
    placed = [e["id"] for e in toc if e.get("id") in starts]
    after = dict(zip(placed, placed[1:], strict=False))

    def leaves(ident: str) -> list[str]:
        first = starts[ident]
        run = next((s for r in runs if first in (s := set(map(norm_ref, r["refs"])))), {first})
        end = len(refs)
        if (then := after.get(ident)) is not None:
            end = place[starts[then]] + any(
                h["shared"] for h in heads.get(then) or () if norm_ref(h["ref"]) == starts[then])
        out = [first]
        for ref in refs[place[first] + 1:end]:
            if ref not in run:
                break
            out.append(ref)
        return out

    top: list[dict] = []
    stack: list[tuple[int, dict]] = []
    for i, e in enumerate(toc):
        depth = max(e.get("level") or 0, 1)     # front matter stands beside the chapters
        node = {"id": f"{at}/range/{i + 1}", "type": "Range", "label": _title(e, lang),
                "items": [{"id": f"{at}/canvas/{r}", "type": "Canvas"}
                          for r in (leaves(e["id"]) if e.get("id") in starts else [])]}
        while stack and stack[-1][0] >= depth:
            stack.pop()
        (stack[-1][1]["items"] if stack else top).append(node)
        stack.append((depth, node))

    def kept(nodes: list[dict]) -> list[dict]:
        """Less every range that holds nothing, which the specification does not allow."""
        out = []
        for n in nodes:
            if n["type"] == "Range":
                n["items"] = kept(n["items"])
                if not n["items"]:
                    continue
            out.append(n)
        return out
    return kept(top)


def _canvas(root: Path, ref: str, at: str) -> dict:
    with Image.open(scan_for(ref, root)) as im:       # reads the header only
        width, height = im.size
    name = stores.page_names_of(root)[ref]
    canvas = f"{at}/canvas/{ref}"
    size = {"height": height, "width": width}
    return {
        "id": canvas, "type": "Canvas",
        "label": {"none": [name.n]} if name.n else _en(name.said),
        **size,
        "homepage": [{"id": f"{at}{name.url}", "type": "Text", "format": "text/html",
                      "label": _en("This page in the edition")}],
        "items": [{"id": f"{canvas}/page", "type": "AnnotationPage", "items": [{
            "id": f"{canvas}/image", "type": "Annotation", "motivation": "painting",
            "target": canvas,
            "body": {"id": f"{at}/page/{ref}.png", "type": "Image",
                     "format": "image/png", **size}}]}],
    }


def manifest(root: Path) -> dict:
    """The whole book. Only for a text `offered`."""
    root = Path(root)
    work = stores.work(root)
    at = f"{work['origin']}{layout.site_base(root)}"
    names = stores.page_names_of(root)
    refs = sorted((r for r, n in names.items() if n.url and scan_for(r, root).is_file()),
                  key=parse_ref)
    said = [_field(label, *values) for label, values in (
        ("Author", [work["author"]] if work["author"] else []),
        ("Date", [work["date"]] if work["date"] else []),
        ("Publisher", work["publishers"]),
        ("Series", [f"{s['title']}, vol. {s['volume']}" if s["volume"] else s["title"]
                    for s in work["series"]])) if values]
    out = {
        "@context": CONTEXT, "id": f"{at}/{NAME}", "type": "Manifest",
        "label": {layout.lang(root): [work["title"]]},
        "rights": RIGHTS,
        "provider": [{"id": f"{work['origin']}/", "type": "Agent", "label": _en(meta.SITE_NAME),
                      "homepage": [{"id": f"{work['origin']}/", "type": "Text",
                                    "format": "text/html", "label": _en(meta.SITE_NAME)}]}],
        "homepage": [{"id": f"{at}/", "type": "Text", "format": "text/html",
                      "label": _en("The annotated edition")}],
        "seeAlso": [{"id": f"{at}/{layout.stem(root)}.xml", "type": "Dataset",
                     "format": "application/xml", "label": _en("The text as TEI XML")}],
        "items": [_canvas(root, r, at) for r in refs],
    }
    if said:
        out["metadata"] = said
    if work["scans"]:
        # A value is read as HTML only if it opens and closes with a tag.
        out["requiredStatement"] = {"label": _en("Scans"), "value": _en(
            "<span>" + " ".join(work["scans"]).replace("<strong>", "<b>")
            .replace("</strong>", "</b>") + "</span>")}
    if ranges := _ranges(root, refs, at):
        out["structures"] = ranges
    return out
