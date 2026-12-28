"""A question about how the whole book is zoned is asked once, and one answer settles every
place it came up (`zone_questions`)."""
from __future__ import annotations

import json
import os
import shutil
import time

import pytest
from test_zones_accept import LREF, A, lined, said_of  # noqa: F401

from harness import dispatch, zone_questions, zones
from harness import readings as R
from harness import zones_accept as P
from harness import zones_review as Z
from harness.cli import main
from harness.paths import verdict_path

OTHER = "1-052"
#: The last line is a band of its own, and the question is what it is.
CUT = {"op": "split", "line": 2, "label": "MainZone-P"}
ASK = {"name": "told-by", "lines": [2], "ask": "What is a line that says who told it?"}
RULE = "**A line that says who told it** is `MainZone-Other`."


@pytest.fixture
def two(lined):  # noqa: F811
    """The page and another like it."""
    from harness.figures import set_none
    for store in ("scans", "mz/zones", "mz/ocr"):
        for p in (lined / store).glob(f"chukchi-{LREF}.*"):
            shutil.copy(p, p.with_name(p.name.replace(LREF, OTHER)))
    set_none(OTHER, lined, R.LLM_FIGS)
    return lined


def ask(root, ref, *questions, edits=(CUT,)):
    said_of(root, *edits, ref=ref)
    p = verdict_path(ref, root)
    p.write_text(json.dumps(json.loads(p.read_text()) | {"questions": list(questions)}))
    return Z.issues(ref, root)


def wrong(rec):
    return " | ".join(e["detail"] for e in rec["errors"])


def labels(root, ref, store=R.LLM_ZONES):
    return [z["label"] for z in zones.read_zones(ref, root, store=store)]


def test_a_question_says_what_it_asks_until_it_is_known(two):
    bare = {"name": "told-by", "lines": [2]}
    assert "nobody has asked" in wrong(ask(two, LREF, bare))
    assert ask(two, LREF, ASK)["errors"] == []
    assert ask(two, OTHER, bare)["errors"] == []
    assert "joined by hyphens" in wrong(ask(two, OTHER, {**ASK, "name": "Told by"}))
    assert "on this page" in wrong(ask(two, OTHER, {**ASK, "lines": [9]}))
    assert "its fields are" in wrong(ask(two, OTHER, {**ASK, "why": "w"}))


def test_it_is_listed_once_and_holds_nothing(two, capsys):
    ask(two, LREF, ASK)
    ask(two, OTHER, {"name": "told-by", "lines": [2]})
    for ref in (LREF, OTHER):
        P.accept(ref, two, A, commit=True)
    assert zone_questions.listed(two) == [
        {"name": "told-by", "ask": ASK["ask"], "pages": 2, "zoned": "MainZone-P 2",
         "refs": f"{OTHER} {LREF}"}]
    assert main(["zones", "doubts", "--all", "--root", str(two)]) == 0
    assert capsys.readouterr().out.count("told-by") == 1


def test_one_answer_settles_every_place_but_the_editors_own(two):
    ask(two, LREF, ASK)
    ask(two, OTHER, {"name": "told-by", "lines": [2]})
    for ref in (LREF, OTHER):
        P.accept(ref, two, A, commit=True)
    P.answer(OTHER, two, zone=2, commit=True)                   # right as it stands
    got = zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE)
    assert [(p["ref"], p["becomes"], p["left_alone"]) for p in got["places"]] == [
        (OTHER, "", "you answered for it"), (LREF, "MainZone-Other", "")]
    assert labels(two, LREF) == ["MainZone-P", "MainZone-P"]    # a report writes nothing
    assert not (two / "config/zoning.md").exists()
    zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE, commit=True)
    assert labels(two, LREF) == ["MainZone-P", "MainZone-Other"]
    assert labels(two, OTHER) == ["MainZone-P", "MainZone-P"]
    assert P.accepted(LREF, two) and zone_questions.listed(two) == []
    assert RULE in (two / "config/zoning.md").read_text()
    assert [z["by"] for z in P.items(LREF, two)] == ["agent", "editor"]


def test_a_page_reviewed_after_the_answer_takes_it_too(two):
    ask(two, LREF, ASK)
    zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE, commit=True)
    assert ask(two, OTHER, {"name": "told-by", "lines": [2]})["zones"][1]["label"] == (
        "MainZone-Other")


def test_lines_with_no_zone_of_their_own_are_given_one(two):
    rec = ask(two, LREF, ASK, edits=())
    assert [z["label"] for z in rec["zones"]] == ["MainZone-P"]
    zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE, commit=True)
    rec = Z.issues(LREF, two)
    assert rec["errors"] == [] and rec["open"] == []
    assert [z["label"] for z in rec["zones"]] == ["MainZone-P", "MainZone-Other"]


def test_it_may_be_part_of_what_stands_above_it(two):
    ask(two, LREF, ASK)
    zone_questions.settle("told-by", two, above=True, rule="**It runs on.**", commit=True)
    assert [z["label"] for z in Z.issues(LREF, two)["zones"]] == ["MainZone-P"]


def test_two_that_crossed_are_joined_and_answered_as_one(two):
    ask(two, LREF, ASK)
    ask(two, OTHER, {**ASK, "name": "attribution", "ask": "And who recorded it?"})
    assert len(zone_questions.listed(two)) == 2
    with pytest.raises(ValueError, match="whose word"):
        zone_questions.join("attribution", "told-by", two, commit=True)
    zone_questions.join("attribution", "told-by", two, A, commit=True)
    assert [(q["name"], q["ask"], q["pages"]) for q in zone_questions.listed(two)] == [
        ("told-by", ASK["ask"], 2)]
    zone_questions.settle("attribution", two, "MainZone-Other", rule=RULE, commit=True)
    for ref in (LREF, OTHER):
        assert Z.issues(ref, two)["zones"][1]["label"] == "MainZone-Other"


def test_the_rule_is_one_bullet_and_an_answer_changed_changes_it(two):
    own = two / "config/zoning.md"
    own.write_text("# Zoning\n\n- **An older one.**\n")
    ask(two, LREF, ASK)
    zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE, commit=True)
    zone_questions.settle("told-by", two, "MainZone-P", rule="**It opens one.**", commit=True)
    doc = own.read_text()
    assert doc.startswith("# Zoning\n\n- **An older one.**\n\n## Settled in review\n\n- **It ")
    assert RULE not in doc and doc.count("(the editor, ") == 1
    ask(two, OTHER, {**ASK, "name": "verse"})
    zone_questions.settle("verse", two, "MainZone-Quote", rule="**Verse.**", commit=True)
    assert own.read_text().count("## Settled in review") == 1
    assert own.read_text().count("(the editor, ") == 2


@pytest.mark.parametrize("kw, why", [
    ({"label": "MainZone-Other"}, "--rule"), ({"rule": RULE}, "say what it is"),
    ({"label": "Verse", "rule": RULE}, "is not one of"),
])
def test_half_an_answer_is_refused(two, kw, why):
    ask(two, LREF, ASK)
    with pytest.raises(ValueError, match=why):
        zone_questions.settle("told-by", two, **kw)
    with pytest.raises(ValueError, match="the open ones are told-by"):
        zone_questions.settle("verse", two, "MainZone-P", rule=RULE)


def test_a_reviewer_is_told_what_is_open_and_what_was_settled_since(two):
    dispatch.queue_refs([OTHER], two, track=dispatch.ZONING)
    os.utime(dispatch.queue_path(two, dispatch.ZONING), (time.time() - 60,) * 2)
    assert "Asked of the editor" not in dispatch.zoning_build(OTHER, two)["page_block"]
    ask(two, LREF, ASK)
    told = dispatch.zoning_build(OTHER, two)["page_block"]
    assert "- `told-by` (1 pages): What is a line that says who told it?" in told
    zone_questions.settle("told-by", two, "MainZone-Other", rule=RULE, commit=True)
    told = dispatch.zoning_build(OTHER, two)["page_block"]
    assert "settled these since" in told and RULE in told and "`told-by`" not in told
    # The next batch is sent it with the conventions, and need not be told again.
    os.utime(dispatch.queue_path(two, dispatch.ZONING), (time.time() + 60,) * 2)
    assert "settled these" not in dispatch.zoning_build(OTHER, two)["page_block"]
    assert RULE in dispatch.zoning_prompt(two)


def test_settle_shows_the_wording_before_it_writes_it(two, capsys):
    ask(two, LREF, ASK)
    argv = ["zones", "settle", "told-by", "--label", "MainZone-Other", "--rule", RULE,
            "--root", str(two)]
    assert main(argv) == 0
    said = capsys.readouterr().out
    assert "who told it" in said and LREF in said and not zone_questions.answers(two)
    assert main([*argv, "--commit"]) == 0 and zone_questions.answers(two)
    assert main(["zones", "settle", "told-by", "--same-as", "verse", "--root", str(two)]) == 2
