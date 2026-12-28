"""The entity store: its parser, its gate, and what a rule may link."""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from conftest import write_project

from harness import entities as E

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"


def entry(root: Path, ident: str, *, review: str = "ed",
          aliases=(), canonical: str = "",
          extra: str = "", gloss: str = "a gloss") -> Path:
    """One store file. An alias is `(form, auto)` or `(form, auto, lang)`; `auto` is a
    bool for `yes`/`no`, or the column's own string."""
    cls, slug = ident.split(":")
    rows = "\n".join(f"| {a[0]} | {a[2] if len(a) > 2 else ''} | "
                     f"{a[1] if isinstance(a[1], str) else ('yes' if a[1] else 'no')}"
                     f" | |" for a in aliases)
    p = root / "edition" / "entities" / cls / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        f"# {ident} — {canonical or slug.title()}\n\n"
        f"- by: unrecorded\n- review: {review}\n{extra}"
        f"\n## aliases\n\n| form | lang | auto | note |\n|---|---|---|---|\n"
        f"{rows}\n\n## gloss\n\n{gloss}\n", encoding="utf-8")
    return p


# ------------------------------------------------------------- the identity

def test_an_identity_is_class_and_slug():
    """The man and the book he wrote share the slug `jochelson`."""
    assert E.split_id("person:jochelson") == ("person", "jochelson")


@pytest.mark.parametrize("bad", ["jochelson", ":jochelson", "person:", "person"])
def test_a_bare_slug_is_not_an_identity(bad):
    with pytest.raises(ValueError, match="class:slug"):
        E.split_id(bad)


def test_an_unknown_class_is_refused():
    with pytest.raises(ValueError, match="unknown class"):
        E.split_id("wizard:merlin")


def test_every_class_maps_to_a_name_type_or_to_nothing():
    """`validate` compares a page's `<name @type>` with its entity's class by this map."""
    from harness.validate import NAME_TYPES
    for cls, typ in E.ENTITY_CLASSES.items():
        assert typ is None or typ in NAME_TYPES, cls


# --------------------------------------------------------------- the parser

def test_a_record_parses(tmp_path):
    entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    rec = E.load(tmp_path)["place:markova"]
    assert (rec["class"], rec["by"], rec["review"]) == ("place", "unrecorded", "ed")
    assert rec["aliases"] == [
        {"form": "Markova", "lang": "", "auto": True, "scope": "all", "word": "",
         "note": "", "by": "unrecorded", "review": "ed", "text": ""}]


def test_the_file_is_read_as_nfd(tmp_path):
    """An alias held precomposed would silently match no page."""
    p = entry(tmp_path, "person:doring", aliases=[("x", False)])
    p.write_text(p.read_text(encoding="utf-8").replace(
        "| x |", "| " + unicodedata.normalize("NFC", "Döring") + " |"),
        encoding="utf-8")
    form = E.load(tmp_path)["person:doring"]["aliases"][0]["form"]
    assert form == unicodedata.normalize("NFD", "Döring")
    assert form != unicodedata.normalize("NFC", "Döring")


def test_an_absent_store_is_empty_not_an_error(tmp_path):
    assert E.load(tmp_path) == {}


def test_there_is_no_since_field(tmp_path):
    """The card derives every page that mentions the entity; a `since:` in a file is
    inert."""
    p = entry(tmp_path, "place:markova")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "- by: ed\n- review: ed\n", "- by: ed\n- review: ed\n- since: 1-021\n"),
        encoding="utf-8")
    assert "since" not in E.load(tmp_path)["place:markova"]


def test_an_alias_needs_an_explicit_auto(tmp_path):
    """`auto` declares a form safe out of context, so there is no default."""
    p = entry(tmp_path, "place:markova")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "|---|---|---|---|\n", "|---|---|---|---|\n| Markova | | maybe | |\n"),
        encoding="utf-8")
    with pytest.raises(E.Malformed, match="auto"):
        E.load(tmp_path)


# ---------------------------------------------------- the language column

def test_the_old_section_name_is_refused_and_names_the_rename(tmp_path):
    """Read as "no aliases", such a file would silently link nothing."""
    p = entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    p.write_text(p.read_text(encoding="utf-8")
                 .replace("## aliases", "## triggers"), encoding="utf-8")
    with pytest.raises(E.Malformed, match="`## triggers` is now `## aliases`"):
        E.load(tmp_path)


def test_a_declared_language_is_carried(tmp_path):
    entry(tmp_path, "place:uelen", aliases=[("Uweˊlen", True, "ckt")])
    assert E.load(tmp_path)["place:uelen"]["aliases"][0]["lang"] == "ckt"


def test_a_blank_language_is_unstated_and_not_an_error(tmp_path):
    """Most rows are the book's own English and leave it blank."""
    entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    assert E.load(tmp_path)["place:markova"]["aliases"][0]["lang"] == ""
    assert E.check(tmp_path)["ok"]


def test_a_language_outside_the_vocabulary_is_an_error(tmp_path):
    """`rus` is a real ISO code, but a page's `xml:lang` says `ru`."""
    entry(tmp_path, "people:chukchee", aliases=[("Чукча", True, "rus")])
    with pytest.raises(E.Malformed, match="unknown language 'rus'"):
        E.load(tmp_path)


def test_apparatus_mentions_are_listed_and_an_open_item_is_not(tmp_path):
    store = {
        "place:a": {"gloss": "Fine.\n\nSee `geo verify` for it.\n\n"
                             "**Open: `geo verify` has not run.**",
                    "aliases": [{"form": "A", "note": "unattested in gt/ocr/"},
                                {"form": "B", "note": "the book's spelling"}]},
        "place:b": {"gloss": "A village the store of the fair sold to.",
                    "aliases": []},
    }
    assert E.apparatus_mentions(store) == [
        {"id": "place:a", "where": "gloss", "hit": "`geo v"},
        {"id": "place:a", "where": "A", "hit": "gt/"},
        {"id": "place:b", "where": "gloss", "hit": "the store"},
    ]


def test_untagged_aliases_are_counted_and_never_gate(tmp_path):
    """A worklist: a gate on it would be answered by deleting the alias."""
    entry(tmp_path, "place:uelen",
          aliases=[("Uelen", True), ("{=Uweˊlen}", True, "ckt"), ("{=Uˊlak}", True)])
    got = E.check(tmp_path)
    assert got["aliases_untagged"] == 2
    assert got["ok"]


# ----------------------------------------------------------------- the gate

def test_a_clean_store_checks_out(tmp_path):
    entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    assert E.check(tmp_path)["ok"]


def test_the_heading_must_agree_with_the_directory(tmp_path):
    """A moved file is an error, not a silent reclassification."""
    p = entry(tmp_path, "place:markova")
    moved = tmp_path / "edition" / "entities" / "water" / "markova.md"
    moved.parent.mkdir(parents=True, exist_ok=True)
    moved.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    p.unlink()
    assert any("directory" in e for e in E.check(tmp_path)["errors"])


def test_a_file_outside_a_class_directory_is_named(tmp_path):
    """The store's `glob("*/*.md")` cannot see it."""
    (tmp_path / "edition" / "entities").mkdir(parents=True)
    (tmp_path / "edition" / "entities" / "stray.md").write_text("# x", encoding="utf-8")
    assert any("outside a class directory" in e for e in E.check(tmp_path)["errors"])


def test_a_dangling_within_is_an_error(tmp_path):
    entry(tmp_path, "place:markova", extra="- within: place:nowhere\n")
    assert any("resolves to nothing" in e for e in E.check(tmp_path)["errors"])


def test_a_dangling_wikilink_is_an_error(tmp_path):
    entry(tmp_path, "place:markova", gloss="near [[water:nowhere]] somewhere")
    assert any("[[water:nowhere]] resolves to nothing" in e
               for e in E.check(tmp_path)["errors"])


def test_a_wikilink_in_an_alias_note_is_checked_too(tmp_path):
    entry(tmp_path, "place:markova",
          aliases=[("Markova", False)],
          extra="", gloss="x")
    p = tmp_path / "edition" / "entities" / "place" / "markova.md"
    p.write_text(p.read_text(encoding="utf-8").replace(
        "| Markova |  | no | |", "| Markova | | no | see [[person:ghost]] |"),
        encoding="utf-8")
    assert any("[[person:ghost]]" in e for e in E.check(tmp_path)["errors"])


def test_a_within_cycle_is_an_error(tmp_path):
    """A cycle would hang a walk up the tree."""
    entry(tmp_path, "place:a", extra="- within: place:b\n")
    entry(tmp_path, "place:b", extra="- within: place:a\n")
    assert any("cycle" in e for e in E.check(tmp_path)["errors"])


def test_two_entities_may_share_a_form_and_that_is_reported_not_refused(tmp_path):
    """"Eskimo" is three peoples in this book."""
    entry(tmp_path, "people:eskimo", aliases=[("Eskimo", False)])
    entry(tmp_path, "people:yupik", aliases=[("Eskimo", False)])
    rep = E.check(tmp_path)
    assert rep["ok"]
    assert rep["collisions"][0]["claimed_by"] == "people:eskimo people:yupik"


def test_two_entities_may_not_both_claim_a_form_unconditionally(tmp_path):
    """`auto: yes` says the form means this entity wherever it appears."""
    entry(tmp_path, "people:eskimo", aliases=[("Eskimo", True)])
    entry(tmp_path, "people:yupik", aliases=[("Eskimo", True)])
    rep = E.check(tmp_path)
    assert not rep["ok"]
    assert any("cannot both own a form" in e for e in rep["errors"])


def test_the_census_climbs_the_ladder_to_find_where_two_rows_meet(tmp_path):
    """`raven` and `Raven` meet at the `Raven` a sentence opens with."""
    entry(tmp_path, "taxon:corvus-corax", aliases=[("raven", True)])
    entry(tmp_path, "being:raven", aliases=[("Raven", True)])
    rep = E.check(tmp_path)
    assert not rep["ok"]
    hit, = rep["collisions"]                    # once, at `Raven` and not `RAVEN`
    assert hit["form"] == "Raven"
    assert hit["claimed_by"] == "being:raven taxon:corvus-corax"
    assert hit["rows"] == "Raven raven"
    assert any("case ladder brings them together" in e for e in rep["errors"])


def test_a_collision_counts_the_row_that_links_by_rule(tmp_path):
    """One entity holds the variant through two rows, the first in the sort `auto: no`."""
    entry(tmp_path, "being:raven", aliases=[("RAVEN", False), ("Raven", True)])
    entry(tmp_path, "taxon:corvus-corax", aliases=[("RAVEN", True)])
    rep = E.check(tmp_path)
    hit, = rep["collisions"]
    assert hit["auto"] == 2 and not rep["ok"]


def test_approving_reads_the_head_and_leaves_the_gloss_alone(tmp_path):
    root = write_project(tmp_path / "repo")
    text = ("# place:markova — Markova\n\n- by: ed\n- review:mz\n\n## aliases\n\n"
            "## gloss\n\n- by: ed\n- review: mz\nis how a draft says it.\n")
    assert E.approve_text(text, root) == text.replace(
        "- by: ed\n- review:mz\n", "- by: ed\n- review: ed\n", 1)


TWO_TEXTS = """# river:kolyma — Kolyma

- by: model:a
- review: mz

## aliases

| form | lang | auto | note |
|---|---|---|---|

## aliases: chukchi

| form | lang | auto | note | by | review |
|---|---|---|---|---|---|
| Kolyma | | yes | | | |
| Kalyma | | no | | ed | ed |

## aliases: other-book

| form | lang | auto | note |
|---|---|---|---|
| Колыма | ru | yes | |

## gloss

(unwritten)
"""


def test_a_spelling_stands_at_its_entrys_marks_unless_it_has_its_own(tmp_path):
    rows = {t["form"]: (t["by"], t["review"]) for t in E.parse(TWO_TEXTS)["aliases"]}
    assert rows == {"Kolyma": ("model:a", "mz"), "Kalyma": ("ed", "ed"),
                    "Колыма": ("model:a", "mz")}


def test_a_spelling_is_approved_only_where_its_entry_is():
    idx = E.alias_index({"river:kolyma": E.parse(TWO_TEXTS)})
    assert not idx["Kalyma"][0]["approved"]
    idx = E.alias_index({"river:kolyma": E.parse(TWO_TEXTS.replace(
        "- review: mz", "- review: ed", 1).replace("| ed | ed |", "| model:a | mz |"))})
    assert idx["Kolyma"][0]["approved"] and not idx["Kalyma"][0]["approved"]


def test_approving_from_one_book_leaves_anothers_spellings_as_they_stood(tmp_path):
    root = write_project(tmp_path / "repo")
    rec = E.parse(E.approve_text(TWO_TEXTS, root))
    assert (rec["by"], rec["review"]) == ("model:a", "ed")
    assert {t["form"]: (t["by"], t["review"]) for t in rec["aliases"]} == {
        "Kolyma": ("model:a", "ed"), "Kalyma": ("ed", "ed"), "Колыма": ("model:a", "mz")}


@pytest.mark.parametrize("head, says", [
    ("- by: Bob\n- review: ed", "who wrote it"), ("- by: ed\n- review: ratified", "who has read"),
    ("- review: ed", "who wrote it"), ("- status: ratified", "unknown field")])
def test_who_wrote_and_who_read_are_said_in_the_rulings_words(head, says):
    with pytest.raises(E.Malformed, match=says):
        E.parse(TWO_TEXTS.replace("- by: model:a\n- review: mz", head))


def test_a_models_spelling_on_an_approved_entry_says_so(tmp_path):
    p = entry(tmp_path, "place:markova", aliases=[("Markova", True)])
    _alias(tmp_path, "place:markova", "Markovo", auto="yes", by="model:a")
    assert "| Markovo | | yes | | model:a | mz |" in p.read_text(encoding="utf-8")
    idx = E.alias_index(E.load(tmp_path))
    assert {f: E.rank_of(c) for f, c in idx.items()} == {"Markova": "#mz", "Markovo": "#llm"}
    assert E.approve_text(p.read_text(encoding="utf-8"), tmp_path).count("| model:a | ed |") == 1


def test_a_cards_account_is_approved_once_and_by_its_head(tmp_path):
    """A line of the account that reads like the field is left alone, and the CLI
    refuses a card with no account before writing anything."""
    from types import SimpleNamespace

    from harness.cli._entity import run_approve

    text = ("# disambig:twin\n\n- by: ed\n- review: mz\n"
            "- members: person:twin-a person:twin-b\n\n"
            "## forms\n\n| form | lang |\n|---|---|\n| Twin | |\n\n## gloss\n\n"
            "- by: ed\n- review: mz\nis how a draft says it.\n")
    assert E.approve_text(text, tmp_path) == text.replace(
        "- by: ed\n- review: mz\n", "- by: ed\n- review: ed\n", 1)
    assert E.approve_text(E.approve_text(text, tmp_path), tmp_path) == E.approve_text(text, tmp_path)
    entry(tmp_path, "person:twin-a")
    entry(tmp_path, "person:twin-b")
    card = tmp_path / "edition" / "entities" / "disambig" / "twin.md"
    card.parent.mkdir(parents=True)
    card.write_text(text, encoding="utf-8")
    a = SimpleNamespace(root=tmp_path, commit=False, json=False, toon=False,
                        pager=False, idents=["disambig:twin"])
    assert run_approve(a) == 0 and card.read_text(encoding="utf-8") == text
    with pytest.raises(ValueError, match="no account written"):
        run_approve(SimpleNamespace(**{**vars(a), "commit": True,
                                      "idents": ["disambig:twin", "disambig:x"]}))
    assert card.read_text(encoding="utf-8") == text
    run_approve(SimpleNamespace(**{**vars(a), "commit": True,
                                  "idents": ["disambig:twin"]}))
    assert E.cards(tmp_path)["disambig:twin"]["review"] == "ed"


def test_a_collision_is_reported_once_and_not_at_every_rung(tmp_path):
    """`MURDOCH` has the same two claimants as `Murdoch`, so it is not a second one."""
    entry(tmp_path, "person:murdoch", aliases=[("Murdoch", False)])
    entry(tmp_path, "source:murdoch-1892", aliases=[("Murdoch", False)])
    assert [c["form"] for c in E.check(tmp_path)["collisions"]] == ["Murdoch"]


def test_an_entity_is_not_in_collision_with_itself_across_the_ladder(tmp_path):
    entry(tmp_path, "taxon:ursus-arctos",
          aliases=[("brown bears", True), ("Brown bears", True)])
    rep = E.check(tmp_path)
    assert rep["ok"]
    assert rep["collisions"] == []


# -------------------------------------------------------------- the matcher

def idx(*specs):
    """An alias index by hand. A claim is `(id, auto, approved)`, `auto` a bool or the
    alias column's own `once`/`yes`/`no`."""
    def claim(i, a, s):
        scope = a if isinstance(a, str) else ("all" if a else "")
        scope = {"yes": "all", "once": "first", "no": ""}.get(scope, scope)
        return {"id": i, "auto": bool(scope), "scope": scope, "approved": s}
    return {form: [claim(*c) for c in claims] for form, claims in specs}


def test_an_alias_matches_whole_words_only():
    i = idx(("Ana", [("place:ana", True, True)]))
    assert E.match("Anadyr basin", i) == []
    assert [h["form"] for h in E.match("the Ana river", i)] == ["Ana"]


def test_a_combining_mark_is_a_word_character_here():
    """To Python's `\\w` it is not, so a plain boundary would match `Do` in `Döring`."""
    i = idx(("Do", [("person:do", True, True)]))
    assert E.match("a D" + unicodedata.normalize("NFD", "ö") + "ring b", i) == []
    assert len(E.match("a Do b", i)) == 1


def test_a_footnote_marker_does_not_swallow_the_name_in_front_of_it():
    """`Ciˊṛluk⁶` on 1-051. Python's `\\w` matches a superscript digit; here it is
    always a footnote marker (`keying_spec.md` §2.10)."""
    i = idx(("Nelson", [("person:nelson", True, True)]))
    for marker in "¹²³⁴⁵⁶⁷⁸⁹⁰":
        got = E.match(f"as Nelson{marker} reports", i)
        assert [h["form"] for h in got] == ["Nelson"], marker
        # The marker is apparatus and stays outside the span.
        assert got[0]["text"] == "Nelson"
    # An ordinary digit is not a marker (§2.10) and still ends the word.
    assert E.match("as Nelson2 reports", i) == []


def test_the_longest_form_wins():
    i = idx(("Chukchee", [("people:chukchee", False, True)]),
            ("Chukchee Peninsula", [("place:cp", True, True)]))
    assert [h["form"] for h in E.match("on the Chukchee Peninsula", i)] \
        == ["Chukchee Peninsula"]


def test_a_form_broken_across_a_printed_line_still_matches():
    """As on 1-021; a generated page keeps the printed breaks."""
    i = idx(("Jesup North Pacific Expedition",
             [("event:jesup", True, True)]))
    hits = E.match("part of the Jesup North\nPacific Expedition. The", i)
    assert [h["form"] for h in hits] == ["Jesup North Pacific Expedition"]
    assert "\n" in hits[0]["text"]


def test_matching_is_case_sensitive():
    i = idx(("Boas", [("person:boas", True, True)]))
    assert E.match("the boas constrictor", i) == []


# --------------------------------------------------- what a rule may link

def test_a_form_two_entities_claim_is_never_auto_linked():
    """Whatever either file says: the rule reads the whole store, not the entry."""
    i = idx(("Eskimo", [("people:eskimo", True, True),
                        ("people:yupik", True, True)]))
    assert E.auto_forms(i) == {}


def test_a_suggest_only_form_is_never_auto_linked():
    i = idx(("Jesup", [("event:jesup", False, True)]))
    assert E.auto_forms(i) == {}


def test_an_approved_claim_stands_before_an_unapproved_one():
    i = idx(("Markova", [("place:markova", True, False), ("person:markova", "once", True)]),
            ("Anadyr", [("river:anadyr", False, True), ("place:anadyr", True, False)]),
            ("Kolyma", [("river:kolyma", True, False)]))
    assert E.auto_forms(i) == {"Markova": "person:markova", "Kolyma": "river:kolyma"}
    assert [E.rank_of(E.standing(i[f])) for f in ("Markova", "Kolyma")] == ["#mz", "#llm"]


def test_the_three_conditions_together_are_what_licenses_a_link():
    i = idx(("Markova", [("place:markova", True, True)]))
    assert E.auto_forms(i) == {"Markova": "place:markova"}


# --------------------------------------------------------- `auto: once`

def test_once_parses_as_a_licence_with_a_narrower_scope(tmp_path):
    """`auto` stays a bool, the scope a second key: callers test `claim["auto"]` for
    truth, and the string `"no"` is true."""
    entry(tmp_path, "people:chukchi", aliases=[("Chukchee", "once")])
    t = E.load(tmp_path)["people:chukchi"]["aliases"][0]
    assert t["auto"] is True and t["scope"] == "first"


def test_once_licenses_a_link_exactly_as_yes_does():
    """How many of a page's occurrences take the link is `rule_links`' business."""
    i = idx(("Chukchee", [("people:chukchi", "once", True)]))
    assert E.auto_forms(i) == {"Chukchee": "people:chukchi"}


def test_the_auto_column_offers_all_three_when_it_refuses_one(tmp_path):
    p = entry(tmp_path, "place:markova")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "|---|---|---|---|\n", "|---|---|---|---|\n| Markova | | maybe | |\n"),
        encoding="utf-8")
    with pytest.raises(E.Malformed, match="`yes`, `once` or `no`"):
        E.load(tmp_path)


def test_once_collides_with_a_second_claim_exactly_as_yes_does(tmp_path):
    """`once` narrows how many links a page gets, not which entity a form means."""
    entry(tmp_path, "people:eskimo", aliases=[("Eskimo", "once")])
    entry(tmp_path, "people:yupik", aliases=[("Eskimo", "yes")])
    errs = E.check(tmp_path)["errors"]
    assert any("rule-linked for" in e and "Eskimo" in e for e in errs)


def test_rule_links_reduces_a_once_form_to_the_pages_first_occurrence():
    i = idx(("Chukchee", [("people:chukchi", "once", True)]))
    autos = E.auto_forms(i)
    hits = E.match("The Chukchee say. A Chukchee man. The Chukchee again.", i)
    assert len(hits) == 3
    kept = E.rule_links(hits, autos)
    assert [h["start"] for h in kept] == [hits[0]["start"]]


def test_once_is_spent_per_form_and_not_per_entity():
    """`once` belongs to an alias row. 1-031 gives the people's names in five languages,
    and each takes its link."""
    i = idx(("Chukchee", [("people:chukchi", "once", True)]),
            ("Chukchee tribe", [("people:chukchi", "once", True)]))
    autos, seen = E.auto_forms(i), set()
    kept = E.rule_links(E.match("The Chukchee tribe, and a Chukchee man.", i),
                        autos, seen)
    assert sorted(h["form"] for h in kept) == ["Chukchee", "Chukchee tribe"]


def test_rule_links_passes_a_yes_form_through_whole():
    i = idx(("Chukchee", [("people:chukchi", True, True)]))
    hits = E.match("The Chukchee say. A Chukchee man.", i)
    assert len(E.rule_links(hits, E.auto_forms(i))) == 2


def test_the_once_count_is_the_callers_and_spans_the_whole_page():
    """`generate` marks up one block at a time, so the caller holds the set."""
    i = idx(("Chukchee", [("people:chukchi", "once", True)]))
    autos, seen = E.auto_forms(i), set()
    first = E.rule_links(E.match("The Chukchee say.", i), autos, seen)
    second = E.rule_links(E.match("The Chukchee again.", i), autos, seen)
    assert len(first) == 1 and second == []


# --------------------------------------------------- setting a field in place

def test_a_field_that_exists_is_replaced_where_it_stands():
    from harness.cli._entity import _set_field

    text = ("# place:x — X\n\n- by: ed\n- review: ed\n"
            "- within: place:y\n- geo: 1.0 2.0\n- link: wikidata:Q1\n\n"
            "## gloss\n\nx\n")
    got = _set_field(text, "geo", "3.0 4.0")
    assert "- geo: 3.0 4.0\n- link:" in got
    assert got.count("- geo:") == 1


def test_a_field_that_is_missing_is_inserted_where_the_scaffold_puts_it():
    from harness.cli._entity import FIELD_ORDER, _set_field

    text = ("# place:x — X\n\n- by: ed\n- review: ed\n"
            "- link: wikidata:Q1\n\n## gloss\n\nx\n")
    got = _set_field(text, "geo", "watershed:anadyr")
    fields = [line[2:].split(":")[0] for line in got.splitlines()
              if line.startswith("- ")]
    assert fields == ["by", "review", "geo", "link"]
    assert fields == sorted(fields, key=FIELD_ORDER.index)


def test_a_field_is_never_written_into_the_gloss():
    """`- foo: bar` below a `##` is prose."""
    from harness.cli._entity import _set_field

    text = ("# place:x — X\n\n- by: ed\n- review: ed\n- since: 1-021\n\n"
            "## gloss\n\n- authority: this is prose\n")
    got = _set_field(text, "authority", "k")
    head, _, gloss = got.partition("## gloss")
    assert "- authority: k" in head
    assert "- authority: this is prose" in gloss


def test_a_set_field_round_trips_through_the_parser(tmp_path):
    """`locate` re-parses before it writes, so a bad value never reaches the file."""
    from harness.cli._entity import _set_field, _set_lines

    p = entry(tmp_path, "place:x", extra="- within: place:y\n")
    base = p.read_text(encoding="utf-8")
    assert E.geo_points(E.parse(_set_field(base, "geo", "66.0 -170.0"))) \
        == [(66.0, -170.0)]

    # `_set_field` replaces a single line; a union of members needs `_set_lines`.
    got = _set_lines(base, "geo", ["watershed:anadyr", "marine:chaun-bay"])
    assert E.geo_shapes(E.parse(got)) == ["watershed:anadyr", "marine:chaun-bay"]
    assert E.geo_shapes(E.parse(_set_lines(got, "geo", ["marine:chaun-bay"]))) \
        == ["marine:chaun-bay"], "it replaces the run rather than appending"

    # A member that is neither two degrees nor a `kind:slug`.
    with pytest.raises(E.Malformed, match="three things"):
        E.parse(_set_field(base, "geo", "somewhere near the river"))


# ---------------------------------------------------------------- renaming

class _Args:
    """`run_rename`'s argument object, which the CLI builds out of click."""

    def __init__(self, root, old, new, canonical="", commit=True):
        self.root, self.old, self.new = root, old, new
        self.canonical, self.commit = canonical, commit
        self.json = self.toon = self.pager = False


def _rename(tmp_path, old, new, **kw):
    from harness.cli._entity import run_rename
    return run_rename(_Args(tmp_path, old, new, **kw))


def test_a_rename_repoints_within_and_wikilinks(tmp_path):
    """And a `geo:` member that names an entity. It is rewritten without asking its
    kind: a point is two numbers, and a shape kind may never be an entity class.

    `within:` must be geographical on both ends."""
    entry(tmp_path, "people:chukchee", aliases=[("Chukchee tribe", True)])
    entry(tmp_path, "land:chukotka-old")
    entry(tmp_path, "place:markova", extra="- within: land:chukotka-old\n",
          gloss="home of the [[people:chukchee]]")
    entry(tmp_path, "people:reindeer", extra="- geo: people:chukchee\n")
    _rename(tmp_path, "people:chukchee", "people:chukchi")

    store = E.load(tmp_path)
    assert "people:chukchi" in store and "people:chukchee" not in store
    assert not (tmp_path / "edition" / "entities" / "people" / "chukchee.md").exists()
    assert "[[people:chukchi]]" in store["place:markova"]["gloss"]
    assert E.geo_refs(store["people:reindeer"]) == ["people:chukchi"]
    assert E.check(tmp_path)["ok"]

    _rename(tmp_path, "land:chukotka-old", "land:chukotka")
    assert E.load(tmp_path)["place:markova"]["within"] == "land:chukotka"
    assert E.check(tmp_path)["ok"]


def test_a_retitled_entry_keeps_the_book_spelling_as_an_alias(tmp_path):
    """`detectors.entity_forms` reads the store as its proper-noun dictionary; without
    the alias, every printed "Chukchee" would be a transcription candidate."""
    entry(tmp_path, "people:chukchee", canonical="Chukchee",
          aliases=[("Chukchee tribe", True)])
    _rename(tmp_path, "people:chukchee", "people:chukchi", canonical="Chukchi")

    rec = E.load(tmp_path)["people:chukchi"]
    assert rec["canonical"] == "Chukchi"
    assert "Chukchee" in {t["form"] for t in rec["aliases"]}


def test_the_old_canonical_is_not_filed_twice(tmp_path):
    """`parse` refuses a form listed twice in one file."""
    entry(tmp_path, "people:chukchee", canonical="Chukchee",
          aliases=[("Chukchee", False)])
    _rename(tmp_path, "people:chukchee", "people:chukchi", canonical="Chukchi")

    forms = [t["form"] for t in E.load(tmp_path)["people:chukchi"]["aliases"]]
    assert forms.count("Chukchee") == 1


def test_a_rename_regenerates_its_pages_and_never_rewrites_one(tmp_path):
    """A page with no ground truth to rebuild from is left as it is and reported, not
    raised."""
    entry(tmp_path, "place:markova")
    p = tmp_path / "tei" / "chukchi-1-021.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('<TEI><rs ref="place:markova">M</rs></TEI>', encoding="utf-8")

    assert _rename(tmp_path, "place:markova", "place:markovo") == 0
    assert not (tmp_path / "edition" / "entities" / "place" / "markova.md").exists()
    assert (tmp_path / "edition" / "entities" / "place" / "markovo.md").exists()
    # No `gt/ocr/` here to rebuild it from.
    assert p.read_text(encoding="utf-8") == '<TEI><rs ref="place:markova">M</rs></TEI>'



def test_a_rename_may_not_cross_a_name_type(tmp_path):
    """`place:` → `water:` is toponym to hydronym: the ref would contradict the
    `@type` beside it on the page."""
    entry(tmp_path, "place:markova")
    with pytest.raises(ValueError, match="changes the class"):
        _rename(tmp_path, "place:markova", "water:markova")


def test_a_rename_within_one_name_type_moves_the_class(tmp_path):
    """`place:` and `land:` are both `toponym`; point or region is the store's to say,
    and no page asserts it."""
    entry(tmp_path, "place:kamchatka")
    entry(tmp_path, "place:golyghina", extra="- within: place:kamchatka\n")
    (tmp_path / "tei").mkdir()
    (tmp_path / "tei" / "chukchi-1-021.xml").write_text(
        '<TEI><name type="toponym" ref="place:kamchatka">K</name></TEI>',
        encoding="utf-8")

    assert _rename(tmp_path, "place:kamchatka", "land:kamchatka") == 0
    store = E.load(tmp_path)
    assert "land:kamchatka" in store and "place:kamchatka" not in store
    assert store["place:golyghina"]["within"] == "land:kamchatka"
    assert E.check(tmp_path)["ok"]


def test_a_rename_between_two_typeless_classes_is_still_refused(tmp_path):
    """Neither class has a `@type`, and `None == None` is not "the type does not move"."""
    entry(tmp_path, "taxon:rangifer")
    with pytest.raises(ValueError, match="changes the class"):
        _rename(tmp_path, "taxon:rangifer", "source:rangifer")


def test_a_rename_onto_an_existing_id_is_refused(tmp_path):
    entry(tmp_path, "place:markova")
    entry(tmp_path, "place:anadyr")
    with pytest.raises(ValueError, match="already exists"):
        _rename(tmp_path, "place:markova", "place:anadyr")


def test_a_reported_rename_writes_nothing(tmp_path):
    entry(tmp_path, "place:markova", gloss="x")
    entry(tmp_path, "place:other", gloss="near [[place:markova]]")
    _rename(tmp_path, "place:markova", "place:markovo", commit=False)

    assert (tmp_path / "edition" / "entities" / "place" / "markova.md").exists()
    assert "[[place:markova]]" in E.load(tmp_path)["place:other"]["gloss"]


# ------------------------------------------------------------ the live store

def test_the_committed_store_checks_out():
    assert E.check(PROJECT)["ok"]


# ------------------------------------------------------------- adding an alias

class _AliasArgs:
    def __init__(self, root, ident, form, lang="", auto="no", note="",
                 commit=True, shared=True, by="ed"):
        self.root, self.ident, self.form, self.by = root, ident, form, by
        self.lang, self.auto, self.note, self.commit = lang, auto, note, commit
        self.shared = shared
        self.json = self.toon = self.pager = False


def _alias(tmp_path, ident, form, **kw):
    from harness.cli._entity import run_alias
    return run_alias(_AliasArgs(tmp_path, ident, form, **kw))


def test_an_alias_is_normalized_to_nfd_on_the_way_in(tmp_path):
    entry(tmp_path, "place:x", aliases=[("X", False)])
    _alias(tmp_path, "place:x", "Йош")      # composed Й
    forms = [t["form"] for t in E.load(tmp_path)["place:x"]["aliases"]]
    assert "Йош" in forms             # decomposed
    assert "Йош" not in forms


def test_an_unresolvable_handle_refuses_and_writes_nothing(tmp_path):
    p = entry(tmp_path, "place:x", aliases=[("X", False)])
    before = p.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="names no word"):
        _alias(tmp_path, "place:x", "{no-such-key}")
    assert p.read_text(encoding="utf-8") == before


def test_a_duplicate_form_is_refused_before_it_breaks_the_file(tmp_path):
    entry(tmp_path, "place:x", aliases=[("Markova", True)])
    with pytest.raises(ValueError, match="already lists"):
        _alias(tmp_path, "place:x", "Markova")


def test_the_language_is_checked_and_blank_is_legal(tmp_path):
    entry(tmp_path, "place:x", aliases=[("X", False)])
    with pytest.raises(ValueError, match="alias vocabulary"):
        _alias(tmp_path, "place:x", "Y", lang="klingon")
    _alias(tmp_path, "place:x", "Y")
    row = [t for t in E.load(tmp_path)["place:x"]["aliases"] if t["form"] == "Y"]
    assert row and row[0]["lang"] == "" and row[0]["auto"] is False


def test_auto_has_no_default_and_the_flag_is_the_declaration(tmp_path):
    """Without the flag the verb writes `no` rather than leaving the cell empty."""
    entry(tmp_path, "place:x", aliases=[("X", False)])
    _alias(tmp_path, "place:x", "Loud", auto="yes")
    _alias(tmp_path, "place:x", "Sometimes", auto="once")
    _alias(tmp_path, "place:x", "Quiet")
    got = {t["form"]: (t["auto"], t["scope"])
           for t in E.load(tmp_path)["place:x"]["aliases"]}
    assert got["Loud"] == (True, "all")
    assert got["Sometimes"] == (True, "first")
    assert got["Quiet"] == (False, "")


def test_a_reported_alias_writes_nothing(tmp_path):
    p = entry(tmp_path, "place:x", aliases=[("X", False)])
    before = p.read_text(encoding="utf-8")
    _alias(tmp_path, "place:x", "Y", commit=False)
    assert p.read_text(encoding="utf-8") == before


class _NewArgs:
    def __init__(self, root, ident, canonical):
        self.root, self.ident, self.canonical = root, ident, canonical
        self.aliases, self.lang = (), ""
        self.within = self.part_of = self.authority = ""
        self.geos = ()
        self.commit, self.by = True, "ed"
        self.json = self.toon = self.pager = False


def _scaffold(tmp_path, ident, canonical="X"):
    from harness.cli._entity import run_new
    run_new(_NewArgs(tmp_path, ident, canonical))
    cls, slug = ident.split(":")
    return tmp_path / "edition" / "entities" / cls / f"{slug}.md"


def test_a_scaffold_with_no_alias_has_a_header_only_table(tmp_path):
    """And the first alias lands directly under the header."""
    p = _scaffold(tmp_path, "place:x")
    assert "|---|---|---|---|\n\n## gloss" in p.read_text(encoding="utf-8")
    assert E.load(tmp_path)["place:x"]["aliases"] == []
    _alias(tmp_path, "place:x", "Markova")
    assert "|---|---|---|---|\n| Markova | | no | |\n" in p.read_text(encoding="utf-8")
    assert [t["form"] for t in E.load(tmp_path)["place:x"]["aliases"]] == ["Markova"]


@pytest.mark.parametrize("row", ["| | | no | |", "| | | no | the form is lost |",
                                 "| | ckt | yes | |"])
def test_a_row_with_no_form_is_refused(tmp_path, row):
    p = entry(tmp_path, "place:x")
    text = p.read_text(encoding="utf-8").replace(
        "|---|---|---|---|\n", f"|---|---|---|---|\n{row}\n")
    p.write_text(text, encoding="utf-8")
    with pytest.raises(E.Malformed, match="empty form"):
        E.load(tmp_path)


# --------------------------------------------------- the printed sigla

class _SiglaArgs:
    def __init__(self, root, commit=True):
        self.root, self.commit = root, commit
        self.json = self.toon = self.pager = False


def _authorities(root: Path, *works) -> None:
    """`edition/authorities.json` with just the `cited_as` this verb reads."""
    import json
    p = root / "edition"
    p.mkdir(parents=True, exist_ok=True)
    (p / "authorities.json").write_text(json.dumps({"authorities": [
        {"key": k, "cited_as": [{"name": n, "volume": v, "short_title": t}
                                for n, v, t in cited]}
        for k, cited in works]}), encoding="utf-8")


def _sigla(tmp_path, **kw):
    from harness.cli._entity import run_sigla
    return run_sigla(_SiglaArgs(tmp_path, **kw))


def test_a_volume_yields_both_spellings_and_the_name_joins_them(tmp_path):
    """The book cites both `Maydell I, p. 331.` and `Maydell, I, pp. 627-680.`; the
    name is what `[Cited, MAYDELL, I, II.]` prints."""
    _authorities(tmp_path, ("maydell1893", [("Maydell", "I", None),
                                            ("Maydell", "II", None)]))
    p = entry(tmp_path, "source:maydell-1893", canonical="Maydell 1893",
              aliases=[("Maydell", False)], extra="- authority: maydell1893\n")
    _sigla(tmp_path)
    rec = E.load(tmp_path)["source:maydell-1893"]
    assert rec["canonical"] == "Maydell, I, II"
    assert {t["form"] for t in rec["aliases"]} == {
        "Maydell", "Maydell, I", "Maydell I", "Maydell, II", "Maydell II"}
    assert p.read_text(encoding="utf-8").startswith(
        "# source:maydell-1893 — Maydell, I, II\n")


def test_an_uncontested_bare_surname_is_raised_and_never_renames(tmp_path):
    """No `person:` claims "Nelson", so the work's own row is raised to `yes`. The
    heading stays: a bare surname does not say which work."""
    _authorities(tmp_path, ("nelson1899", [("Nelson", None, None)]))
    p = entry(tmp_path, "source:nelson-1899", canonical="Nelson 1899",
              aliases=[("Nelson", False)], extra="- authority: nelson1899\n")
    _sigla(tmp_path)
    rec = E.load(tmp_path)["source:nelson-1899"]
    assert rec["canonical"] == "Nelson 1899"
    assert [(t["form"], t["auto"]) for t in rec["aliases"]] == [("Nelson", True)]
    assert p.read_text(encoding="utf-8").startswith(
        "# source:nelson-1899 — Nelson 1899\n")


def test_a_contested_bare_surname_stays_no(tmp_path):
    """`Wrangell` is a man the book narrates and a book it cites; telling them apart is
    `citations.py`'s job, by the locator."""
    _authorities(tmp_path, ("wrangell1840", [("Wrangell", None, None)]))
    p = entry(tmp_path, "source:wrangell-1840", canonical="Wrangell 1840",
              aliases=[("Wrangell", False)], extra="- authority: wrangell1840\n")
    entry(tmp_path, "person:wrangell", aliases=[("Wrangell", False)])
    before = p.read_text(encoding="utf-8")
    _sigla(tmp_path)
    assert p.read_text(encoding="utf-8") == before


def test_a_noted_surname_row_is_a_ruling_and_stands(tmp_path):
    _authorities(tmp_path, ("nelson1899", [("Nelson", None, None)]))
    p = entry(tmp_path, "source:nelson-1899", canonical="Nelson 1899",
              extra="- authority: nelson1899\n")
    text = p.read_text(encoding="utf-8").replace(
        "|---|---|---|---|\n", "|---|---|---|---|\n| Nelson | | no | too common |\n")
    p.write_text(text, encoding="utf-8")
    _sigla(tmp_path)
    assert E.load(tmp_path)["source:nelson-1899"]["aliases"][0]["auto"] is False


def test_a_short_title_siglum_is_one_row_and_not_two(tmp_path):
    """Unlike a volume, a short title is always printed with its comma."""
    _authorities(tmp_path, ("boas1888", [("Boas", None, "Central Eskimo")]))
    entry(tmp_path, "source:boas-1888", canonical="Boas 1888",
          aliases=[("Boas", False)], extra="- authority: boas1888\n")
    _sigla(tmp_path)
    rec = E.load(tmp_path)["source:boas-1888"]
    assert rec["canonical"] == "Boas, Central Eskimo"
    assert {t["form"] for t in rec["aliases"]} == {"Boas", "Boas, Central Eskimo"}


def test_a_form_another_entry_claims_is_written_auto_no(tmp_path):
    _authorities(tmp_path, ("dall1870", [("Dall", "I", None)]))
    entry(tmp_path, "source:dall-1870", canonical="Dall 1870",
          extra="- authority: dall1870\n")
    entry(tmp_path, "person:dall", canonical="William Dall",
          aliases=[("Dall, I", False)])
    _sigla(tmp_path)
    rows = {t["form"]: t["auto"]
            for t in E.load(tmp_path)["source:dall-1870"]["aliases"]}
    assert rows["Dall, I"] is False and rows["Dall I"] is True


def test_two_entries_with_one_siglum_do_not_both_claim_it_unconditionally(tmp_path):
    """`alias_index` is a snapshot taken before the first write, so it cannot tell the
    second entry of the first one's claim."""
    _authorities(tmp_path, ("a1", [("Krause", "I", None)]),
                 ("a2", [("Krause", "I", None)]))
    entry(tmp_path, "source:krause-1881", canonical="Krause 1881",
          extra="- authority: a1\n")
    entry(tmp_path, "source:krause-1882", canonical="Krause 1882",
          extra="- authority: a2\n")
    _sigla(tmp_path)
    store = E.load(tmp_path)
    autos = [t["auto"] for i in ("source:krause-1881", "source:krause-1882")
             for t in store[i]["aliases"] if t["form"] == "Krause, I"]
    assert autos.count(True) == 1, autos


def test_a_reported_run_writes_nothing(tmp_path):
    _authorities(tmp_path, ("boas1888", [("Boas", None, "Central Eskimo")]))
    p = entry(tmp_path, "source:boas-1888", canonical="Boas 1888",
              extra="- authority: boas1888\n")
    before = p.read_text(encoding="utf-8")
    _sigla(tmp_path, commit=False)
    assert p.read_text(encoding="utf-8") == before


def _claims(*ids, word=""):
    return [{"id": i, "approved": True, "word": word} for i in ids]


def test_two_spellings_on_one_address_clash_until_declared_one_word():
    """`Aiˊwanat` and `Aiwaˊnat` (the stress set two ways) share an address. Listed on a
    card file as forms of one word, they do not clash."""
    def nfd(s):
        return unicodedata.normalize("NFD", s)
    idx = {nfd("Aiˊwanat"): _claims("people:a", "people:b"),
           nfd("Aiwaˊnat"): _claims("people:a", "people:b")}
    (card,) = E.disambiguations(idx).values()
    assert card["id"] == "disambig:aiwanat" and card["clash"]
    idx = {f: _claims("people:a", "people:b", word="aiwan") for f in idx}
    (card,) = E.disambiguations(idx).values()
    assert card["id"] == "disambig:aiwan" and not card["clash"]


def test_one_word_in_two_notations_is_one_card_listing_every_claimant():
    """`taˊn˙ñɪt` and the Materials' `таньги` are one word (the editor's ruling)."""
    tannit = unicodedata.normalize("NFD", "taˊn˙ñɪt")
    idx = {tannit: _claims("people:koryak", "people:americans", word="tannit"),
           "таньги": _claims("people:koryak", "people:chuvans", word="tannit")}
    (card,) = E.disambiguations(idx).values()
    assert card["id"] == "disambig:tannit" and not card["clash"]
    assert card["ids"] == ["people:americans", "people:chuvans", "people:koryak"]
    assert E.disambig_id("таньги", idx["таньги"]) == "disambig:tannit"
    assert E.disambig_id("Eskimo", _claims("people:a", "people:b")) == "disambig:eskimo"


def _card(root: Path, slug: str, text: str) -> Path:
    p = root / "edition" / "entities" / "disambig" / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _word(root: Path, slug: str, members: str, forms, *, review="ed",
          title: str = "", gloss: str = "x") -> Path:
    """A card file: its members, its `(form, lang)` rows, its account."""
    rows = "".join(f"| {f} | {lang} |\n" for f, lang in forms)
    return _card(root, slug, f"# disambig:{slug}\n\n- by: unrecorded\n- review: {review}\n"
                 f"{f'- title: {title}' + chr(10) if title else ''}"
                 f"- members: {members}\n\n## forms\n\n| form | lang |\n"
                 f"|---|---|\n{rows}\n## gloss\n\n{gloss}\n")


def test_a_card_lends_its_forms_to_each_of_its_members(tmp_path):
    """A word's forms are written once, on its card, and each member claims each of
    them. Members keep the card's order."""
    entry(tmp_path, "people:koryak")
    entry(tmp_path, "people:chuvans")
    _word(tmp_path, "tannit", "people:koryak people:chuvans",
          [("Tannit", "ckt"), ("таньги", "ru")])
    store = E.load(tmp_path)
    lent = [t for t in store["people:chuvans"]["aliases"] if t["word"]]
    assert [(t["form"], t["lang"], t["auto"], t["word"]) for t in lent] == [
        ("Tannit", "ckt", False, "tannit"), ("таньги", "ru", False, "tannit")]
    idx = E.alias_index(store)
    assert sorted(c["id"] for c in idx["таньги"]) == ["people:chuvans", "people:koryak"]
    (card,) = E.disambiguations(idx).values()
    assert card["id"] == "disambig:tannit" and card["approved"]
    assert E.card_members(E.cards(tmp_path)["disambig:tannit"], card["ids"]) == [
        "people:koryak", "people:chuvans"]
    assert not E.check(tmp_path)["errors"]


def test_a_card_claim_stands_at_the_cards_approval(tmp_path):
    """Whatever its members' own: the member list is what the editor read."""
    entry(tmp_path, "people:koryak")
    entry(tmp_path, "people:americans", review="mz")
    _word(tmp_path, "tannit", "people:koryak people:americans", [("Tannit", "ckt")])
    idx = E.alias_index(E.load(tmp_path))
    assert {c["approved"] for c in idx["Tannit"]} == {True}
    _word(tmp_path, "tannit", "people:koryak people:americans", [("Tannit", "ckt")],
          review="mz")
    idx = E.alias_index(E.load(tmp_path))
    assert {c["approved"] for c in idx["Tannit"]} == {False}


def test_a_card_form_is_written_once(tmp_path):
    """Not again on a member's own table, on a non-member's in another case, or on a
    second card."""
    entry(tmp_path, "people:koryak", aliases=[("таньги", False, "ru")])
    entry(tmp_path, "people:chuvans")
    entry(tmp_path, "people:yukaghir", aliases=[("tannit", False)])
    _word(tmp_path, "tannit", "people:koryak people:chuvans",
          [("Tannit", "ckt"), ("таньги", "ru")])
    _word(tmp_path, "tang", "people:koryak people:chuvans", [("Tannit", "ckt")])
    errors = E.check(tmp_path)["errors"]
    assert any("alias 'таньги' is a form of disambig:tannit" in e for e in errors), errors
    assert any("alias 'tannit' meets disambig:" in e for e in errors), errors
    assert any("'Tannit' is also a form of" in e for e in errors), errors


def test_a_card_file_is_held_to_its_own_shape(tmp_path):
    entry(tmp_path, "people:koryak")
    _word(tmp_path, "tannit", "people:koryak people:nobody", [("Tannit", "ckt")],
          gloss="[[people:nobody]]")
    errors = E.check(tmp_path)["errors"]
    assert any("names people:nobody, which the store does not hold" in e
               for e in errors), errors
    assert any("[[people:nobody]] resolves to nothing" in e for e in errors)
    for text, said in [
        ("- by: ed\n- review: mz\n- members: people:koryak\n\n## forms\n\n"
         "| form | lang |\n|---|---|\n| Tannit | |\n", "names 1 entry"),
        ("- by: ed\n- review: mz\n- members: people:a people:b\n\n## gloss\n\nx\n",
         "lists none"),
        ("- by: ed\n- review: mz\n- title: Tang\n- members: people:a people:b\n\n"
         "## forms\n\n| form | lang |\n|---|---|\n| Tannit | |\n", "none of the card's"),
        ("- by: ed\n- review: mz\n- members: people:a people:b\n\n## aliases\n\nx\n",
         "a card's sections are"),
        ("- by: ed\n- review: mz\n- members: people:a people:b\n\n## forms\n\n"
         "| form | lang |\n|---|---|\n| Tannit | rus |\n", "unknown language"),
    ]:
        with pytest.raises(E.Malformed, match=said):
            E.parse_card(f"# disambig:tannit\n\n{text}")
