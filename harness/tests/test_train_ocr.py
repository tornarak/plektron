"""The recognizer's training set, where it differs from the segmentation tracks' and a
mistake would be invisible.

- The split unit is the page, not the line: lines off one leaf share its ink and wear.
- The raster is the blot, because that is what `lines predict` reads.
- An unmarked page is in neither list, or the training set would grow between a
  `remark-eval` and a run.
- A `gt/lines/` correction is not in the ALTO, so `ketos compile` cannot see it.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import write_project, write_scan

from harness import recognize as R
from harness import zones as zn
from harness.layout import stem

ALTO = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Description><sourceImageInformation><fileName>chukchi-{ref}.png</fileName>
  </sourceImageInformation></Description>
  <Layout><Page ID="p" WIDTH="600" HEIGHT="800"><PrintSpace
    HPOS="0" VPOS="0" WIDTH="600" HEIGHT="800">
    <TextBlock ID="b1" HPOS="50" VPOS="100" WIDTH="500" HEIGHT="200">{lines}
    </TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""
LINE = """
      <TextLine ID="l{n}" HPOS="50" VPOS="{y}" WIDTH="500" HEIGHT="40"
                BASELINE="50 {b} 550 {b}">
        <Shape><Polygon POINTS="50 {y} 550 {y} 550 {b} 50 {b}"/></Shape>
        <String CONTENT="{text}"/>
      </TextLine>"""


def write_page(root: Path, ref: str, texts: list[str],
               store: str = R.GTDIR) -> Path:
    """One page in `gt/ocr/`, with a raster and a blot beside it."""
    lines = "".join(
        LINE.format(n=i, y=100 + i * 50, b=140 + i * 50, text=t)
        for i, t in enumerate(texts, 1))
    p = root / store / f"{stem(root)}-{ref}.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(ALTO.format(ref=ref, lines=lines).replace("chukchi-", f"{stem(root)}-"),
                 encoding="utf-8")
    write_scan(root, ref, size=(600, 800))
    blot = zn.blot_dir(root) / f"{stem(root)}-{ref}.png"
    blot.parent.mkdir(parents=True, exist_ok=True)
    if not blot.exists():
        blot.symlink_to((root / "scans" / f"{stem(root)}-{ref}.png").resolve())
    return p


@pytest.fixture
def root(tmp_path: Path) -> Path:
    for ref in ("1-021", "1-031", "2-014", "2-020", "3-009"):
        write_page(tmp_path, ref, ["one line", "and another"])
    return tmp_path


# --------------------------------------------------------------- the split


def test_every_keyed_page_is_marked_and_the_holdout_is_whole_pages(root):
    R.remark_eval(root, 0.40, commit=True)
    marks = R.rec_splits(root)
    assert len(marks) == 5
    assert set(marks.values()) <= {"train", "eval"}


def test_the_split_is_stratified_per_part(root):
    """A part is a separate volume with its own press run, and a pooled draw can miss
    one."""
    R.remark_eval(root, 0.50, commit=True)
    marks = R.rec_splits(root)
    held = {r.split("-")[0] for r, s in marks.items() if s == "eval"}
    assert held == {"1", "2"}, "one of each two-page part, none from the singleton"


def test_a_mark_already_made_is_never_moved(root):
    from harness.figures import set_split
    set_split("1-021", "eval", root, R.SPLIT_STORE)
    R.remark_eval(root, 1.0, commit=True)
    assert R.rec_splits(root)["1-021"] == "eval"
    rep = R.remark_eval(root, 1.0, commit=True)
    assert rep["newly_marked"] == 0 and rep["already_marked"] == 5


def test_preview_writes_nothing(root):
    rep = R.remark_eval(root, 0.40)
    assert rep["committed"] is False
    assert R.rec_splits(root) == {}


# ------------------------------------------------------------ the layout


def test_the_raster_is_the_blot_not_the_raw_scan(root):
    """`train assemble fig` links the raw scan; this must not."""
    R.remark_eval(root, 0.0, commit=True)
    blot = zn.blot_dir(root) / "chukchi-1-021.png"
    blot.unlink()
    blot.write_bytes(b"a distinct blot")
    R.assemble(root)
    link = root / R.DATADIR / "chukchi-1-021.png"
    assert link.resolve() == blot.resolve()
    assert link.resolve() != (root / "scans/chukchi-1-021.png").resolve()


def test_a_page_with_no_blot_is_refused_not_substituted(root):
    R.remark_eval(root, 0.0, commit=True)
    (zn.blot_dir(root) / "chukchi-2-014.png").unlink()
    rep = R.assemble(root)
    assert rep["missing_blot"] == "2-014"
    assert not (root / R.DATADIR / "chukchi-2-014.xml").exists()


def test_an_unmarked_page_is_in_neither_list(root):
    from harness.figures import set_split
    for ref in ("1-021", "1-031"):
        set_split(ref, "train", root, R.SPLIT_STORE)
    rep = R.assemble(root)
    assert rep["train_pages"] == 2 and rep["eval_pages"] == 0
    assert set(rep["unmarked"].split()) == {"2-014", "2-020", "3-009"}


def test_the_lists_are_relative_and_unresolved(root):
    """Resolving would follow the symlink back into `gt/ocr/` and compile the store."""
    R.remark_eval(root, 0.0, commit=True)
    R.assemble(root)
    listed = (root / R.DATADIR / "train.lst").read_text().split()
    assert listed and all(p.startswith(R.DATADIR) for p in listed)
    assert not any(R.GTDIR in p for p in listed)


def test_the_alto_is_linked_from_the_ground_truth_store(root):
    R.remark_eval(root, 0.0, commit=True)
    R.assemble(root)
    link = root / R.DATADIR / "chukchi-1-021.xml"
    assert link.is_symlink()
    assert link.resolve() == R.alto_for("1-021", root, R.GTDIR).resolve()


def test_the_eval_manifest_names_the_dataset_and_not_the_pages(root):
    """kraken's `-e` takes a file of paths; the training set is a positional argument
    and needs none."""
    R.remark_eval(root, 1.0, commit=True)
    R.assemble(root)
    mft = (root / R.DATADIR / "eval.mft").read_text().split()
    assert mft == [f"{R.DATADIR}/eval.arrow"]


def test_assemble_clears_a_previous_layout(root):
    R.remark_eval(root, 0.0, commit=True)
    R.assemble(root)
    stale = root / R.DATADIR / "chukchi-9-999.xml"
    stale.write_text("stale")
    R.assemble(root)
    assert not stale.exists()


# ------------------------------------------------- what the counts mean


def test_empty_lines_are_not_counted_because_ketos_skips_them(root):
    write_page(root, "1-050", ["text here", "", "  "])
    R.remark_eval(root, 0.0, commit=True)
    rep = R.assemble(root)
    assert rep["train_lines"] == 5 * 2 + 1


def test_a_correction_is_counted_apart_and_does_not_train(root):
    from conftest import add_lines
    R.remark_eval(root, 0.0, commit=True)
    before = R.assemble(root)["train_lines"]
    add_lines(root, "1-021", [{"x0": 50, "y0": 400, "x1": 550, "y1": 430}])
    rep = R.assemble(root)
    assert rep["corrections_excluded"] == 1
    assert rep["train_lines"] == before


# ------------------------- training on what the machine's draft got wrong


def _texts(root: Path, ref: str) -> list[str]:
    """What `ketos compile` would be given for a page."""
    from lxml import etree
    tree = etree.parse(str(root / R.DATADIR / f"chukchi-{ref}.xml"))
    return [s.get("CONTENT") for s in tree.iter("{*}String")]


@pytest.fixture
def drafted(tmp_path: Path) -> Path:
    """Two training pages and a held-out one, each with one line of three misread."""
    from harness.figures import set_split
    for ref, split in (("1-021", "train"), ("1-031", "train"), ("2-014", "eval")):
        write_page(tmp_path, ref, ["plain", "Čeˊñe", "also plain"])
        write_page(tmp_path, ref, ["plain", "Če'ñe", "also plain"], store=R.MZDIR)
        set_split(ref, split, tmp_path, R.SPLIT_STORE)
    return tmp_path


def test_only_misread_lines_train_when_no_right_ones_are_asked_for(drafted):
    rep = R.assemble(drafted, right_lines=0)
    assert _texts(drafted, "1-021") == _texts(drafted, "1-031") == ["Čeˊñe"]
    assert rep["train_lines"] == 2 and rep["right_left_out"] == 4


def test_the_held_out_pages_stay_whole(drafted):
    """Or the score covers the hard lines alone, and compares with no other model's."""
    rep = R.assemble(drafted, right_lines=0)
    assert _texts(drafted, "2-014") == ["plain", "Čeˊñe", "also plain"]
    assert rep["eval_lines"] == 3


def test_a_share_of_the_right_lines_is_the_same_on_every_run(drafted):
    def laid():
        rep = R.assemble(drafted, right_lines=2)
        assert rep["train_lines"] == 4 and rep["right_left_out"] == 2
        return _texts(drafted, "1-021"), _texts(drafted, "1-031")
    assert laid() == laid()


def test_laying_out_part_of_a_page_leaves_the_ground_truth_alone(drafted):
    """The work directory otherwise holds links into `gt/ocr/`."""
    store = R.alto_for("1-021", drafted, R.GTDIR)
    before = store.read_bytes()
    R.assemble(drafted)
    R.assemble(drafted, right_lines=0)
    assert store.read_bytes() == before
    assert not (drafted / R.DATADIR / "chukchi-1-021.xml").is_symlink()


def test_a_line_end_read_as_a_not_sign_was_misread(drafted):
    """`lines._line_text` folds CATMuS's `¬` into the hyphen; here it is the mistake."""
    write_page(drafted, "1-021", ["plain", "bro-"])
    write_page(drafted, "1-021", ["plain", "bro¬"], store=R.MZDIR)
    R.assemble(drafted, right_lines=0)
    assert _texts(drafted, "1-021") == ["bro-"]


def test_a_page_with_no_draft_trains_whole_and_one_with_no_mistake_not_at_all(drafted):
    """Nothing says an undrafted line was read right. A page of none is not listed."""
    R.alto_for("1-021", drafted, R.MZDIR).unlink()
    write_page(drafted, "1-031", ["plain", "Čeˊñe", "also plain"], store=R.MZDIR)
    rep = R.assemble(drafted, right_lines=0)
    assert rep["train_lines"] == 3 and rep["train_pages"] == 1
    listed = (drafted / R.DATADIR / "train.lst").read_text().split()
    assert listed == [f"{R.DATADIR}/chukchi-1-021.xml"]


def test_the_report_names_the_model_whose_mistakes_were_chosen(drafted):
    """A later sweep by another recognizer changes which lines these are."""
    p = R.alto_for("1-021", drafted, R.MZDIR)
    step = ("harness: 1; kind: model; step: harness lines predict; label: recognition; "
            "version: kraken 7.0.3; model: models/some.mlmodel; sha256: abc; device: cpu")
    p.write_text(p.read_text(encoding="utf-8").replace(
        "</Description>",
        f'<Processing ID="OCR_1"><processingStepSettings>{step}</processingStepSettings>'
        "</Processing></Description>"), encoding="utf-8")
    assert R.assemble(drafted, right_lines=0)["drafted_by"] == "models/some.mlmodel"


# ------------------------------------------ a page off a PDF's text layer


def _layered(root: Path, ref: str) -> None:
    """Three lines of words in blocks of ink, the boxes a text layer's: the first stops short
    of its dash, the second is right, the third stands on the second line's ink."""
    import numpy as np
    from PIL import Image
    from test_linefit import set_line
    texts = ["aaa aa aaaa —", "aa aaaaa aa aaa", "aaaaaa a a aaaa"]
    p = write_page(root, ref, texts)
    ink = np.zeros((800, 600), bool)
    ends = [set_line(ink, t, 60, 200 + 100 * i) for i, t in enumerate(texts)]
    blot = zn.blot_dir(root) / f"chukchi-{ref}.png"
    blot.unlink()
    Image.fromarray(~ink).save(blot)
    from lxml import etree
    tree = etree.parse(str(p))
    for tl, (x1, foot) in zip(tree.iter("{*}TextLine"),
                              [(ends[0] - 50, 200), (ends[1], 300), (ends[2], 305)],
                              strict=True):
        for k, v in (("HPOS", 58), ("VPOS", foot - 34), ("WIDTH", x1 - 58), ("HEIGHT", 42)):
            tl.set(k, str(v))
    step = ("harness: 1; kind: model; step: harness lines import; "
            "label: text layer of the source PDF; version: v; model: a.pdf; sha256: abc")
    p.write_text(etree.tostring(tree, encoding="unicode").replace(
        "</Description>", f'<Processing ID="OCR_1"><processingStepSettings>{step}'
        "</processingStepSettings></Processing></Description>"), encoding="utf-8")


def test_a_text_layers_line_is_fitted_to_its_ink_in_the_copy_alone(tmp_path):
    from lxml import etree
    _layered(tmp_path, "1-021")
    R.remark_eval(tmp_path, 0.0, commit=True)
    store = R.alto_for("1-021", tmp_path, R.GTDIR)
    before = store.read_bytes()
    rep = R.assemble(tmp_path)
    tls = {t.get("ID"): t for t in etree.parse(
        str(tmp_path / R.DATADIR / "chukchi-1-021.xml")).iter("{*}TextLine")}
    was = {t.get("ID"): t for t in etree.parse(str(store)).iter("{*}TextLine")}
    assert int(tls["l1"].get("WIDTH")) >= int(was["l1"].get("WIDTH")) + 45
    assert tls["l1"].get("BASELINE").split()[1] == "200"
    assert store.read_bytes() == before
    assert rep["fitted"] == rep["train_lines"]


def test_a_box_on_another_lines_ink_does_not_train_and_is_named(tmp_path):
    _layered(tmp_path, "1-021")
    R.remark_eval(tmp_path, 0.0, commit=True)
    rep = R.assemble(tmp_path)
    assert "aaaaaa a a aaaa" not in _texts(tmp_path, "1-021")
    left = (tmp_path / R.DATADIR / "left_out.tsv").read_text(encoding="utf-8")
    assert "1-021\tl3\t" in left and rep["fit_left_out"] == len(left.splitlines()) - 1


def test_a_page_with_outlines_of_its_own_is_linked_and_not_fitted(root):
    R.remark_eval(root, 0.0, commit=True)
    rep = R.assemble(root)
    assert rep["fitted"] == 0
    assert (root / R.DATADIR / "chukchi-1-021.xml").is_symlink()


# ------------------------------------------------- the reported commands


def _cmds(root) -> str:
    R.remark_eval(root, 0.20, commit=True)
    return "\n".join(R.assemble(root)["commands"])


def test_normalization_is_named_and_is_never_a_compatibility_form(root):
    """NFKC and NFKD destroy two inventory glyphs, `ᵋ` U+1D4B and `˙` U+02D9."""
    cmds = _cmds(root)
    assert "-u NFD" in cmds
    assert "NFKC" not in cmds and "NFKD" not in cmds


def test_the_split_is_passed_explicitly_which_is_what_disables_partition(root):
    """kraken sets `partition` to 1 when `-e` is given; without it, it would divide
    the pooled line set."""
    cmds = _cmds(root)
    assert f"-e {R.DATADIR}/eval.mft" in cmds
    assert "--partition" not in cmds and " -p " not in cmds


def test_resize_uses_only_a_value_kraken_implements(root):
    """`kraken/train/vgsl.py` implements `fail`, `union` and `new`; the `add` and
    `both` its help advertises raise."""
    base = R.shared(root, R.DEFAULT_REC_MODEL)      # without one it trains from scratch
    base.parent.mkdir(parents=True, exist_ok=True)
    base.write_bytes(b"")
    cmds = _cmds(root)
    for value in ("--resize add", "--resize both"):
        assert value not in cmds
    assert "--resize union" in cmds


def test_the_baseline_is_reported_beside_the_finetune(root):
    """Over the same manifest, by the same command."""
    cmds = [c for c in R.assemble(root)["commands"] if " test " in c]
    assert len(cmds) == 2
    assert any(R.DEFAULT_REC_MODEL in c for c in cmds)
    assert any(R.RUNDIR in c for c in cmds)
    # `ketos train` puts the score in the name, `best_{score}.safetensors`.
    assert any("best_*.safetensors" in c for c in cmds)
    # The two commands differ in the model alone.
    a, b = (c.replace(R.DEFAULT_REC_MODEL, "M") for c in cmds)
    import re
    assert re.sub(r"-m \S+", "-m M", a) == re.sub(r"-m \S+", "-m M", b)


def test_an_installed_model_is_the_baseline_and_is_scored_before_training(root):
    """The question is then whether the new one beats the one in use, not the stock one."""
    mine = R.shared(root, R.INSTALLED_MODEL)
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_bytes(b"")
    for scratch in (False, True):
        rep = R.assemble(root, scratch=scratch)
        assert rep["baseline"] == R.INSTALLED_MODEL
        cmds = rep["commands"]
        assert R.DEFAULT_REC_MODEL not in "\n".join(cmds)
        scored = next(i for i, c in enumerate(cmds)
                      if " test " in c and R.INSTALLED_MODEL in c)
        trained = next(i for i, c in enumerate(cmds) if " train -f binary" in c)
        assert scored < trained


def test_only_going_on_with_the_same_book_lowers_the_learning_rate(root):
    """Another book's letters are to be learnt, and the lower rate only settles."""
    def trains(**kw):
        return next(c for c in R.assemble(root, **kw)["commands"] if " train -f binary" in c)
    for model, taught, lowered in ((R.DEFAULT_REC_MODEL, "", False),
                                   (R.INSTALLED_MODEL, "another-book", False),
                                   (R.INSTALLED_MODEL, "chukchi", True)):
        p = R.shared(root, model)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"")
        if taught:
            p.with_suffix(".json").write_text(json.dumps({"text": taught}), encoding="utf-8")
        assert f" -i {R.shared_rel(root, model)} " in trains()
        assert (R.GO_ON_RATE in trains()) is lowered
    assert " -r " not in trains(scratch=True)


def test_epochs_fixes_the_length_and_early_stopping_names_no_limit(root):
    """kraken reads `-N` only under `-q fixed`; beside `early` it is a limit that is none."""
    def trains(**kw):
        return next(c for c in R.assemble(root, **kw)["commands"] if " train -f binary" in c)
    assert trains(epochs=2).endswith(" -q fixed -N 2")
    assert "-q early" in trains() and " -N " not in trains()


def test_a_workspace_model_is_named_from_the_directory_the_commands_run_in(tmp_path):
    """The stock model is the workspace's, and the commands run in the text's directory."""
    (tmp_path / "workspace.json").write_text("{}", encoding="utf-8")
    base = tmp_path / R.DEFAULT_REC_MODEL
    base.parent.mkdir(parents=True)
    base.write_bytes(b"")
    book = write_project(tmp_path / "book")
    write_page(book, "1-021", ["one line"])
    import re
    named = re.findall(r" -[im] (\S+)", "\n".join(R.assemble(book)["commands"]))
    stock = [m for m in named if R.DEFAULT_REC_MODEL in m]
    assert len(stock) == 2                          # what it trains from, and the baseline
    assert all((book / m).exists() for m in stock), stock


def test_scratch_names_itself_rather_than_arriving_by_a_missing_file(root):
    """An absent base model also means random init, and the report says which it was."""
    rep = R.assemble(root, scratch=True)
    assert "scratch" in rep["base"]
    assert " -i " not in "\n".join(rep["commands"])
    plain = R.assemble(root)
    assert "scratch" in plain["base"] and "no base model found" in plain["base"]


def test_the_run_directory_is_made_so_the_reported_command_runs_as_printed(root):
    """kraken creates the output directory it is given, but not its parents."""
    R.assemble(root)
    assert (root / R.RUNDIR).is_dir()


# ------------------------------------------------------- more than one book


def _shelf(tmp_path):
    """The book a model is for, read by a model alone; a finished one; and a glossed one."""
    (tmp_path / "workspace.json").write_text("{}")
    new, old, third = (write_project(tmp_path / n, t) for n, t in
                       (("new", "koryak"), ("old", "chukchi"), ("third", "eskimo")))
    for n in range(20):
        write_page(new, f"1-{n + 300}", ["one line", "and another"], store="llm/ocr")
    for n in range(10):
        write_page(old, f"1-{n + 100}", ["one line", "and another"])
    R.remark_eval(old, commit=True)
    write_page(third, "1-031", ["A song.", "ta-ta xa-xa", "one two"], store="llm/ocr")
    zn.save_zones("1-031", [{"label": "MainZone-P", "x0": 50, "y0": 90, "x1": 550, "y1": 195},
                            {"label": "MainZone-Other", "x0": 50, "y0": 195, "x1": 550,
                             "y1": 400}], third, split="train")
    d = third / "review/1-031"
    d.mkdir(parents=True)
    (d / "proposal.json").write_text(json.dumps({"lines": {
        "0": {"text": "A song."}, "1": {"text": "ta-ta xa-xa", "native": "ta-ta xa-xa"},
        "2": {"text": "one two"}}}))
    return new


def _listed(root, split):
    return (root / R.DATADIR / f"{split}.lst").read_text().split()


def test_pages_only_a_model_has_read_train_when_asked_for(tmp_path):
    new = _shelf(tmp_path)
    assert R.assemble(new)["train_pages"] == 0
    rep = R.assemble(new, unreviewed=True)
    assert rep["train_pages"] + rep["eval_pages"] == 20 and 0 < rep["eval_pages"] < 10
    assert rep["unreviewed"] == 20
    held = _listed(new, "eval")
    R.assemble(new, unreviewed=True)                    # the same pages held out each time
    assert _listed(new, "eval") == held


def test_another_books_pages_train_and_its_held_out_ones_do_not(tmp_path):
    new = _shelf(tmp_path)
    rep = R.assemble(new, unreviewed=True, also={"old": 1.0})
    held = {r for r, s in R.rec_splits(tmp_path / "old").items() if s == "eval"}
    theirs = {n[-9:-4] for n in _listed(new, "train") if "chukchi-" in n}
    assert held and theirs and not theirs & held and len(theirs | held) == 10
    assert not any("chukchi-" in n for n in _listed(new, "eval"))
    assert rep["also"] == f"old {len(theirs)}"
    assert all((new / n).exists() for n in _listed(new, "train"))


def test_a_book_only_a_model_has_read_is_not_borrowed_unasked(tmp_path):
    new = _shelf(tmp_path)
    assert R.assemble(new, also={"third": 1.0})["also"] == "third 0"


def test_the_rows_of_gloss_can_be_left_out(tmp_path):
    new = _shelf(tmp_path)
    before = R.assemble(new, unreviewed=True, also={"third": 1.0})
    rep = R.assemble(new, unreviewed=True, also={"third": 1.0}, no_gloss=("third",))
    assert before["train_lines"] - rep["train_lines"] == rep["gloss_left_out"] == 1
    page = (new / R.DATADIR / "eskimo-1-031.xml").read_text()
    assert "ta-ta" in page and "A song." in page and "one two" not in page
    assert "one two" in (tmp_path / "third/llm/ocr/eskimo-1-031.xml").read_text()
