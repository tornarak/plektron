"""What the browser posts, and what the server declares it will accept.

The client's body and the server's model are written by hand in two files that do not
import each other. Each case below is one endpoint's real client body, copied from the
`.js` that builds it. The model must accept it and drop none of it: Pydantic drops an
undeclared field silently, and the save would still return 200.

The route checks at the foot run against a `tmp_path` root: `gt/zones/` is a tracked
store, and somebody may have the page open while the suite runs.
"""
from __future__ import annotations

import re

import pytest

from harness.web import edition as E
from harness.web import issues as IS
from harness.web import leaf as LF
from harness.web import review as R
from harness.web import ruling as RL
from harness.web import translation as TR
from harness.web import zones as Z

ZONE = {"label": "MainZone-P", "y0": 100, "y1": 200,
        "column": 0, "x0": 307, "x1": 2085}

#: `(name, model, body the client sends, fields the consumer reads)`.
#: The last column is what the server-side function pulls out of the payload.
CASES = [
    # static/js/zones.js `save()`, zone track only.
    ("zones /save", Z.Save,
     {"ref": "1-097", "split": "train", "exempt": ["order"], "nudge": 4,
      "ink_exempt": [{"y0": 10, "y1": 20}], "zones": [ZONE]},
     ("ref", "split", "exempt", "nudge", "ink_exempt", "zones")),
    # With the figure track touched, which adds three more keys.
    ("zones /save +figs", Z.Save,
     {"ref": "1-097", "split": "train", "exempt": [], "nudge": 0,
      "ink_exempt": [], "zones": [ZONE], "fig_ids": "gt",
      "fig_exempt": {"captions-lte-figures": "the plate's parts share one caption"},
      "figs": [{"id": "f1", "label": "GraphicZone",
                "x0": 1, "y0": 2, "x1": 3, "y1": 4}]},
     ("figs", "fig_ids", "fig_exempt")),
    # static/js/zones.js, the single-page segmenter run.
    ("zones /predict", Z.Predict,
     {"ref": "1-097", "force": True, "single": True}, ("ref", "force", "single")),
    # static/js/zones-list.js, the sweep — no `single`.
    ("zones /predict (list)", Z.Predict,
     {"ref": "1-097", "force": False}, ("ref", "force")),
    ("zones /delete", Z.Delete, {"ref": "1-097"}, ("ref",)),
    # static/js/leaf.js `save()`, and leaf-sheet.js.
    ("leaf /save", LF.Save,
     {"ref": "1-097", "mark": "ab", "kind": "text", "whole": True, "sure": False,
      "figs": [{"id": "", "label": "GraphicZone-FigDesc", "x0": 1, "y0": 2, "x1": 3,
                "y1": 4, "lines": ["Fig. 1."], "turn": None}],
      "right": ["001"], "dismissed": [{"picture": True, "box": [1, 2, 3, 4]}],
      "notes": True, "fig_exempt": {"captions-lte-figures": "why"}},
     ("mark", "kind", "whole", "figs", "right", "dismissed", "notes", "fig_exempt")),
    ("leaf /kind", LF.Kinds, {"refs": ["1-097"], "kind": "plate", "sure": True},
     ("refs", "kind", "sure")),
    # static/js/reading.js `post()` and `finish()`.
    ("review /save", R.Save,
     {"ref": "1-080", "finish": False, "sure": False, "edits": [
         {"index": 1, "text": "a", "prior": "a", "note": "x", "misprint": "teh => the",
          "meant": ""}]}, ("ref", "edits", "finish", "sure")),
    ("review /save, a line", R.LineSave,
     {"index": 1, "text": "a", "prior": "a", "note": "x", "misprint": "", "meant": "teh => "},
     ("index", "text", "prior", "note", "misprint", "meant")),
    # static/js/ruling.js `send()`.
    ("ruling /save", RL.Save,
     {"kind": "word", "table": "language", "row": "ke'let", "answers": [
         {"table": "language", "row": "ke'let", "set": {"lang": "ckt", "note": "x"}}],
      "dismiss": [{"table": "language", "row": "ke'let"}]},
     ("kind", "table", "row", "answers", "dismiss")),
    # static/js/translation.js `send()` and `noted()`.
    ("english /save", TR.Save, {"ref": "1-394", "src": "a1", "en": "Hm.", "settled": True},
     ("ref", "src", "en", "settled")),
    # static/js/issues.js `file()` and the panel's own forms.
    ("issue /file", IS.File,
     {"on": "words", "target": "1-021", "refs": ["1-021", "1-022"], "quote": "teh",
      "before": "in ", "after": " spring", "says": "a slip", "reads": "the",
      "kind": "misprint"},
     ("on", "target", "refs", "quote", "before", "after", "says", "reads", "kind")),
    ("issue /reply", IS.Say, {"id": 1, "text": "yes"}, ("id", "text")),
    ("issue /settle", IS.Settle, {"id": 1, "state": "dismissed", "why": "meant"},
     ("id", "state", "why")),
    ("issue /accept", IS.Accept,
     {"id": 1, "reads": "the", "kind": "misprint", "spelling": False},
     ("id", "reads", "kind", "spelling")),
    ("issue /accept-each", IS.AcceptEach,
     {"asked": [{"id": 1, "kind": "misprint", "reads": "the"}]}, ("asked",)),
    ("english /note", TR.Note, {"ref": "1-394", "src": "a1", "after": "Hm", "text": "x"},
     ("ref", "src", "after", "text")),
    # static/js/entry.js.
    ("edition /ratify", E.Ratify, {"id": "place:markova"}, ("id",)),
    ("edition /entity/save", E.EntrySave,
     {"id": "place:markova", "cls": "place", "slug": "markova", "name": "Markova",
      "inside": "", "position": "", "description": "", "spellings": [
          {"was": "Markova", "form": "Markova", "lang": "", "auto": "yes", "note": "",
           "shared": False}]},
     ("id", "cls", "slug", "name", "inside", "position", "description", "spellings")),
]


@pytest.mark.parametrize("name,model,body,reads",
                         CASES, ids=[c[0] for c in CASES])
def test_the_model_accepts_what_the_client_sends(name, model, body, reads):
    model(**body)


@pytest.mark.parametrize("name,model,body,reads",
                         CASES, ids=[c[0] for c in CASES])
def test_the_model_drops_nothing_the_client_sends(name, model, body, reads):
    got = model(**body).model_dump()
    assert sorted(set(body) - set(got)) == []


@pytest.mark.parametrize("name,model,body,reads",
                         CASES, ids=[c[0] for c in CASES])
def test_the_model_carries_what_the_server_reads(name, model, body, reads):
    """A field the consumer looks for and the model does not declare can only ever be
    its default."""
    missing = [f for f in reads if f not in model.model_fields]
    assert missing == [], f"{name}: consumer reads {missing}, model declares none"


def test_an_untouched_figure_track_sends_no_figs_key():
    """`zones_ui.save_payload` asks `"figs" not in payload` to decide whether to touch
    the figure store, so a default must not put the key in the dump. The store refuses
    an empty figure file, and `views build w-figs-blotted` keys its rasters off `gt/fig/`'s mtimes."""
    body = {"ref": "1-097", "split": "train", "exempt": [], "nudge": 0,
            "ink_exempt": [], "zones": [ZONE]}
    assert "figs" not in Z.Save(**body).model_dump(exclude_unset=True)
    touched = Z.Save(**body, figs=[]).model_dump(exclude_unset=True)
    assert "figs" in touched and touched["figs"] == []


def test_the_save_route_dumps_only_what_was_set():
    """`model_dump()` without `exclude_unset` puts every default back."""
    import inspect
    src = inspect.getsource(Z.save)
    assert "exclude_unset=True" in src


# --- through the route, not past it ------------------------------------------
#
# Other zones tests call `save_payload` directly. These go through the router, so the
# request model is in the path.


def _app(root):
    """The app over a temp root, with the committed zone config copied in: the route
    resolves its config from the root it serves."""
    from conftest import write_zone_config
    from starlette.testclient import TestClient

    from harness.web import Sessions, create_app
    write_zone_config(root)
    return TestClient(create_app(root, Sessions(root=root), editor="zones"))


def test_a_zone_save_goes_through_the_route_and_writes(tmp_path):
    from test_zones_ui import scans

    from harness import zones as zn
    scans(tmp_path, "1-048")
    r = _app(tmp_path).post("/zones/save", json={
        "ref": "1-048", "split": "eval", "exempt": ["rank-monotone"], "nudge": 4,
        "ink_exempt": [], "zones": [{"label": "MainZone-P", "y0": 600, "y1": 900,
                                     "column": 0, "x0": 307, "x1": 2085}]})
    assert r.status_code == 200, r.text
    assert zn.has_zones("1-048", tmp_path)
    assert zn.load_splits(tmp_path) == {"1-048": "eval"}
    assert zn.load_exempt(tmp_path) == {"1-048": ["rank-monotone"]}


def test_a_zone_save_leaves_the_figure_store_alone(tmp_path):
    """No `figs` key, no trace in `gt/fig/`."""
    from test_zones_ui import scans
    scans(tmp_path, "1-048")
    r = _app(tmp_path).post("/zones/save", json={
        "ref": "1-048", "split": "train", "exempt": [], "nudge": 0,
        "ink_exempt": [], "zones": [{"label": "MainZone-P", "y0": 600, "y1": 900,
                                     "column": 0, "x0": 307, "x1": 2085}]})
    assert r.status_code == 200, r.text
    assert not (tmp_path / "gt" / "fig").exists()
    assert "figs_saved" not in r.json()


def test_every_save_says_which_book_its_page_is_of():
    """`_install_same_book` refuses a save from another book's page by its `X-Book`, and can
    refuse nothing that does not say."""
    from harness.web import STATIC, TEMPLATES
    silent = [f"{p.name}: {post[:60]}"
              for p in [*STATIC.glob("js/*.js"), *TEMPLATES.rglob("*.html")]
              for post in re.findall(r"fetch\(.*?method: 'POST'.*?\);", p.read_text(), re.S)
              if "'/stop'" not in post and "'X-Book': " not in post]
    assert silent == []


def test_the_write_endpoints_can_answer_in_json():
    """`errors.install` returns `{"error": …}` only for endpoints marked `@fetched`. An
    unmarked one answers a store's refusal with an HTML 500, which the client reports as
    a JSON parse error.

    Read off the routers, so a new editor is covered. `shell`'s `/session/{editor}` and
    `/stop` are the process's, not an editor's, and are left out.
    """
    from harness.web import EDITORS, load_editors
    load_editors()
    unmarked = []
    for ed in EDITORS.values():
        for route in ed.router.routes:
            if "POST" not in (getattr(route, "methods", None) or set()):
                continue
            if not getattr(route.endpoint, "__web_fetched__", False):
                unmarked.append(f"{ed.name}{route.path}")
    assert unmarked == [], f"POST endpoints not marked @fetched: {unmarked}"
