"""The three model-training tracks as one record, and the little that generalizes.

**Imports nothing from this package**: `zones`, `figures` and `recognize` read their
constants from here, and an import back would close a loop (`test_leaf_modules.py`).

It is a registry, as `farms.py` is, so that one command can say which tracks have a
split, a laid-out set, an installed model.

**The split helpers are deliberately NOT merged.** `zones.load_splits`/`set_split` carry
a **seven**-value vocabulary (`TEXT_SPLITS + LEAF_KINDS`) and sweep all seven lists on a
re-mark; `figures`' carry two. The record names the store, and each track keeps its own
helpers.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Track:
    """One model this project trains, from its ground-truth store to its install.

    `trainer` is `ketos`'s subcommand: `segtrain` trains a region segmenter off ALTO
    geometry and `train` a line recognizer off ALTO text, with different flags entirely.

    `mz_store` is **what `score` reads**: the comparison is store against store.

    `default_model` is where `install --commit` puts the winner and where every
    downstream verb looks for it. The suffixes differ because of what each consumer
    loads; do not tidy them.
    """

    name: str            # the CLI token
    workdir: str         # train/zones-seg …
    modeldir: str        # models/zones-seg …
    model_name: str      # zones-seg | fig-seg | text-rec
    default_model: str   # modeldir/model_name.{safetensors,mlmodel}
    split_store: str     # gt/zones | gt/fig | gt/ocr
    mz_store: str        # what `score` compares against
    fraction: float      # the default share `remark-eval` moves or mints
    trainer: str         # ketos subcommand: segtrain | train

    @property
    def datadir(self) -> str:
        """What `ketos` reads: a raster link and an ALTO per page, plus the lists. Kept
        apart from `model/`, so no glob over the training set picks up a checkpoint."""
        return f"{self.workdir}/data"

    @property
    def rundir(self) -> str:
        return f"{self.workdir}/model"


ZONES = Track(
    name="zones", workdir="train/zones-seg", modeldir="models/zones-seg",
    model_name="zones-seg",
    default_model="models/zones-seg/zones-seg.safetensors",
    split_store="gt/zones", mz_store="mz/zones", fraction=0.20,
    trainer="segtrain")

FIG = Track(
    name="fig", workdir="train/fig-seg", modeldir="models/fig-seg",
    model_name="fig-seg",
    default_model="models/fig-seg/fig-seg.safetensors",
    split_store="gt/fig", mz_store="mz/fig", fraction=0.20,
    trainer="segtrain")

#: `fraction` is 0.10, not a fifth: the recognizer splits pages too but is measured in
#: *lines*, and 10% of the corpus is already ~3,000 eval lines.
OCR = Track(
    name="ocr", workdir="train/text-rec", modeldir="models/text-rec",
    model_name="text-rec",
    default_model="models/text-rec/text-rec.safetensors",
    split_store="gt/ocr", mz_store="mz/ocr", fraction=0.10,
    trainer="train")

TRACKS = (ZONES, FIG, OCR)
BY_NAME = {t.name: t for t in TRACKS}
NAMES = tuple(t.name for t in TRACKS)

#: The per-action pools: which tracks each `train` action accepts.
SPLITTABLE = NAMES
ASSEMBLABLE = NAMES
#: `ocr` is absent from both because neither action is implemented for it.
INSTALLABLE = ("zones", "fig")
SCORABLE = ("zones", "fig")
#: `ketos segtrain --resize new` renumbers the output layer, so the zone segmenter's
#: classes can come back in any order. `remap` puts the learned names back.
REMAPPABLE = ("zones",)


#: The effective defaults for the track-specific flags on `train`.
#:
#: One flag serves a pool of tracks, so the parser must leave it `default=None`, and the
#: default is applied from here.
#:
#: `DECODE` must equal the defaults of `zones.score`, `predicted_zones` and
#: `install_model`, or `install` and `score` report different figures for one checkpoint
#: (undecoded, 61.3% precision against 90.8%).
#: `test_every_default_decoder_is_the_same_decoder` holds them equal.
DECODE = "dp"
MIN_IOU = 0.5
BATCH = 8


def next_run(track: Track, root: Path = Path(".")) -> str:
    """A fresh `run-N` under the track's `model/`, never reused.

    Each run needs its own directory: `ketos` names its output
    `best_<score>.safetensors`, so two runs that scored alike in one directory would be
    one file.
    """
    n = 1
    while (Path(root) / track.rundir / f"run-{n}").exists():
        n += 1
    return f"run-{n}"
