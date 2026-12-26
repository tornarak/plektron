"""A gate prints its exit code, because a groundtruth-reader is refused shell operators
and cannot `echo $?`.

`check` exits 0 both when it found nothing and when it found only advisories. The
`means` line tells the two apart, and these tests are about that line.
"""

import json

import pytest

# A defect: `resolved` names a codepoint the text does not contain.
DEFECT = {"3": {"text": "sometimes called Čiñeiˊ-ñew here",
                "resolved": "Čiñeiˊ-ñew = C+U+030C, i, U+0333 COMBINING DOUBLE "
                            "LOW LINE"}}
# An advisory and nothing else: a bare Tier-1 `g` on a dot-prone suffix, with
# `resolved` present so the notation arm stays quiet. `1-064` line 39 as its reader
# keyed it.
ADVISORY = {"39": {
    "text": "More uncommon is taˊɪrgɪn, a peculiar disease",
    "resolved": "taˊɪrgɪn = t, a, U+02CA MODIFIER LETTER ACUTE ACCENT, "
                "U+026A LATIN LETTER SMALL CAPITAL I, r, g, "
                "U+026A LATIN LETTER SMALL CAPITAL I, n",
}}
CLEAN = {"7": {"text": "an ordinary English line"}}


def run(tmp_path, capsys, lines):
    """One page through `main`, returning (exit code, the verdict section)."""
    from harness.cli import main

    d = tmp_path / "review" / "1-064"
    d.mkdir(parents=True)
    (d / "proposal.json").write_text(json.dumps({"lines": lines}),
                                     encoding="utf-8")
    code = main(["--root", str(tmp_path), "proposal", "check", "1-064",
                 "--json"])
    return code, json.loads(capsys.readouterr().out)["verdict"]


def test_the_verdict_row_reports_the_code_the_process_exits_with(tmp_path,
                                                                 capsys):
    code, v = run(tmp_path, capsys, DEFECT)
    assert code == 1 and v["exit"] == 1


def test_a_defect_gates_and_the_verdict_says_it_is_the_readers_to_fix(tmp_path,
                                                                      capsys):
    code, v = run(tmp_path, capsys, DEFECT)
    assert code == 1
    assert "1 gating issue" in v["means"] and "again" in v["means"]


def test_clean_and_advisory_only_share_an_exit_code_and_not_a_verdict(tmp_path,
                                                                      capsys):
    """The clean half; the advisory half is the next test."""
    clean_code, clean = run(tmp_path, capsys, CLEAN)
    assert clean_code == 0 and "clean" in clean["means"]


def test_an_advisory_alone_exits_zero_and_says_why(tmp_path, capsys):
    code, v = run(tmp_path, capsys, ADVISORY)
    assert code == 0
    assert "no defects" in v["means"]
    # A measurement, not a fault: a rare but correct form cannot be made common.
    assert "measurement" in v["means"] and "note" in v["means"]
    assert "clean" not in v["means"]


@pytest.mark.parametrize("lines,expect", [(CLEAN, 0), (ADVISORY, 0),
                                          (DEFECT, 1)])
def test_the_verdict_is_the_last_section_whatever_it_says(tmp_path, capsys,
                                                          lines, expect):
    from harness.cli import main

    d = tmp_path / "review" / "1-064"
    d.mkdir(parents=True)
    (d / "proposal.json").write_text(json.dumps({"lines": lines}),
                                     encoding="utf-8")
    assert main(["--root", str(tmp_path), "proposal", "check", "1-064",
                 "--json"]) == expect
    assert list(json.loads(capsys.readouterr().out))[-1] == "verdict"


def test_normalize_distinguishes_nothing_to_do_from_work_it_would_do(tmp_path,
                                                                     capsys):
    """It too exits 0 in two cases: an empty scan, and findings that do not block but
    that `--commit` would rewrite. This is the first."""
    from harness.cli import main

    assert main(["--root", str(tmp_path), "corpus", "normalize", "--all",
                 "--json"]) == 0
    v = json.loads(capsys.readouterr().out)["verdict"]
    assert v["exit"] == 0 and "clean" in v["means"]


def test_normalize_refuses_a_named_path_that_is_not_there(tmp_path, capsys):
    """The scoped walk intersects the corpus globs with what was named, so a mistyped
    path would otherwise read "clean" over no files. A ref tolerates absence: it fans
    out to several candidate files and no page holds them all."""
    from harness.cli import main

    (tmp_path / "review" / "2-999").mkdir(parents=True)
    (tmp_path / "review" / "2-999" / "decision.json").write_text(
        '{"ref": "2-999", "lines": {}}', encoding="utf-8")

    assert main(["--root", str(tmp_path), "corpus", "normalize",
                 "review/2-998/decision.json", "--json"]) == 2
    assert main(["--root", str(tmp_path), "corpus", "normalize",
                 "review/2-999/decision.json", "--json"]) == 0
    capsys.readouterr()
    # The page's `proposal.json`, `gt/fig/` and `tei/` members are all absent.
    assert main(["--root", str(tmp_path), "corpus", "normalize",
                 "2-999", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["normalize"]["files"] == 1
