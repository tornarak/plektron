"""The English by hand (`harness translation edit`): a save is the editor's, of one block and
no other, and what a block still wants is shown on it."""
from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from harness import english as E
from harness.tests.test_english import (  # noqa: F401
    BY,
    FORM,
    REF,
    done,
    srcs,
    stored,
    who,
    workspace,
)
from harness.web import Sessions, create_app, load_editors

AT = f"http://127.0.0.1:{load_editors()['english'].port}"


@pytest.fixture
def screen(done):  # noqa: F811
    return TestClient(create_app(done, Sessions(root=done, by_editor={"english": {
        "refs": [REF]}}), editor="english"), base_url=AT, headers={"X-Requested-With": "fetch"})


def save(screen, src, **over):
    return screen.post("/english/save", json={"ref": REF, "src": src} | over).json()


def test_a_page_shows_each_block_with_its_source_and_its_english(screen, done):  # noqa: F811
    assert 'data-show="unedited"' in screen.get("/english/blocks").text
    got = screen.get("/english/counts").json()
    assert got["all"] == len(srcs(done)) and got["kinds"]["unedited"] == len(srcs(done))
    cards = screen.get("/english/cards").text
    assert cards.count("data-src=") == got["all"] and stored(done)[srcs(done)[0]]["en"] in cards
    assert f'data-ins="{FORM}"' in cards
    assert "data-src=" not in screen.get("/english/cards", params={"kind": "doubt"}).text


def test_a_form_is_offered_without_the_case_ending_the_english_drops(workspace):  # noqa: F811
    from harness import translation
    from harness.tests.test_translation import PAGE, text
    from harness.web.translation import _card
    text(workspace, PAGE.replace(FORM, f"{FORM}\u2019а"))
    at = next(i for i, u in enumerate(translation.units(workspace, REF), 1) if u["native"])
    assert f"{FORM}\u2019а" in translation.units(workspace, REF)[at - 1]["native"]
    assert FORM in _card(workspace, f"{REF}.{at}", {})["native"]


def test_what_is_saved_is_the_editors_and_what_is_right_is_only_read(screen, done):  # noqa: F811
    a, form, _ = srcs(done)
    assert save(screen, a, en="Hm¹.") == {"errors": [], "en": "Hm¹."}
    assert who(done, a) == (BY, "ed", "ed")
    assert save(screen, form)["errors"] == [] and who(done, form) == (BY, "", "ed")
    # They type a form with its own letters, and one the source has not is refused.
    assert save(screen, form, en=f"{FORM}: force.")["errors"] == []
    assert save(screen, form, en="Force.")["errors"] and stored(done)[form]["en"] == \
        f"{FORM}: force."
    assert "no such block" in save(screen, "0" * 16)["errors"][0]


def test_the_reading_view_opens_a_block_here_and_a_published_page_does_not(screen, done):  # noqa: F811
    from harness import tei_html
    from harness.translation import lookup
    page, _ = tei_html.page_source(REF, done)
    a = srcs(done)[0]
    seen = [tei_html.render(page, flags=f, translations=lookup(done, REF), text_root=done)["html"]
            for f in (True, False)]
    assert f'data-en="{REF}/{a}"' in seen[0] and "data-en" not in seen[1]
    edition = TestClient(create_app(done, Sessions(root=done), editor="edition"),
                         base_url="http://127.0.0.1:8734", follow_redirects=False)
    assert edition.get(f"/edition/edit-english/{REF}/{a}").headers["location"] == \
        f"{AT}/english/blocks?refs={REF}#{a}"


def test_a_name_marked_and_a_doubt_settled(screen, done):  # noqa: F811
    a = srcs(done)[0]
    E.put(done, REF, [E.Change(a, note={"class": "doubt", "text": "who"}, keep_note=False)], BY,
          "edit", True)
    assert "unsure: who" in screen.get("/english/cards", params={"refs": REF}).text
    assert save(screen, a, settled=True)["errors"] == []
    assert "note" not in stored(done)[a] and who(done, a)[2] == "ed"


def test_a_note_hangs_on_the_english_as_it_is(screen, done, monkeypatch):  # noqa: F811
    from harness import editorial
    asked = []
    monkeypatch.setattr(editorial, "add", lambda *a: asked.append(a[1:]))
    body = {"ref": REF, "src": srcs(done)[0], "after": "wonder", "text": "a word of theirs"}
    assert screen.post("/english/note", json=body).json() == {"errors": []}
    assert asked == [(REF, body["src"], "wonder", "a word of theirs", "ed", True)]


def test_a_block_is_found_on_the_scan_by_its_lines(done, monkeypatch):  # noqa: F811
    from harness import lines
    rows = [{"line_id": f"l{i}", "text": t} for i, t in enumerate(
        ["5", "Что за диво!", "Идетъ онъ по бе-", "регу къ морю.", "Конецъ сказки объ оленѣ"])]
    monkeypatch.setattr(lines, "page_lines", lambda *a, **k: rows)
    find = lambda s: E.lines_of(done, REF, {"printed": s})
    assert find("Идетъ онъ по берегу\nкъ морю.") == ("l2", "l3")
    # A letter the page has otherwise does not lose the block.
    assert find("Идетъ она по берегу\nкъ морю.") == ("l2", "l3")
    assert find("диво!") == ("l1", "l1") and find("нѣтъ его") is None


def test_a_book_opened_with_no_pages_named_is_listed_once_an_opening(done, monkeypatch):  # noqa: F811
    """Under `edition serve` nobody has sat down to the English, and each scroll listed the
    whole book again. Opened again, the list is as the book now stands."""
    from harness import english_rounds
    screen = TestClient(create_app(done, Sessions(root=done), editor="english"),
                        base_url=AT, headers={"X-Requested-With": "fetch"})
    listed, real = [], english_rounds.of_page
    monkeypatch.setattr(english_rounds, "of_page",
                        lambda root, ref: listed.append(ref) or real(root, ref))
    screen.get("/english/blocks")
    was = screen.get("/english/counts").json()
    rows = screen.get("/english/cards").text
    screen.get("/english/cards", params={"start": 12})
    assert was["all"] == was["kinds"]["unedited"] == len(srcs(done)) == rows.count("data-src=")
    assert listed == english_rounds.pages(done)

    src = srcs(done)[0]
    assert save(screen, src, en="Hm¹.")["errors"] == []
    assert "Hm¹." in screen.get("/english/cards").text          # the list stands, the card is new
    screen.get("/english/blocks")
    now = screen.get("/english/counts").json()
    assert now["all"] == was["all"] - 1 and src not in screen.get("/english/cards").text
