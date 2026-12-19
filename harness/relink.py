"""Rule-applied entity links a page lacks: found (`missing`), and repaired by
regenerating it (`refresh_pages`).

**The gap this closes.** `tei generate` links every auto form the store held
*at the moment it ran*. Ratify an entity afterwards and every page built before
keeps plain text where a rule would now put a link — silently, because
`validate` re-derives the `#mz` links a page *has* and has nothing to say about
the ones it lacks. `missing` reports them; `refresh_pages` rebuilds the pages.

`relink` itself, below, is the text-level matcher `missing` runs. It once also
rewrote signed pages in place (`apply_to_corpus`); no page is signed any more,
so a page is regenerated instead, and the reasoning that follows about
byte-identical rewriting is the matcher's.

**It rewrites the source text, not a parse tree.** A signed page must come back
byte-identical everywhere the rule did not act, so that its diff is exactly the
links and a reader can check them by eye. Round-tripping through a parser would
re-indent, re-quote and re-order attributes across the whole file, and the one
thing that must be reviewable would be the one thing buried.

**What it will not touch**, each reported rather than skipped in silence:

- text already inside an `<rs>` — it is linked, and `validate` re-derives it;
- text inside a `<name>`, `<foreign>` or `<term>` is never *pierced* — a Tier-1
  handle is enclosed by a reference, and enclosure edits the element's markup
  rather than its text. It is now offered, where the element's **whole content**
  is the form: `<rs><name>Kuluˊči</name></rs>`, which is what `tei generate`
  writes. A hit that is only part of the content is reported and refused,
  because picking where such a span ends is `_entity_spans`' judgement and not
  this module's;
- a segment carrying an XML entity, because matching would have to run on
  unescaped text and the offsets would no longer be the source's;
- a match that would cross an element boundary, which is the same refusal
  `_entity_spans` makes and for the same reason: nothing may pick the extent.
"""
from __future__ import annotations

import re

from .entities import alias_index, auto_forms, link_tags, match

#: A tag, a comment, or a run of text. Comments first, because one may hold a
#: `>` — the generator writes prose in them — and a naive `<[^>]*>` would end the
#: comment at that character and read the rest of it as page text.
_SEG = re.compile(r"<!--.*?-->|<[^>]*>|[^<]+", re.S)

#: Inside any of these, a form is not linked here. `rs` is already a reference;
#: the other three hold glyphs a rule may not reach into. `name` is both,
#: depending on its attributes — see `_is_ref`.
_OPAQUE = ("rs", "name", "foreign", "term")

_TAG = re.compile(r"<\s*(/?)\s*([A-Za-z][\w:.-]*)([^>]*?)(/?)\s*>", re.S)

#: An existing reference and what it encloses, for the `once` count below.
#: **Both tags a rule link is written as**, or the count is blind to exactly the
#: geographic links this module now emits: a page whose first `Markova` is a
#: `<name ref>` would read as unlinked, and `once` would spend a second link on
#: the same page — the failure the count exists to prevent, one tag over.
_LINKED = re.compile(r"<rs\b[^>]*>(.*?)</rs>|<name\b[^>]*\bref=[^>]*>(.*?)</name>",
                     re.S)
_REF_ATTR = re.compile(r"\bref\s*=")


def _is_ref(tag: str, attrs: str) -> bool:
    """Is this open tag an entity reference, rather than a handle to enclose?

    `<rs>` always is. `<name>` is one only when it carries a `@ref` — a bare
    `<name>` is a proper noun a collator marked and a rule may still enclose,
    while `<name ref=…>` is already the link this module would be adding.
    """
    return tag == "rs" or (tag == "name" and bool(_REF_ATTR.search(attrs)))
_INNER_TAGS = re.compile(r"<[^>]*>")


def relink(text: str, store: dict) -> tuple[str, list[dict], list[dict]]:
    """`(new_text, applied, skipped)` — the page with every missing rule link in it.

    `applied` and `skipped` are rows, not counts: a caller reporting "3 links"
    has told the reader nothing they can check, and the whole point of doing
    this to a collated page is that it stays checkable.
    """
    idx = alias_index(store)
    autos = auto_forms(idx)
    if not autos:
        return text, [], []

    # **`once` is counted over the links the page already has, not over the text
    # this pass can see.** Everything else here works on unlinked text, because
    # linked text is by definition done; counting a `once` form that way would
    # find the second occurrence with the first one hidden inside an `<rs>`,
    # read it as the first, and link it — turning "once per page" into twice on
    # exactly the pages this module exists to fix.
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

        **This is the half that was missing, and it was missing silently.**
        A Tier-1 handle is enclosed by a reference and never pierced by one —
        `<rs><name>Kuluˊči</name></rs>`, which is what `tei generate` writes —
        and the enclosure is an edit to the element's *markup*, not to its text.
        This function rewrites text, so it had nothing to say and said nothing:
        the segment was appended and skipped without a row, in a module whose
        docstring promises every refusal is reported. So a ratified entity whose
        only form on a page was Tier-1 linked on regeneration and never on a
        page a collator had already signed.

        Enclosure is offered only where the element's **whole content** is the
        form. That is narrower than `generate._entity_spans`, which can also take
        a hit spanning the handle and the words after it — "Kuluˊči Bay" — and
        the difference is deliberate: that hit crosses element boundaries, which
        is the one edit this module refuses on principle, since nothing here may
        pick where a span ends. A partial hit is reported instead.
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
            # Inside an opaque element: the text is kept for `close` to judge as
            # a whole, and never rewritten in place.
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
    """Every auto form sitting unlinked in this page — the worklist, no rewriting.

    `validate` re-derives the links a page *has*; without this, the ones it
    lacks are invisible, and an entry ratified after the page was collated looks
    from the outside exactly like one whose form the page never printed.
    """
    _new, applied, skipped = relink(text, store)
    return applied + skipped


def refresh_pages(root, store: dict, ids, write: bool = True) -> list[str]:
    """Regenerate the pages holding an unlinked mention of `ids`.

    **Regenerated, never relinked in place.** Every page in `tei/` is the
    generator's (`docs/decisions.md`, "The TEI is a join"), so an edit to one is
    overwritten by the next run. And a page carries the generator's own
    questions beside its text — `<!-- entity candidate: 'Wrangell’s Land' — …,
    whose entry is still `proposed` -->` — which applying the link alone would
    leave standing beside a fresh `<rs>`. `tei generate` rebuilds both from the
    same store in one pass, so it is what runs here. There used to be a second,
    in-place pass for pages a collator had signed; there are none now.

    Scoped to the pages that actually mention the entity, because the
    alternative is a corpus sweep on every click.
    """
    from .entities import occurrences
    from .generate import Unready, generate
    from .tei_html import collated

    got = occurrences(ids, collated(root), store, root)
    stale = sorted({r["ref"] for i in ids for r in got[i]["unlinked"]})
    if write:
        for ref in stale:
            try:
                generate(ref, root)
            except Unready:
                # **Ratifying does not fail because a derived file cannot be
                # rebuilt.** The act is a human's judgement about an entry; a
                # draft whose ground truth was withdrawn is a fact about another
                # store entirely, and letting it raise would turn a click on an
                # entity card into a 500 naming a page the reader never touched.
                # The ref stays in the returned list, which is what says the
                # page is still out of date.
                pass
    return stale
