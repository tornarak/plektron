"""What a reading-view page says about itself in its `<head>`: a description, its
canonical address, a link preview, citation tags and schema.org JSON-LD.

**Everything about the book is read from the corpus teiHeader**, through `stores.work`: a
field the header lacks emits no tag, never one built from a default.

**A page number is cited only where a page recorded its folio**, and a chapter's first
and last page only where its own first and last text leaves did. Nothing infers a folio
(CLAUDE.md, page refs).

**Absolute addresses only for a published text**: the header's `<ptr>` and the text's
`site_base`, and only where the manifest says `publish`.
"""
from __future__ import annotations

import html as H
import json
import re
from pathlib import Path
from urllib.parse import quote, unquote

from .. import layout, tei_html
from ..entities import GEO_CLASSES, UNWRITTEN

#: Roughly what a search result shows. Cut at a word, not mid-word.
DESC_LEN = 160
#: The site's own name, for `og:site_name`. A constant because a header's `<authority>`
#: is one text's.
SITE_NAME = "Plectrum Press"

#: Entity class → schema.org type. Only where the class says what the thing is;
#: the rest are `Thing`, which claims nothing.
SCHEMA_TYPES = {"person": "Person", "place": "Place", "land": "Place",
                "water": "Place", "river": "Place", "institution": "Organization"}


def clip(text: str, n: int = DESC_LEN) -> str:
    """`text`, whitespace folded within each line and blank lines dropped, cut back
    to a word boundary at `n` with an ellipsis. A line break is kept: a two-line
    description is two lines."""
    t = "\n".join(" ".join(ln.split()) for ln in text.split("\n") if ln.strip())
    if len(t) <= n:
        return t
    cut = re.split(r"\s(?=\S*$)", t[:n])[0].rstrip(",;:—-– \n")
    return cut + "…"


def plain(html: str) -> str:
    """Rendered HTML as the text a `content` attribute holds: tags gone, entities
    decoded — once, since the template escapes it again on the way out."""
    return H.unescape(tei_html.strip_tags(html))


def first_paragraph(html: str) -> str:
    """The text of the first `<p>` in rendered page HTML that has words in it — what
    a chapter or a page describes itself by. Tags gone, entities decoded."""
    for m in re.finditer(r"<p\b[^>]*>(.*?)</p>", html, flags=re.S):
        p = m.group(1)
        # A footnote marker is a number in the prose's middle, and noise here.
        p = re.sub(r'<a class="noteref"[^>]*>.*?</a>', "", p, flags=re.S)
        text = plain(p)
        if len(text.split()) >= 5:
            return text
    return ""


def lead(text: str) -> str:
    """`text` up to its first sentence's end, a colon counting as one: the claim a
    paragraph opens with, without the list that elaborates it."""
    m = re.match(r"(.+?)[.:;!?](?:\s|$)", text, flags=re.S)
    return f"{m.group(1)}." if m else text


def _ld(obj: dict) -> str:
    """JSON for a `<script type="application/ld+json">`: `</` escaped, so a string
    in it cannot close the element."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def _book(work: dict) -> dict:
    """The printed work, as schema.org has it. Only the fields the header holds."""
    book: dict = {"@type": "Book", "name": work["title"]}
    if work.get("author"):
        people = [{"@type": "Person", "name": n} for n in work["author"].split(", ")]
        book["author"] = people[0] if len(people) == 1 else people
    if work.get("publishers"):
        book["publisher"] = [{"@type": "Organization", "name": p} for p in work["publishers"]]
    if work.get("date"):
        # The volume's range, verbatim: `datePublished` takes no range, and one year of
        # it would be a claim the title page does not make.
        book["dateCreated"] = work["date"]
    if work.get("series"):
        book["isPartOf"] = [{"@type": "PublicationVolume", "volumeNumber": s["volume"],
                             "isPartOf": {"@type": "CreativeWorkSeries", "name": s["title"]}}
                            if s["volume"] else {"@type": "CreativeWorkSeries", "name": s["title"]}
                            for s in work["series"]]
    return book


def _part(ref: str) -> str:
    """The part a `PP-NNN` ref is in."""
    return str(int(ref.split("-")[0]))


def head(root: Path, work: dict, path: str, base: str, *, title: str,
         description: str = "", kind: str = "website",
         cite: dict | None = None, entity: dict | None = None,
         links: dict[str, str] | None = None, noindex: bool = False,
         image: dict | None = None) -> dict:
    """The head of one view, as `edition/_meta.html` renders it.

    `path` is the request's path and `base` the prefix it is mounted under, so the
    canonical address is the published one whatever this server mounts. `cite`
    asks for citation tags: `{title, refs, folios}`, the view's own title and its
    text leaves' refs and recorded folios, in order. `entity` is a store record.
    `links` is `rel → href` for `<link>`s: prev, next, up. `image` is the view's
    picture, `{src, alt}` with `src` under the text's base or absolute: **a view names
    its own picture or has none**, never the text's.
    """
    origin = work.get("origin") if layout.publish(root) else ""
    rel = path[len(base):] if base and path.startswith(base) else path
    # Spelled as the host serves it: `build._canon`'s quoting, under which a colon
    # is `%3A` — the host redirects a bare one there (`site/deploy/README.md`).
    rel = quote(unquote(rel), safe="/")
    canonical = f"{origin}{layout.site_base(root)}{rel or '/'}" if origin else ""
    pic = ""
    if image:
        pic = image["src"] if image["src"].startswith(("http://", "https://")) else (
            f"{origin}{layout.site_base(root) if origin else base}{image['src']}")
    desc = clip(description) if description else ""

    og = [("og:type", kind), ("og:title", title), ("og:site_name", SITE_NAME),
          ("og:locale", layout.lang(root).replace("-", "_"))]
    if desc:
        og.append(("og:description", desc))
    if canonical:
        og.append(("og:url", canonical))
    if pic:
        og += [("og:image", pic), ("og:image:alt", image["alt"])]
    names = [("twitter:card", "summary_large_image" if pic else "summary")]
    if noindex:
        names.append(("robots", "noindex"))

    page: dict = {"@context": "https://schema.org", "@type": "WebPage", "name": title,
                  "isPartOf": {"@type": "WebSite", "name": SITE_NAME,
                               **({"url": origin + "/"} if origin else {})},
                  "inLanguage": layout.lang(root)}
    if canonical:
        page["url"] = canonical
    if desc:
        page["description"] = desc
    if work.get("licence_urls"):
        page["license"] = work["licence_urls"]
    if pic:
        page["image"] = pic
    book = _book(work)
    cites: list[tuple[str, str]] = []
    if cite is not None:
        refs, folios = cite["refs"], cite["folios"]
        chapter = {"@type": "Chapter", "name": cite["title"], "isPartOf": book}
        if folios and folios[0]:
            chapter["pageStart"] = str(folios[0])
        if folios and folios[-1]:
            chapter["pageEnd"] = str(folios[-1])
        page["mainEntity"] = chapter
        cites = _citation(work, cite["title"], refs, folios, canonical)
    elif entity is not None:
        page["mainEntity"] = _thing(entity)
    else:
        page["mainEntity"] = book
    return {"description": desc, "canonical": canonical, "og": og, "names": names,
            "citation": cites, "licences": work.get("licence_urls") or [],
            "links": sorted((links or {}).items()), "ld": _ld(page)}


def _citation(work: dict, title: str, refs: list[str], folios: list,
              canonical: str) -> list[tuple[str, str]]:
    """Highwire Press tags, which Google Scholar and Zotero read. One date: the
    part's, where the header records one for the part every ref is in; else none."""
    out = [("citation_title", title), ("citation_inbook_title", work["title"])]
    out += [("citation_author", ", ".join(x for x in (a["surname"], a.get("forename", "")) if x))
            for a in work.get("author_parts") or () if a.get("surname")]
    in_parts = {_part(r) for r in refs}
    if len(in_parts) == 1:
        date = (work.get("parts") or {}).get(next(iter(in_parts)), {}).get("date")
        if date:
            out.append(("citation_publication_date", date))
    for p in work.get("publishers", [])[:1]:
        out.append(("citation_publisher", p))
    for s in work.get("series", []):
        out.append(("citation_series_title", s["title"]))
        if s["volume"]:
            out.append(("citation_volume", s["volume"]))
            break
    if folios and folios[0]:
        out.append(("citation_firstpage", str(folios[0])))
    if folios and folios[-1]:
        out.append(("citation_lastpage", str(folios[-1])))
    if canonical:
        out.append(("citation_public_url", canonical))
    return out


def _thing(rec: dict) -> dict:
    from .. import edition_ui as ui
    thing: dict = {"@type": SCHEMA_TYPES.get(rec.get("class", ""), "Thing"),
                   "name": rec["canonical"]}
    if rec.get("gloss"):
        thing["description"] = clip(_plain(rec["gloss"]))
    same = []
    for link in rec.get("links") or []:
        kind, _, val = link.partition(":")
        if kind in ui.LINK_KINDS and kind != "url" and val:
            same.append(ui.LINK_KINDS[kind][0].format(val))
    if same:
        thing["sameAs"] = same
    pts = [g for g in rec.get("geo") or [] if g.get("kind") == "point"]
    if thing["@type"] == "Place" and len(pts) == 1:
        thing["geo"] = {"@type": "GeoCoordinates",
                        "latitude": pts[0]["lat"], "longitude": pts[0]["lon"]}
    return thing


def _plain(md: str) -> str:
    """A gloss's Markdown, flattened: links to their text, emphasis marks gone."""
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)
    return re.sub(r"[*_`]", "", md)


#: What an entry is, by its class, as the first line of its description.
KINDS = {"person": "Person", "people": "People", "place": "Place",
         "land": "Land region", "water": "Body of water", "river": "River",
         "animal": "Animal", "being": "Being", "event": "Event",
         "sky": "Celestial body", "taxon": "Taxon", "institution": "Institution",
         "source": "Source"}


def entity_description(rec: dict | None, store: dict | None = None) -> str:
    """Two lines: what the entry is — its class, and for somewhere on the earth
    what it is `within` — then its gloss, where one is written. An unwritten gloss
    is a placeholder for the editor and says nothing to a reader."""
    if not rec:
        return ""
    kind = KINDS.get(rec["class"], rec["class"].capitalize())
    up = (store or {}).get(rec.get("within") or "")
    if up and rec["class"] in GEO_CLASSES:
        kind = f"{kind} in {up['canonical']}"
    gloss = " ".join(_named(_plain(rec.get("gloss") or ""), store or {}).split())
    return clip(kind if gloss in ("", UNWRITTEN) else f"{kind}\n{gloss}")


def entity_line(rec: dict, store: dict) -> str:
    """An entry in one line, for a link's hover: its name, and the first sentence of its
    gloss, or what kind of thing it is where none is written."""
    gloss = " ".join(_named(_plain(rec.get("gloss") or ""), store).split())
    said = (KINDS.get(rec["class"], rec["class"].capitalize()).lower()
            if gloss in ("", UNWRITTEN) else lead(gloss))
    return clip(f"{rec['canonical']}: {said}")


_XREF = re.compile(r"\[\[([^\]]+)\]\]")
#: A parenthesis of nothing but cross-references: the card's pointer to the entry
#: just named, which in plain text only names it twice.
_XREF_ONLY = re.compile(r"\s*\((?:\s*\[\[[^\]]+\]\]\s*,?)+\)")


def _named(text: str, store: dict) -> str:
    """A gloss's `[[class:slug]]` links as the names the card prints for them."""
    text = _XREF_ONLY.sub("", text)
    return _XREF.sub(lambda m: (store.get(m[1]) or {}).get("canonical")
                     or m[1].partition(":")[2].replace("-", " "), text)

