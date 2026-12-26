"""Rule-applied entity links a page lacks: found (`missing`), and repaired by
regenerating it (`refresh_pages`).

`tei generate` links every auto form the store held *when it ran*, so an entity ratified
afterwards leaves plain text on every page built before. `validate` re-derives the `#mz`
links a page *has*; `missing` reports the ones it lacks.

`relink` is the text-level matcher `missing` runs. A page is regenerated, never rewritten
in place, so only the tests read its rewritten text. It works on the source text, not a
parse tree, so the result differs from the input by exactly the links.

**What it will not touch**:

- text already inside a reference: it is linked, and `validate` re-derives it;
- text inside a `<name>`, `<foreign>` or `<term>` is never *pierced*. Where the element's
  **whole content** is the form it is enclosed, `<rs><name>Kuluˊči</name></rs>`, as
  `tei generate` writes it; a hit on part of the content is reported and refused,
  because picking where such a span ends is `_entity_spans`' judgement;
- a segment carrying an XML entity is reported, since matching would run on unescaped
  text and the offsets would not be the source's;
- a match that would cross an element boundary: nothing may pick the extent.
"""
from __future__ import annotations

import re

from .entities import alias_index, auto_forms, link_tags, match

#: A tag, a comment, or a run of text. Comments first: one may hold a `>`, and
#: `<[^>]*>` would end it there and read the rest as page text.
_SEG = re.compile(r"<!--.*?-->|<[^>]*>|[^<]+", re.S)

#: Inside any of these, a form is not linked here. `rs` is already a reference;
#: the other three hold glyphs a rule may not reach into. `name` is both,
#: depending on its attributes — see `_is_ref`.
_OPAQUE = ("rs", "name", "foreign", "term")

_TAG = re.compile(r"<\s*(/?)\s*([A-Za-z][\w:.-]*)([^>]*?)(/?)\s*>", re.S)

#: An existing reference and what it encloses, for the `once` count below. **Both tags a
#: rule link is written as**: without `<name ref>`, a geographic form already linked
#: would be linked a second time.
_LINKED = re.compile(r"<rs\b[^>]*>(.*?)</rs>|<name\b[^>]*\bref=[^>]*>(.*?)</name>",
                     re.S)
_REF_ATTR = re.compile(r"\bref\s*=")


def _is_ref(tag: str, attrs: str) -> bool:
    """Is this open tag an entity reference, rather than a handle to enclose?

    `<rs>` always is. `<name>` is one only when it carries a `@ref` — a bare
    `<name>` is a proper noun the page marks and a rule may still enclose,
    while `<name ref=…>` is already the link this module would be adding.
    """
    return tag == "rs" or (tag == "name" and bool(_REF_ATTR.search(attrs)))
_INNER_TAGS = re.compile(r"<[^>]*>")


def relink(text: str, store: dict) -> tuple[str, list[dict], list[dict]]:
    """`(new_text, applied, skipped)` — the page with every missing rule link in it.

    `applied` and `skipped` are rows, not counts.
    """
    idx = alias_index(store)
    autos = auto_forms(idx)
    if not autos:
        return text, [], []

    # **`once` is counted over the links the page already has.** The rest of this function
    # sees only unlinked text, where a second occurrence would read as the first.
    once = {" ".join(_INNER_TAGS.sub("", m.group(1) or m.group(2)).split())
            for m in _LINKED.finditer(text)}

    def spend(form: str) -> bool:
        """May a rule link this occurrence? Consumes a `once` form's one link."""
        if idx[form][0]["scope"] != "first":
            return True
        if form in once:
            return False
        once.add(form)
        return True

    out: list[str] = []
    applied: list[dict] = []
    skipped: list[dict] = []
    stack: list[dict] = []   # the open _OPAQUE elements, innermost last
    in_body = False

    def close(frame) -> None:
        """An opaque element has ended: enclose it, or say why not.

        Only where the element's **whole content** is the form; a partial hit is
        reported. Narrower than `generate._entity_spans`, which can also take a hit
        spanning the handle and the words after it ("Kuluˊči Bay"): that crosses element
        boundaries, and nothing here may pick where a span ends.
        """
        inner = "".join(frame["text"])
        if frame["ref"] or frame["child"] or not inner.strip():
            return
        if any(f["ref"] for f in stack):
            return                                   # already inside a reference
        hits = [h for h in match(inner, idx)
                if not h["hyphenated"] and autos.get(h["form"])]
        if not hits:
            return
        if "&" in inner:
            skipped.extend(
                {"form": h["form"], "why": "segment carries an XML entity"}
                for h in hits)
            return
        whole = [h for h in hits
                 if not inner[:h["start"]].strip() and not inner[h["end"]:].strip()]
        if not whole:
            skipped.append({
                "form": hits[0]["form"],
                "why": f"a hit inside <{frame['tag']}> that is not its whole "
                       f"content — enclosing would have to pick where the span "
                       f"ends, which is `tei generate`'s to do and not this"})
            return
        if not spend(whole[0]["form"]):
            return
        owner = autos[whole[0]["form"]]
        outer, shut = link_tags(owner, over_name=frame["tag"] == "name")
        out[frame["at"]] = outer + out[frame["at"]]
        out.append(shut)
        applied.append({"form": whole[0]["form"], "id": owner})

    for m in _SEG.finditer(text):
        seg = m.group(0)
        if seg.startswith("<!--"):
            out.append(seg)
            continue
        if seg.startswith("<"):
            out.append(seg)
            t = _TAG.match(seg)
            if t:
                closing, name, attrs, selfclose = t.groups()
                local = name.rpartition(":")[2]
                if local == "body":
                    in_body = not closing
                elif local in _OPAQUE and not selfclose:
                    if closing:
                        if stack:
                            frame = stack.pop()
                            close(frame)
                            if stack:
                                stack[-1]["text"] += frame["text"]
                    else:
                        if stack:
                            stack[-1]["child"] = True
                        stack.append({"tag": local, "at": len(out) - 1,
                                      "text": [], "child": False,
                                      "ref": _is_ref(local, attrs)})
            continue
        if not in_body:
            out.append(seg)
            continue
        if stack:
            # Kept for `close` to judge as a whole, never rewritten in place.
            stack[-1]["text"].append(seg)
            out.append(seg)
            continue
        if "&" in seg:
            hits = [h for h in match(seg, idx) if autos.get(h["form"])]
            skipped += [{"form": h["form"], "why": "segment carries an XML entity"}
                        for h in hits]
            out.append(seg)
            continue

        pos = 0
        pieces = []
        for h in match(seg, idx):
            owner = None if h["hyphenated"] else autos.get(h["form"])
            if not owner or not spend(h["form"]):
                continue
            pieces.append(seg[pos:h["start"]])
            outer, shut = link_tags(owner)
            pieces.append(f'{outer}{seg[h["start"]:h["end"]]}{shut}')
            pos = h["end"]
            applied.append({"form": h["form"], "id": owner})
        pieces.append(seg[pos:])
        out.append("".join(pieces))
    return "".join(out), applied, skipped


def missing(text: str, store: dict) -> list[dict]:
    """Every auto form sitting unlinked in this page: the worklist, no rewriting."""
    _new, applied, skipped = relink(text, store)
    return applied + skipped


def refresh_pages(root, store: dict, ids, write: bool = True) -> list[str]:
    """Regenerate the pages holding an unlinked mention of `ids`.

    **Regenerated, never relinked in place.** Every page in `tei/` is the generator's
    (`docs/decisions.md`, "The TEI is a join"), so an edit to one is overwritten by the
    next run; and the link alone would leave the generator's own question comment
    (`<!-- entity candidate: … -->`) standing beside it.

    Returns every page found stale, including any that could not be rebuilt.
    """
    from .entities import occurrences
    from .generate import Unready, generate, stores
    from .tei_html import readable

    got = occurrences(ids, readable(root), store, root)
    stale = sorted({r["ref"] for i in ids for r in got[i]["unlinked"]})
    if write and stale:
        shared = stores(root)
        for ref in stale:
            try:
                generate(ref, root, shared)
            except Unready:
                # Ratifying an entry does not fail because a derived page cannot be
                # rebuilt. The ref stays in the returned list.
                pass
    return stale
