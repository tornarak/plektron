"""`config/zones.json`: the seven zone types and the columns they are drawn in.

One file, two consumers, and that is the whole reason it is a file rather than a
table of module constants. `zones.py` validates against it; the browser UI receives
it verbatim as a JS literal and draws, binds keys and raises order warnings from the
same numbers. A type added here appears in the UI with its key and colour and in the
validator's rules without either being edited, which is what the brief asked for:
the domain-knowledge assumptions are configurable and exemptible, not hardcoded.

**Every rule in it is a warning.** `order_rules` carries a `severity` field and the
only value it takes is `"warn"` — the shipped config has no rule that can refuse a
save. That is deliberate and it is the house position: a page whose layout breaks
the expected order is the interesting page, and a tool that refuses it teaches its
operator to key a lie. Refusal is reserved for the mechanical impossibilities in
`zones.validate_page` (a zone of negative height, a label nobody declared).

**Side is not persisted anywhere.** `parity_hint` below is what the UI starts a
fresh session on, and nothing more: the editor flips it with `v`, it alternates
across next/prev, and it never reaches the ALTO. Only part 1's parity mapping is
anchored to a printed folio at all (see the file's own `_provenance`), so treating
it as a fact rather than a starting guess would be inventing evidence.
"""
from __future__ import annotations

import re
from itertools import pairwise
from pathlib import Path

from .refs import norm_ref, parse_ref

CONFIG = "config/zones.json"

#: The thresholds `zones_rule` reads, all of them, so a block missing one is
#: refused at load rather than met as a KeyError halfway through a sweep. Only a
#: text whose zones are derived off its text layer carries the block at all; its
#: absence is how `zones propose` knows a text was never calibrated for it.
TEXT_RULE_KEYS = ("head_max_y", "foot_max_w", "number_pad", "gap_min_px",
                  "indent_px", "indent_tol", "heading_max_w", "centre_tol",
                  "gutter_min_px", "gutter_min_rows",
                  "gutter_max_offset", "rule_bridge_px", "rule_fill_min", "footrule_min_px",
                  "footrule_max_start", "footrule_max_end", "stream_rule_min_px",
                  "stream_rule_band_px", "stream_rule_bridge_px",
                  "speck_max_chars", "speck_max_px", "missing_min_h", "missing_edge_px")


#: The per-text rules `tei generate` reads off a book's own conventions, and the
#: shape each takes. Absent, a text gets *The Chukchee*'s behaviour, which is what
#: every key's default is: that book needed none of this, so its manifest names
#: none of it.
#:
#: `folio.running_title`: `alone` takes a folio only from a head line that is
#:   nothing but a number; `edge` also takes one standing first or last on the line
#:   (the 1900 *Materials* sets `2 Г. БОГОРАЗЪ, I,1.` and `… ФОЛЬКЛОРА. 121`).
#: `folio.quire_marks`: whether `QuireMarksZone` may supply a folio. *The
#:   Chukchee* prints a chapter opening's bracketed folio there; the *Materials*
#:   prints its gathering signature there, which is no folio at all.
#: `commentary`: two patterns for an endnote apparatus set as prose — the heading
#:   that opens it and the opener each note starts with. The opener's groups name
#:   the note's number (`n`) and, where it names one, the line it comments on
#:   (`line`; a note on the text as a whole names none).
#: `attribution`: a pattern for the line naming where and from whom a text was
#:   taken down (`Записано отъ …`). Where one closes the untranscribed stream of
#:   a parallel text, it is set after the translation the stream sits above.
GENERATE_DEFAULTS = {"folio": {"running_title": "alone", "quire_marks": True},
                     "commentary": None, "attribution": None}
FOLIO_MODES = ("alone", "edge")


class ConfigError(ValueError):
    """A malformed config, raised at load rather than met halfway through a session.

    Everything `load_config` checks is something that would otherwise surface as a
    UI that silently drops a type, or a keystroke that quietly does two things.
    Both are worse than a refusal to start.
    """


def config_path(root: Path = Path(".")) -> Path:
    return root / CONFIG


def raw_config(root: Path = Path(".")) -> dict:
    """The config composed **key by key over the workspace's**, unvalidated.

    Two tiers, as `config/keying.json` has (`layout.layered`). What every text in
    a workspace shares (the types, their keys, the actions, the order rules, the
    figure track) sits in the workspace's `config/zones.json`. What one book's
    scans measure (its column, its pixel tolerances, the paragraph split
    calibrated on its pages) sits in the text's. A second text adds its own
    geometry without restating a vocabulary it shares. Raises `ConfigError` when
    neither tier holds one.
    """
    from .layout import LayerError, layered, workspace_root

    root = Path(root)
    ws = workspace_root(root)
    if not config_path(root).exists() and not (ws and (ws / CONFIG).exists()):
        raise ConfigError(f"no zone config at {config_path(root)} or its "
                          f"workspace — expected {CONFIG}")
    try:
        merged, _, _ = layered(root, CONFIG)
    except LayerError as e:
        raise ConfigError(str(e)) from e
    # **A text adds a type without restating the vocabulary.** `layered` replaces a
    # list whole, so a text's `types` would be a second copy of the workspace's
    # seven, drifting from it on the next edit. `extra_types` is appended instead,
    # and `load_config` holds the union to the same uniqueness checks.
    extra = merged.pop("extra_types", None)
    if extra is not None:
        if not isinstance(extra, list):
            raise ConfigError(f"{config_path(root)}: extra_types must be a list")
        merged["types"] = list(merged.get("types") or []) + extra
    return merged


def load_config(root: Path = Path(".")) -> dict:
    """Read and check `config/zones.json`.

    Checks the properties the rest of the package then assumes: labels and keys
    unique, `auto_select` naming types that exist, every part carrying both sides
    with at least one ordered window, tolerances positive. Unique keys in
    particular cannot be left to chance — a duplicate would bind one keystroke to
    two types and the loser would simply never be reachable, which is invisible
    from the page.
    """
    p = config_path(root)
    cfg = raw_config(root)

    types = cfg.get("types")
    if not isinstance(types, list) or not types:
        raise ConfigError(f"{p}: 'types' must be a non-empty list")
    seen_label, seen_key = set(), set()
    for t in types:
        for field in ("label", "key"):
            if not t.get(field):
                raise ConfigError(f"{p}: a type is missing '{field}': {t!r}")
        if t["label"] in seen_label:
            raise ConfigError(f"{p}: duplicate type label {t['label']!r}")
        if t["key"] in seen_key:
            raise ConfigError(
                f"{p}: key {t['key']!r} is bound to two types — one of them would "
                "be unreachable from the keyboard and nothing would say so")
        # Navigation and column cycling live on non-letter keys precisely so that
        # this space stays free for types; a multi-character key would collide with
        # the UI's single-keystroke model.
        if len(t["key"]) != 1:
            raise ConfigError(f"{p}: type key {t['key']!r} must be one character")
        seen_label.add(t["label"])
        seen_key.add(t["key"])
        rank = t.get("rank")
        if rank is not None and not isinstance(rank, int):
            raise ConfigError(f"{p}: rank of {t['label']!r} must be an integer or null")
        dh = t.get("default_height")
        if dh is not None and (not isinstance(dh, int) or dh <= 0):
            raise ConfigError(
                f"{p}: default_height of {t['label']!r} must be a positive integer "
                "or null — a zero-height default would place an invisible zone on "
                "one click and report nothing")
        ga = t.get("gap_after")
        if ga is not None and not isinstance(ga, int):
            raise ConfigError(f"{p}: gap_after of {t['label']!r} must be an integer")
        ca = t.get("chain_after")
        if ca is not None and not isinstance(ca, bool):
            raise ConfigError(
                f"{p}: chain_after of {t['label']!r} must be true or false — a "
                "number here would read as a gap and silently do nothing")

    # The figure track's types share that same keyboard — one editor, one set of
    # keystrokes, two tracks — so they join the collision check rather than getting
    # their own. A key bound to `MainZone-P` and to `GraphicZone` would place a band
    # or a rectangle depending on a mode the typist is not thinking about.
    figs = cfg.get("figures") or {}
    fig_types_ = figs.get("types") or []
    if figs and not fig_types_:
        raise ConfigError(f"{p}: 'figures' is present but declares no types")
    for t in fig_types_:
        for field in ("label", "key"):
            if not t.get(field):
                raise ConfigError(f"{p}: a figure type is missing '{field}': {t!r}")
        if t["label"] in seen_label:
            raise ConfigError(
                f"{p}: {t['label']!r} is declared as both a zone type and a figure "
                "type — the two stores would claim the same label and nothing in an "
                "ALTO says which store wrote it")
        if len(t["key"]) != 1:
            raise ConfigError(
                f"{p}: figure type key {t['key']!r} must be one character")
        if t["key"] in seen_key:
            raise ConfigError(
                f"{p}: key {t['key']!r} is bound to two types — one of them would "
                "be unreachable from the keyboard and nothing would say so")
        seen_label.add(t["label"])
        seen_key.add(t["key"])
        # `auto_place` carries a type name and nothing else. It had a height and a
        # gap once, so that committing a picture armed a whole finished caption
        # box; the imputed height was wrong more often than right and could not be
        # adjusted without deleting the box and drawing it again. What it hands
        # over now is one corner — the zone chain gives the next zone its top edge
        # and asks for the bottom, and this asks for the opposite corner.
        ap = t.get("auto_place")
        if ap is not None:
            if not ap.get("after"):
                raise ConfigError(
                    f"{p}: auto_place on {t['label']!r} names no 'after' type")
            if ap["after"] not in {x.get("label") for x in fig_types_}:
                raise ConfigError(
                    f"{p}: auto_place on {t['label']!r} follows "
                    f"{ap['after']!r}, which is not a figure type")

    # Actions share the keyboard with types, so they share the collision check.
    # A key bound to both "paragraph start" and "undo" would fire exactly one of
    # them, consistently, and look like a broken shortcut rather than a bad config.
    actions = {k: v for k, v in (cfg.get("actions") or {}).items()
               if not k.startswith("_")}
    actions.update({k: v for k, v in (figs.get("actions") or {}).items()
                    if not k.startswith("_")})
    seen_action: dict[str, str] = {}
    for name, key in actions.items():
        if not isinstance(key, str) or not key:
            raise ConfigError(f"{p}: action {name!r} has no key")
        # Shift is expressed by the character for a printable key — `X` against `x`,
        # which is how `delete_page` and `save` already sit next to each other. A
        # named key has no case to carry it, so it takes a prefix instead. Refused on
        # a printable one because `Shift+a` names an event that never arrives:
        # KeyboardEvent.key for that press is `A`, and the binding would be dead.
        if key.startswith("Shift+"):
            bare = key[len("Shift+"):]
            if len(bare) < 2:
                raise ConfigError(
                    f"{p}: action {name!r} binds {key!r}, but the shift of a "
                    f"printable key is already in the character — write "
                    f"{bare.upper()!r}")
        if key in seen_key:
            raise ConfigError(
                f"{p}: key {key!r} is bound to both a type and the {name!r} action")
        if key in seen_action:
            raise ConfigError(
                f"{p}: key {key!r} is bound to two actions, {seen_action[key]!r} "
                f"and {name!r}")
        seen_action[key] = name

    auto = cfg.get("auto_select") or {}
    fresh = auto.get("fresh_page")
    if fresh and fresh not in seen_label:
        raise ConfigError(f"{p}: auto_select.fresh_page {fresh!r} is not a declared type")
    for before, after in (auto.get("after") or {}).items():
        for lab in (before, after):
            if lab not in seen_label:
                raise ConfigError(f"{p}: auto_select.after names undeclared type {lab!r}")

    parts = ((cfg.get("columns") or {}).get("parts")) or {}
    if not parts:
        raise ConfigError(f"{p}: columns.parts is empty — nothing to draw against")
    for part, spec in parts.items():
        for field in ("measure", "fallback_x0"):
            v = spec.get(field)
            if not isinstance(v, (int, float)) or v <= 0:
                raise ConfigError(f"{p}: part {part} needs a positive {field}")
        if "window" in spec and (not isinstance(spec["window"], (int, float))
                                 or spec["window"] < spec["measure"]):
            raise ConfigError(f"{p}: part {part}'s window must be a number no "
                              "narrower than its measure")
    anchor = (cfg.get("columns") or {}).get("anchor") or {}
    for field in ("band_top", "band_bottom", "ink_row_share", "max_run_gap_px",
                  "min_run_px", "min_run_share", "ink_pad_left", "ink_pad_right"):
        if not isinstance(anchor.get(field), (int, float)):
            raise ConfigError(f"{p}: columns.anchor.{field} must be a number")
    if not 0 <= anchor["band_top"] < anchor["band_bottom"] <= 1:
        raise ConfigError(f"{p}: columns.anchor band must satisfy 0 <= top < bottom <= 1")
    for ref, spec in ((cfg.get("columns") or {}).get("overrides") or {}).items():
        if ref.startswith("_"):
            continue
        wins = spec.get("columns") if isinstance(spec, dict) else None
        if not isinstance(wins, list) or not wins:
            raise ConfigError(f"{p}: override {ref} needs a non-empty 'columns' list")
        for w in wins:
            if not isinstance(w.get("x0"), (int, float)) or \
               not isinstance(w.get("x1"), (int, float)):
                raise ConfigError(f"{p}: override {ref} window {w!r} needs x0 and x1")
            if w["x1"] <= w["x0"]:
                raise ConfigError(f"{p}: override {ref} window {w!r} is not left-to-right")

    for field in ("width_tolerance_px", "min_zone_h_px", "max_overlap_px"):
        v = cfg.get(field)
        if not isinstance(v, (int, float)) or v < 0:
            raise ConfigError(f"{p}: {field} must be a non-negative number")

    rule = cfg.get("text_rule")
    if rule is not None:
        if not isinstance(rule, dict):
            raise ConfigError(f"{p}: text_rule must be an object")
        missing = [k for k in TEXT_RULE_KEYS if k not in rule]
        if missing:
            raise ConfigError(f"{p}: text_rule lacks {', '.join(missing)}")
        unknown = [k for k in rule if not k.startswith("_") and k not in TEXT_RULE_KEYS]
        if unknown:
            raise ConfigError(
                f"{p}: text_rule names {', '.join(unknown)}, which the rule does not "
                "read — a mistyped threshold would sit here looking set while the "
                "rule ran without it")
        for k in TEXT_RULE_KEYS:
            v = rule[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                raise ConfigError(f"{p}: text_rule.{k} must be a non-negative number")
    _check_generate(cfg.get("generate"), p)
    return cfg


def _check_generate(block, p: Path) -> None:
    """Refuse a malformed `generate` block at load, key by key."""
    if block is None:
        return
    if not isinstance(block, dict):
        raise ConfigError(f"{p}: generate must be an object")
    unknown = [k for k in block if not k.startswith("_") and k not in GENERATE_DEFAULTS]
    if unknown:
        raise ConfigError(f"{p}: generate names {', '.join(unknown)}, which "
                          "`tei generate` does not read")
    folio = block.get("folio")
    if folio is not None:
        if not isinstance(folio, dict):
            raise ConfigError(f"{p}: generate.folio must be an object")
        extra = [k for k in folio if not k.startswith("_")
                 and k not in GENERATE_DEFAULTS["folio"]]
        if extra:
            raise ConfigError(f"{p}: generate.folio names {', '.join(extra)}")
        if folio.get("running_title", "alone") not in FOLIO_MODES:
            raise ConfigError(f"{p}: generate.folio.running_title must be one of "
                              f"{', '.join(FOLIO_MODES)}")
        if not isinstance(folio.get("quire_marks", True), bool):
            raise ConfigError(f"{p}: generate.folio.quire_marks must be true or false")
    com = block.get("commentary")
    if com is not None:
        if not isinstance(com, dict) or not {"heading", "opener"} <= set(com):
            raise ConfigError(f"{p}: generate.commentary needs heading and opener")
        for k in ("heading", "opener"):
            try:
                rx = re.compile(com[k])
            except (re.error, TypeError) as e:
                raise ConfigError(f"{p}: generate.commentary.{k} is no pattern: {e}") from e
            if k == "opener" and "n" not in rx.groupindex:
                raise ConfigError(f"{p}: generate.commentary.opener must name the "
                                  "group n (and may name line)")
    att = block.get("attribution")
    if att is not None:
        try:
            re.compile(att)
        except (re.error, TypeError) as e:
            raise ConfigError(f"{p}: generate.attribution is no pattern: {e}") from e


def generate_rules(root: Path = Path(".")) -> dict:
    """The text's `generate` block, checked, over `GENERATE_DEFAULTS` key by key.

    Read from the raw composition rather than `load_config`, because the folio is
    wanted wherever a page says what page it is (`context._running_title`, the
    view's folio index) and those readers have no reason to pay for, or fail on,
    the editor's whole vocabulary check. The block itself is still checked.
    """
    try:
        cfg = raw_config(root)
    except ConfigError:
        cfg = {}
    block = cfg.get("generate")
    _check_generate(block, config_path(root))
    block = block or {}
    return {"folio": {**GENERATE_DEFAULTS["folio"],
                      **{k: v for k, v in (block.get("folio") or {}).items()
                         if not k.startswith("_")}},
            "commentary": block.get("commentary"),
            "attribution": block.get("attribution")}


def types_by_key(cfg: dict) -> dict[str, dict]:
    return {t["key"]: t for t in cfg["types"]}


def types_by_label(cfg: dict) -> dict[str, dict]:
    return {t["label"]: t for t in cfg["types"]}


def rank_of(cfg: dict, label: str) -> int | None:
    t = types_by_label(cfg).get(label)
    return None if t is None else t.get("rank")


def train_merges(cfg: dict) -> dict[str, str]:
    """`{label: label it is folded into}` for training, empty if none declared.

    **Training only.** The editor offers every declared type, `gt/zones/` stores
    what was keyed, and every check reads the keyed label — a distinction a human
    drew is evidence, and it is not destroyed because a model finds it hard. This
    only ever narrows what `harness train assemble zones` asks the segmenter to learn.
    """
    raw = cfg.get("train_merges") or {}
    return {k: v["into"] for k, v in raw.items()
            if not k.startswith("_") and isinstance(v, dict) and "into" in v}


def part_spec(cfg: dict, ref: str) -> dict:
    part, _ = parse_ref(ref)
    spec = ((cfg.get("columns") or {}).get("parts") or {}).get(str(part))
    if spec is None:
        raise ValueError(f"no column config for part {part} (ref {norm_ref(ref)})")
    return spec


def window_width(spec: dict) -> int:
    """How wide a zone's column window is: the part's `window`, else its `measure`.

    Two quantities that *The Chukchee* never had to tell apart, since its measure
    was taken off line boxes, which carry their own air. The 1900 *Materials*'
    measure was taken off the text layer's rows, which sit on the ink with none
    (median 1 px left, -2 px right, over 450 pages), so the type's width and the
    window's are different numbers there. `zones_rule` measures rows against
    `measure`; everything that places or checks a zone uses this.
    """
    return int(spec.get("window", spec["measure"]))


def override_windows(cfg: dict, ref: str) -> list[dict] | None:
    """Hand-set columns for one page, or None to measure it.

    An override **replaces** the measured column rather than adding to it: a
    two-column page's body does not also occupy the one-column measure, and
    offering both would let the wrong one be picked by a keystroke.
    """
    spec = ((cfg.get("columns") or {}).get("overrides") or {}).get(norm_ref(ref))
    if not isinstance(spec, dict) or not spec.get("columns"):
        return None
    return [{"x0": w["x0"], "x1": w["x1"]} for w in spec["columns"]]


def order_warnings(cfg: dict, zones: list[dict],
                   exempt: tuple[str, ...] | list[str] = ()) -> list[dict]:
    """Evaluate the declarative order rules over one page's zones.

    Pure: takes the config and a list of `{label, y0}` and returns records, so both
    the validator and the UI's client-side check can be held to it by a test rather
    than by two implementations agreeing today.

    An exempted rule still returns its warnings, flagged `exempted`. Suppressing
    them outright would make an exemption indistinguishable from a clean page, and
    the exemption file is exactly where a wrong call would go to hide.

    Rules whose id is not implemented here are ignored rather than errored: the
    config is meant to be edited, and a typo in a rule id that silently disabled
    validation would be worse than one that does nothing. `zones.validate_page`
    reports unknown rule ids separately so the typo is still visible.
    """
    exempted = set(exempt or ())
    ranks = {t["label"]: t.get("rank") for t in cfg["types"]}
    enabled = {r["id"] for r in (cfg.get("order_rules") or [])}
    ordered = sorted(zones, key=lambda z: (z.get("y0", 0), z.get("y1", 0)))
    out: list[dict] = []

    def warn(rule: str, detail: str):
        out.append({"rule": rule, "detail": detail,
                    "exempted": rule in exempted})

    if "title-first" in enabled:
        titles = [i for i, z in enumerate(ordered) if ranks.get(z["label"]) == 0]
        if titles and titles[0] != 0:
            above = ordered[0]
            warn("title-first",
                 f"{ordered[titles[0]]['label']} at y={ordered[titles[0]].get('y0')} "
                 f"is below {above['label']} at y={above.get('y0')}")

    if "rank-monotone" in enabled:
        ranked = [z for z in ordered if ranks.get(z["label"]) is not None]
        for a, b in pairwise(ranked):
            if ranks[b["label"]] < ranks[a["label"]]:
                warn("rank-monotone",
                     f"{b['label']} (rank {ranks[b['label']]}) at y={b.get('y0')} "
                     f"follows {a['label']} (rank {ranks[a['label']]}) "
                     f"at y={a.get('y0')}")

    if "max-per-page" in enabled:
        for t in cfg["types"]:
            cap = t.get("max_per_page")
            if not cap:
                continue
            n = sum(1 for z in ordered if z["label"] == t["label"])
            if n > cap:
                warn("max-per-page",
                     f"{t['label']} occurs {n} times, max_per_page is {cap}")

    # An undeclared label is not handled here. It is an *error*, not a warning
    # about arrangement, and `zones.validate_page` raises it as one — a zone whose
    # type nobody declared has no rank, so every rule above simply skipped it, and
    # a page of nothing but undeclared labels would otherwise come back clean.
    return out


def fig_types(cfg: dict) -> list[dict]:
    return list((cfg.get("figures") or {}).get("types") or [])


def fig_warnings(cfg: dict, blocks: list[dict],
                 exempt: tuple[str, ...] | list[str] = ()) -> list[dict]:
    """Evaluate the figure track's declarative rules over one page's boxes.

    Same contract as `order_warnings` — pure, exempted rules still report, unknown
    rule ids ignored — and a separate function rather than another arm of it,
    because the two ask different kinds of question. An order rule is about a
    vertical *sequence*; these are about *counts* and about a picture's relation to
    its caption. Folding them together would mean one evaluator sorting boxes it
    has no reason to sort.

    **None of these is an error, and two of them were, briefly.** `picture-overlap`
    and `tiny-picture` were first written as mechanical faults, on the zone track's
    model — and that was importing a rule from a geometry regime that does not
    apply here. A zone store *partitions* the page: zones form a chain, so two
    overlapping ones are impossible rather than unusual, and the check can refuse.
    Figures are freely placed. Two pictures on a plate may abut, an inset may sit
    inside the frame it insets, and a 14x38 px box is *suspicious*, not
    unrepresentable. Run over the migrated store the two produced three findings —
    `1-189`, `1-334`, `2-085` — every one of them a real thing to look at and not
    one of them a thing the store must refuse to hold. A gate that a human cannot
    honestly clear is a gate that gets widened until it says nothing.

    `captions-lte-figures` is **a fact about this book, not about printing**, which
    is why it is configured rather than compiled in. Bogoras's compositor never
    sets more captions than pictures on a page: 414 graphics against 395 captions
    across 252 pages, and the caption-heavy pages that once existed were all
    segmentation faults — clipped body-text slivers, an unlabelled graphic, and on
    `2-094` the cheek line-work of fig. 260 read as a line of type. Those boxes were
    deleted, so the class is now empty and a new member means a new fault.
    `docs/apparatus.md` holds that record. A book that sets two captions to one
    composite plate would turn this rule off and lose nothing else.
    """
    exempted = set(exempt or ())
    figs = (cfg.get("figures") or {})
    enabled = {r["id"] for r in (figs.get("rules") or [])}
    out: list[dict] = []

    def warn(rule: str, detail: str):
        out.append({"rule": rule, "detail": detail, "exempted": rule in exempted})

    if "captions-lte-figures" in enabled:
        n_fig = sum(1 for b in blocks if b.get("label") == "GraphicZone")
        n_cap = sum(1 for b in blocks if b.get("label") == "GraphicZone-FigDesc")
        if n_cap > n_fig:
            warn("captions-lte-figures",
                 f"{n_cap} captions to {n_fig} "
                 f"{'picture' if n_fig == 1 else 'pictures'} — this book never "
                 "sets more, so either a picture went undeclared or a caption box "
                 "is a segmentation fault")

    if "tiny-picture" in enabled:
        floor = int(figs.get("min_size_px") or 0)
        for b in blocks:
            w, h = b.get("width", 0), b.get("height", 0)
            if floor and (w < floor or h < floor):
                warn("tiny-picture",
                     f"{b.get('id')} is {w}x{h}, under min_size_px {floor} — at "
                     "this size it is more likely dirt the segmenter boxed than "
                     "anything the book prints")

    if "picture-overlap" in enabled:
        cap = int(figs.get("max_overlap_px") or 0)
        pics = [b for b in blocks if b.get("label") == "GraphicZone"]
        for i, a in enumerate(pics):
            for c in pics[i + 1:]:
                ox = (min(a["hpos"] + a["width"], c["hpos"] + c["width"])
                      - max(a["hpos"], c["hpos"]))
                oy = (min(a["vpos"] + a["height"], c["vpos"] + c["height"])
                      - max(a["vpos"], c["vpos"]))
                if ox > cap and oy > cap:
                    warn("picture-overlap",
                         f"{a.get('id')} and {c.get('id')} overlap by {ox}x{oy} px")

    return out
