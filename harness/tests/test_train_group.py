"""The `train` group: the registry, the pools and the refusals.

One group serves three tracks, so each flag only some of them can use must exit 2 on
the others: `--batch` is ocr's, `--min-iou` fig's, `--model`/`--decode`/`--jobs` zones'.
"""
from __future__ import annotations

import pytest

from harness import figures as F
from harness import recognize as R
from harness import train as T
from harness import zones as Z
from harness.cli import build_parser, main
from harness.cli._common import RENAMED_ACTIONS, _actions

# ---------------------------------------------------------------- the registry

def test_the_record_reproduces_every_constant_it_replaced():
    """A difference here is a training set laid out somewhere else or a model installed
    under another name."""
    assert (Z.WORKDIR, Z.DATADIR, Z.RUNDIR) == (
        "train/zones-seg", "train/zones-seg/data", "train/zones-seg/model")
    assert Z.MODELDIR == "models/zones-seg"
    assert Z.DEFAULT_MODEL == "models/zones-seg/zones-seg.safetensors"

    assert (F.WORKDIR, F.DATADIR, F.RUNDIR) == (
        "train/fig-seg", "train/fig-seg/data", "train/fig-seg/model")
    assert F.MODELDIR == "models/fig-seg"
    assert F.MODEL_NAME == "fig-seg"
    assert F.DEFAULT_MODEL == "models/fig-seg/fig-seg.safetensors"

    assert (R.WORKDIR, R.DATADIR, R.RUNDIR) == (
        "train/text-rec", "train/text-rec/data", "train/text-rec/model")
    assert R.MODELDIR == "models/text-rec"
    assert R.MODEL_NAME == "text-rec"
    assert R.INSTALLED_MODEL == "models/text-rec/text-rec.safetensors"
    assert R.SPLIT_STORE == "gt/ocr"


def test_the_farm_registry_reads_its_train_path_from_the_record():
    """`farms` imports from `train`, never the reverse."""
    from harness import farms

    assert farms.TRAIN_WORK == T.ZONES.workdir
    assert farms.TRAIN_DATA == T.ZONES.datadir


def test_every_track_installs_what_ketos_writes():
    """`ketos` saves its best checkpoint as `.safetensors`, and both the segmenters'
    loader and the recognizer's read it."""
    assert all(t.default_model.endswith(".safetensors") for t in T.TRACKS)


def test_the_recognizer_holds_back_less_and_says_why():
    """The recognizer trains on lines, and a tenth of the pages already holds back
    thousands."""
    assert (T.ZONES.fraction, T.FIG.fraction, T.OCR.fraction) == (0.20, 0.20, 0.10)


def test_next_run_allocates_a_fresh_directory(tmp_path):
    """`ketos` names its output `best_<score>.safetensors`, so two runs sharing a
    directory and a score would be one file."""
    assert T.next_run(T.ZONES, tmp_path) == "run-1"
    (tmp_path / T.ZONES.rundir / "run-1").mkdir(parents=True)
    assert T.next_run(T.ZONES, tmp_path) == "run-2"
    # Per track, not per repo.
    assert T.next_run(T.FIG, tmp_path) == "run-1"


# ---------------------------------------------------------------- the pools

def test_the_pools_only_promise_actions_that_exist():
    """`install` and `score` are not implemented for `ocr`, whose recognizer has never
    been trained."""
    assert T.INSTALLABLE == ("zones", "fig") and "ocr" not in T.INSTALLABLE
    assert T.SCORABLE == ("zones", "fig") and "ocr" not in T.SCORABLE
    assert T.REMAPPABLE == ("zones",)
    assert T.SPLITTABLE == T.ASSEMBLABLE == ("zones", "fig", "ocr")


@pytest.mark.parametrize("act,pool", [
    ("remark-eval", T.SPLITTABLE), ("assemble", T.ASSEMBLABLE),
    ("install", T.INSTALLABLE), ("score", T.SCORABLE), ("remap", T.REMAPPABLE)])
def test_each_action_declares_its_own_pool(act, pool):
    """The parser's `click.Choice` is the pool."""
    cmd = _actions(build_parser())[("train", act)]
    got = next(p for p in cmd.params if p.name == "track")
    assert tuple(got.type.choices) == pool


def test_a_track_outside_the_pool_is_a_usage_error():
    assert main(["train", "remap", "fig"]) == 2
    assert main(["train", "score", "ocr"]) == 2
    assert main(["train", "install", "ocr", "x.safetensors"]) == 2


# ---------------------------------------------------------------- the refusals

@pytest.mark.parametrize("argv", [
    ["train", "assemble", "zones", "--batch", "8"],
    ["train", "assemble", "fig", "--batch", "8"],
    ["train", "assemble", "zones", "--right-lines", "0"],
    ["train", "assemble", "fig", "--right-lines", "0"],
    ["train", "assemble", "zones", "--epochs", "2"],
    ["train", "assemble", "fig", "--epochs", "2"],
    ["train", "score", "fig", "--model", "x.safetensors"],
    ["train", "score", "fig", "--decode", "raw"],
    ["train", "score", "fig", "--jobs", "2"],
    ["train", "score", "zones", "--min-iou", "0.5"],
    ["train", "install", "fig", "x.safetensors", "--jobs", "2"],
])
def test_a_flag_the_track_cannot_use_exits_2(argv):
    """Ignoring the flag would lay out a training set under a setting nothing read."""
    assert main(argv) == 2


def test_the_refusal_names_the_tracks_that_do_accept_it(capsys):
    main(["train", "assemble", "zones", "--batch", "8"])
    err = capsys.readouterr()
    assert "--batch" in (err.err + err.out)
    assert "ocr only" in (err.err + err.out)


def test_score_fig_refuses_model_rather_than_ignoring_it(capsys):
    """`--model` means "segment this in memory". The figure track always compares
    `mz/fig/` with `gt/fig/`, so a report would name a checkpoint nothing opened."""
    assert main(["train", "score", "fig", "--model", "x.safetensors"]) == 2
    out = capsys.readouterr()
    assert "zones only" in (out.err + out.out)


# ---------------------------------------------------------------- migration

@pytest.mark.parametrize("old,new", [
    (("zones", "assemble"), "train assemble zones"),
    (("zones", "score"), "train score zones"),
    (("zones", "install"), "train install zones"),
    (("zones", "remap"), "train remap zones"),
    (("zones", "remark-eval"), "train remark-eval zones"),
    (("fig", "assemble"), "train assemble fig"),
    (("fig", "score"), "train score fig"),
    (("fig", "install"), "train install fig"),
    (("fig", "remark-eval"), "train remark-eval fig"),
    (("ocr", "assemble"), "train assemble ocr"),
    (("ocr", "remark-eval"), "train remark-eval ocr"),
    (("zones", "mark"), "train mark zones"),
    (("zones", "diff"), "train diff zones"),
])
def test_every_moved_spelling_names_its_replacement(old, new):
    """Click answers a removed action with only "No such command"."""
    assert RENAMED_ACTIONS[old] == new
    assert ("train", new.split()[1]) in _actions(build_parser())


def test_the_moved_actions_are_gone_from_their_old_groups():
    live = _actions(build_parser())
    for group, act in RENAMED_ACTIONS:
        if group in ("zones", "fig", "ocr"):
            assert (group, act) not in live, f"{group} {act} still exists"


def test_a_repeatable_flag_not_given_stops_no_track():
    from types import SimpleNamespace

    from harness.cli._train import _track_only
    _track_only(SimpleNamespace(track="ocr", also=()), {"also": ("--also", "zones")})
    with pytest.raises(ValueError, match="--also does not apply"):
        _track_only(SimpleNamespace(track="ocr", also=("x=1",)), {"also": ("--also", "zones")})
