"""A question about how a whole book is zoned, asked once (`zones settle`).

A reviewer who meets a kind of thing the conventions do not settle says so in its review, as
`{"name", "lines", "ask"}`; one who meets it again gives the `name` and its own `lines`, and no
`ask`. **The name is the question**: every place it came up is in the reviews, and nothing
else holds a list of them.

What was said of a question is kept by who said it, `{NAME: {…}}`: the editor's answer in
`gt/zones/_questions.json`, `{label | above, rule, at}`; an agent's word that two names are one
question in `llm/zones/_questions.json`, `{same_as, by}`. An answer is laid over each review as
it is read (`overlay`), under the editor's word on a single zone, so a page reviewed before the
answer and one reviewed after come out alike. Its `rule` goes into the book's
`config/zoning.md`, which every later batch is sent.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import zones as zmod
from . import zones_config as zc
from .lines import line_band
from .paths import page_refs_under, verdict_path
from .readings import LLM_ZONES
from .refs import norm_ref

NAME = "_questions.json"
NAME_RE = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
FIELDS = ("name", "lines", "ask")
HEADING = "## Settled in review"


def _load(root: Path, store: str) -> dict:
    p = Path(root) / store / NAME
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _keep(root: Path, store: str, doc: dict) -> None:
    from .atomic import write_atomic
    p = Path(root) / store / NAME
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + "\n")


def answers(root: Path = Path(".")) -> dict[str, dict]:
    return _load(root, zmod.ZONEDIR)


def called(name: str, root: Path = Path("."), joins: dict | None = None) -> str:
    """The name a question goes by, the one it was joined to where it was."""
    joins = _load(root, LLM_ZONES) if joins is None else joins
    seen = {name}
    while (to := joins.get(name, {}).get("same_as")) and to not in seen:
        seen.add(name := to)
    return name


def entries(v: dict | None) -> list[dict]:
    """The questions a review holds that are fit to read; `errors` says what is not."""
    said = v.get("questions") if isinstance(v, dict) else None
    return [q for q in said if isinstance(q, dict) and isinstance(q.get("name"), str)
            and isinstance(q.get("lines"), list)] if isinstance(said, list) else []


def errors(v: dict, ref: str, root: Path, lines: set[int]) -> list[str]:
    said, out = v.get("questions", []), []
    if not isinstance(said, list):
        return ["`questions` must be a list"]
    asked = None
    for k, q in enumerate(said, 1):
        if not isinstance(q, dict) or set(q) - set(FIELDS):
            out.append(f"question {k}: its fields are {', '.join(FIELDS)}")
            continue
        name, at = q.get("name"), q.get("lines")
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            out.append(f"question {k}: `name` is a few small words joined by hyphens, "
                       f"not {name!r}")
            continue
        if not isinstance(at, list) or not at or any(
                isinstance(i, bool) or i not in lines for i in at):
            out.append(f"question {k}: `lines` are the lines it is about, on this page: {at!r}")
        if not str(q.get("ask") or "").strip():
            asked = asked if asked is not None else book(root, but=ref)
            if called(name, root) not in asked:
                out.append(f"question {k}: nobody has asked {name!r} yet, so say in `ask` "
                           "what it asks")
    return out


def book(root: Path = Path("."), but: str = "") -> dict[str, dict]:
    """Every question the reviews hold: `{name: {ask, places, answer}}`, `places` being
    `(ref, lines)`, but those of the page `but`."""
    from .zones_review import load
    joins, said, out = _load(root, LLM_ZONES), answers(root), {}
    for ref in page_refs_under(root):
        if ref == but or not verdict_path(ref, root).exists():
            continue
        try:
            found = entries(load(ref, root))
        except ValueError:                      # its own gate says so
            continue
        for q in found:
            name = called(q["name"], root, joins)
            rec = out.setdefault(name, {"ask": "", "places": [], "answer": said.get(name)})
            # The one it goes by asks it; a joined one's words stand only until then.
            if q.get("ask") and (not rec["ask"] or q["name"] == name != rec.get("by")):
                rec["ask"], rec["by"] = q["ask"].strip(), q["name"]
            rec["places"].append((ref, q["lines"]))
    return out


# ------------------------------------------------------------------- on one page

def spans(v: dict | None, zones: list[dict], lines: list[dict], root: Path) -> list[dict]:
    """Where the page's questions are, `{name, y0, y1}`: the whole zone where its lines are
    all a question names, else those lines. `lines` are the page's as the review saw them."""
    joins, out = _load(root, LLM_ZONES), []
    by_line = {int(r["index"]): r for r in lines}
    for q in entries(v):
        held: dict = {}
        for i in q["lines"]:
            if i in by_line and (at := line_band(by_line[i], zones)) is not None:
                held.setdefault(at, set()).add(i)
        for at, some in held.items():
            z = zones[at]
            whole = some == {i for i, r in by_line.items() if line_band(r, zones) == at}
            y = ([z["y0"], z["y1"]] if whole else
                 [min(by_line[i]["vpos"] for i in some),
                  max(by_line[i]["vpos"] + by_line[i]["height"] for i in some)])
            out.append({"name": called(q["name"], root, joins), "y0": round(y[0]),
                        "y1": round(y[1]), "whole": whole})
    return out


def overlay(v: dict | None, zones: list[dict], lines: list[dict], root: Path) -> list[dict]:
    """The page's zones with the editor's answers to its questions in them."""
    from . import zone_answers
    said = answers(root)
    if not said or not entries(v):
        return zones
    return zone_answers.overlay(zones, [
        {"y0": s["y0"], "y1": s["y1"], "label": a.get("label"), "gone": bool(a.get("above")),
         "fill": True}
        for s in spans(v, zones, lines, root) if (a := said.get(s["name"]))
        and (s["whole"] or not a.get("above"))], lines)


def settled(ref: str, root: Path, zones: list[dict]) -> set[int]:
    """Which of the page's zones, from 0, an answer to a question has made what they are."""
    from . import zones_review as zr
    v, said = zr.legible(ref, root), answers(root)
    if not said or not entries(v):
        return set()
    lines = zr.baseline(ref, root, v.get("reviewed"))["lines"]
    return {i for s in spans(v, zones, lines, root) if s["name"] in said
            for i, z in enumerate(zones) if z["y0"] <= (s["y0"] + s["y1"]) / 2 <= z["y1"]}


# --------------------------------------------------------------- the book's, and its answer

def listed(root: Path = Path("."), cfg: dict | None = None) -> list[dict]:
    """Every question nobody has answered: `{name, ask, pages, zoned, refs}`, `zoned` being
    what its places are for now."""
    from collections import Counter

    from .zones_accept import standing
    cfg, out = cfg or zc.load_config(root), []
    for name, q in sorted(book(root).items(), key=lambda kv: -len(kv[1]["places"])):
        if q["answer"]:
            continue
        now: Counter = Counter()
        refs = sorted({r for r, _ in q["places"]}, key=zmod.parse_ref)
        for ref in refs:
            for s in _places(ref, root, cfg, name, standing):
                now[s["is"]] += 1
        out.append({"name": name, "ask": q["ask"], "pages": len(refs),
                    "zoned": ", ".join(f"{k} {n}" for k, n in now.most_common()),
                    "refs": " ".join(refs)})
    return out


def _places(ref: str, root: Path, cfg: dict, name: str, standing) -> list[dict]:
    """This question's spans on the page, each with the label it has now (`is`)."""
    from . import zones_review as zr
    v = zr.legible(ref, root)
    now = standing(ref, root, cfg)
    if not now.get("zones"):
        return []
    lines = zr.baseline(ref, root, v.get("reviewed"))["lines"]
    out = []
    for s in spans(v, now["zones"], lines, root):
        if s["name"] == name:
            mid = (s["y0"] + s["y1"]) / 2
            z = next((z for z in now["zones"] if z["y0"] <= mid <= z["y1"]), None)
            out.append({**s, "is": z["label"] if z else ""})
    return out


def bullet(rule: str, day: str = "") -> str:
    """The rule as it goes into `config/zoning.md`."""
    import textwrap
    return textwrap.fill(f"- {rule.strip()} (the editor, {day or time.strftime('%Y-%m-%d')})",
                         92, subsequent_indent="  ", break_on_hyphens=False)


def settle(name: str, root: Path = Path("."), label: str | None = None, above: bool = False,
           rule: str = "", commit: bool = False, tick=None) -> dict:
    """The editor's answer. Every place the question came up takes it, but on a page they
    have saved or in a zone they have answered for; the rule goes into the book's
    conventions. `{name, answer, rule, places}`."""
    from . import zone_answers, zones_accept
    cfg = zc.load_config(root)
    have = book(root)
    name = called(name, root)
    if name not in have:
        raise ValueError(f"nobody has asked {name!r}: the open ones are "
                         f"{', '.join(n for n, q in have.items() if not q['answer']) or 'none'}")
    if (label is None) == (not above):
        raise ValueError("say what it is, --label, or that it is part of what stands above "
                         "it, --above")
    if label is not None and label not in zc.types_by_label(cfg):
        raise ValueError(f"{label!r} is not one of {', '.join(zc.types_by_label(cfg))}")
    if not rule.strip():
        raise ValueError("--rule says it in words, for whoever zones a later page")
    refs = sorted({r for r, _ in have[name]["places"]}, key=zmod.parse_ref)
    places, relay = [], []
    for n, ref in enumerate(refs, 1):
        saved = zmod.has_zones(ref, root)
        theirs = zone_answers.load(ref, root)["zones"]
        for s in _places(ref, root, cfg, name, zones_accept.standing):
            mid = (s["y0"] + s["y1"]) / 2
            why = ("you saved the page" if saved else "you answered for it" if any(
                a["y0"] <= mid <= a["y1"] for a in theirs) else "")
            places.append({"ref": ref, "y0": s["y0"], "y1": s["y1"], "is": s["is"],
                           "becomes": "" if why else label or "part of the zone above",
                           "left_alone": why})
        if not saved and zones_accept.accepted(ref, root):
            relay.append(ref)
        if tick:
            tick(ref, n, len(refs))
    text = bullet(rule)
    if commit:
        said = answers(root)
        old = said.get(name)
        said[name] = {**({"label": label} if label else {"above": True}),
                      "rule": text, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        _keep(root, zmod.ZONEDIR, said)
        _write_rule(root, text, old and old["rule"])
        for ref in relay:
            zones_accept.lay_again(ref, root, cfg)
    return {"name": name, "ask": have[name]["ask"], "answer": label or "part of the zone above",
            "rule": text, "places": places}


def _write_rule(root: Path, text: str, old: str | None) -> None:
    """Into the book's `config/zoning.md`, in place of what the same question was told."""
    from .atomic import write_atomic
    p = Path(root) / "config" / "zoning.md"
    doc = p.read_text(encoding="utf-8").rstrip("\n") if p.exists() else "# Zoning this book"
    if old and old in doc:
        doc = doc.replace(old, text)
    elif HEADING in doc:
        head, tail = doc.split(HEADING, 1)
        # At the end of its own section, whatever follows it.
        at = tail.find("\n## ")
        body, rest = (tail, "") if at < 0 else (tail[:at].rstrip("\n"), "\n" + tail[at:])
        doc = f"{head}{HEADING}{body}\n{text}{rest}"
    else:
        doc = f"{doc}\n\n{HEADING}\n\n{text}"
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, doc + "\n")


def join(name: str, into: str, root: Path = Path("."), by: str = "",
         commit: bool = False) -> dict:
    """Say two names are one question, which goes by `into`."""
    have = book(root)
    if not have.get(called(name, root)) or not have.get(called(into, root)):
        raise ValueError(f"the questions are {', '.join(have) or 'none'}")
    if called(name, root) == called(into, root):
        raise ValueError(f"{name} and {into} are one question already")
    if have[called(name, root)]["answer"]:
        raise ValueError(f"{name} is answered: join the other to it")
    if commit:
        if not by.startswith("model:") and by != "ed":
            raise ValueError("whose word is it? --by model:NAME, or ed")
        doc = _load(root, LLM_ZONES)
        doc[called(name, root)] = {"same_as": called(into, root), "by": by}
        _keep(root, LLM_ZONES, doc)
    return {"name": called(name, root) if not commit else name, "goes_by": called(into, root),
            "commit": commit}


def block(root: Path, since: float) -> str:
    """What `zones claim` prints under the page: the questions open now, and those answered
    after `since`, when the batch was sent out."""
    open_, new = [], []
    for name, q in sorted(book(root).items()):
        if not q["answer"]:
            open_.append(f"- `{name}` ({len({r for r, _ in q['places']})} pages): {q['ask']}")
        elif time.mktime(time.strptime(q["answer"]["at"][:19], "%Y-%m-%dT%H:%M:%S")) >= since:
            new.append(q["answer"]["rule"])
    out = ""
    if new:
        out += ("\nThe editor has settled these since your prompt was written. Each is a "
                "convention:\n\n" + "\n".join(new) + "\n")
    if open_:
        out += ("\nAsked of the editor already, and not answered yet. Where your page has one, "
                "add it to your `questions` by its name:\n\n" + "\n".join(open_) + "\n")
    return out


def on_page(ref: str, root: Path = Path(".")) -> list[tuple[int, int]]:
    """The stretches of the page some question is about, open or answered."""
    from . import zones_review as zr
    v = zr.legible(norm_ref(ref), root)
    if not entries(v):
        return []
    base = zr.baseline(ref, root, v.get("reviewed"))
    by_line = {int(r["index"]): r for r in base["lines"]}
    return [(by_line[i]["vpos"], by_line[i]["vpos"] + by_line[i]["height"])
            for q in entries(v) for i in q["lines"] if i in by_line]
