"""`harness verbs` — `VERBS.md` addressed by verb instead of read whole.

One action, deliberately: a lookup into a file that is already gated. It exists because an
agent that reads the whole reference spends a fifth of its context on it.
"""
from __future__ import annotations

from ..verbs import lookup
from ._common import action, arg, group, out


def register(cli):
    g = group(cli, "verbs", "the CLI's own reference, one entry at a time — "
              "what an action does, reads, writes, and what its exit code means",
              section="Apparatus and reports")

    p = action(g, "show", run_show,
               help="one action's entry from VERBS.md (`verbs show reading zoom`), a "
               "whole group's plus the Conventions that bind every action "
               "(`verbs show ocr`), or — with nothing named — the list of every "
               "action there is. Reach for this instead of reading the reference: "
               "it is ~100 KB and answering one question with all of it has cost a "
               "single reading pass a fifth of its context")
    arg(p, "query", nargs=-1, metavar="[GROUP [ACTION]]")


def run_show(a) -> int:
    q = " ".join(a.query or ())
    # Never pass `a.root`: the reference is the harness's, not the text's, and is read from
    # the checkout this code runs from.
    rec = lookup(q)
    # Prose goes to stdout as prose; `out()` would wrap it in a table.
    if rec["text"]:
        print(rec["text"])
    else:
        out(a, [{"action": n} for n in rec["actions"]], name="actions")
    return 0
