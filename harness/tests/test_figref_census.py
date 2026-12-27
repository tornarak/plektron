"""`edition figrefs` over the whole book: its counts, and that it is the view's own answer.

Apart from `test_edition_runs.py` because it walks the live corpus: a file stays on one
worker (`--dist loadfile`), and with this in it that one held the whole run open.
"""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

import pytest

#: The walk the verb made, by the root and pages it asked for.
_WALKED: dict = {}


def _figrefs_cli(*argv):
    """The verb over the live corpus. The census is walked once per root and pages; a
    flag that reached it would be a new key and a new walk."""
    from click.testing import CliRunner

    from harness.cli import build_parser
    from harness.web import edition
    real = edition.figref_census

    def once(root, refs, tick=None, **k):
        key = (str(root), tuple(refs), *sorted(k.items()))
        if key not in _WALKED:
            _WALKED[key] = real(root, refs, tick=tick, **k)
        return _WALKED[key]

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(edition, "figref_census", once)
        r = CliRunner().invoke(build_parser(), ["edition", "figrefs", *argv, "--json"])
    assert r.exit_code == 0, r.output
    return json.loads(r.stdout[r.stdout.index("{"):])


@pytest.fixture(scope="module")
def figrefs_all():
    """The walk with the plates' ruled numbers left out, so that the book, every one of
    whose references is answered, has some that are not."""
    from harness import figures
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(figures, "plate_numbers", lambda root: {})
        yield _figrefs_cli("--all")


def test_the_counts_are_over_every_mark_and_not_over_the_listing(figrefs_all):
    """`--refused` narrows the listing, not the census."""
    whole = figrefs_all
    refused = _figrefs_cli("--all", "--refused")
    assert whole["counts"] == refused["counts"]
    assert len(refused.get("figrefs", [])) < len(whole["figrefs"])
    assert all(r["state"] != "link" for r in refused.get("figrefs", []))


def test_limit_cuts_the_listing_and_leaves_the_counts(figrefs_all):
    one = _figrefs_cli("--all", "--limit", "1")
    assert len(one["figrefs"]) == 1
    assert one["counts"] == figrefs_all["counts"]


def test_the_census_agrees_with_what_the_reading_view_serves(figrefs_all):
    """Every mark the verb refuses carries the same reason on the served page."""
    from fastapi.testclient import TestClient

    from harness.web import create_app
    from harness.web.cache import frozen
    rows = figrefs_all["figrefs"]
    refs = sorted({r["ref"] for r in rows if r["state"] != "link"})
    assert refs, "no refused mark to compare"
    c = TestClient(create_app(Path(".")))
    with frozen():                        # nothing writes a store under a test
        for ref in refs:
            html = c.get(f"/edition/page/{ref}").text
            for r in (x for x in rows if x["ref"] == ref and x["state"] != "link"):
                assert escape(r["why"], quote=True) in html, (ref, r)
