"""The human view. `emit.py` stays the serializer and never learns about terminals.

Three output modes, and **the default is decided by `sys.stdout.isatty()`**:

    --json      indented JSON, the parse-this-as-a-contract escape
    --toon      TOON, whatever the stream is
    (neither)   TOON down a pipe, an aligned table at a terminal

A model's invocation has no TTY, so it gets TOON while a human gets columns. `--toon`
lets a human reproduce exactly what a model saw.

**Nothing here truncates.** `rich.Table` ellipsizes a cell that will not fit, and a `…`
inside a page ref or a Tier-1 form reads as a value and is not one. So the console is
built at the table's own natural width, measured before rendering, and never smaller;
output too wide for the terminal is the pager's problem.

**Payload shapes.** A uniform list of records becomes a table, a flat dict aligned
`key: value`, a list of scalars a wrapped comma list, a dict of those sections each in
turn (`_sections`). **Anything ragged or nested falls back to TOON**; no layout is
invented for it.

**Scalars are spelled the way TOON spells them** — `null`, `true`, `false`, never
Python's `None`/`True`.

**rich is imported lazily and only in table mode**: it costs 38 ms on a CLI whose whole
`--help` is 110 ms, and `test_render.py` pins it. Never align by `len`: `len("g̣")` is 2
where its display width is 1, the store being NFD; `rich.cells.cell_len` returns 1.
"""
from __future__ import annotations

import contextlib
import os
import shlex
import shutil
import subprocess
import sys
import time

from .emit import emit

MODES = ("json", "toon", "table")


def mode(a) -> str:
    """Which of the three, decided once per invocation.

    `--json` and `--toon` are mutually exclusive at the parser, so their order here is
    not a precedence rule.

    **Cached on the namespace**, because `pager` replaces `sys.stdout` before the action
    runs, and the answer must come from the real one.
    """
    if (cached := getattr(a, "_mode", None)) is not None:
        return cached
    if getattr(a, "json", False):
        m = "json"
    elif getattr(a, "toon", False):
        m = "toon"
    else:
        m = "table" if sys.stdout.isatty() else "toon"
    try:
        a._mode = m
    except AttributeError:                      # a mapping-ish fake in a test
        pass
    return m


# ------------------------------------------------------------------- palette
#
# Rich's own `repr.*` theme, by the cell's *type* and **never as a verdict**: a renderer
# cannot tell `keyed: false` (an unread page, ordinary) from `ok: false` (a gate failed).
# Only `report` below knows a verdict. Numbers are not painted: they are most cells, and
# would drown the rest.
NULL = "repr.none"
BOOL = {True: "repr.bool_true", False: "repr.bool_false"}
HEADER = "bold"


def colour() -> bool:
    """Whether to emit ANSI, by the conventions the environment already uses.

    `NO_COLOR` wins over `FORCE_COLOR`, and both beat the TTY test.
    """
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


# ------------------------------------------------------------------ sections
#
# A verb may print several tables, since two key sets have to be two tables in TOON. So
# that `--json` is always **one document**, JSON mode buffers and `flush` emits: the
# payload bare for one section, an object keyed by section name for several.
#
# Known limit: a section that is empty this run may be missing its key, so consumers
# should use `.get()`.
_SECTIONS: list[tuple[str | None, object, str | None]] = []


def collect(name: str | None, obj, default: str | None = None) -> None:
    _SECTIONS.append((name, obj, default))


def flush() -> str | None:
    """The buffered sections as one JSON document, or None if nothing buffered.

    **A verb names only its extra sections**; the primary one takes the action's name,
    so `zones check --json` reads `{"check": {...}, "pages": [...]}`. Raises where two
    sections resolve to one key, which would silently drop a whole table.
    """
    sections, _SECTIONS[:] = list(_SECTIONS), []
    if not sections:
        return None
    if len(sections) == 1:
        return emit(sections[0][1], as_json=True)
    names = [n or d or "" for n, _, d in sections]
    if len(set(names)) != len(names) or not all(names):
        raise ValueError(
            f"--json: {len(sections)} sections resolve to {sorted(set(names))} — a "
            "verb printing more than one table must give each a distinct name, or "
            "they cannot be one document (see harness/render.py)")
    return emit(dict(zip(names, (o for _, o, _ in sections), strict=True)),
                as_json=True)


def render(obj, m: str = "toon") -> str:
    """Serialize a payload for one of the three modes. Never mutates `obj`."""
    if m == "json":
        return emit(obj, as_json=True)
    if m == "toon":
        return emit(obj)
    text = _table(obj)
    return emit(obj) if text is None else text


# --------------------------------------------------------------------- shapes


def _scalar(v) -> str:
    """One cell, spelled as TOON spells it, without TOON's quoting of its delimiter."""
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    return str(v)


def _is_scalar(v) -> bool:
    return v is None or isinstance(v, (str, int, float, bool))


def _numeric(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _records(obj) -> list[dict] | None:
    """`obj` as a uniform list of flat records, or None if it is not one.

    Uniform means **identical key sets and every value a scalar**, the condition TOON's
    own tabular collapse requires.
    """
    if not isinstance(obj, list) or not obj:
        return None
    if not all(isinstance(r, dict) and r for r in obj):
        return None
    keys = list(obj[0])
    if any(list(r) != keys for r in obj):
        return None
    if any(not _is_scalar(v) for r in obj for v in r.values()):
        return None
    return obj


# ---------------------------------------------------------------------- table


def _table(obj) -> str | None:
    """The rendered payload, or None to fall back to TOON."""
    if isinstance(obj, list) and not obj:
        return "(none)"             # never blank, which reads as clean
    if rows := _records(obj):
        return _grid(list(rows[0]), rows)
    if isinstance(obj, dict) and obj and all(_is_scalar(v) for v in obj.values()):
        return _pairs(obj)
    if isinstance(obj, list) and all(_is_scalar(v) for v in obj):
        return _wrapped([_scalar(v) for v in obj])
    if (sections := _sections(obj)) is not None:
        return sections
    return None


def _sections(obj) -> str | None:
    """A payload built of named sections, drawn as a head block then one table each.

    The same picture as a verb that calls `out()` once per section (`proposal marks`
    hands its sections over in one dict). **Every** value must be a scalar or a
    renderable record list, and at least one a list; else None, and TOON.
    """
    if not isinstance(obj, dict) or not obj:
        return None
    head, blocks = {}, []
    for k, v in obj.items():
        if _is_scalar(v):
            head[k] = v
        elif isinstance(v, list) and (not v or _records(v) is not None):
            blocks.append((k, _grid(list(v[0]), v) if v else "(none)"))
        else:
            return None
    if not blocks:
        return None
    parts = [_pairs(head)] if head else []
    parts += [f"{rule(k)}\n{body}" for k, body in blocks]
    return "\n".join(parts)


def _console(width: int):
    """A string-capturing console at exactly `width`, never narrower."""
    import io

    from rich.console import Console

    return Console(file=io.StringIO(), width=width, force_terminal=colour(),
                   soft_wrap=False, highlight=False)


def _flush(console) -> str:
    # rich right-pads every line to the console width.
    return "\n".join(ln.rstrip() for ln in console.file.getvalue().split("\n")).rstrip("\n")


def _cell(v):
    """One value as a styled `Text` — the colour is the value's *type*, see above."""
    from rich.text import Text

    if v is None:
        return Text("null", style=NULL)
    if isinstance(v, bool):
        return Text(_scalar(v), style=BOOL[v])
    return Text(_scalar(v))


def _grid(keys: list[str], rows: list[dict]) -> str:
    from rich.table import Table

    # A column is right-justified only when **every** value in it is a number.
    # Deciding per cell would stagger a column holding a count and a `null`.
    right = {k for k in keys if all(_numeric(r[k]) for r in rows)}

    def build():
        t = Table(box=None, pad_edge=False, header_style=HEADER)
        for k in keys:
            t.add_column(k, justify="right" if k in right else "left",
                         no_wrap=True, overflow="ignore")
        for r in rows:
            t.add_row(*(_cell(r[k]) for k in keys))
        return t

    # Measured before it is drawn, so the console is wide enough that rich never shrinks
    # a column, which is the only way a `…` can appear.
    probe = _console(10_000)
    natural = build().__rich_measure__(probe, probe.options).maximum

    console = _console(max(natural, _term_width()))
    console.print(build())
    return _flush(console)


def _pairs(record: dict) -> str:
    """A single flat record as aligned `key: value`. Through rich's `Table`, never
    `ljust`, for `cell_len` (module docstring)."""
    from rich.table import Table

    def build():
        # `collapse_padding` for one space between the columns, not two.
        t = Table(box=None, pad_edge=False, show_header=False,
                  collapse_padding=True)
        t.add_column(style=HEADER, no_wrap=True, overflow="ignore")
        t.add_column(no_wrap=True, overflow="ignore")
        for k, v in record.items():
            t.add_row(f"{k}:", _cell(v))
        return t

    probe = _console(10_000)
    console = _console(max(build().__rich_measure__(probe, probe.options).maximum,
                           _term_width()))
    console.print(build())
    return _flush(console)


def _wrapped(items: list[str]) -> str:
    """A bare list of scalars — `ocr pages`' 34 refs — comma-joined and wrapped."""
    import textwrap

    return "\n".join(textwrap.wrap(", ".join(items), width=_term_width(),
                                   break_long_words=False,
                                   break_on_hyphens=False)) or "(none)"


# ----------------------------------------------------------------- progress
#
# **On stderr**, so `harness … > file` holds exactly the payload.
#
# Drawn only once the work has run this many seconds, never by item count, which cannot
# tell a 4-page raster sweep (~1 s) from a 40-page `ocr lines` (~5 ms).
PROGRESS_AFTER = 0.5


@contextlib.contextmanager
def progress(label: str):
    """Yield a `tick(item, done, total)` for `parallel.pmap`, if anyone is watching.

    Yields **None** whenever stderr is not a terminal, and `pmap` skips the call
    entirely. The bar is `transient`: only the payload stays on the screen.
    """
    if not sys.stderr.isatty():
        yield None
        return

    from rich.console import Console
    from rich.progress import (
        BarColumn,
        MofNCompleteColumn,
        Progress,
        TextColumn,
        TimeElapsedColumn,
    )

    bar = Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(), MofNCompleteColumn(), TimeElapsedColumn(),
        TextColumn("{task.fields[item]}"),
        console=Console(stderr=True), transient=True)
    task, started = bar.add_task(label, total=None, item=""), time.monotonic()

    def tick(item, done: int, total: int) -> None:
        if not bar.live.is_started:
            if time.monotonic() - started < PROGRESS_AFTER:
                return
            bar.start()
        bar.update(task, completed=done, total=total, item=str(item))

    try:
        yield tick
    finally:
        if bar.live.is_started:
            bar.stop()


DEFAULT_PAGER = "less -SRFX"


@contextlib.contextmanager
def pager(a):
    """Send this invocation's stdout to `$PAGER`, on `--pager` only.

    In `DEFAULT_PAGER`, `-S` chops long lines instead of wrapping them, so the columns
    of a wide table stay aligned; `-R` passes the colour through; `-X` leaves the output
    in the scrollback; `-F` prints a short payload inline.

    Redirects `sys.stdout`, so every print reaches the pager, including `tei validate`'s
    prose, which does not go through `out()`.

    An action declared `pageable=False` is never paged. The servers (`zones edit`, `ocr
    review`) must be: they print a URL and block, and it would sit unread in the pager.
    """
    cmd = os.environ.get("PAGER", DEFAULT_PAGER)
    if (mode(a) != "table" or not getattr(a, "pager", False)
            or not getattr(a, "_pageable", True) or not cmd.strip()):
        yield
        return
    argv = shlex.split(cmd)
    if not shutil.which(argv[0]):
        yield
        return
    proxy = _LazyPager(argv)
    saved, sys.stdout = sys.stdout, proxy
    try:
        yield
    finally:
        sys.stdout = saved
        proxy.close()


class _LazyPager:
    """A stdout stand-in that starts the pager on the first byte written.

    Lazy because of the progress bar, which draws on the same terminal: a sweep prints
    at its end, so the bar is finished before the pager starts.
    """

    def __init__(self, argv: list[str]):
        self._argv, self._proc = argv, None

    def _stdin(self):
        if self._proc is None:
            self._proc = subprocess.Popen(
                self._argv, stdin=subprocess.PIPE, text=True,
                env={**os.environ, "LESSCHARSET": "utf-8"})
        return self._proc.stdin

    def write(self, s: str) -> int:
        try:
            return self._stdin().write(s)
        except BrokenPipeError:
            # The reader quit first, `q` in less: ordinary, not an error.
            return len(s)

    def flush(self) -> None:
        with contextlib.suppress(BrokenPipeError, ValueError):
            if self._proc is not None:
                self._proc.stdin.flush()

    def isatty(self) -> bool:
        # The pager is one. `mode` is resolved and cached before this object exists.
        return True

    def close(self) -> None:
        if self._proc is None:
            return
        with contextlib.suppress(BrokenPipeError, ValueError):
            self._proc.stdin.close()
        self._proc.wait()


# The line heads `validate.Report.render` prints, which must stay in step with it. The one
# place a verdict is known, since the report states it itself.
_VERDICTS = {
    "RESULT: PASS": "bold green", "RESULT: FAIL": "bold red",
    "ERROR": "red", "WARN": "yellow", "WORKLIST": "cyan", "METRICS": "bold",
}


def report(text: str, m: str = "toon") -> str:
    """`validate.Report.render`'s prose, with its verdict lines painted.

    **Gated on table mode as well as `colour()`**: it is printed unconditionally, so
    `FORCE_COLOR` alone would put ANSI into a piped gate report.
    """
    if m != "table" or not colour():
        return text
    # `Style.render` and **never** a `Console`, whose width would silently crop a long
    # line such as `METRICS:`.
    from rich.style import Style

    out = []
    for line in text.split("\n"):
        head = next((h for h in _VERDICTS if line.startswith(h)), None)
        style = _VERDICTS.get(head)
        out.append(Style.parse(style).render(line) if style else line)
    return "\n".join(out)


def rule(name: str) -> str:
    """A section label for table mode — the `# name` line's terminal spelling."""
    from rich.cells import cell_len

    pad = max(0, _term_width() - cell_len(name) - 1)
    line = f"{name} {'─' * pad}"
    return f"\033[1m{line}\033[0m" if colour() else line


def _term_width() -> int:
    import shutil

    return shutil.get_terminal_size(fallback=(80, 24)).columns
