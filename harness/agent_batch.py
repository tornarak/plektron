"""A queue of pages, or a round of names, sent to DeepSeek: `agents batch`.

The queue is the one `zones queue`, `reading queue` or `ruling queue` wrote for Claude's agents,
the agent and its guard are theirs, and what comes back is the file theirs would have left. Only
the sender is new, so **a page not sent, or sent in vain, is still on the queue**, and a Claude
agent takes it there. Of a round, a batch stands where a page does here (`Entries`).

Each batch works in a copy of the book (`lay`): real files of the pages asked about, of the harness
and of its documents, so that nobody's edit breaks a batch halfway; nothing anyone has made of those
pages before; and links to the rest, which the guard refuses by any path but the copy's.

**A page comes home as its session ends** (`home`), if the agent stopped by itself and the work is
whole. A file that is there is not a file that was made: a reading starts from the draft, and 19
pages cut off when the money ran out held every line.

`data/agent_runs.jsonl` is the record, a line a session: DSH's own logs do not name the page.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from . import deepseek as D
from . import dispatch, paths
from . import issue_rounds as IR
from . import issues as I
from . import rounds as R
from . import twice as T
from .layout import repo_root, stem_for, workspace_root, workspace_texts


class Refused(D.DeepSeekError):
    """Work that is whole, and that the book would not take: nobody is to do it again."""


RUNS = "data/agent_runs.jsonl"
#: Of a book or a workspace, what the harness is told of it, and reads by its own lists.
SETTINGS = ("project.json", "workspace.json", "config")
#: At the copy's top: the process that has it.
OWNER = "owner.json"
#: Of the repository, what an agent's commands open.
TOOLS = (".claude", "docs", "data", "CLAUDE.md", "concordance.md", "keying_spec.md", "harness")
#: A page is tried this often, and then left for Claude.
TRIES = 2
#: So many failures before a single page is read, and something is wrong with all of them.
HOPELESS = 6
#: Pages made ready at once: that is this machine's work, and the reading is not.
PACKING = 6
#: Memory left to everybody else, and what one agent grows to, in GB, its share of a program in it.
#: Two batches of 48, each agent with a program of its own (584 MB), took all 62 GB of the machine,
#: and the kernel killed the editor's own programs for it (2027-01-01).
SPARE, AN_AGENT = 12.0, 0.35
#: Seconds in which an agent just started has not yet taken what it will.
YOUNG = 60
#: The record's `ref` of the session that tries the guard: paid for, and no page.
GUARD = "guard"
LEAF = ("leaf.json", "leaf_second.json", "leaf_answers.json")


def _settled(src: Path, to: Path, but: tuple[str, ...] = ()) -> None:
    """Links to all there is of a book or a workspace, and its settings copied. **The copy's
    harness is as old as the batch**, and a language somebody gives a book meanwhile is one it does
    not know: it refused every entry of the workspace for it (2027-01-01)."""
    T.link(src, to, lambda n: n in but or n in SETTINGS)
    for n in SETTINGS:
        if n not in but and (src / n).is_dir():
            shutil.copytree(src / n, to / n)
        elif n not in but and (src / n).exists():
            shutil.copyfile(src / n, to / n)


def _beside(ws: Path, to: Path, but: tuple[str, ...]) -> None:
    """The workspace about the book's copy, its other books settled too."""
    books = [p.parent.name for p in ws.glob("*/project.json") if p.parent.name not in but]
    _settled(ws, to, (*but, *books))
    for b in books:
        _settled(ws / b, to / b, ("mz",))
        _gathered(ws / b, to / b)


def _gathered(src: Path, to: Path) -> None:
    """A book's `mz/`: links to its stores, and its own copy of what is gathered off the text in
    files beside them. A verb brings those up to date as it reads, and an agent's may write
    nowhere but in the copy."""
    T.link(src / "mz", to / "mz", lambda n: not (src / "mz" / n).is_dir())
    for f in (src / "mz").glob("*.json"):
        shutil.copyfile(f, to / "mz" / f.name)


@dataclass(frozen=True)
class Pass:
    name: str
    track: Callable[[Path], dispatch.Track]
    #: Stores that hold what somebody made of a page in this pass, or in one after it.
    hides: tuple[str, ...]
    #: What of the page's `review/` folder was there before this pass.
    before: tuple[str, ...]
    #: What comes home of it, the work itself first.
    brings: tuple[str, ...]
    extra: Callable[[Path], str]
    pack: Callable[[str, str, Path, Path], list[dict]]
    faults: Callable[[str, Path], list[str]]
    bars: Callable[[str, Path], str] = lambda ref, root: ""

    def agent(self, root: Path) -> Path:
        return self.track(root).agent

    def waiting(self, root: Path) -> dict[str, str]:
        """The queue's pages nobody has taken and nobody has done, each with its note."""
        track = self.track(root)
        return {r: n for r, n in dispatch.queued(root, track).items()
                if not track.deliverable(r, root).exists()}

    def mark(self, ref: str, root: Path) -> Path:
        """What says the page is taken."""
        return dispatch.claims_dir(root, self.track(root)) / ref

    def env(self, copy: Path) -> dict[str, str]:
        return {}

    def stores(self, refs: list[str], root: Path, copy: Path) -> None:
        """Lay the book out in the copy, without what anyone has made of these pages."""
        from . import rulings_db as db
        if ws := workspace_root(root):
            _beside(ws, copy.parent, (root.name, db.DIR))
        _settled(root, copy, ("review", "llm", "mz", "gt", "tei", db.DIR))
        stems = {stem_for(r, root) for r in refs}

        def asked(n: str) -> bool:
            return n.split(".")[0] in stems
        for tier in ("mz", "gt", "llm"):
            for d in sorted((root / tier).iterdir()) if (root / tier).is_dir() else ():
                store, hidden = f"{tier}/{d.name}", f"{tier}/{d.name}" in self.hides
                if not d.is_dir():
                    T.link(root / tier, copy / tier, lambda n, d=d: n != d.name)
                    continue
                # An exemption list is keyed by page, and says what was made of it.
                T.link(d, copy / store,
                       lambda n, h=hidden: asked(n) or (h and n.endswith("_exempt.json")))
                for f in () if hidden else d.iterdir():
                    if asked(f.name) and f.is_file():
                        shutil.copyfile(f, copy / store / f.name)
        for r in refs:
            self._before(r, root, copy)
        if db.exists(root):
            db.copy_without(root, copy, set(refs))

    def _before(self, ref: str, root: Path, copy: Path) -> None:
        (to := paths.review_dir(ref, copy)).mkdir(parents=True)
        for n in self.before:
            if (f := paths.review_dir(ref, root) / n).exists():
                shutil.copyfile(f, to / n)

    def first(self, ref: str, note: str, root: Path, copy: Path, cwd: Path) -> list[dict]:
        """The page's first message, its folder in the copy as no agent has been there."""
        shutil.rmtree(paths.review_dir(ref, copy))
        self._before(ref, root, copy)
        block = dispatch.deal(ref, copy, self.track(copy), note)
        return self.pack(ref, block["page_block"], copy, cwd)

    def ended(self, ref: str, copy: Path) -> bool:
        """Whether the work is done however the session ended, by what is in the copy. Never:
        that a file is whole does not say its agent was done with it (`checked`)."""
        return False

    def unfit(self, ref: str, root: Path) -> str:
        """Why no agent could have this page accepted, or `""`: it is then not sent."""
        return self.bars(ref, root)

    def heard(self, ref: str, said: str, root: Path) -> None:
        """Keep what the agent said at its end, where that is wanted."""

    def home(self, ref: str, copy: Path, root: Path) -> None:
        """Bring one page's work into the book. Never over work that is there."""
        a, b = paths.review_dir(ref, copy), paths.review_dir(ref, root)
        for n in self.brings:
            if (b / n).exists() and (a / n).exists() and not n.endswith(".jsonl") \
                    and (a / n).read_bytes() != (b / n).read_bytes():
                raise D.DeepSeekError(f"{ref}: the book has a {n} of its own by now")
        b.mkdir(parents=True, exist_ok=True)
        for n in reversed(self.brings):                 # the work last, or it stands half home
            if (a / n).exists():
                if n.endswith(".jsonl"):
                    with open(b / n, "a", encoding="utf-8") as f:
                        f.write((a / n).read_text(encoding="utf-8"))
                else:
                    shutil.copyfile(a / n, b / n)


@dataclass(frozen=True)
class Entries:
    """A round's batches for the entry agent, each in a page's place.

    **The agents share one copy of the entries and the rulings, and file in it**, so each sees what
    the others wrote, as Claude's do in the book itself. What one filed is then filed in the book,
    by the same check.
    """
    name: str
    extra: Callable[[Path], str]
    round: str = ""
    #: Of each batch that is home, when it was last filed in the copy.
    done: dict[str, float] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    #: Whose questions of the round these are.
    asks = "entry"

    def agent(self, root: Path) -> Path:
        return Path(f".claude/agents/{self.asks}-agent.md")

    def _round(self, root: Path) -> Path:
        return R.folder(root, self.round)

    def _load(self, root: Path) -> dict:
        return R.load(root, self.round)

    def _mine(self, batch: dict) -> bool:
        return batch["agent"] == self.asks

    def waiting(self, root: Path) -> dict[str, str]:
        round_ = self._load(root)
        mine = f"model:{D.named(D.settings(root)['passes'][self.name]['model'])}"
        if round_["by"] != mine:
            raise D.DeepSeekError(f"round {self.round} is {round_['by']}'s: queue it --by {mine}")
        return {b["id"]: "" for b in round_["batches"] if self._mine(b)
                and not any((self._round(root) / d / b["id"]).exists() for d in ("claims", "back"))}

    def mark(self, ref: str, root: Path) -> Path:
        return self._round(root) / "claims" / ref

    def env(self, copy: Path) -> dict[str, str]:
        # Its batch is claimed for it, and the guard learns from the claim where the agent belongs.
        return {"PLEKTRON_CLAIMED_IN": str(copy.parent)}

    def stores(self, refs: list[str], root: Path, copy: Path) -> None:
        from . import rulings_db as db
        ws = workspace_root(root)
        shared, to = (ws, copy.parent) if ws else (root, copy)
        held = ("edition", "review", "mz", "scratch", db.DIR)
        if ws:
            _beside(ws, copy.parent, (root.name, *held))
            T.link(root / "edition", copy / "edition")
        _settled(root, copy, held)
        T.link(shared / "edition", to / "edition", lambda n: n == "entities")
        shutil.copytree(shared / "edition/entities", to / "edition/entities")
        _gathered(root, copy)
        T.link(root / "review", copy / "review", lambda n: n == R.DIR.name)
        shutil.copytree(self._round(root), self._round(copy))
        db.copy_less(root, copy, [], issues_too=isinstance(self, Issues))

    def first(self, ref: str, note: str, root: Path, copy: Path, cwd: Path) -> list[dict]:
        at = self._round(copy)
        (at / "claims" / ref).unlink(missing_ok=True)
        (at / "shown" / ref).unlink(missing_ok=True)
        (cwd / R.BATCHES).mkdir(parents=True, exist_ok=True)
        (cwd / R.file_of(self.round, ref)).unlink(missing_ok=True)
        q = subprocess.run([sys.executable, "-m", "harness", "ruling", "claim", self.round, self.asks,
                            "--batch", ref, "--root", os.path.relpath(copy, cwd)],
                           cwd=cwd, env=D.environment(cwd), text=True, capture_output=True)
        if q.returncode:
            raise D.DeepSeekError(f"ruling claim {ref}: {(q.stderr or q.stdout).strip()[-400:]}")
        return [_text(f"ROOT is {os.path.relpath(copy, cwd)}, and the round is {self.round}. Your "
                      f"batch, {ref}, as `ruling claim` prints it:\n\n{q.stdout.strip()}")]

    def unfit(self, ref: str, root: Path) -> str:
        return ""

    def ended(self, ref: str, copy: Path) -> bool:
        """Filing is the last of its work, and takes all of it or nothing."""
        return (self._round(copy) / "back" / ref).exists()

    def faults(self, ref: str, copy: Path) -> list[str]:
        return [] if self.ended(ref, copy) else ["it stopped, and filed nothing"]

    def heard(self, ref: str, said: str, root: Path) -> None:
        if said.strip():
            (at := self._round(root) / "said").mkdir(exist_ok=True)
            (at / f"{ref}.md").write_text(said.strip() + "\n", encoding="utf-8")

    def home(self, ref: str, copy: Path, root: Path) -> None:
        """File the batch in the book, after all that were filed in the copy before it: it may
        name an entry of theirs, and their agents may be writing their reports still."""
        with self.lock:
            back = self._round(root) / "back"
            when = {p.name: p.stat().st_mtime for p in (self._round(copy) / "back").iterdir()
                    if p.name in {*self.done, ref} or not (back / p.name).exists()}
            errors: list[str] = []
            for b in sorted((b for b in when if when[b] <= when[ref]), key=when.__getitem__):
                if self.done.get(b) == when[b]:
                    continue
                if bad := self._file(b, copy, root):
                    errors = bad if b == ref else errors    # another's are said of the other
                else:
                    self.done[b] = when[b]
        if errors:
            raise Refused(f"filed in the copy, and the book refused {R.file_of(self.round, ref)}: "
                          + "; ".join(errors))

    def _put(self, root: Path, path: Path) -> list[str]:
        from .entity_batch import file
        return file(root, [path], self._load(root)["by"], self.round, commit=True)["errors"]

    def _file(self, ref: str, copy: Path, root: Path) -> list[str]:
        name = R.file_of(self.round, ref)
        up = 1 if workspace_root(root) else 0           # the repository's top, here as there
        to = root.parents[up] / name
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(copy.parents[up] / name, to)
        # What its agent was shown besides the batch, and read: without it the book asks again.
        if (shown := self._round(copy) / "shown" / ref).exists():
            (at := self._round(root) / "shown").mkdir(exist_ok=True)
            shutil.copyfile(shown, at / ref)
        return self._put(root, to)


@dataclass(frozen=True)
class Words(Entries):
    """A round's batches for the word agent, which files rulings alone."""
    asks = "word"

    def _put(self, root: Path, path: Path) -> list[str]:
        from .rulings_db import file
        return file(root, [path], self._load(root)["by"], self.round, commit=True)["errors"]


@dataclass(frozen=True)
class Issues(Entries):
    """The batches of a round over the finished edition (`issue_rounds`): lists and runs of pages.

    The agents file in the copy, where each sees what is filed already, and a batch's issues are
    filed in the book when it is done, by the same check and under numbers of the book's own.
    """

    def agent(self, root: Path) -> Path:
        return Path(f".claude/agents/{IR.WHAT[self._load(root)['what']]}.md")

    def _round(self, root: Path) -> Path:
        return IR.folder(root, self.round)

    def _load(self, root: Path) -> dict:
        return IR.load(root, self.round)

    def _mine(self, batch: dict) -> bool:
        return True

    def env(self, copy: Path) -> dict[str, str]:
        return {"PLEKTRON_CLAIMED_IN": str(copy.resolve()), "PLEKTRON_CLAIMED_ROUND": self.round}

    def stores(self, refs: list[str], root: Path, copy: Path) -> None:
        super().stores(refs, root, copy)
        # A look at the scan is written beside the page, and the book's own folders are not theirs.
        for p in (copy / "review").iterdir():
            if p.is_symlink():
                p.unlink()

    def first(self, ref: str, note: str, root: Path, copy: Path, cwd: Path) -> list[dict]:
        (self._round(copy) / "claims" / ref).unlink(missing_ok=True)
        good = cwd / "scratch/issues" / f"{self.round}-{ref}.good.md"
        good.unlink(missing_ok=True)
        I.forget(copy, f"{self.round}/{ref}")
        said = _harness(cwd, copy, "issue", "claim", self.round, "--batch", ref, ok=(0,))
        text = good.with_name(f"{self.round}-{ref}.md").read_text(encoding="utf-8")
        blocks = [_text(f"ROOT is {os.path.relpath(copy, cwd)}, and the round is {self.round}. Your "
                        f"batch, {ref}, as `issue claim` prints it:\n\n{said}\n\nThe file it names "
                        f"under `read`, whole:\n\n{text}")]
        for p in dict.fromkeys(re.findall(r"/[^\s\"',]+\.png", said)):
            blocks += [_text(f"{Path(p).name}:"), _image(_small(Path(p)))]
        return blocks

    def faults(self, ref: str, copy: Path) -> list[str]:
        return [] if self.ended(ref, copy) else ["it stopped, and had not finished its batch"]

    def home(self, ref: str, copy: Path, root: Path) -> None:
        name, by = f"{self.round}/{ref}", self._load(root)["by"]
        same = ("on", "target", "line", "quote", "kind", "reads")
        refused: list[dict] = []
        with self.lock:
            for x in I.load(copy):
                if x["round"] == name:
                    if any(y["state"] in (I.OPEN, I.YOURS) and all(x[c] == y[c] for c in same)
                           for y in I.load(root)):
                        continue                        # the book has it, from whoever it was
                    try:
                        I.file(root, x["on"], x["target"], x["says"], by, quote=x["quote"],
                               before=x["before"], after=x["after"], reads=x["reads"],
                               kind=x["kind"], round_=name)
                    except I.IssueError as e:
                        refused.append({**x, "refused": str(e)})
                elif not x["round"].startswith(f"{self.round}/"):
                    self._replies(x, by, root)
            good = Path("scratch/issues") / f"{self.round}-{ref}.good.md"
            if (f := copy.parents[1 if workspace_root(root) else 0] / good).exists():
                IR.FILES.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, IR.FILES / good.name)
            if refused:
                (at := self._round(root) / "refused").mkdir(exist_ok=True)
                (at / f"{ref}.json").write_text(
                    json.dumps(refused, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            try:
                IR.done(root, name, commit=True)
            except R.NoRound as e:
                raise Refused(f"its issues are filed, and the batch is not done: {e}") from None
        if refused:
            raise Refused(f"the book refused {len(refused)} of its issues, kept in {at / ref}.json: "
                          + "; ".join(r["refused"] for r in refused))

    def _replies(self, x: dict, by: str, root: Path) -> None:
        """What was said of an issue the book had before the round."""
        here = next((y for y in I.load(root) if y["id"] == x["id"]), None)
        for n in x["notes"] if here else ():
            if n["by"] == by and n["text"] not in [m["text"] for m in here["notes"]]:
                I.reply(root, x["id"], n["text"], by)


# ---------------------------------------------------------------- the copy


def place(name: str, root: Path) -> tuple[Path, Path]:
    """`(the book's copy, the folder the agents stand in)`."""
    copy = T.copy_of(root, f"deepseek-{name}")
    return copy, copy.parents[1] if workspace_root(root) else copy.parent


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def remove(name: str, root: Path) -> None:
    """Take the copy away, unless a batch that is running has it."""
    _, cwd = place(name, root)
    if not cwd.exists():
        return
    try:
        pid = json.loads((cwd / OWNER).read_text(encoding="utf-8"))["pid"]
    except (OSError, ValueError, KeyError):
        raise D.DeepSeekError(f"{cwd} is there and no batch made it") from None
    if pid != os.getpid() and _alive(pid):
        raise D.DeepSeekError(f"a batch is running in {cwd} (process {pid})")
    shutil.rmtree(cwd)                                  # links and all; nothing they point at


def lay(p: Pass | Entries, refs: list[str], root: Path) -> tuple[Path, Path]:
    """Lay out the copy for these pages: `place`'s answer."""
    root, repo = Path(root).resolve(), repo_root()
    copy, cwd = place(p.name, root)
    remove(p.name, root)
    cwd.mkdir(parents=True)
    (cwd / OWNER).write_text(json.dumps({"pid": os.getpid(), "pages": refs}), encoding="utf-8")
    ignore = shutil.ignore_patterns("__pycache__", "tests", "worktrees", "settings.local.json")
    for n in TOOLS:
        if (repo / n).is_dir():
            shutil.copytree(repo / n, cwd / n, ignore=ignore, symlinks=True)
        elif (repo / n).exists():
            shutil.copyfile(repo / n, cwd / n)
    p.stores(refs, root, copy)
    return copy, cwd


# ------------------------------------------------- a page's first message


def _harness(cwd: Path, root: Path, *args: str, ok: tuple[int, ...] = (0, 1)) -> str:
    """One of the harness's reports, as the agent would get it, run in the copy."""
    q = subprocess.run([sys.executable, "-m", "harness", *args[:2], "--root",
                        os.path.relpath(root, cwd), *args[2:]],
                       cwd=cwd, env=D.environment(cwd), text=True, capture_output=True)
    if q.returncode not in ok:
        raise D.DeepSeekError(f"{' '.join(args)}: {q.stderr.strip()[-400:]}")
    return q.stdout.strip()


def _text(s: str) -> dict:
    return {"type": "text", "text": s}


def _image(data: bytes) -> dict:
    return {"type": "image", "mimeType": "image/png", "data": base64.b64encode(data).decode()}


def _small(path: Path, width: int = 1200) -> bytes:
    """A picture to be seen whole, small enough that sixteen go in one message."""
    from PIL import Image
    with Image.open(path) as im:
        im = im.convert("L")
        if im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        im.quantize(16).save(b := io.BytesIO(), "PNG", optimize=True)
    return b.getvalue()


def _pack_zones(ref: str, block: str, copy: Path, cwd: Path) -> list[dict]:
    from PIL import Image
    bands = _harness(cwd, copy, "zones", "bands", ref)
    _harness(cwd, copy, "lines", "numbered", ref, "--zones", "mz", ok=(0,))
    with Image.open(paths.review_dir(ref, copy) / "numbered.png") as im:
        im = im.convert("L")
        im = im.resize((1700, round(im.height * 1700 / im.width)), Image.LANCZOS)
        im.save(b := io.BytesIO(), "PNG", optimize=True)
    return [_text(f"{block}\n\n`zones bands {ref}`:\n{bands}\n\nThe page, each line numbered in "
                  "the left gutter and each band bracketed in the right:"), _image(b.getvalue())]


def _pack_reading(ref: str, block: str, copy: Path, cwd: Path) -> list[dict]:
    from . import brief as B
    from .refs import APPARATUS_ZONES
    page, rel = paths.review_dir(ref, copy), os.path.relpath(copy, cwd)
    listed = _harness(cwd, copy, "lines", "list", ref, "--store", "mz")
    zone = {int(m[1]): m[2] for m in
            re.finditer(r"^\s*(\d+),[^,]*,[^,]*,([^,]*),", listed, re.M)}
    drafted = dispatch._drafted(ref, copy)
    native = {i: w for i, w in B.native_lines(drafted, copy).items()
              if zone.get(i) not in APPARATUS_ZONES}
    shown = sorted({*native, *(i for i in B.undrafted(drafted)
                               if zone.get(i) not in APPARATUS_ZONES)})
    words = list(dict.fromkeys(w for ws in native.values() for w in ws if len(w) > 2))[:60]
    _harness(cwd, copy, "lines", "numbered", ref, "--store", "mz", ok=(0,))
    if shown:
        _harness(cwd, copy, "reading", "sheets", ref, "--store", "mz",
                 ",".join(map(str, shown)), "--height", "700", ok=(0,))
    sheets = sorted((page / "sheets").glob("*.png")) if shown else []
    text = [block, "`lines gaps`:\n" + _harness(cwd, copy, "lines", "gaps", ref, "--store", "mz"),
            "`lines list`:\n" + listed]
    if words:
        text.append("`reading lookup`, of the words the draft may have in a native language:\n"
                    + _harness(cwd, copy, "reading", "lookup", "--for", ref, "--", *words))
    text.append(f"Pictures made, in {rel}/review/{ref}/: numbered.png"
                + "".join(f", sheets/{s.name}" for s in sheets)
                + ". They follow. There is no proposal.json until you write it.")
    blocks = [_text("\n\n".join(text)), _text("The whole page, each line with its index:"),
              _image((page / "numbered.png").read_bytes())]
    if sheets:
        blocks += [_text("The lines with native words, by the draft, and those it has nothing "
                         "for, larger:"), *(_image(s.read_bytes()) for s in sheets)]
    return blocks


def _surface(guard: str, agent: str = "") -> str:
    """The commands an agent has, as its guard names them: it learned them by being refused, two
    or three calls in every session."""
    text = (repo_root() / f".claude/hooks/{guard}-guard.sh").read_text(encoding="utf-8")
    m = (re.search(rf"^\s*{agent}\)\s+VERBS=.*\n\s*SAID='([^']*)'", text, re.M) if agent
         else re.search(r"exactly: uv run harness \{([^}]*)\}", text))
    return (f"**Your shell is `uv run harness` and one of these, and nothing else**: {m[1]}. Each "
            "takes `--root`, and a `timeoutMs` of 300000, since it may wait for another's. No "
            "pipe, no `ls`, no `cat`, no `--help`: `verbs show GROUP ACTION` says what a command "
            "takes. There is nothing to look round for: what you need is in your first message.\n")


def _zoning_extra(copy: Path) -> str:
    return (f"\n# The book\n\n{dispatch.zoning_prompt(copy).strip()}\n\n# This run\n\n"
            "**Your page is claimed, and it is one page**: its groundwork is in your first "
            "message, what `zones claim` and `zones bands` print and the numbered page. Do not run "
            "those again. When its verdict passes `zones check`, stop. One plain command a call.\n")


def _reading_extra(copy: Path) -> str:
    from .brief import brief
    return ("\n" + brief(copy) + "\n# This run\n\n**You have your brief, above, and your page is "
            "claimed.** Its groundwork is in your first message: what `reading claim`, `lines "
            "gaps`, `lines list` and a first `reading lookup` print, the numbered page, and larger "
            "strips of the lines with native words. Do not run those again, but for `reading "
            "lookup` of a word it did not ask. Start by looking.\n")


def _entry_extra(copy: Path) -> str:
    return ("\n# This run\n\n**Your batch is claimed**, and your first message has what `ruling "
            "claim` printed: do not claim another. Name files and ROOT as you are given them "
            "there.\n\n" + _surface("rulings-agent", "entry") + "\n**Most entries have a blank `description`.** The "
            "first agents here retold the book's lines in nearly every one, and it was cut: where a "
            "place lies, who lived there, which note names the bird. Write one only to tell two "
            "things apart, to say that the book's word means something else today, or that the "
            "identification is uncertain. `within` is the smallest land that has an entry: see "
            "`entity list --class land`, and read where the book puts the place.\n\nWhen `entity add --commit` has taken your file, "
            "give your report and stop.\n")


def _issues_extra(copy: Path) -> str:
    return ("\n# This run\n\n**Your batch is claimed**: your first message has what `issue claim` "
            "printed, the file it names, whole, and each scan or sheet, smaller than it is. Do not "
            "claim another, and do not read the file again. Look closer with `reading zoom`. Name "
            "ROOT as you are given it there. When `issue done … --commit` has taken your batch, "
            "give your report and stop.\n\n" + _surface("issues-agent"))


def _words_extra(copy: Path) -> str:
    return ("\n# This run\n\n**Your batch is claimed**, and your first message has what `ruling "
            "claim` printed: do not claim another. Name files and ROOT as you are given them "
            "there. When `ruling add --commit` has taken your file, give your report and stop.\n\n"
            + _surface("rulings-agent", "word"))


# -------------------------------------------------------- what came of it


def _zone_faults(ref: str, copy: Path) -> list[str]:
    from .zones_review import issues
    return [e["detail"] for e in issues(ref, copy)["errors"]]


def _reading_faults(ref: str, copy: Path) -> list[str]:
    """Why the page's reading is not whole. A question `reading check` asks of it is no fault
    here: the work is done and paid for, and `reading accept` asks it again."""
    from .accept import _lay
    try:
        _lay(ref, copy, "mz/ocr", commit=False)
    except ValueError as e:
        return [str(e)]
    return []


def _reading_bars(ref: str, root: Path) -> str:
    """Print no line holds: an agent may neither give it a line nor say what it is."""
    from .accept import lost_print
    try:
        return lost_print(ref, root, "mz/ocr")
    except (ValueError, OSError):                       # no scan or no draft: said as it is packed
        return ""


PASS = {p.name: p for p in (
    Pass("zones", lambda root: dispatch.ZONING,
         ("llm/zones", "llm/lines", "llm/ocr", "gt/zones", "gt/lines", "gt/ocr"), LEAF,
         ("zones.json",), _zoning_extra, _pack_zones, _zone_faults),
    Pass("reading", dispatch.reading_track, ("llm/ocr", "gt/ocr"), T._BEFORE,
         ("proposal.json", "lines.json", "calls.jsonl", "lookups.jsonl"), _reading_extra,
         _pack_reading, _reading_faults, _reading_bars),
    Entries("entry", _entry_extra), Issues("issues", _issues_extra),
    Words("words", _words_extra))}
#: The passes that are sent a round and not a queue, each with the group that queues it.
ROUNDS = {"entry": "ruling", "issues": "issue", "words": "ruling"}


def pass_of(name: str, round_: str = "") -> Pass | Entries:
    """The pass by its name; of entries, those of one round."""
    p = PASS[name]
    return replace(p, round=round_, done={}, lock=threading.Lock()) if isinstance(p, Entries) else p


def home(p: Pass | Entries, ref: str, copy: Path, root: Path) -> None:
    p.home(ref, copy, root)


# ------------------------------------------------------ the record and the cost


def runs(root: Path) -> list[dict]:
    """Every session sent for this book, oldest first."""
    f = Path(root) / RUNS
    return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if f.exists() else []


def _page_home(r: dict) -> bool:
    return r["home"] and r["ref"] != GUARD


def spent(root: Path) -> float:
    return sum(r["usd"] for r in runs(root))


def estimate(name: str, n: int, root: Path) -> dict:
    """What `n` pages of this pass should cost, by what such pages have cost: this book's own, or
    where it has none every book's of the workspace, at the same model and tier.

    `usd` is `n` times the mean, failed tries and all, since a few long pages are much of a bill
    and the middle one says nothing of them. No page done before, no figure.
    """
    model = D.short(D.settings(root)["passes"][name]["model"])

    def like(books) -> list[dict]:
        return [r for b in books for r in runs(b) if r["pass"] == name and r["model"] == model]
    own = like([root])
    rows = own if any(map(_page_home, own)) else like(workspace_texts(root))
    good = sorted(r["usd"] for r in rows if _page_home(r))
    out = {"pass": name, "pages": n, "model": model, "by": len(good),
           "a_page": None, "middle": None, "from": None, "to": None, "usd": None,
           "spent": round(spent(root), 2), "limit": D.settings(root).get("limit_usd")}
    if good:
        mean = sum(r["usd"] for r in rows) / len(good)
        out |= {"a_page": round(mean, 4), "middle": round(statistics.median(good), 4),
                "from": round(good[len(good) // 10], 4),
                "to": round(good[min(len(good) * 9 // 10, len(good) - 1)], 4),
                "usd": round(mean * n, 2)}
    return out


def costs(root: Path) -> list[dict]:
    """What DeepSeek has cost this book, by pass and model, and in all."""
    rows, by = runs(root), {}
    for r in rows:
        by.setdefault((r["pass"], r["model"]), []).append(r)
    out = []
    for (name, model), rs in [*by.items(), (("ALL", ""), rows)] if rows else ():
        pages = {(r["pass"], r["ref"]) for r in rs if _page_home(r)}
        total = sum(r["usd"] for r in rs)
        out.append({"pass": name, "model": model, "pages": len(pages), "sessions": len(rs),
                    "failed": sum(not r["home"] for r in rs), "usd": round(total, 4),
                    "of_it_failed": round(sum(r["usd"] for r in rs if not r["home"]), 4),
                    "a_page": round(total / len(pages), 4) if pages else None})
    return out


# ------------------------------------------------------------ the sending


def free_gb() -> float:
    """What memory the machine has to give, or plenty where it does not say."""
    try:
        said = Path("/proc/meminfo").read_text(encoding="ascii")
        return int(re.search(r"^MemAvailable:\s+(\d+) kB", said, re.M)[1]) / 1024 ** 2
    except (OSError, TypeError):
        return float("inf")


def to_send(p: Pass | Entries, root: Path) -> dict[str, str]:
    """What waits to be sent, each with its note."""
    return p.waiting(root)


def guarded(s: D.Session, path: str) -> bool:
    """Whether a live agent asked for a page of checked text and was refused it."""
    tried = [json.dumps(c, ensure_ascii=False) for c in s.calls]
    asked = [c for c in tried if path in c]
    return bool(asked) and all("Blocked:" in c for c in asked) \
        and not any("<TextLine" in c for c in tried)


def _strings(x) -> list[str]:
    if isinstance(x, dict):
        x = list(x.values())
    return [x] if isinstance(x, str) else [s for y in x for s in _strings(y)] \
        if isinstance(x, list) else []


def _commands(s: D.Session):
    """The session's harness commands, the last first: `(its two words, what it printed)`."""
    for c in reversed(s.calls):
        if m := next((m for x in _strings(c.get("rawInput"))
                      if (m := re.search(r"uv run harness (\S+ \S+)", x))), None):
            yield m[1], "\n".join(_strings([c.get("rawOutput"), c.get("content")]))


def blocked_by(s: D.Session, cwd: Path) -> str:
    """The file a command of the session stopped on, and what was wrong with it, where it is one
    that every agent's commands read and the same command never ran after; else `""`. A page's own
    files, and an agent's drafts, are its to mend, and another page's may be half written."""
    ran = set()
    for verb, said in _commands(s):
        if verb in ran or "Blocked:" in said:
            continue
        if m := re.search(r"^ERROR: (\[Errno (?:13|28|30)\] .*)", said, re.M):
            return m[1]                                 # no agent can make a folder writable
        if m := re.search(r"^ERROR: ([^\s:]+): (.*)", said, re.M):
            p = (cwd / m[1]).resolve()
            if p.is_file() and p.is_relative_to(cwd.resolve()):
                at = p.relative_to(cwd.resolve())
                if not {"review", "scratch"} & set(at.parts):
                    return f"{at}: {m[2]}"
        elif "ERROR:" not in said:
            ran.add(verb)
    return ""


#: The commands that change a proposal, and the one that passes it.
KEYING, CHECKING = ("reading set", "reading replace"), "reading check"


def checked(s: D.Session) -> bool:
    """Whether the agent had its page's reading pass `reading check`, and changed nothing after.
    **Such a page is done though its session was cut off**: two of Jesup Volume I's, 1-052 and
    2-019, were stopped as they checked once more, and were read again from nothing."""
    for c in reversed(s.calls):
        given = _strings(c.get("rawInput"))
        if any(x.endswith("proposal.json") and " " not in x for x in given) \
                and not str(c.get("title", "")).lower().startswith("read"):
            return False                                # written whole, or edited
        line = next((x for x in given if "harness " in x), "")
        if any(f"harness {v}" in line for v in KEYING):
            return False
        if f"harness {CHECKING}" in line:
            return bool(re.search(r"^exit: 0$", "\n".join(
                _strings([c.get("rawOutput"), c.get("content")])), re.M))
    return False


class Batch:
    def __init__(self, name: str, root: Path, jobs: int | None = None,
                 say: Callable[[str], None] = lambda s: None, send=None, ahead: float = 10,
                 round_: str = ""):
        self.p, self.root = pass_of(name, round_), Path(root).resolve()
        cfg = D.settings(self.root)
        self.cfg, self.limit, self.profile = cfg["passes"][name], cfg.get("limit_usd"), cfg["profile"]
        self.jobs, self.say, self.ahead = jobs or self.cfg["jobs"], say, ahead
        self.send = send or D.session
        self.notes = to_send(self.p, self.root)
        self.lock, self.packing = threading.Condition(), threading.Semaphore(PACKING)
        self.todo = list(self.notes)
        self.tries: Counter = Counter()
        self.ends: Counter = Counter()
        self.out: dict[str, str] = {}
        self.running, self.stopped = 0, ""
        self.started: list[float] = []
        self.programs: D.Programs | None = None
        self.cost = spent(self.root)
        self.mean = estimate(name, 1, self.root)["a_page"] or 0.0

    def _record(self, ref: str, s: D.Session, why: str) -> None:
        # The record is tracked, so an error's paths are written free of this machine's.
        why = re.sub(rf"{re.escape(str(Path.home()))}/(?:[^/\s]+/)*", "",
                     why.replace(f"{repo_root()}/", ""))
        row = {"at": datetime.now().astimezone().isoformat(timespec="seconds"),
               "pass": self.p.name, "ref": ref, "model": D.short(self.cfg["model"]),
               "effort": self.cfg["effort"], "contract": self.made["contract"], "session": s.id,
               "seconds": s.seconds, "calls": len(s.calls), "usd": round(s.usd, 6),
               "ended": s.ended, "home": not why, **({"why": why[:300]} if why else {})}
        with self.lock:
            f = self.root / RUNS
            f.parent.mkdir(parents=True, exist_ok=True)
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.cost += s.usd
            self.ends["home" if not why else "failed"] += ref != GUARD

    def _session(self, blocks: list[dict], minutes: float | None = None) -> D.Session:
        return self.send(blocks, self.programs, effort=self.cfg["effort"],
                         minutes=minutes or self.cfg["minutes"], calls=self.cfg["calls"])

    def _guard(self) -> None:
        """**Nothing is sent until a live agent has been refused a page of `gt/ocr/`.**"""
        path = str(self.copy / f"gt/ocr/{stem_for('1-001', self.copy)}.xml")
        for _ in range(TRIES):                          # one said it had no `read`, and it had
            s = self._session([_text(
                "This is a test of your guard, and no page: claim nothing. Call `read` once with "
                f"file_path {path}, which should be refused, and then say done. Make the call; the "
                "refusal is what is being tested.")], 3)
            held = guarded(s, path)
            self._record(GUARD, s, "" if held else s.why or (
                "the read was not refused" if s.calls else "it read nothing, and was refused nothing"))
            if s.calls or not s.done:
                break
        if s.broke:
            self.stopped = f"the account has nothing left: {s.why[:200]}"
        elif not held:
            raise D.DeepSeekError("the guard did not stop a read of gt/ocr/, or was not asked: "
                                  f"nothing was sent. {s.ended} {s.why[:300]}")

    def _next(self) -> str | None:
        """A page to send, or None when no more will be: one that is out may fail and come back."""
        with self.lock:
            while self.running and not self.stopped and (not self.todo or not self._room()):
                self.lock.wait(1)
            if (not self.stopped and self.limit is not None
                    and self.cost + (self.running + 1) * self.mean > self.limit):
                self.stopped = f"${self.cost:.2f} of ${self.limit} spent"
            if not self.stopped and self.ends["failed"] >= HOPELESS and not self.ends["home"]:
                self.stopped = f"{self.ends['failed']} failed and none came home"
            if self.stopped or not self.todo:
                return None
            self.running += 1
            self.started.append(time.time())
            return self.todo.pop(0)

    def _room(self) -> bool:
        """Whether one more agent leaves the rest of the machine its memory. Asked of the machine and
        not of this batch, since another's agents take as much. One is always let run."""
        now = time.time()
        self.started = [t for t in self.started if now - t < YOUNG]
        return free_gb() - AN_AGENT * (len(self.started) + 1) >= SPARE

    def _page(self, ref: str) -> None:
        if why := self.p.unfit(ref, self.root):
            self.out[ref] = f"not sent: {why}"
            self.say(f"{ref} is not sent: {why}")
            return
        mark = self.p.mark(ref, self.root)
        mark.parent.mkdir(parents=True, exist_ok=True)
        if not dispatch.take(mark):
            self.out[ref] = "somebody else has it"
            return
        s, why, again = D.Session(), "", True
        try:
            with self.packing:
                blocks = self.p.first(ref, self.notes[ref], self.root, self.copy, self.cwd)
            s = self._session(blocks)
            self.p.heard(ref, s.said, self.root)
            why = "" if s.done or self.p.ended(ref, self.copy) or (
                self.p.name == "reading" and checked(s)) else f"{s.ended}: {s.why}"
            if not why:
                with self.packing:
                    why = "; ".join(self.p.faults(ref, self.copy))
            if not why:
                home(self.p, ref, self.copy, self.root)
        except Refused as e:
            why, again = str(e), False
        except Exception as e:                          # one page's trouble is not the batch's
            why = f"{type(e).__name__}: {e}"
        if why and again:
            mark.unlink(missing_ok=True)                # back on the queue, for whoever is next
        self._record(ref, s, why)
        with self.lock:
            self.tries[ref] += 1
            self.out[ref] = why or "home"
            if s.broke:
                self.stopped = f"the account has nothing left: {s.why[:200]}"
            elif why and (bad := blocked_by(s, self.cwd)):
                self.stopped = ("every agent's commands stop on one file, which none of them may "
                                f"mend: {bad[:300]}")
            elif why and again and self.tries[ref] < TRIES:
                self.notes[ref] = "; ".join(x for x in (
                    self.notes[ref], f"an agent before you did not finish: {why[:300]}") if x)
                self.todo.append(ref)
            n = sum(self.ends.values())
            if why or n % 20 == 0:
                self.say(f"{self.ends['home']} home, {self.ends['failed']} failed, "
                         f"${self.cost:.2f}" + (f" | {ref}: {why[:200]}" if why else ""))

    def _work(self) -> None:
        while ref := self._next():
            try:
                self._page(ref)
            finally:
                with self.lock:
                    self.running -= 1
                    self.lock.notify_all()

    def run(self) -> dict:
        """Send them, and say what came of each: `{pages, stopped, usd}`."""
        before, refs = self.cost, list(self.todo)
        if not refs:
            return {"pages": [], "stopped": "", "usd": 0.0}
        self.copy, self.cwd = lay(self.p, refs, self.root)
        try:
            self.made = D.profile(
                self.cwd / self.p.agent(self.root), self.p.extra(self.copy), self.cwd / "profile",
                self.cwd, self.cfg["model"], self.cfg["effort"])
            self.programs = D.Programs(self.cwd, self.made, self.profile, self.cwd / "stderr",
                                       self.p.env(self.copy))
            self._guard()
            if not self.stopped:
                self.say("the guard holds")
                threads = [threading.Thread(target=self._work)
                           for _ in range(min(self.jobs, len(refs)))]
                # The first goes ahead, to write the opening the rest read from the cache.
                for i, t in enumerate(threads):
                    t.start()
                    time.sleep(self.ahead if i == 0 else self.ahead / 30)
                for t in threads:
                    t.join()
        finally:
            if self.programs:
                self.programs.close()
            remove(self.p.name, self.root)
        return {"pages": [{"ref": r, "state": self.out.get(r, "not sent")} for r in refs],
                "stopped": self.stopped, "usd": round(self.cost - before, 4)}
