"""Naming several pages at once: the output rule, the refusals, the up-front check.

`test_cli_surface.py` gates that every ref positional is plural. Here:

- one ref emits the single-page shape the documentation shows;
- several pool into one table with `ref` first and one key set across rows, because TOON
  collapses a uniform record list and degrades on a ragged one;
- refusals come before any work.
"""
from __future__ import annotations

import json
from pathlib import Path

from harness.cli import main

ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"


def _alto(root: Path, store: str, ref: str, texts=("one", "two")) -> Path:
    """A minimal `ocr predict`-shaped page: geometry, one `String` per line."""
    p = root / store / f"chukchi-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = "".join(
        f'<TextLine ID="l{i}" HPOS="100" VPOS="{200 + i * 60}" WIDTH="1700" '
        f'HEIGHT="50" BASELINE="100 {245 + i * 60} 1800 {245 + i * 60}">'
        f'<Shape><Polygon POINTS="100 {200 + i * 60} 1800 {250 + i * 60}"/></Shape>'
        f'<String CONTENT="{t}" HPOS="100" VPOS="{200 + i * 60}" WIDTH="1700" '
        f'HEIGHT="50"/></TextLine>'
        for i, t in enumerate(texts, 1))
    p.write_text(f'<alto xmlns="{ALTO_NS}"><Layout><Page><PrintSpace>'
                 f'<TextBlock ID="r1">{lines}</TextBlock>'
                 "</PrintSpace></Page></Layout></alto>", encoding="utf-8")
    return p


def _proposal(root: Path, ref: str, texts=("one", "two")) -> Path:
    p = root / "review" / ref / "proposal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(
        {"ref": ref,
         "lines": {str(i): {"text": t} for i, t in enumerate(texts)}}),
        encoding="utf-8")
    return p


def _run(capsys, *argv) -> tuple[int, str, str]:
    """Exit code, stdout, stderr: `readouterr` drains both streams at once."""
    code = main(list(argv))
    cap = capsys.readouterr()
    return code, cap.out, cap.err


# ------------------------------------------------------------- the output rule

def test_one_ref_emits_what_it_always_did(tmp_path, capsys):
    """No `ref` column and no pooling: the documented single-page shape."""
    _alto(tmp_path, "gt/ocr", "1-048")
    code, out, _err = _run(capsys, "ocr", "lines", "1-048", "--store", "gt",
                     "--root", str(tmp_path))
    assert code == 0
    header = out.splitlines()[0]
    assert header.startswith("[2]{index,")     # first field is the record's own
    assert "ref" not in header.split("{", 1)[1].split(",")[0]


def test_several_refs_pool_with_ref_first(tmp_path, capsys):
    for ref in ("1-048", "1-049"):
        _alto(tmp_path, "gt/ocr", ref)
    code, out, _err = _run(capsys, "ocr", "lines", "1-048", "1-049", "--store", "gt",
                     "--root", str(tmp_path))
    assert code == 0
    header = out.splitlines()[0]
    assert header.startswith("[4]{ref,"), header
    # The nested form TOON falls back to on ragged rows.
    assert "- ref:" not in out


def test_all_pools_even_when_it_matches_one_page(tmp_path, capsys):
    """The shape follows what was asked for, not what the store happens to hold."""
    _alto(tmp_path, "gt/ocr", "1-048")
    code, out, _err = _run(capsys, "ocr", "lines", "--all", "--store", "gt",
                     "--root", str(tmp_path))
    assert code == 0
    assert out.splitlines()[0].startswith("[2]{ref,")


def test_a_scalar_list_field_is_joined_into_the_cell(capsys):
    """A list of bare strings joins with spaces rather than getting its own table."""
    from argparse import Namespace

    from harness.cli._common import out_per_ref

    out_per_ref(Namespace(json=False),
                [("1-048", {"n": 1, "hits": []}),
                 ("1-049", {"n": 2, "hits": ["x", "y"]})])
    out = capsys.readouterr().out
    assert "[2]{ref,n,hits}" in out
    assert "1-049,2,x y" in out
    assert "# hits" not in out


def test_a_report_with_list_fields_splits_into_tables(tmp_path, capsys):
    """Counts in the row, each list its own ref-keyed table."""
    from argparse import Namespace

    from harness.cli._common import out_per_ref

    out_per_ref(Namespace(json=False),
                       [("1-048", {"n": 1, "hits": []}),
                        ("1-049", {"n": 2, "hits": [{"line": 3}]})])
    out = capsys.readouterr().out
    assert "[2]{ref,n,hits}" in out            # the counts row
    assert "1-049,2,1" in out
    assert "# hits" in out                     # the detail, under its own heading
    assert "[1]{ref,line}" in out


def test_a_list_field_absent_from_the_first_page_is_still_split(capsys):
    """The field set is decided over every payload: a list field that reached `_pool`
    unsplit would trip its guard after every page had been computed."""
    from argparse import Namespace

    from harness.cli._common import out_per_ref

    out_per_ref(Namespace(json=False),
                [("1-048", {"n": 1}),
                 ("1-049", {"n": 2, "hits": [{"line": 3}]})])
    out = capsys.readouterr().out
    assert "# hits" in out
    assert "[1]{ref,line}" in out


def test_sub_tables_follow_field_order_not_set_iteration(capsys):
    """Python randomises string hashing per process, so a `set` of the fields would
    reorder the blocks between runs."""
    from argparse import Namespace

    from harness.cli._common import out_per_ref

    keys = ["zulu", "alpha", "mike", "bravo"]
    out_per_ref(Namespace(json=False),
                [("1-048", {k: [{"i": 1}] for k in keys}),
                 ("1-049", {k: [{"i": 2}] for k in keys})])
    out = capsys.readouterr().out
    assert [ln[2:] for ln in out.splitlines() if ln.startswith("# ")] == keys


def test_proposal_check_pools_across_refs(tmp_path, capsys):
    """Its detectors share one key set, so several pages make one table."""
    for ref, text in (("1-048", "dances.¹ The woman"), ("1-049", "Ye'rgɪn")):
        d = tmp_path / "review" / ref
        d.mkdir(parents=True)
        (d / "proposal.json").write_text(json.dumps(
            {"lines": {"1": {"text": text, "resolved": ""}}}), encoding="utf-8")
    code, out, _err = _run(capsys, "reading", "check", "1-048", "1-049",
                           "--root", str(tmp_path))
    # The bare suffix is an advisory and would not have gated alone.
    assert code == 1
    # Four detectors under one header: footnote (page-level), apostrophe, bare suffix,
    # notation with no `resolved`.
    assert out.splitlines()[0].endswith(
        "{ref,line,issue,severity,token,context,detail}:"), out
    assert "- ref:" not in out                         # never the nested form


# --------------------------------------------------------------- the refusals

def test_a_bad_ref_refuses_before_anything_is_emitted(tmp_path, capsys):
    """A refusal arriving after pages of output is the least likely to be read."""
    _alto(tmp_path, "gt/ocr", "1-048")
    code, out, _err = _run(capsys, "ocr", "lines", "1-048", "48", "--store", "gt",
                     "--root", str(tmp_path))
    assert code == 2
    assert out == ""


def test_refs_and_all_together_are_a_usage_error(tmp_path, capsys):
    _alto(tmp_path, "gt/ocr", "1-048")
    code, _out, err = _run(capsys, "ocr", "lines", "1-048", "--all", "--store", "gt",
                   "--root", str(tmp_path))
    assert code == 2


def test_naming_nothing_is_a_usage_error_that_says_all(tmp_path, capsys):
    code, _out, err = _run(capsys, "ocr", "lines", "--store", "gt", "--root", str(tmp_path))
    assert code == 2
    assert "--all" in err


def test_a_per_page_flag_refuses_a_second_ref(tmp_path, capsys):
    """With `--out`, the second page would overwrite the first's images."""
    for ref in ("1-048", "1-049"):
        _alto(tmp_path, "gt/ocr", ref)
    code, _out, err = _run(capsys, "reading", "codepoints", "1-048", "1-049", "22",
                           "--root", str(tmp_path))
    assert code == 2

    # `reading sheets` takes a line selection positionally, so `1-049` could be read as
    # lines 1 through 49 of `1-048`.
    code, _out, err = _run(capsys, "reading", "sheets", "1-048", "1-049", "--store", "gt",
                   "--out", str(tmp_path / "x"), "--root", str(tmp_path))
    assert code == 2
    assert "one ref at a time" in err


def test_path_refuses_a_second_ref(tmp_path, capsys):
    for ref in ("1-048", "1-049"):
        _proposal(tmp_path, ref)
    code, _out, err = _run(capsys, "reading", "check", "1-048", "1-049",
                   "--path", str(tmp_path / "review" / "1-048" / "proposal.json"),
                   "--root", str(tmp_path))
    assert code == 2


# -------------------------------------------------------------- the exit code

def test_exit_is_the_worst_across_refs(tmp_path, capsys):
    _proposal(tmp_path, "1-048", texts=("clean text",))
    _proposal(tmp_path, "1-049", texts=("has an ' apostrophe",))
    clean, _o1, _e1 = _run(capsys, "reading", "check", "1-048", "--root", str(tmp_path))
    dirty, _o2, _e2 = _run(capsys, "reading", "check", "1-049", "--root", str(tmp_path))
    both, _o3, _e3 = _run(capsys, "reading", "check", "1-048", "1-049",
                   "--root", str(tmp_path))
    assert (clean, dirty) == (0, 1)
    assert both == 1


# ------------------------------------------------- what the sweep must not do

def test_a_named_exempt_page_still_predicts(tmp_path):
    """Naming a ref means that page, even where a human ruled it not a text page. Several
    named refs go through `predict_all`, so the models load once, and `named=` carries
    the override there."""
    from harness import zones as Z

    (tmp_path / "gt" / "zones").mkdir(parents=True)
    (tmp_path / "gt" / "zones" / "_plate.lst").write_text(
        "gt/zones/chukchi-1-048.xml\n", encoding="utf-8")
    splits = Z.load_splits(tmp_path)
    assert splits.get("1-048") == "plate"

    assert Z.predict_skip("1-048", tmp_path, splits=splits) == \
        "ruled not a text page"
    assert Z.predict_skip("1-048", tmp_path, splits=splits, single=True) != \
        "ruled not a text page"


def test_restore_skips_a_page_whose_ground_truth_is_newer(tmp_path):
    """A named page's `restore` refuses a target already holding text, which would refuse
    the whole store in a sweep. So `--all` asks whether the decision is newer than the
    ground truth it produced, and `--force` ignores even that."""
    import os

    from harness.review import restore_skip

    dec = tmp_path / "review" / "1-048" / "decision.json"
    dec.parent.mkdir(parents=True)
    dec.write_text("{}", encoding="utf-8")
    gt = tmp_path / "gt" / "ocr" / "chukchi-1-048.xml"
    gt.parent.mkdir(parents=True)
    gt.write_text("<alto/>", encoding="utf-8")

    os.utime(gt, (2_000_000_000, 2_000_000_000))      # gt newer than the decision
    assert restore_skip("1-048", tmp_path) == \
        "ground truth is already newer than the decision"
    assert restore_skip("1-048", tmp_path, force=True) == ""

    os.utime(dec, (2_100_000_000, 2_100_000_000))     # re-adjudicated since
    assert restore_skip("1-048", tmp_path) == ""


def test_restore_skip_is_silent_about_a_page_with_no_decision(tmp_path):
    from harness.review import restore_skip

    assert restore_skip("1-048", tmp_path) == "no decisions"


# ------------------------------------------------ the mixed positional list

def test_normalize_takes_refs_and_paths_in_one_list(tmp_path, capsys):
    """Anything that does not parse as a `PP-NNN` ref is taken as a path."""
    _alto(tmp_path, "gt/ocr", "1-048")
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "lexicon_extra.txt").write_text("plain\n", encoding="utf-8")
    code, out, _err = _run(capsys, "corpus", "normalize", "1-048",
                     "config/lexicon_extra.txt", "--root", str(tmp_path))
    assert code == 0
    assert "files: 2" in out


def test_normalize_scopes_a_named_ref_to_its_own_proposal(tmp_path, capsys):
    """A named ref covers `proposal.json` where `--all` does not, on purpose: an
    already-restored page's proposal keeps apostrophe hits that can never be resolved,
    which would be permanent noise in a corpus-wide gate."""
    # Counted before and after, not against a literal: the fixture text holds other
    # scoped files.
    _, out_before, _ = _run(capsys, "corpus", "normalize", "--all", "--root", str(tmp_path))
    _proposal(tmp_path, "1-048")
    named, out_named, _en = _run(capsys, "corpus", "normalize", "1-048",
                            "--root", str(tmp_path))
    swept, out_swept, _es = _run(capsys, "corpus", "normalize", "--all",
                            "--root", str(tmp_path))
    assert (named, swept) == (0, 0)
    assert "files: 1" in out_named
    count = lambda out: next(ln for ln in out.splitlines() if ln.startswith("files:"))  # noqa: E731
    assert count(out_swept) == count(out_before)
