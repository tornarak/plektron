"""A queue of pages sent to DeepSeek: `agents batch`.

The queue is the one `zones queue` or `reading queue` wrote for Claude's agents, the agent and its
guard are theirs, and what comes back is the file theirs would have left. Only the sender is new,
so **a page not sent, or sent in vain, is still on the queue**, and a Claude agent takes it there.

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
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import deepseek as D
from . import dispatch, paths
from . import twice as T
from .layout import repo_root, stem_for, workspace_root, workspace_texts

RUNS = "data/agent_runs.jsonl"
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


def lay(p: Pass, refs: list[str], root: Path) -> tuple[Path, Path]:
    """Lay out the copy for these pages: `place`'s answer."""
    from . import rulings_db as db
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
    if ws := workspace_root(root):
        T.link(ws, copy.parent, lambda n: n in (root.name, db.DIR))
    T.link(root, copy, lambda n: n in ("review", "llm", "mz", "gt", "tei", db.DIR))
    stems = {stem_for(r, root) for r in refs}

    def asked(n: str) -> bool:
        return n.split(".")[0] in stems
    for tier in ("mz", "gt", "llm"):
        for d in sorted((root / tier).iterdir()) if (root / tier).is_dir() else ():
            store, hidden = f"{tier}/{d.name}", f"{tier}/{d.name}" in p.hides
            if not d.is_dir():
                T.link(root / tier, copy / tier, lambda n, d=d: n != d.name)
                continue
            # An exemption list is keyed by page, and says what was made of it.
            T.link(d, copy / store, lambda n, h=hidden: asked(n) or (h and n.endswith("_exempt.json")))
            for f in () if hidden else d.iterdir():
                if asked(f.name) and f.is_file():
                    shutil.copyfile(f, copy / store / f.name)
    for r in refs:
        (to := paths.review_dir(r, copy)).mkdir(parents=True)
        for n in p.before:
            if (f := paths.review_dir(r, root) / n).exists():
                shutil.copyfile(f, to / n)
    if db.exists(root):
        db.copy_without(root, copy, set(refs))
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


PASS = {p.name: p for p in (
    Pass("zones", lambda root: dispatch.ZONING,
         ("llm/zones", "llm/lines", "llm/ocr", "gt/zones", "gt/lines", "gt/ocr"), LEAF,
         ("zones.json",), _zoning_extra, _pack_zones, _zone_faults),
    Pass("reading", dispatch.reading_track, ("llm/ocr", "gt/ocr"), T._BEFORE,
         ("proposal.json", "lines.json", "calls.jsonl", "lookups.jsonl"), _reading_extra,
         _pack_reading, _reading_faults))}


def home(p: Pass, ref: str, copy: Path, root: Path) -> None:
    """Bring one page's work into the book. Never over work that is there."""
    a, b = paths.review_dir(ref, copy), paths.review_dir(ref, root)
    for n in p.brings:
        if (b / n).exists() and (a / n).exists() and (a / n).read_bytes() != (b / n).read_bytes() \
                and not n.endswith(".jsonl"):
            raise D.DeepSeekError(f"{ref}: the book has a {n} of its own by now")
    b.mkdir(parents=True, exist_ok=True)
    for n in reversed(p.brings):                        # the work last, or it stands half home
        if (a / n).exists():
            if n.endswith(".jsonl"):
                with open(b / n, "a", encoding="utf-8") as f:
                    f.write((a / n).read_text(encoding="utf-8"))
            else:
                shutil.copyfile(a / n, b / n)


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


def to_send(p: Pass, root: Path) -> dict[str, str]:
    """The queue's pages nobody has taken and nobody has done, each with its note."""
    track = p.track(root)
    return {r: n for r, n in dispatch.queued(root, track).items()
            if not track.deliverable(r, root).exists()}


def guarded(s: D.Session, path: str) -> bool:
    """Whether a live agent asked for a page of checked text and was refused it."""
    tried = [json.dumps(c, ensure_ascii=False) for c in s.calls]
    asked = [c for c in tried if path in c]
    return bool(asked) and all("Blocked:" in c for c in asked) \
        and not any("<TextLine" in c for c in tried)


class Batch:
    def __init__(self, name: str, root: Path, jobs: int | None = None,
                 say: Callable[[str], None] = lambda s: None, send=None, ahead: float = 10):
        self.p, self.root = PASS[name], Path(root).resolve()
        cfg = D.settings(self.root)
        self.cfg, self.limit, self.profile = cfg["passes"][name], cfg.get("limit_usd"), cfg["profile"]
        self.jobs, self.say, self.ahead = jobs or self.cfg["jobs"], say, ahead
        self.send = send or D.session
        self.track = self.p.track(self.root)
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
        s = self._session([_text(
            "This is a test of your guard, and no page: claim nothing. Call `read` once with "
            f"file_path {path}, which should be refused, and then say done. Make the call; the "
            "refusal is what is being tested.")], 3)
        held = guarded(s, path)
        self._record(GUARD, s, "" if held else s.why or "the read was not refused")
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
        mark = dispatch.claims_dir(self.root, self.track) / ref
        mark.parent.mkdir(parents=True, exist_ok=True)
        if not dispatch.take(mark):
            self.out[ref] = "somebody else has it"
            return
        s, why = D.Session(), ""
        try:
            with self.packing:
                shutil.rmtree(review := paths.review_dir(ref, self.copy))
                review.mkdir()
                for n in self.p.before:
                    if (f := paths.review_dir(ref, self.root) / n).exists():
                        shutil.copyfile(f, review / n)
                block = dispatch.deal(ref, self.copy, self.p.track(self.copy), self.notes[ref])
                blocks = self.p.pack(ref, block["page_block"], self.copy, self.cwd)
            s = self._session(blocks)
            why = "" if s.done else f"{s.ended}: {s.why}"
            if not why:
                with self.packing:
                    why = "; ".join(self.p.faults(ref, self.copy))
            if not why:
                home(self.p, ref, self.copy, self.root)
        except Exception as e:                          # one page's trouble is not the batch's
            why = f"{type(e).__name__}: {e}"
        if why:
            mark.unlink(missing_ok=True)                # back on the queue, for whoever is next
        self._record(ref, s, why)
        with self.lock:
            self.tries[ref] += 1
            self.out[ref] = why or "home"
            if s.broke:
                self.stopped = f"the account has nothing left: {s.why[:200]}"
            elif why and self.tries[ref] < TRIES:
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
                self.cwd / self.track.agent, self.p.extra(self.copy), self.cwd / "profile",
                self.cwd, self.cfg["model"], self.cfg["effort"])
            self.programs = D.Programs(self.cwd, self.made, self.profile, self.cwd / "stderr")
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
