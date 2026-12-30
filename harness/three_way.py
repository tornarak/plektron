"""A file a command writes and a person also edits, written again without losing either's work.

Three things are known of it: what the command `made` last time, what the file says `now`, and
what the command would make of it anew (`new`). Where the person changed nothing the new stands;
where the command has nothing new to say the person's stands; where both changed one thing to
different ends it is a conflict, named and never settled here.
"""
from __future__ import annotations

_GONE = object()
#: What a file says of itself, which is the person's once they have touched it.
_REMARKS = ("_about", "_why")


def merge(made: dict, now: dict, new: dict, path: tuple[str, ...] = ()) -> tuple[dict, list[str]]:
    """The three laid together, and the paths they contradict each other on. An object is
    merged key by key; anything else, a list included, is one thing."""
    out, conflicts = {}, []
    for k in dict.fromkeys((*new, *now, *made)):
        was, is_, to = (d.get(k, _GONE) for d in (made, now, new))
        if isinstance(is_, dict) and (isinstance(to, dict)
                                      or to is _GONE and isinstance(was, dict)):
            got, more = merge(was if isinstance(was, dict) else {}, is_,
                              {} if to is _GONE else to, (*path, k))
            conflicts += more
            got = _GONE if to is _GONE and not got else got
        elif is_ == was or is_ == to:
            got = to
        elif to == was or {k, *path} & set(_REMARKS):
            got = is_
        else:
            got = is_
            conflicts.append(".".join((*path, k)))
        if got is not _GONE:
            out[k] = got
    return out, conflicts
