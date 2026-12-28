"""The two dispatch texts are rendered from `dispatch.md`, never transcribed.

The template must stay locatable and fully substituted, and the refusals, which are
`dispatch.md`'s survey of the four stores, must fire. Fixtures are built in `tmp_path`,
except where a test is about the repo's own `dispatch.md`.
"""

import re
from pathlib import Path

import pytest
from conftest import write_project

from harness.dispatch import (
    AGENT,
    BEGIN,
    CLAIM_BEGIN,
    CLAIM_END,
    DOC,
    END,
    Unready,
    build,
    claim,
    claim_one,
    queue_refs,
    reconcile,
    survey,
    template,
)

REPO = Path(__file__).resolve().parent.parent.parent


def make_page(root: Path, ref="3-063", *, zones=True, mz=True, gt=False,
              figs=False, exempt=False):
    """The smallest tree `survey` reads: four stores and the exempt list."""
    write_project(root)
    alto = ('<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
            '<Page WIDTH="2550" HEIGHT="3525"><PrintSpace>'
            '<TextBlock ID="b1"><TextLine ID="l1" HPOS="10" VPOS="10" '
            'WIDTH="100" HEIGHT="20"><String CONTENT="hi"/></TextLine></TextBlock>'
            '</PrintSpace></Page></Layout></alto>')
    for store, on in (("gt/zones", zones), ("mz/ocr", mz),
                      ("gt/ocr", gt), ("gt/fig", figs)):
        d = root / store
        d.mkdir(parents=True, exist_ok=True)
        if on:
            (d / f"chukchi-{ref}.xml").write_text(alto, encoding="utf-8")
    lst = root / "gt/zones/_plate.lst"
    lst.write_text(f"chukchi-{ref}.xml\n" if exempt else "", encoding="utf-8")
    doc = root / DOC
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text((REPO / DOC).read_text(encoding="utf-8"), encoding="utf-8")
    # A stub agent, because `queue` refuses a root that has none: the agent body is the
    # reader's system prompt. `test_transclusion.py` tests the contract itself.
    agent = root / AGENT
    agent.parent.mkdir(parents=True, exist_ok=True)
    agent.write_text("stub\n", encoding="utf-8")
    return root


@pytest.mark.parametrize("markers,floor", [
    ((BEGIN, END), 400),
    ((CLAIM_BEGIN, CLAIM_END), 40),
])
def test_the_repo_templates_are_locatable_and_nonempty(markers, floor):
    """Against the live doc. The floors are not-empty checks, well under the real
    lengths."""
    lines = (REPO / DOC).read_text(encoding="utf-8").splitlines()
    begin, end = markers
    assert lines.count(begin) == 1 and lines.count(end) == 1
    assert lines.index(begin) < lines.index(end)
    assert len(template(REPO, markers)) > floor


def test_the_prompt_every_reader_gets_names_no_page():
    """Against the live doc. Only byte-identical first prompts share the cache, so anything
    that varies costs every reader the whole shared context."""
    prompt = template(REPO, (CLAIM_BEGIN, CLAIM_END))
    assert "{" not in prompt and "}" not in prompt
    assert not re.search(r"\b\d-\d{3}\b", prompt), "a ref in the fixed prompt"
    assert "PP-NNN" not in prompt
    # It names the agent type, because a reader spawned as the wrong type has no agent
    # body to tell it so.
    assert "groundtruth-reader" in prompt


def test_every_placeholder_the_template_uses_is_supplied(tmp_path):
    """A placeholder added to the doc and not to `build` raises `KeyError` here."""
    rec = build("3-063", make_page(tmp_path))
    assert "{" not in rec["page_block"] and "}" not in rec["page_block"]


def test_the_survey_is_substituted_not_described(tmp_path):
    rec = build("3-063", make_page(tmp_path))
    assert "**3-063**" in rec["page_block"]
    assert "PP-NNN" not in rec["page_block"]
    assert f"{rec['lines']} lines over {rec['blocks']} zones" in rec["page_block"]


def test_the_figure_clause_says_which_situation_the_page_is_in(tmp_path):
    """A `gaps` band is a dropped line in one case and may be artwork in the other."""
    absent = build("3-063", make_page(tmp_path / "a", figs=False))["page_block"]
    present = build("3-063", make_page(tmp_path / "b", figs=True))["page_block"]
    assert "does NOT exist" in absent and "genuine dropped-line candidate" in absent
    assert "are masked out of the detector" in present
    assert "genuine dropped-line candidate" not in present


def test_a_note_lands_in_the_branch_paragraph(tmp_path):
    rec = build("3-063", make_page(tmp_path), note="Sparse page; watch the gaps.")
    assert "does not exist. Sparse page; watch the gaps." in rec["page_block"]


def test_no_note_leaves_no_dangling_space(tmp_path):
    assert "does not exist.\n" in build("3-063", make_page(tmp_path))["page_block"]


@pytest.mark.parametrize("kw,expected", [
    ({"zones": False}, "No zones, no dispatch"),
    ({"exempt": True}, "not a text page"),
    ({"gt": True}, "independent witness"),
    ({"mz": False}, "lines predict"),
])
def test_a_page_that_is_not_a_candidate_is_refused_with_its_remedy(
        tmp_path, kw, expected):
    """A reader sent at a page with `gt` would read the human text through every ALTO verb,
    so its proposal would not be an independent witness."""
    with pytest.raises(Unready, match=expected):
        build("3-063", make_page(tmp_path, **kw))


def test_a_prediction_with_no_lines_is_refused(tmp_path):
    """`lines predict` writes the file whether or not it found a baseline, as on `2-100`."""
    make_page(tmp_path)
    (tmp_path / "mz/ocr/chukchi-3-063.xml").write_text(
        '<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#"><Layout>'
        '<Page WIDTH="2550" HEIGHT="3525"><PrintSpace><TextBlock ID="b1"/>'
        '</PrintSpace></Page></Layout></alto>', encoding="utf-8")
    with pytest.raises(Unready, match="lines add 3-063"):
        build("3-063", tmp_path)


def test_both_surveys_ask_the_split_rather_than_the_list(tmp_path):
    """A survey that looked for the page in a list file it named would stop refusing,
    silently, when that file was renamed; `zones.is_exempt` raises instead. So the mark
    is made with `set_split`, and as `blank`, since `plate` is the list the fixture's
    `exempt=True` writes."""
    from harness.zones import set_split
    root = make_page(tmp_path, exempt=False)
    assert survey("3-063", root)["exempt"] is False

    set_split("3-063", "blank", root)
    assert not (root / "gt/zones/_exempt.lst").exists()
    assert survey("3-063", root)["exempt"] is True
    with pytest.raises(Unready, match="not a text page"):
        build("3-063", root)


def test_survey_reports_all_four_stores(tmp_path):
    s = survey("3-063", make_page(tmp_path, figs=True, gt=True))
    assert (s["zones"], s["figures"], s["gt"], s["mz"]) == (True, True, True, True)
    assert s["ref"] == "3-063"


def test_a_missing_doc_names_itself_rather_than_raising_a_path_error(tmp_path):
    make_page(tmp_path)
    (tmp_path / DOC).unlink()
    with pytest.raises(Unready, match="only source"):
        template(tmp_path)


def test_a_doc_without_markers_says_so(tmp_path):
    """Finding the block by its heading instead would pick up whatever prose followed."""
    make_page(tmp_path)
    (tmp_path / DOC).write_text("# no markers here\n", encoding="utf-8")
    with pytest.raises(Unready, match="prompt:begin"):
        template(tmp_path)


def test_a_marker_inside_a_sentence_is_not_a_marker(tmp_path):
    """The doc explains its own delimiters, so a substring search would find that prose
    first."""
    make_page(tmp_path)
    (tmp_path / DOC).write_text(
        f"Prose mentioning {BEGIN} mid-sentence, which is not a marker.\n"
        f"\n{BEGIN}\n\n    the real block\n\n{END}\n", encoding="utf-8")
    assert template(tmp_path) == "the real block"


# --- queue, claim, reconcile ------------------------------------------------

def _queued(root, *refs, note=None):
    for r in refs:
        make_page(root, r)
    return queue_refs(list(refs), root, note=note)


def test_queue_returns_the_fixed_prompt_and_writes_the_batch(tmp_path):
    rec = _queued(tmp_path, "3-063", "3-064")
    assert rec["queued"] == ["3-063", "3-064"]
    assert rec["prompt"] == template(tmp_path, (CLAIM_BEGIN, CLAIM_END))
    assert (tmp_path / "review/_queue.txt").read_text() == "3-063\n3-064\n"


def test_a_ref_named_twice_is_refused(tmp_path):
    """Two readers on one page overwrite each other's proposal."""
    make_page(tmp_path, "3-063")
    with pytest.raises(Unready, match="named twice"):
        queue_refs(["3-063", "3-63"], tmp_path)


def test_queue_refuses_the_whole_batch_on_one_bad_page(tmp_path):
    """Before anything is written: a reader could not act on the failure."""
    make_page(tmp_path, "3-063")
    make_page(tmp_path, "3-064", mz=False)
    with pytest.raises(Unready, match="lines predict"):
        queue_refs(["3-063", "3-064"], tmp_path)
    assert not (tmp_path / "review/_queue.txt").exists()


def test_claim_takes_each_ref_once_then_runs_out(tmp_path):
    _queued(tmp_path, "3-063", "3-064")
    assert claim_one(tmp_path)[0] == "3-063"
    assert claim_one(tmp_path)[0] == "3-064"
    assert claim_one(tmp_path) is None


def test_claim_renders_that_page_and_no_other(tmp_path):
    _queued(tmp_path, "3-063", "3-064")
    first = claim(tmp_path)
    assert "**3-063**" in first["page_block"]
    assert "3-064" not in first["page_block"]


def test_the_claimed_page_names_its_root_absolutely(tmp_path):
    """A reader's shell starts in the dispatcher's directory, so a relative root would be
    right only from the repo root."""
    _queued(tmp_path, "3-063")
    assert f"--root {tmp_path.resolve()}" in claim(tmp_path)["page_block"]


def test_queue_warns_when_not_run_from_the_repo_root(tmp_path, capsys, monkeypatch):
    from harness import cli
    make_page(tmp_path, "3-063")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["reading", "queue", "3-063", "--root", str(tmp_path)]) == 0
    assert "not the repo root" in capsys.readouterr().err


def test_the_note_reaches_the_page_block_through_the_queue(tmp_path):
    _queued(tmp_path, "3-063", note="Sparse page; watch the gaps.")
    assert "does not exist. Sparse page; watch the gaps." in claim(tmp_path)["page_block"]


def test_concurrent_claimers_never_share_a_ref(tmp_path):
    """The marker is made with `O_CREAT|O_EXCL`; `if not exists: write` would leave a
    window between the check and the take. Eight claimers, three refs."""
    from concurrent.futures import ThreadPoolExecutor

    _queued(tmp_path, "3-063", "3-064", "3-065")
    with ThreadPoolExecutor(max_workers=8) as ex:
        got = [f.result() for f in [ex.submit(claim_one, tmp_path) for _ in range(8)]]
    refs = sorted(g[0] for g in got if g)
    assert refs == ["3-063", "3-064", "3-065"]
    assert got.count(None) == 5


def test_a_new_queue_clears_the_claims(tmp_path):
    """An old claim would silently withhold a page from the new batch."""
    _queued(tmp_path, "3-063")
    assert claim_one(tmp_path)[0] == "3-063"
    _queued(tmp_path, "3-063")
    assert claim_one(tmp_path)[0] == "3-063"


def test_a_claim_is_never_released(tmp_path):
    """A reader that dies leaves its claim standing, so the page is not silently
    retried."""
    _queued(tmp_path, "3-063")
    claim_one(tmp_path)
    assert claim_one(tmp_path) is None
    assert (tmp_path / "review/_claims/3-063").exists()


def test_a_claim_that_could_not_be_handed_out_is_released(tmp_path):
    """`claim` takes the ref and then builds the block, so a `build` that refuses would
    leave a ref locked that nobody was handed. It happens when a store changes between
    `queue` and `claim`."""
    import dataclasses

    from harness.dispatch import READING

    _queued(tmp_path, "3-063")

    def refuses(ref, root, note=None):
        raise Unready(f"{ref}: the inputs moved")

    track = dataclasses.replace(READING, build=refuses)
    with pytest.raises(Unready):
        claim(tmp_path, track)

    assert not (tmp_path / "review/_claims/3-063").exists(), \
        "the ref was locked to a batch that never got it"
    # It is offered again.
    assert claim_one(tmp_path) == ("3-063", "")


def test_an_interrupted_claim_leaves_no_lock(tmp_path):
    """`claim` catches `BaseException`, not `Exception`, for Ctrl-C."""
    import dataclasses

    from harness.dispatch import READING

    _queued(tmp_path, "3-063")

    def interrupted(ref, root, note=None):
        raise KeyboardInterrupt

    track = dataclasses.replace(READING, build=interrupted)
    with pytest.raises(KeyboardInterrupt):
        claim(tmp_path, track)

    assert not (tmp_path / "review/_claims/3-063").exists()


def test_reconcile_tells_the_two_kinds_of_miss_apart(tmp_path):
    """Nobody took the page, or somebody took it and did not come back."""
    from harness.paths import proposal_path

    _queued(tmp_path, "3-063", "3-064", "3-065")
    claim_one(tmp_path)                      # 3-063, taken and keyed
    claim_one(tmp_path)                      # 3-064, taken and lost
    p = proposal_path("3-063", tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{}", encoding="utf-8")

    states = {r["ref"]: r["state"] for r in
              reconcile(["3-063", "3-064", "3-065"], tmp_path)}
    assert states == {"3-063": "keyed", "3-064": "CLAIMED, no proposal",
                      "3-065": "unclaimed"}


def test_a_claim_is_stamped_for_diagnosis(tmp_path):
    """The stamp only helps to say which reader stalled; nothing decides on it."""
    _queued(tmp_path, "3-063")
    claim_one(tmp_path)
    row = reconcile(["3-063"], tmp_path)[0]
    assert row["claimed_at"].startswith("20")


# --- the text names its reading track ----------------------------------------

def _materials(root: Path, ref="1-026", **kw) -> Path:
    """`make_page`, for a text whose manifest names the Materials reader."""
    import json

    make_page(root, ref, **kw)
    pj = root / "project.json"
    pj.write_text(json.dumps({**json.loads(pj.read_text(encoding="utf-8")),
                              "reader": "materials-reader"}), encoding="utf-8")
    from harness.layout import _project
    _project.cache_clear()
    return root


def test_the_live_materials_prompt_names_its_reader_and_no_page():
    from harness.dispatch import reading_tracks
    prompt = template(REPO, (CLAIM_BEGIN, CLAIM_END), reading_tracks()["materials-reader"].doc)
    assert "materials-reader" in prompt and "{" not in prompt
    assert not re.search(r"\b\d-\d{3}\b", prompt)


def test_the_manifest_chooses_the_track(tmp_path):
    from harness.dispatch import READING, reading_track
    assert reading_track(make_page(tmp_path / "a")) == READING
    got = reading_track(_materials(tmp_path / "b"))
    assert got.agent.name == "materials-reader.md"
    assert got.doc.parent.name == "read-materials-page"


def test_a_pass_names_its_own_reader(tmp_path):
    """A new book's reader is a line in its pass's `dispatch.md`, and no code."""
    from harness.dispatch import reading_tracks
    skills = tmp_path / ".claude/skills"
    for skill, line in (("read-x", "<!-- reader: x-reader -->\n"), ("other", "")):
        (skills / skill).mkdir(parents=True)
        (skills / skill / "dispatch.md").write_text(f"# A pass\n{line}", encoding="utf-8")
    got = reading_tracks(tmp_path)
    assert list(got) == ["x-reader"]
    assert got["x-reader"].doc == Path(".claude/skills/read-x/dispatch.md")
    assert got["x-reader"].agent == Path(".claude/agents/x-reader.md")
    (skills / "other/dispatch.md").write_text("<!-- reader: x-reader -->\n", encoding="utf-8")
    with pytest.raises(Unready, match="two passes"):
        reading_tracks(tmp_path)


def test_a_reader_no_pass_names_is_refused(tmp_path):
    import json

    from harness.dispatch import reading_track
    from harness.layout import _project
    root = make_page(tmp_path)
    pj = root / "project.json"
    pj.write_text(json.dumps({**json.loads(pj.read_text(encoding="utf-8")),
                              "reader": "nobody"}), encoding="utf-8")
    _project.cache_clear()
    with pytest.raises(Unready, match="nobody"):
        reading_track(root)


def test_a_materials_claim_renders_the_materials_block(tmp_path):
    from harness.dispatch import reading_track
    root = _materials(tmp_path)
    track = reading_track(root)
    rec = queue_refs(["1-026"], root, track=track)
    assert "materials-reader" in rec["prompt"]
    block = claim(root, track)["page_block"]
    assert "**1-026**" in block and "copy A's text layer" in block
    assert "{" not in block.replace("{Ajn", "")


def test_a_materials_page_with_ground_truth_is_refused(tmp_path):
    with pytest.raises(Unready, match="already exists"):
        build("1-026", _materials(tmp_path, gt=True))
