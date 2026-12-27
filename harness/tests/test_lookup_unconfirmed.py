"""What a reader may look up on a page nobody has confirmed: a book read by models alone would
else teach its readers nothing. Each sighting says which kind it is."""
from __future__ import annotations

import json

import pytest

from harness.dispatch import QUEUE
from harness.lookup import expand, index, nearby, search
from harness.proposal_check import check
from harness.tests.test_lookup import _store, nfd
from harness.tests.test_proposal_marks import _proposal

WORD, KEY = nfd("Tuˊrkɪñ"), "Tu'rki_n~"


@pytest.fixture
def root(tmp_path):
    """1-051 is confirmed (`Nuˊnlig̣ren`); 1-052 is read and waiting."""
    root = _store(tmp_path, "1-051")
    _proposal(root, "1-052", [f"at {WORD}, near", "Nuˊnlig̣ren."])
    return root


def queued(root, *refs):
    (root / QUEUE).parent.mkdir(parents=True, exist_ok=True)
    (root / QUEUE).write_text("".join(f"{r}\n" for r in refs), encoding="utf-8")


def row(root, q):
    got = search([q], root, idx=index(root, over="read"))["matches"]
    return next((r for r in got if r["form"] in (WORD, nfd("Nuˊnlig̣ren"))), None)


def test_an_unconfirmed_page_is_found_and_says_so(root):
    r = row(root, "turkin")
    assert (r["count"], r["confirmed"], r["key"]) == (1, 0, KEY)
    r = row(root, "nunligren")
    assert r["count"] == r["confirmed"] + 1 > 1


def test_what_else_reads_the_index_sees_confirmed_pages_alone(root):
    assert KEY not in index(root)["by_key"]


def test_the_batch_being_read_stays_out(root):
    """Two readers of one batch who make up the same word do not corroborate each other."""
    queued(root, "1-052", "1-053")
    assert row(root, "turkin") is None
    assert KEY in index(root, over="all")["by_key"]
    queued(root, "1-053")
    assert row(root, "turkin")


def test_a_key_seen_only_unconfirmed_can_be_written(root):
    assert expand(f"{{{KEY}}}", root) == (WORD, [])


def test_an_unconfirmed_spelling_does_not_contest_a_confirmed_one(root):
    """`Nuˊnligren`, its dot lost, must neither take the key from the confirmed form nor
    be offered one."""
    _proposal(root, "1-052", [nfd("Nuˊnligren")])
    got = {r["form"]: r for r in search(["nunligren"], root,
                                        idx=index(root, over="read"))["matches"]}
    assert got[nfd("Nuˊnlig̣ren")]["key"] == "Nu'nlig.ren"
    bad = got[nfd("Nuˊnligren")]
    assert bad["key"] == "" and "unconfirmed" in bad["why"]
    assert expand("{Nu'nligren}", root)[1]


def test_a_word_the_reader_listed_counts_though_nothing_marks_it(root):
    p = root / "review/1-052/proposal.json"
    p.write_text(json.dumps({"lines": {"0": {"text": "the ramkin said", "native": "ramkin"}}}))
    idx = index(root, over="read")
    assert "ramkin" in idx["by_key"] and "said" not in idx["by_key"]


def test_the_pages_before_are_offered_with_what_they_are_worth(root):
    rows = {r["form"]: r for r in nearby("1-054", root, span=5, most=999)}
    assert rows[WORD]["confirmed"] == 0 and rows[nfd("Nuˊnlig̣ren")]["confirmed"] >= 1


def test_check_sets_a_new_word_beside_an_unconfirmed_one(root):
    p = root / "review/1-060/proposal.json"
    _proposal(root, "1-060", [nfd("Turkɪñ came")])
    near = [i for i in check(p, "1-060", root) if "close to" in i["issue"]]
    assert near and WORD in near[0]["detail"] and "unconfirmed" in near[0]["detail"]
