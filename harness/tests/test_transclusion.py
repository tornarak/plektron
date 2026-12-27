"""The reader's contract carries two files verbatim, and this keeps the copies true.

`keying_spec.md` and the reading checklist are copied between markers into
`.claude/agents/groundtruth-reader.md`; `dispatch.sync_transcludes` says why.
"""

from pathlib import Path

import pytest

from harness.dispatch import AGENT, TRANSCLUDE, Unready, sync_transcludes
from harness.dispatch import ZONE_AGENT as REVIEWER

#: The structure patcher's contract. It never sees a glyph it could key: the
#: generator lays the band's own text into its patch.
PATCHER = Path(".claude/agents/structure-patcher.md")

REPO = Path(__file__).resolve().parent.parent.parent


def blocks(text: str) -> list[tuple[str, str]]:
    """Each `(source, body)` pair the markers delimit."""
    return [(m.group("src"),
             m.group(0).split("\n", 1)[1].rsplit("\n", 1)[0].strip("\n"))
            for m in TRANSCLUDE.finditer(text)]


# What each dispatched agent must carry.
CARRIES = {
    AGENT: {"keying_spec.md",
            ".claude/skills/rebuild-groundtruth/checklist.md"},
    # A patch's characters never reach the page, so the inventory is no use to it.
    PATCHER: set(),
    # It serves every text; a text's conventions reach it in the batch's prompt
    # (`dispatch.zoning_conventions`).
    REVIEWER: set(),
}


@pytest.mark.parametrize("agent", sorted(CARRIES), ids=lambda p: p.name)
def test_each_agent_carries_the_texts_it_says_it_does(agent):
    """The reader's body tells it not to open the spec because it already has it, so a
    missing block would leave it with none."""
    got = {src for src, _ in blocks((REPO / agent).read_text(encoding="utf-8"))}
    assert got == CARRIES[agent]


@pytest.mark.parametrize("agent,src",
                         [(a, s) for a, ss in sorted(CARRIES.items()) for s in sorted(ss)],
                         ids=lambda v: getattr(v, "name", v))
def test_every_transcluded_block_matches_its_source_byte_for_byte(agent, src):
    """An edit to the source fails this until `reading queue` or `reading sync --commit`
    copies it in."""
    text = (REPO / agent).read_text(encoding="utf-8")
    body = dict(blocks(text))[src]
    assert body == (REPO / src).read_text(encoding="utf-8").strip("\n"), (
        f"{src} and its copy in {agent} disagree. Run `harness reading sync "
        "--commit` and commit the result.")


def test_sync_is_idempotent(tmp_path):
    """A second run reports nothing changed."""
    (tmp_path / "src.md").write_text("one\ntwo\n", encoding="utf-8")
    a = tmp_path / "agent.md"
    a.write_text("head\n<!-- transclude: src.md -->\n<!-- /transclude -->\ntail\n",
                 encoding="utf-8")
    assert sync_transcludes(tmp_path, Path("agent.md"))["updated"] == ["src.md"]
    assert sync_transcludes(tmp_path, Path("agent.md"))["updated"] == []
    assert "one\ntwo" in a.read_text(encoding="utf-8")


def test_sync_replaces_a_stale_block_rather_than_appending(tmp_path):
    (tmp_path / "src.md").write_text("new\n", encoding="utf-8")
    a = tmp_path / "agent.md"
    a.write_text("<!-- transclude: src.md -->\nold\n<!-- /transclude -->\n",
                 encoding="utf-8")
    sync_transcludes(tmp_path, Path("agent.md"))
    text = a.read_text(encoding="utf-8")
    assert "old" not in text and text.count("new") == 1


def test_text_outside_the_markers_is_untouched(tmp_path):
    (tmp_path / "src.md").write_text("body\n", encoding="utf-8")
    a = tmp_path / "agent.md"
    a.write_text("BEFORE\n<!-- transclude: src.md -->\n<!-- /transclude -->\nAFTER\n",
                 encoding="utf-8")
    sync_transcludes(tmp_path, Path("agent.md"))
    text = a.read_text(encoding="utf-8")
    assert text.startswith("BEFORE\n") and text.endswith("AFTER\n")


def test_a_missing_source_is_named_not_skipped(tmp_path):
    a = tmp_path / "agent.md"
    a.write_text("<!-- transclude: gone.md -->\nstale\n<!-- /transclude -->\n",
                 encoding="utf-8")
    with pytest.raises(Unready, match="gone.md"):
        sync_transcludes(tmp_path, Path("agent.md"))


def test_an_agent_file_with_no_markers_is_a_no_op(tmp_path):
    a = tmp_path / "agent.md"
    a.write_text("nothing to do here\n", encoding="utf-8")
    assert sync_transcludes(tmp_path, Path("agent.md"))["updated"] == []
    assert a.read_text(encoding="utf-8") == "nothing to do here\n"


def test_the_sync_verb_finds_every_agent_whichever_text_it_is_run_for(capsys):
    """The agents are the repo's, not the text's."""
    from harness.cli import main
    root = Path(__file__).resolve().parents[2] / "jesup/bogoras-materials"
    assert main(["reading", "sync", "--root", str(root)]) == 0
    got = capsys.readouterr().out
    assert "materials-reader" in got and "ABSENT" not in got
