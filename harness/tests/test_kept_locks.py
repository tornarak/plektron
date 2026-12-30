"""A gathering and a save may each want what the other holds (`kept`, `rulings_db`)."""
from __future__ import annotations

import threading

from harness import kept
from harness import rulings_db as db


def test_a_save_and_a_gathering_that_want_each_others_place_both_finish(tmp_path, monkeypatch):
    """The gathering reads rulings another program has just changed, which takes the database;
    the save, in it, resolves a name, which gathers. With a lock apiece neither ever ended."""
    d = tmp_path / "rulings"
    (d / "noms").mkdir(parents=True)
    monkeypatch.setattr(db, "home", lambda root: d)
    monkeypatch.setattr("harness.text._stamp", lambda root: "as it was")
    met = threading.Barrier(2)

    def meet():
        try:
            met.wait(0.5)
        except threading.BrokenBarrierError:
            pass                            # the other is waiting its turn, as it should

    def gathers():
        def compute():
            meet()
            with db._alone(tmp_path):
                return {}
        kept.gathered(tmp_path, "a.json", "seen", "t", "t", compute)

    def saves():
        with db._alone(tmp_path):
            meet()
            kept.gathered(tmp_path, "b.json", "seen", "t", "t", dict)

    both = [threading.Thread(target=f, daemon=True) for f in (gathers, saves)]
    for t in both:
        t.start()
    for t in both:
        t.join(10)
    assert not any(t.is_alive() for t in both)
