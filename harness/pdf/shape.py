"""What a book's pages are measured by: the size of its page, where its running head stands,
its type. *The Chukchee*'s are the defaults; another text says its own in its
`project.json`, `"pdf": {"page": [574, 835], …}`.

**Every number about a scan is for one of 300 dots to the inch**, which `at_300` makes of any.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields

SIZES = {"body": 13.6, "chapter": 13.6, "heading": 13.6, "folio": 11, "table": 11, "note": 9.5,
         "number": 8, "gap": 9.5}


@dataclass(frozen=True)
class Shape:
    #: In points: the page, and its running head's baseline.
    page: tuple[float, float] = (612, 846)
    head: float = 92
    #: The most each kind of line is set at.
    sizes: dict[str, float] = field(default_factory=lambda: dict(SIZES))
    #: In the scan's dots: a column too narrow to be the book's, and what the lines of its
    #: smaller type stand closer than.
    narrow: int = 1700
    close: int = 53
    #: In points, the least from the rule over the notes to the first one's baseline, for the
    #: accents of its typeface.
    clear: float = 0
    face: str = "Brill"
    #: The letters on its printed pages that its typeface lacks, and another may give.
    spare: str = ""
    #: What stands over the middle of its left pages and its right, where the print's own
    #: running heads are kept: with the number, and the part and text the page is in.
    heads: tuple[str, str] | None = None
    #: A heading run into its text stands upright, and `(стр. 5)` in a note is in italics.
    upright: bool = False

    #: For a book with its English opposite: its title in English, what its front note says of
    #: it, and its title leaves, set anew. A leaf is its rows, each how far down it stands, its
    #: size, its words and their English; one with no words is a rule, and one whose words are
    #: two lists stands in two columns.
    title: str = ""
    note: list[str] = field(default_factory=list)
    titles: dict[str, list[list]] = field(default_factory=dict)

    @property
    def middle(self) -> float:
        return self.page[0] / 2


CHUKCHEE = Shape()


def of(said: bool | dict) -> Shape:
    """The shape a text's `pdf` setting gives."""
    if not isinstance(said, dict):
        return CHUKCHEE
    if odd := sorted(set(said) - {f.name for f in fields(Shape)}):
        raise ValueError(f"the text's `pdf` has settings nothing reads: {', '.join(odd)}")
    own = dict(said)
    if "page" in own:
        own["page"] = tuple(own["page"])
    return Shape(**own | {"sizes": SIZES | own.get("sizes", {})})


def at_300(recs: list[dict], dpi: int) -> list[dict]:
    """A leaf's lines as a scan of 300 dots to the inch has them."""
    if dpi == 300:
        return recs
    k = 300 / dpi
    return [r | {key: r[key] * k for key in ("hpos", "vpos", "width", "height") if key in r}
            | {"baseline": " ".join(str(float(n) * k) for n in r["baseline"].split())}
            for r in recs]
