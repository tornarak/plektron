"""Figure and plate cross-references: what the prose prints, and where it points.

`scan` never sees a store and `resolve` never sees a string, so they are tested apart.
The phrases are ones the corpus sets.
"""

from __future__ import annotations

from conftest import patterns_of

from harness import figrefs

#: The books' own patterns, off the live rulings.
CHUKCHEE, MATERIALS = patterns_of("bogoras-chukchee"), patterns_of("bogoras-materials")


def foreign(before: str, names: set[str]) -> str:
    return figrefs.foreign_citation(before, names, CHUKCHEE)


def _printed(text: str) -> list[str]:
    """Each reference as `kind:plate:number`."""
    return [f"{s['kind']}:{s['plate']}:{s['number']}" for s in figrefs.scan(text, CHUKCHEE)]


# --- scan: what the page prints ----------------------------------------------

def test_a_bare_figure_reference():
    assert _printed("as shown in Fig. 87 above") == ["figure::87"]


def test_a_plate_on_its_own():
    assert _printed("(Plate XIV)") == ["plate::XIV"]


def test_a_plate_scopes_the_figure_attached_to_it():
    """The book restarts figure numbering at 1 on every plate."""
    assert _printed("(see Plate XXVII, Fig. 3)") == ["plate::XXVII", "figure:XXVII:3"]


def test_a_semicolon_ends_the_plate_s_scope():
    assert _printed("(see Plate XXIII, Fig. 2; also Fig. 177)") == [
        "plate::XXIII", "figure:XXIII:2", "figure::177"]


def test_a_bracket_does_not_end_it():
    assert _printed("Plates V (Fig. 1)") == ["plate::V", "figure:V:1"]


def test_every_numeral_of_a_run_is_its_own_reference():
    assert _printed("(Figs. 214, 215, 216)") == [
        "figure::214", "figure::215", "figure::216"]


def test_one_numeral_may_carry_several_sub_letters():
    """One picture and two of its details."""
    assert _printed("(Figs. 188, a, i)") == ["figure::188"]


def test_the_sub_letters_stop_at_the_first_word():
    """`1-358` sets a gloss inside the run."""
    assert _printed("(Fig. 53, a, a narwhal; Fig. 52, a, a dog)") == [
        "figure::53", "figure::52"]


def test_a_semicolon_separates_the_members_of_a_lettered_run():
    """`1-171`. The comma is spoken for inside a member: `44, a¹` is one picture and its
    detail."""
    assert _printed("(Figs. 44, a¹; 46, a¹; 46, b)") == [
        "figure::44", "figure::46", "figure::46"]


def test_a_semicolon_run_carries_the_plate_scope_to_every_member():
    assert _printed("(Plate XXI, Figs. 2, a; 4, b)") == [
        "plate::XXI", "figure:XXI:2", "figure:XXI:4"]


def test_a_semicolon_still_ends_a_run_before_anything_but_a_numeral():
    """`1-334` sets both in one reference: the semicolon carries the run to `190` and
    ends it at `also`. A sub-letter with no number before it is not a member."""
    assert _printed("(Figs. 188, a, i; 190, b; also Plate XXVIII)") == [
        "figure::188", "figure::190", "plate::XXVIII"]
    assert _printed("(Fig. 87; see also Fig. 177)") == [
        "figure::87", "figure::177"]
    assert _printed("Detail of Bow represented in Fig. 69; b (??/????)") == [
        "figure::69"]


def test_the_semicolon_is_the_figure_run_s_alone():
    """`I` is a roman numeral, so a plate run continues past a semicolon only where a
    `, Fig.` follows the roman."""
    assert _printed("(Plate II; I have seen it)") == ["plate::II"]


def test_a_plate_run_continues_past_its_figure():
    """`1-301`: two plates, each with its own picture, then a text figure. The semicolon
    still ends each plate's scope."""
    assert _printed("(Plates XXIII, Fig. 1; XXIV, Fig. 2; also Fig. 168)") == [
        "plate::XXIII", "figure:XXIII:1", "plate::XXIV", "figure:XXIV:2",
        "figure::168"]
    assert _printed("(Plates X, Fig. 4; XI, Fig. 1).") == [
        "plate::X", "figure:X:4", "plate::XI", "figure:XI:1"]


def test_a_range_names_the_numerals_it_prints():
    """A link to 3 would have no text on the page to sit on."""
    assert _printed("(see Plate XXI, Figs. 2-4)") == [
        "plate::XXI", "figure:XXI:2", "figure:XXI:4"]


def test_a_sub_letter_is_consumed_and_never_linked():
    """`a` is a part of one picture, and the store keys pictures."""
    assert _printed("(see Fig. 190, a)") == ["figure::190"]


def test_a_superscript_on_a_sub_letter_changes_nothing():
    assert _printed("(Fig. 21, a¹)") == ["figure::21"]
    assert _printed("(see Fig. 44, c¹)") == ["figure::44"]


def test_a_page_number_after_a_figure_is_not_a_figure():
    assert _printed("(see Fig. 74, k, p. 156.)") == ["figure::74"]


def test_the_numeral_alone_is_the_span():
    """Without the `Fig.`, so a run of three numerals can be three links."""
    s = figrefs.scan("see Fig. 87 there", CHUKCHEE)[0]
    assert "see Fig. 87 there"[s["start"]:s["end"]] == "87"


def test_prose_with_no_reference_scans_to_nothing():
    assert _printed("The Chukchee retaliate by saying that the Lamut") == []


# --- the authority guard -----------------------------------------------------

NAMES = {"Sauer", "Nelson", "Hough", "Lamp", "Boas"}


def test_another_author_s_plate_is_refused():
    """This book has a Plate XIV and so does Sauer. Only the name in front tells them
    apart, and `Authorities Quoted` holds the names."""
    assert foreign("Compare Sauer, ", NAMES) == "Sauer"


def test_a_short_title_between_the_name_and_the_plate():
    """The store holds `Lamp`, a short title, as a citation name too, so either answer
    is right in the first case."""
    assert foreign("W. Hough, in Lamp (", NAMES) in NAMES
    assert foreign("Hough, Armor, ", NAMES) == "Hough"


def test_a_possessive_is_the_word_that_says_whose_figure_it_is():
    """`1-358` sets `with Kroeber’s Fig. 52, a, a dog` twice."""
    assert foreign("with Kroeber’s ", NAMES | {"Kroeber"}) \
        == "Kroeber"
    assert foreign("with Nelson's ", NAMES) == "Nelson"


def test_ibid_is_somebody_else_s_book():
    """This book cites itself with `See p.`, never `Ibid.` (`1-277`), so the word stands
    where a name would and takes the same furniture, a page locator included (`2-069`)."""
    assert foreign("² Ibid., ", NAMES) == "Ibid."
    assert foreign("² Ibid., p. 325, ", NAMES) == "Ibid."
    assert foreign("³ Ibid., Plate XLV, ", NAMES) == "Ibid."
    assert foreign("Ibid, ", NAMES) == "Ibid."


def test_a_run_s_later_members_are_the_same_author_s():
    """The guard is asked once per numeral, here at the `4` of 1-285's note and the `29`
    of 1-195's. The references in between do not end the citation."""
    assert foreign(
        "⁴ Ibid., Plate XLVIII, Figs. 3, ", NAMES) == "Ibid."
    assert foreign(
        "¹ Murdoch, Eskimo Bows, Plate X, Fig. 27; Plate XI, Figs. 28, ",
        NAMES | {"Murdoch"}) == "Murdoch"


def test_the_five_furniture_shapes_that_leaked():
    """Another author's number, each off the page that sets it (`docs/decisions.md`)."""
    N = NAMES | {"Nelson", "Schrenck", "Teit", "Hough", "Lamp"}
    # A run past its second member (1-145).
    assert foreign(
        "Schrenck, II, Plate XXXVI, Figs. 3, 4, ", N) == "Schrenck"
    assert foreign(
        "See Nelson, Plate LXXXVI, Figs. 5, 6, 20, ", N) == "Nelson"
    # A bare numeral takes the locants a numbered one does (1-226).
    assert foreign("Compare Nelson, Fig. 22, 1, ", N) == "Nelson"
    # `and` joining a run, and `also` continuing it past a semicolon (1-259).
    assert foreign(
        "Nelson, Plates LXXXVIII and ", N) == "Nelson"
    assert foreign(
        "Nelson, Plates LXXXVIII and LXXXIX; also Fig. ", N) == "Nelson"
    # The semicolon between two citations of one work (1-278).
    assert foreign(
        "Compare Teit, Fig. 127, p. 185; and Fig. ", N) == "Teit"
    # An arabic plate number, which this book never uses for its own (1-241).
    assert foreign(
        "Compare the illustration in Hough, Lamp, Plate 15, Fig. ", N) == "Hough"
    # The dash of a numeral range, the guard being asked at the 164 (2-071).
    assert foreign(
        "Compare Nelson, p. 448, Figs. 162-", N) == "Nelson"


def test_a_footnote_marker_after_a_name_ends_the_citation():
    """`illustrated by Nelson.\u00b9 Fig. 22` (1-143) is Bogoras's own figure. The
    superscript is not a decimal digit, so no numeral branch steps over it."""
    N = NAMES | {"Nelson"}
    assert foreign(
        "which is illustrated by Nelson.\u00b9 Fig. ", N) == ""
    assert foreign(
        "as described by Nelson,\u00b9 except that the ribs are set closer (Fig. ",
        N) == ""


def test_a_sentence_ends_the_citation():
    assert foreign(
        "as Nelson found. The winter house is drawn in ", NAMES) == ""


def test_this_book_s_own_reference_is_untouched():
    assert foreign("The lamp is shown in ", NAMES) == ""


def test_no_authorities_means_no_suppression():
    """The guard fails towards linking this book's own pictures, the common case."""
    assert foreign("Sauer, ", set()) == ""


def test_authority_names_takes_both_fields():
    got = figrefs.authority_names([
        {"cited_as": [{"name": "Hough", "short_title": "Lamp"}]},
        {"cited_as": [{"name": "Sauer", "short_title": None}]},
        {"cited_as": []},
    ])
    assert got == {"Hough", "Lamp", "Sauer"}


# --- resolve: where it points ------------------------------------------------

#: The corpus's own values, reduced. `1-287` and `1-049` are plate leaves and both
#: carry a picture numbered 1.
BY_PLATE = {"XXI": {"ref": "1-287", "keys": ["003", "001"]},
            "I": {"ref": "1-049", "keys": ["002", "005", "001"]},
            "V": {"ref": "1-123", "keys": ["001", "002"]}}
BY_NUMBER = {"177": [{"ref": "1-313", "key": "001", "keys": ["001"]}],
             "140": [{"ref": "1-276", "key": "005", "keys": ["005", "006"]}],
             "1": [{"ref": "1-287", "key": "003", "keys": ["003"]},
                   {"ref": "1-049", "key": "002", "keys": ["002"]}]}
BOXES = {"1-287": [{"n": "1", "key": "003", "caption": "Fig. 1. Ke´lE.",
                    "zone_ids": ["fig_1-287_003"]},
                   {"n": "2", "key": "001", "caption": "Fig. 2. Ke´lE.",
                    "zone_ids": ["fig_1-287_001"]}],
         "1-276": [{"n": "140", "key": "005",
                    "caption": "Fig. 140. Drum-Sticks: a, b.",
                    "zone_ids": ["fig_1-276_005", "fig_1-276_006"]}],
         "1-123": [{"n": None, "key": "001",
                    "zone_ids": ["fig_1-123_001", "fig_1-123_002"]}]}


# Every caption a leaf prints, whether or not the geometry paired it to a picture. On
# `2-068` both pictures are paired with Fig. 239's caption, so Fig. 240's is in no box
# record and `rulings/figure_number` names the boxes by hand. `1-313` prints one number
# twice.
CAPTIONS = {ref: [b["caption"] for b in boxes if b.get("caption")]
            for ref, boxes in BOXES.items()}
CAPTIONS["2-068"] = ["Fig. 239 (??/???? a). Wooden Figure.",
                     "Fig. 240 (??/????). Leather Ornament."]
CAPTIONS["1-313"] = ["Fig. 177. One.", "Fig. 177. Other."]
BY_NUMBER["9"] = [{"ref": "1-037", "key": "001", "keys": ["001"]}]
BOXES["1-037"] = [{"n": None, "key": "001", "zone_ids": ["fig_1-037_001"],
                   "caption": "Map, by W. Bogoras and W. Jochelson. Fig. 9."}]
CAPTIONS["1-037"] = ["Map, by W. Bogoras and W. Jochelson. Fig. 9."]
BY_NUMBER["239"] = [{"ref": "2-068", "key": "004", "keys": ["004"]}]
BY_NUMBER["240"] = [{"ref": "2-068", "key": "002", "keys": ["002"]}]
BOXES["2-068"] = [{"n": "239", "key": "002",
                   "caption": "Fig. 239 (??/???? a). Wooden Figure.",
                   "zone_ids": ["fig_2-068_002", "fig_2-068_004"]}]


def _resolve(**span):
    span = {"kind": "figure", "number": "", "plate": "", **span}
    return figrefs.resolve(span, BY_NUMBER, BY_PLATE, BOXES.get, CAPTIONS.get)


def test_a_plate_resolves_to_every_picture_on_its_leaf():
    assert _resolve(kind="plate", number="XXI")["pairs"] == \
        ["1-287/003", "1-287/001"]


def test_a_plate_of_two_pictures_under_one_caption_gives_both():
    """`1-123` is Plate V: two pictures, one caption, no number."""
    assert _resolve(kind="plate", number="V")["pairs"] == \
        ["1-123/001", "1-123/002"]


def test_a_plate_scoped_figure_resolves_where_a_bare_one_cannot():
    assert _resolve(number="1", plate="XXI")["pairs"] == ["1-287/003"]
    assert _resolve(number="1")["pairs"] == []


def test_a_bare_number_excludes_the_plate_leaves():
    """A plate's figure is never cited without its plate. Both candidates here are on
    plate leaves, so none is left."""
    assert _resolve(number="1", plate="")["why"].startswith("0 text figures")


def test_a_figure_drawn_in_two_boxes_names_both():
    """`1-276`'s Fig. 140 is two boxes lettered a and b under one caption."""
    assert _resolve(number="140")["pairs"] == ["1-276/005", "1-276/006"]


def test_a_plate_that_is_not_located_refuses_and_says_so():
    out = _resolve(kind="plate", number="XCIX")
    assert out["pairs"] == [] and "no plate" in out["why"]


def test_a_plate_figure_with_no_numbered_caption_refuses():
    """Plate V's two pictures carry one unnumbered caption, so nothing says which is
    Fig. 2, and position is a guess."""
    out = _resolve(number="2", plate="V")
    assert out["pairs"] == [] and "0 figures numbered 2" in out["why"]


def test_a_reference_carries_the_caption_under_the_picture():
    assert _resolve(number="140")["caption"] == "Fig. 140. Drum-Sticks: a, b."
    assert _resolve(number="1", plate="XXI")["caption"] == "Fig. 1. Ke´lE."


def test_a_whole_plate_takes_no_caption_from_its_leaf():
    """Plate XXI is two pictures under two captions, neither of them the plate's. Only
    the printed list sets that one."""
    assert _resolve(kind="plate", number="XXI")["caption"] == ""


def test_a_hand_numbered_figure_takes_the_caption_that_prints_its_number():
    """`2-068`, as at `CAPTIONS`: matched on zone key, 240 would get 239's caption."""
    assert _resolve(number="239")["caption"] == \
        "Fig. 239 (??/???? a). Wooden Figure."
    assert _resolve(number="240")["caption"] == \
        "Fig. 240 (??/????). Leather Ornament."


def test_a_caption_that_parses_no_number_is_still_its_hand_numbered_figures():
    """The map on `1-037` sets its number after the title, where the parser does not find
    it, so the zone's own record (`n` None) supplies the caption. Numbered 9 here
    because the tests above use the fixture's `Fig. 1`."""
    assert _resolve(number="9")["caption"] == \
        "Map, by W. Bogoras and W. Jochelson. Fig. 9."


def test_a_caption_is_absent_rather_than_a_neighbours():
    """`1-313` prints Fig. 177 twice, so no single caption is the reference's."""
    out = _resolve(number="177")
    assert out["pairs"] == ["1-313/001"] and out["caption"] == ""


def test_an_unresolved_reference_always_says_which_store_declined():
    for span in ({"kind": "plate", "number": "XCIX"},
                 {"kind": "figure", "number": "999", "plate": ""},
                 {"kind": "figure", "number": "2", "plate": "V"}):
        assert _resolve(**span)["why"]


# --- scan: a page reference, which has to prove itself ------------------------

def test_the_deictic_page_reference():
    assert _printed("See p. 15.") == ["page::15"]
    assert _printed("Compare p. 221.") == ["page::221"]
    assert _printed("añqaˊlɪt (see p. 11).") == ["page::11"]
    assert _printed("called Kiˊhi (cf. p. 30): hence") == ["page::30"]
    assert _printed("from twelve to fifteen years. See also p. 75.") == ["page::75"]


def test_a_comma_opens_the_clause_as_a_stop_does():
    """3-029's note 4."""
    assert _printed("Concerning the contradictory ideas of the Chukchee, "
                    "compare also p. 336.") == ["page::336"]
    assert _printed("by biting them in the ear, cf. p. 84.") == ["page::84"]
    assert not [x for x in figrefs.scan("Compare Nelson, Plate LXX, Fig. 12, p. 184.", CHUKCHEE)
                if x["kind"] == "page"], (
        "a name between the cue and the locator is still a citation")


def test_a_page_run_is_a_link_each():
    assert _printed("Compare pp. 33, 161.") == ["page::33", "page::161"]
    assert _printed("See pp. 13 and 311.") == ["page::13", "page::311"]


def test_what_follows_a_folio_is_a_place_on_it_not_a_second_folio():
    """`_SEP` continues a run only where a numeral follows."""
    assert _printed("See p. 141, footnote.") == ["page::141"]
    assert _printed("Compare p. 19, Footnote 2.") == ["page::19"]
    assert _printed("Compare also p. 312, Footnote 4.") == ["page::312"]


def test_a_page_locator_closing_a_citation_is_not_scanned():
    """Each names somebody else's page, and a mark would open a leaf of this book. Most
    page locators the corpus prints are of this kind."""
    for s in ("Nelson, Fig. 93, p. 271.",
              "Ibid., p. 115.",
              "Compare Nelson, Plate LXX, Fig. 12, p. 184.",
              "Boas, Baffin-Land Eskimo, Fig. 44, a, c-e, p. 34.",
              "Middendorff, IV, Part 2, p. 1105.",
              "W. H. Hooper, Ten Months among the Tents of the Tuski, p. 100."):
        assert not [x for x in figrefs.scan(s, CHUKCHEE) if x["kind"] == "page"], s


def test_a_cue_the_locator_does_not_immediately_follow_is_not_one():
    """`1-066`, where *He* is Maydell, and `1-068`, Bogoras's other book: each prints a
    bare parenthesised locator with no cue."""
    assert _printed("Maydell, I, pp. 627-680. He even asserts (p. 77) that") == []
    assert _printed("published in my “Chukchee Materials” (p. 52), a man") == []
    assert _printed("See Vol. VI, The Koryak, p. 123.") == []
    assert _printed("See Fig. 110, p. 190.") == ["figure::110"]


def test_a_page_is_never_scoped_to_a_plate():
    """The third argument is `@cRef`: a folio is an address and nothing scopes it."""
    assert figrefs.unmark("page", "15", None) == {
        "kind": "page", "number": "15", "plate": ""}
    assert figrefs.unmark("page", "15", "Plate XXI") is None


def test_page_is_a_kind_a_marked_page_can_carry():
    assert "page" in figrefs.KINDS
    assert figrefs.mark({"kind": "page", "number": "15", "plate": ""}) == (
        ' type="page" n="15"')


# --- scan: a chapter, which is scanned on the plate's terms --------------------

def test_a_chapter_reference():
    """Scanned wherever it stands: the author's name in front is what tells another
    book's, as for a plate."""
    assert _printed("See Chapter XII.") == ["chapter::XII"]
    assert _printed("They will be discussed at length, in Chapter XIII.") == [
        "chapter::XIII"]
    assert _printed("See Chapter VI, section on armor.") == ["chapter::VI"]


def test_a_chapter_is_scoped_to_the_part_named_before_it():
    """*The Koryak*, 2-017."""
    from harness.reference_patterns import Patterns, incomplete
    rows = [("chapter", "opens", r"Chapters? "), ("chapter", "number", r"([IVXLC]+)\b"),
            ("chapter", "joins", r" and ")]
    assert not incomplete((k, n) for k, n, _ in rows)
    pats = Patterns([*rows, ("chapter", "within", r"Part ([IVXLC]+), ")])
    near, far = figrefs.scan("See Chapter IV, and in Part I, Chapter V, the feasts.", pats)
    assert "part" not in near and (far["part"], far["number"]) == ("I", "V")
    assert figrefs.mark(far) == ' type="chapter" n="V" cRef="Part I"'
    assert figrefs.label(far) == "Part I, Chapter V"
    assert figrefs.unmark("chapter", "V", "Part I") == {
        "kind": "chapter", "number": "V", "plate": "", "part": "I"}
    assert figrefs.unmark("page", "5", "Part I") is None


def test_a_chapter_reference_tolerates_the_stop_the_page_sets():
    """`2-004` prints `Compare Chapter. XIII.`"""
    assert _printed("Compare Chapter. XIII.") == ["chapter::XIII"]


def test_another_author_s_chapter_is_scanned_and_the_guard_declines_it():
    """`scan` says what the page prints; `foreign_citation` says whose it is."""
    assert _printed("Compare Bogdanovitch, Chapter V.") == ["chapter::V"]
    assert foreign("Compare Bogdanovitch, ", {"Bogdanovitch"})


def test_a_chapter_named_by_its_title_is_not_matched():
    """Deliberate: `Shamanism` is one title, but `charms` would have to choose among
    several entries, so neither is linked."""
    assert _printed("See chapter on shamanism.") == []
    assert _printed("See chapter on charms.") == []


def test_the_two_kinds_can_stand_in_one_note():
    """`1-243`."""
    assert _printed("See Chapter XII; cf. also p. 101.") == [
        "chapter::XII", "page::101"]


def test_a_chapter_is_never_scoped_to_a_plate():
    assert figrefs.unmark("chapter", "XII", None) == {
        "kind": "chapter", "number": "XII", "plate": ""}
    assert figrefs.unmark("chapter", "XII", "Plate XXI") is None


# -- the second witness: the numbers the book prints ---------------------------

PLATES = frozenset({"I", "II", "XIV", "XXXV"})
FIGURES = frozenset({"1", "2", "94", "302"})


def _span(kind, number, plate=""):
    return {"kind": kind, "number": number, "plate": plate}


def test_a_plate_past_the_book_s_last_is_not_this_book_s():
    """Schrenck's Plate XXXVI and Nelson's Plate LXXXIX. The printed List of
    Illustrations stops at XXXV."""
    assert figrefs.outside_the_book(_span("plate", "XXXVI"), PLATES, FIGURES) \
        == "this book prints no Plate XXXVI"
    assert figrefs.outside_the_book(_span("plate", "LXXXIX"), PLATES, FIGURES)
    assert figrefs.outside_the_book(_span("plate", "XIV"), PLATES, FIGURES) == ""


def test_a_figure_on_a_foreign_plate_is_judged_by_the_plate():
    """`Nelson, Plate LXXXVI, Fig. 23`."""
    assert figrefs.outside_the_book(_span("figure", "23", "LXXXVI"),
                                    PLATES, FIGURES)
    assert figrefs.outside_the_book(_span("figure", "23", "XIV"),
                                    PLATES, FIGURES) == ""


def test_a_bare_figure_past_the_book_s_last():
    """Boas's Fig. 525: the author is named after the numeral, `in Boas's Central
    Eskimo`, where the prose guard does not look."""
    assert figrefs.outside_the_book(_span("figure", "525"), PLATES, FIGURES) \
        == "this book prints no Fig. 525"
    assert figrefs.outside_the_book(_span("figure", "302"), PLATES, FIGURES) == ""


def test_it_is_a_set_and_not_a_ceiling():
    assert figrefs.outside_the_book(_span("figure", "3"), PLATES, FIGURES)
    assert figrefs.outside_the_book(_span("plate", "III"), PLATES, FIGURES)


def test_knowing_nothing_is_not_an_answer():
    """With no List of Illustrations the guard declines, and `foreign_citation` stands
    alone."""
    assert figrefs.outside_the_book(_span("plate", "XXXVI"), frozenset(),
                                    FIGURES) == ""
    assert figrefs.outside_the_book(_span("figure", "525"), PLATES,
                                    frozenset()) == ""


def test_the_two_witnesses_are_independent():
    """No name precedes Boas's Fig. 525, so only the range guard answers."""
    assert foreign("compare Fig. 199, a, with Fig. ",
                                    NAMES | {"Boas"}) == ""
    assert figrefs.outside_the_book(_span("figure", "525"), PLATES, FIGURES)


def test_the_citation_s_head_is_the_name_returned():
    """`Authorities Quoted` holds Hough by name and by his short title `Lamp`, so 1-241
    qualifies twice. The answer is hover text on the page and must not depend on the
    order of a set."""
    N = {"Hough", "Lamp"}
    assert foreign(
        "Compare the illustration in Hough, Lamp, Plate 15, Fig. ", N) == "Hough"
    assert foreign(
        "Compare the illustration in Hough, Lamp, Plate 15, Fig. ",
        {"Lamp", "Hough"}) == "Hough"
    # The short title alone still answers where the name is not printed.
    assert foreign("Compare Lamp, Plate 15, Fig. ", N) == "Lamp"


def test_furniture_fails_in_time_proportionate_to_its_length():
    """Two readings per numeral would make the pattern backtrack exponentially, and it is
    asked per name per numeral on a page render."""
    import time

    for text in ("Figs. " + "123, " * 11 + "whereas ", "Abc " * 24 + "whereas ",
                 "Fig. 3 p. 5 " * 11 + "whereas "):
        began = time.perf_counter()
        assert CHUKCHEE.at("cited", "furniture").fullmatch(text) is None
        assert time.perf_counter() - began < 0.5, text


def test_a_locant_stepping_aside_loses_no_citation():
    for text in ("Fig. 22, l. c., ", "Fig. 3 p. 185, ", "Plate 15, Fig. 3 a, b, ",
                 "Plates I and II, ", "Plate 3a, ", "Fig. 3 p. Sauer, ", "pp. 12 a, ",
                 "p. 53a, "):
        assert CHUKCHEE.at("cited", "furniture").fullmatch(text), text


# --- the 1900 Materials' numbered texts and their notes -----------------------

def _texts(text: str) -> list[str]:
    """Each `№` reference as `kind:text:number`."""
    return [f"{s['kind']}:{s.get('text', '')}:{s['number']}" 
            for s in figrefs.scan(text, MATERIALS)]


def test_a_run_of_texts_is_one_link_a_numeral():
    """`и` and the dash join a run as the comma does; a repeated `№№` opens the
    next. 1-024's census of Group II."""
    assert _texts("Сюда относятся №№ 2, 3, 18—20, №№ 63—120 и №№ 153— 168.") == [
        "text::2", "text::3", "text::18", "text::20", "text::63", "text::120",
        "text::153", "text::168"]


def test_the_text_scopes_the_note_after_it():
    """Every text numbers its notes from 1, so the note is nothing without it."""
    assert _texts("ср. выше № 1 прим. 23.") == ["text::1", "commentary:1:23"]
    assert _texts("См. выше №4, прим. 12.") == ["text::4", "commentary:4:12"]


def test_a_note_after_two_texts_is_not_scoped():
    """The string does not say which text's note it is."""
    assert _texts("№№ 2, 3 прим. 5") == ["text::2", "text::3"]


def test_a_journal_issue_is_not_a_text():
    """1-024's footnote: `т. X, № 3` is volume X, number 3, of the Bulletin."""
    assert _texts("Извѣстія Императорской Академіи Наукъ, т. X, № 3, Мартъ 1899 г.") == []


def test_a_sign_with_its_line_to_itself_numbers_what_it_stands_beside():
    """1-048's certificate has its own number in the margin; a citation the
    line end divides still has words on the sign's line."""
    assert _texts("Билетъ.\n№\n37\n.\nОбъявителю") == []
    assert _texts("№\n37") == []
    assert _texts("см. въ №\n37") != []


def test_the_line_or_page_after_a_text_is_not_marked():
    """`стр.` is a line in Section I and a folio in II–III; the string cannot
    tell them apart, so only the text links."""
    assert _texts("(№ 134, стр. 342)") == ["text::134"]
    assert _texts("Сравн. № 9, стр. 17.") == ["text::9"]


def test_the_commentary_heading_is_not_a_reference():
    assert _texts("Примѣчанія къ № 1.") == []


def test_a_french_volume_s_number_is_not_a_text():
    """1-211: Radloff's paper is in `Mémoires … Tome III, №10`."""
    assert _texts("VII-e Série. Tome III, №10. Всѣ образцы фразъ") == []


def test_a_document_number_is_not_a_text():
    """1-049 transcribes a document numbered `№8712`; the texts stop at 168."""
    assert _texts("Секретарь Герасимъ Некрасовъ. №8712. М. П.") == []
