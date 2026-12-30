"""One request, one look at the stores — and never one that hides a save."""
from __future__ import annotations

import json
from threading import Thread

import pytest

from harness import kept, look
from harness.web import cache


@pytest.fixture
def reads(monkeypatch):
    """The files digested, in order."""
    seen, real = [], cache.digest
    monkeypatch.setattr(cache, "digest", lambda data: seen.append(data) or real(data))
    return seen


def test_a_file_is_digested_once_a_look_and_every_time_outside_one(tmp_path, reads):
    f = tmp_path / "a.md"
    f.write_text("one")
    with look.look():
        assert {cache.file_digest(f) for _ in range(5)} == {cache.digest(b"one")}
        assert reads.count(b"one") == 2                 # the test's own, and one
    reads.clear()
    cache.file_digest(f), cache.file_digest(f)
    assert len(reads) == 2


def test_the_next_look_sees_an_edit(tmp_path):
    f = tmp_path / "a.md"
    f.write_text("one")
    with look.look():
        was = cache.file_digest(f)
    f.write_text("two")
    with look.look():
        assert cache.file_digest(f) != was


def test_a_save_is_seen_by_a_look_already_open(tmp_path):
    """A page being built while an entry is saved: what it asks for next is as saved."""
    f = tmp_path / "a.md"
    f.write_text("one")
    with look.look():
        was = cache.file_digest(f)
        with look.saving():
            f.write_text("two")
            now = cache.file_digest(f)                  # and nothing is kept while it runs
            f.write_text("three")
        assert len({was, now, cache.file_digest(f)}) == 3


def test_a_save_reads_back_what_it_wrote_while_a_page_is_being_built(tmp_path):
    """The look is the reading request's, not the process's."""
    f, got = tmp_path / "a.md", []
    f.write_text("one")

    def save():
        got.append(cache.file_digest(f))
        f.write_text("two")
        got.append(cache.file_digest(f))

    with look.look():
        cache.file_digest(f)
        t = Thread(target=save)
        t.start()
        t.join()
    assert got[0] != got[1]


def test_what_raises_is_not_kept():
    def no():
        raise OSError
    with look.look():
        with pytest.raises(OSError):
            look.once("k", no)
        assert look.once("k", lambda: 1) == 1


def test_every_get_is_one_look_and_a_post_is_none(tmp_path):
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    app, asked = create_app(tmp_path, Sessions(root=tmp_path), editor="edition"), []

    def ask():
        for _ in range(3):
            look.once("k", lambda: asked.append(1))
        return {}
    app.get("/static-less/ask")(ask)
    app.post("/static-less/ask")(ask)
    c = TestClient(app)
    c.get("/static-less/ask")
    assert len(asked) == 1
    c.post("/static-less/ask")
    assert len(asked) == 4


def test_a_server_does_not_gather_again_what_newer_code_has_written(tmp_path, monkeypatch):
    """Edit a module, run a command: the server that was running keeps what it has."""
    from harness import text
    monkeypatch.setattr(text, "_stamp", lambda root: "t")
    runs = []

    def ask(seen="g"):
        return kept.gathered(tmp_path, "k.json", seen, "test", "t", lambda: runs.append(1) or [1])
    ask()
    p = tmp_path / "k.json"
    p.write_text(json.dumps(json.loads(p.read_text()) | {"code": "newer"}))
    assert ask() == [1] and len(runs) == 1
    monkeypatch.setattr(text, "_stamp", lambda root: "t2")
    ask("moved")                                        # the text did change
    assert len(runs) == 2


def test_what_a_server_has_it_keeps_while_the_text_is_as_it_was(tmp_path, monkeypatch):
    """Every save of an entry moves the glance, and the text hardly ever: what was gathered is
    then the same object, not read off the disk again, whoever has written it since."""
    from harness import text
    stamp = ["t"]
    monkeypatch.setattr(text, "_stamp", lambda root: stamp[0])
    runs = []

    def ask(seen, also=""):
        return kept.gathered(tmp_path, "k.json", seen, "test", "t",
                             lambda: runs.append(1) or [len(runs)], also=also)
    had = ask("g")
    (tmp_path / "k.json").write_text("{}")
    assert ask("moved") is had and ask("again") is had
    stamp[0] = "t2"
    assert ask("again") is had                          # a glance vouches for the text
    assert ask("g3") == [2]                             # it did change
    assert ask("g3", also="x") == [3]                   # and so did what is read beside it


def test_what_is_gathered_again_and_comes_out_the_same_is_the_same_object(tmp_path, monkeypatch):
    """A new name in an entry has the words listed again, and all but never adds one: what was
    worked out from the list still stands."""
    from harness import text
    monkeypatch.setattr(text, "_stamp", lambda root: "t")
    had, again = (kept.gathered(tmp_path, "k.json", "g", "test", "t", lambda: {"a": [1]}, also=x)
                  for x in "xy")
    assert again is had
