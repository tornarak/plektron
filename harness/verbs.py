"""`VERBS.md`, addressable by verb, so nobody has to read all of it to use one of it.

`VERBS.md` stays the single source, gated by `test_cli_surface.py`; this only slices it on
its `### group action` headings.
"""
from __future__ import annotations

import re
from pathlib import Path

from .layout import repo_root

DOC = Path("harness/VERBS.md")

#: `### group action`, and **both words are required**: a bare `### lines` would parse as an
#: action and answer `lookup("lines")` in place of the group. Must match the same headings
#: as `test_cli_surface`'s `_HEADING`, or the two disagree in silence;
#: `test_verbs_and_codepoints.py` holds them together.
HEAD = re.compile(r"^### (?P<name>[\w-]+ [\w-]+)", re.MULTILINE)


def _text(root: Path | None = None) -> str:
    p = (root or repo_root()) / DOC
    if not p.exists():
        raise FileNotFoundError(f"{DOC} is missing; it is the CLI's reference")
    return p.read_text(encoding="utf-8")


def entries(root: Path | None = None) -> dict[str, str]:
    """Every `### group action` heading mapped to its body, heading included."""
    text = _text(root)
    hits = list(HEAD.finditer(text))
    out: dict[str, str] = {}
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        out[m.group("name")] = text[m.start():end].rstrip()
    return out


def conventions(root: Path | None = None) -> str:
    """The `## Conventions` block — what holds across every action."""
    text = _text(root)
    i = text.find("## Conventions")
    if i < 0:
        return ""
    j = text.find("\n## ", i + 1)
    return text[i:j if j > 0 else len(text)].rstrip()


def lookup(query: str, root: Path | None = None) -> dict:
    """One action, or a whole group, or the list of what there is.

    `""` lists every action name and nothing else. `"lines"` returns that group's entries
    plus Conventions, the rules that hold across every action. `"reading zoom"` returns one
    entry. An unknown name raises, naming the near misses.
    """
    all_ = entries(root)
    q = " ".join(str(query or "").split())
    if not q:
        return {"query": "", "actions": sorted(all_), "text": ""}
    if q in all_:
        return {"query": q, "actions": [q], "text": all_[q]}
    group = {k: v for k, v in all_.items() if k.split()[0] == q}
    if group:
        return {"query": q, "actions": sorted(group),
                "text": conventions(root) + "\n\n"
                        + "\n\n".join(group[k] for k in sorted(group))}
    near = sorted(k for k in all_ if q in k)
    raise ValueError(
        f"{q!r} names no action in {DOC}. "
        + (f"Did you mean: {', '.join(near)}?" if near else
           f"Run it with no argument for the list of {len(all_)} actions."))
