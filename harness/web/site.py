"""`site build` — every published text, and the landing page above them.

`OUT/index.html` lists every text of a workspace that publishes one, with how far each has got
(`harness/progress.py`); each published one sits at `OUT/<workspace>/<text>/`, the
prefix `layout.site_base` gives it, written by `build.build` unchanged. A text says
it is published in its own manifest (`layout.publish`), so the choice is tracked.

**A text is rebuilt only when something upstream is newer than its last clean
build.** Fresh means all of: a `.edition-built` stamp, which only a build with no
refused row leaves; a stamp recording this run's base; and no upstream
path as new as the folder's `.edition-build` mark.

**The mark is the reference time** because it goes down before anything is read, so an
edit landing mid-crawl counts as newer, and because the filesystem stamped it, so no
second clock is compared. A tie rebuilds, since these mtimes are coarse.

**Upstream is everything but what is shown to be unread**: the whole text, its workspace
and the code that renders, less a short list. A false rebuild costs a minute; a false
skip publishes a stale page that nothing marks. Directories count as well as files, since
a deleted entity changes only its parent directory's mtime.

`web/static/` is on that list: no render reads it, and a fresh text takes a new copy each
run. The exception is a static file that has gone, which rebuilds, since a page may still
link it and only a crawl would say so.

What this cannot see: a file put back with an old mtime (`cp -p`, `rsync -t`), a site
directory copied without its mtimes, and `espeak-ng` on the host. `--force` is the answer
to all three.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Iterator
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from urllib.parse import quote

from .. import layout, progress
from . import STATIC, iiif, mapshots, meta, stores, templates
from .build import OUT_MARK, _stub, build

#: What marks a directory as a site's own. A withdrawal deletes under it, so it has to be
#: one this verb wrote.
SITE_MARK = ".edition-site"
#: A clean build's receipt, in the text's folder beside `OUT_MARK`.
STAMP = ".edition-built"
#: The authored prose above the generated list, relative to the repo.
LANDING_PROSE = Path("site") / "landing.html"
#: What a host leaves out of an upload, in gitignore syntax: the verb's own marks, and the
#: note on the third-party logos.
ASSETS_IGNORE = ".edition-*\nREADME.md\n"
#: A text's own folders that a render never opens.
_UNREAD = frozenset({"train", "pdfs"})


def _walk(top: Path, skip: frozenset[str] = frozenset()) -> Iterator[Path]:
    """`top`, and every path below it. Symlinks are never followed: what one points at is
    walked where it lives. A top that is not there yields nothing."""
    if not top.exists():
        return
    yield top
    for d, dirs, files in os.walk(top):
        dirs[:] = sorted(n for n in dirs if n != "__pycache__" and n not in skip)
        here = Path(d)
        yield from (here / n for n in dirs)
        yield from (here / n for n in sorted(files))


#: Files in one upload on Cloudflare's free plan; a paid one takes 100,000 (its Workers limits
#: page, 2026-12-30). The two Jesup texts together were 17,587.
FREE_FILES = 20_000


def files_in(out: Path) -> int:
    """How many files an upload of this site would send, or a few more: the marks a build
    leaves for itself are counted."""
    return sum(1 for p in out.rglob("*") if p.is_file())


def upstream(root: Path) -> Iterator[Path]:
    """Every path a build of this text could have read."""
    root = Path(root).resolve()
    # Not what the edition keeps for itself (`kept`): made of what is walked here, and
    # written by any reader of it, a build among them.
    kept = root / "mz"
    yield from (p for p in _walk(root, _UNREAD)
                if p != kept and not (p.parent == kept and p.suffix == ".json"))
    ws = layout.workspace_root(root)
    if ws is not None:
        siblings = {p.parent.name for p in ws.glob(f"*/{layout.PROJECT_JSON}")}
        yield from _walk(ws, frozenset({"models"}) | siblings)
        # **A sibling this text's pages link into is read too** (`intertext`): a page
        # keyed there changes where a cited folio's link goes here. So is one whose
        # figure an entry or an annotation here shows (`pictures`).
        from .. import intertext, pictures
        for t in sorted((set(intertext.sources(root).values())
                         | pictures.books(root)) - {root}):
            yield from _walk(t.resolve(), _UNREAD)
    code = layout.repo_root()
    yield from _walk(code / "harness", frozenset({"tests", STATIC.name}))
    # Static files are copied, not read — but these paint an entity's map picture.
    yield from (p for p in mapshots.CODE if p.parent.parent == STATIC)
    yield code / "uv.lock"


def _static_gone(dest: Path) -> Path | None:
    """A static file this text's folder holds and the source no longer does."""
    have = dest / "static"
    for p in sorted(have.rglob("*")):
        if p.is_file() and not (STATIC / p.relative_to(have)).exists():
            return p.relative_to(dest)
    return None


def _stamp_text(base: str) -> str:
    return json.dumps({"base": base}, sort_keys=True) + "\n"


def stale(root: Path, dest: Path, base: str) -> str | None:
    """Why this text's folder cannot stand, or None if it can."""
    mark, receipt = dest / OUT_MARK, dest / STAMP
    if not mark.is_file():
        return "never built"
    if not receipt.is_file():
        return "its last build did not finish clean"
    if receipt.read_text(encoding="utf-8") != _stamp_text(base):
        return "built with a different base"
    if (gone := _static_gone(dest)) is not None:
        return f"{gone} is gone from the source"
    since = mark.stat().st_mtime_ns
    newest, when = None, since - 1
    root = Path(root).resolve()
    for p in upstream(root):
        try:
            t = p.lstat().st_mtime_ns
        except OSError:                   # gone since the walk: its directory says so
            continue
        if t > when:
            newest, when = p, t
    if newest is None:
        return None
    for top in (root, layout.repo_root()):
        if newest.is_relative_to(top):
            newest = newest.relative_to(top)
            break
    return f"{newest} is newer"


@dataclass
class SiteReport:
    """What a run did with each text, and what the text's own build refused."""

    out: Path
    #: `{text, state, why}`, one per text and one per withdrawn folder.
    rows: list[dict] = field(default_factory=list)
    #: `{url, why, from}` from `build.Site.rows`, with the text they belong to.
    refused: list[dict] = field(default_factory=list)
    #: What pooled workers wrote to stderr: `{text, stderr_lines, stderr_log}`.
    worker_logs: list[dict] = field(default_factory=list)


def _refuse_out(repo: Path, out: Path, roots: list[Path]) -> None:
    """Nothing is deleted until `out` has been shown to be a site's own."""
    if out.exists() and any(out.iterdir()) and not (out / SITE_MARK).is_file():
        raise ValueError(f"{out} is not empty and holds no {SITE_MARK}, so no site "
                         "build wrote it: refusing to write there. Name a directory "
                         "of its own")
    r = out.resolve()
    for own in {*roots, *filter(None, map(layout.workspace_root, roots)),
                layout.repo_root() / "harness"}:
        if r == own.resolve() or own.resolve() in r.parents:
            raise ValueError(f"{out} is inside {own}, which a build reads: each build "
                             "would make the next one stale. Name a directory outside it")


def _withdraw(out: Path, keep: set[Path], rep: SiteReport) -> None:
    """Take down a built text that nothing publishes. A folder with no build's mark is
    never touched."""
    for mark in sorted(out.glob(f"*/*/{OUT_MARK}")):
        d = mark.parent
        if d.resolve() in keep:
            continue
        shutil.rmtree(d)
        rep.rows.append({"text": str(d.relative_to(out)), "state": "withdrawn",
                         "why": "built here, and no text publishes it now"})
        # Only if that left it empty: rmdir refuses otherwise.
        try:
            d.parent.rmdir()
        except OSError:
            pass


def _workspace(ws: Path) -> dict:
    p = ws / layout.WORKSPACE_JSON
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def _roman(n: int) -> str:
    out = ""
    for value, sign in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        out += sign * (n // value)
        n %= value
    return out


def _slots(ws: Path, texts: list[dict]) -> list[dict]:
    """A workspace's texts as the landing page sets them: `{"vol", "part", "texts", "under"}`
    a row, `texts` empty where the series has a volume and the workspace no text of it.

    `workspace.json`'s `series` names the series and how many `volumes` it ran to; each
    text's own header says which it is. **A volume in parts has a row a part**, up to the last
    one here. `under` sets a text of no volume beneath one that has a place, `{stem: stem}`.
    What neither places comes last, and all of a workspace that declares no series."""
    rec = _workspace(ws)
    stems = {t["stem"]: t for t in texts}
    known = {layout.stem(p.parent) for p in ws.glob(f"*/{layout.PROJECT_JSON}")}
    under: dict[str, list[dict]] = {}
    for child, parent in rec.get("under", {}).items():
        if lost := {child, parent} - known:
            raise ValueError(f"{ws / layout.WORKSPACE_JSON}: `under` names "
                             f"{', '.join(sorted(lost))}, which no text here declares")
        # Beneath one that is not on this page, it stands by itself.
        if child in stems and parent in stems:
            under.setdefault(parent, []).append(stems[child])
    beneath = {t["stem"] for ts in under.values() for t in ts}
    series = rec.get("series", {})
    at: dict[tuple[int, int], list[dict]] = {}
    last = []
    for t in texts:
        if t["stem"] in beneath:
            continue
        own = next((s for s in t["work"]["series"]
                    if series and s["title"] == series["title"] and s["volume"]), None)
        if own is None:
            last.append(t)
        else:
            at.setdefault((int(own["volume"]), int(own["part"] or 0)), []).append(t)
    rows = []
    for vol in range(1, max([series.get("volumes", 0), *(v for v, _ in at)]) + 1):
        most = max((p for v, p in at if v == vol), default=0)
        whole = [0] if not most or (vol, 0) in at else []
        rows += [{"vol": _roman(vol), "part": _roman(part), "texts": at.get((vol, part), [])}
                 for part in [*whole, *range(1, most + 1)]]
    rows += [{"vol": "", "part": "", "texts": [t]} for t in last]
    for row in rows:
        row["under"] = [u for t in row["texts"] for u in under.get(t["stem"], [])]
    return rows


def _shelves(ws: Path, texts: list[dict]) -> dict[str, list]:
    """A workspace's texts in the order the landing page has them: `rows`, `_slots`' for the
    books that are public; `going`, the others, each with the volume it is; and `blank`, the
    volumes of the series no text here is of."""
    rows = _slots(ws, texts)
    return {"rows": [r for r in _slots(ws, [t for t in texts if t["public"]]) if r["texts"]],
            "going": [{"vol": r["vol"] if t in r["texts"] else "",
                       "part": r["part"] if t in r["texts"] else "", "text": t}
                      for r in rows for t in [*r["texts"], *r["under"]] if not t["public"]],
            "blank": [r for r in rows if not r["texts"]]}


#: How much of a page's head is read to tell a page from a stub or a refusal.
#: `_meta.html` puts the robots tag before the JSON-LD, well inside this.
_HEAD_BYTES = 8192
_NOINDEX = re.compile(r"""<meta name=["']robots["'] content=["']noindex["']""")


def _indexable(page: Path) -> bool:
    """Whether a written page is one a search engine should list: not a redirect
    stub (`build._stub`), and not a page whose own head says `noindex`."""
    with page.open("rb") as f:
        head = f.read(_HEAD_BYTES).decode("utf-8", "replace")
    return ("<title>Redirecting</title>" not in head
            and not _NOINDEX.search(head))


def sitemap_urls(dest: Path, origin: str, base: str) -> list[str]:
    """Every page a text's folder holds that a reader would land on, absolute.

    **From what is on disk, not from the crawl's own record**: a text left fresh is not
    crawled again, and its sitemap must still be whole. Fragments (`/partial/`) are
    fetched into a page by script and are not pages."""
    out = []
    for page in sorted(dest.rglob("index.html")):
        rel = page.parent.relative_to(dest).as_posix()
        if rel.startswith("partial/") or rel == "partial" or not _indexable(page):
            continue
        path = f"{base}/{rel}" if rel != "." else f"{base}/"
        out.append(origin + quote(path, safe="/"))
    return out


def _sitemaps(out: Path, published: list[Path]) -> None:
    """`<base>/sitemap.xml` per text and a root `sitemap.xml` indexing them, and
    `robots.txt` naming the index. A text whose header gives no `<ptr>` has no
    address to state, so it has no sitemap; and with none at all, no robots.txt."""
    maps, partials = [], []
    for root in published:
        origin, base = stores.work(root)["origin"], layout.site_base(root)
        dest = out / base.lstrip("/")
        if not origin or not dest.is_dir():
            continue
        urls = sitemap_urls(dest, origin, base)
        body = "".join(f"<url><loc>{escape(u)}</loc></url>\n" for u in urls)
        (dest / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{body}</urlset>\n", encoding="utf-8")
        maps.append(f"{origin}{base}/sitemap.xml")
        partials.append(f"{base}/partial/")
    for name in ("sitemap.xml", "robots.txt"):
        (out / name).unlink(missing_ok=True)
    if not maps:
        return
    origins = {m.split("/", 3)[2] for m in maps}
    body = "".join(f"<sitemap><loc>{escape(m)}</loc></sitemap>\n" for m in maps)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}</sitemapindex>\n", encoding="utf-8")
    # One host per robots.txt.
    if len(origins) != 1:
        raise ValueError(f"the published texts' headers name {len(origins)} hosts "
                         f"({', '.join(sorted(origins))}); one site has one")
    root_url = maps[0].split("/", 3)
    (out / "robots.txt").write_text(
        "User-agent: *\n" + "".join(f"Disallow: {p}\n" for p in partials)
        + f"\nSitemap: {root_url[0]}//{root_url[2]}/sitemap.xml\n", encoding="utf-8")


def _headers(out: Path, published: list[Path]) -> None:
    """`_headers`, the host's own file of response headers: a viewer on another site may
    fetch a manifest and the scans it names, which a browser otherwise refuses it."""
    rules = [f"{layout.site_base(r)}/{at}\n  Access-Control-Allow-Origin: *\n"
             for r in published if iiif.offered(r) for at in (iiif.NAME, "page/*")]
    (out / "_headers").unlink(missing_ok=True)
    if rules:
        (out / "_headers").write_text("".join(rules), encoding="utf-8")


#: Where the front page keeps the picture of a text the site does not hold.
COVERS = Path("static") / "covers"


def _unserved(root: Path, bases: set[str], out: Path | None) -> dict | None:
    """The picture of a text the site does not hold, written beside the front page, and its
    credit's link gone where that leads to a page the site has not got. None where there is
    no picture to cut: a text in preparation stops no build."""
    from .. import edition_ui, pictures
    from .edition import COVER_WIDTHS, declared

    pic = declared(root, layout.site_base(root))
    if pic is None or not pic.get("local"):
        return pic
    path = pictures.source_path(pic["image"], root)
    if path is None:
        return None
    name = f"{layout.stem(root)}-{COVER_WIDTHS[0]}.jpg"
    try:
        data = edition_ui.leaf_thumb(path, COVER_WIDTHS[0])
    except OSError:
        return None
    if out is not None:
        (out / COVERS).mkdir(parents=True, exist_ok=True)
        (out / COVERS / name).write_bytes(data)
    there = not pic.get("inside") or any(pic["page"].startswith(f"{b}/") for b in bases)
    return pic | {"thumb": f"/{(COVERS / name).as_posix()}", "page": pic["page"] if there else ""}


#: A stage's name on its bar: the work, since a bar with none of it done has a name too.
_WORK = {"zoned": "zone", "transcribed": "transcribe", "ruled": "rule",
         "translated": "translate", "proofread": "proofread"}


def _stages(got: dict | None) -> list[dict] | None:
    """A text's count as the page prints it."""
    if got is None:
        return None
    total = got["pages"]
    return [{"name": _WORK[s["name"]], "bar": progress.bar(s, total),
             "count": "" if s["done"] is None else f"{s['done']:,}/{total:,}"}
            for s in got["stages"]]


def _alike(texts: list[dict], field_: str) -> list[dict]:
    """What the texts' headers state, `{html, books}`, one that several word alike said once.
    `books` names whose it is where it is not all of theirs; one they word apart is there as
    each has it, so that the difference shows."""
    whose: dict[str, list[str]] = {}
    for t in texts:
        for html in t["work"][field_]:
            whose.setdefault(html, []).append(t["work"]["short"])
    return [{"html": h, "books": [] if len(b) == len(texts) else b} for h, b in whose.items()]


def landing_html(repo: Path, texts: list[Path], counts: dict[Path, dict] | None = None,
                 out: Path | None = None) -> str:
    """The page that lists these texts by workspace, with how far each has got by `counts`
    (`progress.count`'s; one not there is still being counted).

    With `out` it is the public page, written there: a text that is not published is shown
    and not linked. Without, it is the live server's (`shelf`), which has them all.

    A text's picture is the one it serves itself (`edition.cover`), and its place in its
    series is `_slots`'."""
    from .edition import declared

    public = [r for r in texts if layout.publish(r)]
    bases = {layout.site_base(r) for r in public}
    counts = counts or {}
    prose = Path(repo) / LANDING_PROSE
    if not prose.is_file():
        raise ValueError(f"{prose}: the landing page's prose is not there")
    groups: dict[Path, dict] = {}
    for root in texts:
        # `build_site` refuses one in no workspace; the live server may have it alone.
        ws = layout.workspace_root(root) or root
        linked = out is None or root in public
        groups.setdefault(ws, {"title": _workspace(ws).get("title") or ws.name,
                               "name": ws.name, "texts": []})["texts"].append({
            "stem": layout.stem(root),
            "image": (declared(root, layout.site_base(root)) if linked
                      else _unserved(root, bases, out)),
            "url": layout.site_base(root) + "/" if linked else "",
            "work": stores.work(root),
            "public": root in public,
            "progress": _stages(counts.get(root)),
        })
    for ws, group in groups.items():
        group |= _shelves(ws, group["texts"])
        # The notes at the foot go in the order of the page.
        group["texts"] = [*(t for row in group["rows"] for t in [*row["texts"], *row["under"]]),
                          *(row["text"] for row in group["going"])]
    text = prose.read_text(encoding="utf-8")
    # The site's address, where every published text's header agrees on one.
    origins = {stores.work(r)["origin"] for r in public} - {""}
    origin = origins.pop() if len(origins) == 1 else ""
    pictured = next((p for r in public
                     if (p := declared(r, layout.site_base(r)))), None)
    site_meta = {
        "description": meta.clip(meta.lead(meta.first_paragraph(text))),
        "canonical": f"{origin}/" if origin else "",
        "image": (("" if pictured["full"].startswith("http") else origin) + pictured["full"]
                  if origin and pictured else ""),
        "image_alt": (pictured["alt"] or pictured["caption"]) if pictured else "",
        "site_name": meta.SITE_NAME,
    }
    return templates.env.get_template("site/index.html").render(
        prose=text, meta=site_meta, workspaces=[groups[ws] for ws in sorted(groups)],
        said={f: _alike([t for ws in sorted(groups) for t in groups[ws]["texts"] if t["url"]], f)
              for f in ("licences", "scans", "sources")})


def _counted(published: list[Path]) -> dict[Path, dict]:
    """Every text the front page lists, each counted again: a count moves without its text
    needing a rebuild. **Before any text is built**: keeping one may make a text's `mz/`,
    which after its build would be something newer than it."""
    counts = {}
    for root in sorted({t for r in published for t in layout.workspace_texts(r)}):
        counts[root] = progress.count(root)
        progress.keep(root, counts[root])
    return counts


def _landing(repo: Path, out: Path, published: list[Path], counts: dict[Path, dict]) -> None:
    """The landing page, its assets and the sitemaps. Rewritten every run."""
    # The site root is never cleared, so a cover no longer shown would go on being uploaded.
    shutil.rmtree(out / COVERS, ignore_errors=True)
    html = landing_html(repo, list(counts), counts, out)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "404.html").write_text(templates.env.get_template("site/404.html").render(),
                                  encoding="utf-8")
    # A workspace has no page of its own yet: its address leads to its place on this one.
    for name in {layout.site_base(r).strip("/").split("/")[0] for r in published}:
        (out / name / "index.html").write_text(_stub(f"/#{name}"), encoding="utf-8")
    _sitemaps(out, published)
    _headers(out, published)
    (out / ".assetsignore").write_text(ASSETS_IGNORE, encoding="utf-8")
    css = out / "static" / "css"
    css.mkdir(parents=True, exist_ok=True)
    # The reading view's own sheet, so the theme's tokens are stated once.
    for name in ("edition.css", "landing.css"):
        shutil.copyfile(STATIC / "css" / name, css / name)
    shutil.copytree(STATIC / "fonts", out / "static" / "fonts", dirs_exist_ok=True)
    marks = out / "static" / "site"
    marks.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STATIC / "site" / "plektron.svg", marks / "plektron.svg")
    # At the root as well: a browser asks there whatever a page declares.
    shutil.copyfile(STATIC / "site" / "favicon.ico", out / "favicon.ico")


def build_site(repo: Path, out: Path, force: bool = False, jobs: int | None = None,
               tick=None) -> SiteReport:
    """Bring `out` up to date with every text under `repo`. `tick` is per text's
    crawl. See the module docstring for what makes a text fresh."""
    out = Path(out)
    roots = layout.texts(repo)
    _refuse_out(repo, out, roots)
    for root in roots:
        if layout.publish(root) and layout.workspace_root(root) is None:
            raise ValueError(f"{root} says `publish` and sits in no workspace, so the "
                             "landing page has nowhere to list it")
    published = [r for r in roots if layout.publish(r)]
    if not published:
        raise ValueError(f"no text under {repo} declares `publish` in its "
                         f"{layout.PROJECT_JSON}: nothing to build")
    # Before any text builds, since a crawl takes a minute.
    from .. import pictures
    from .edition import declared

    for root in published:
        if not (rec := layout.image(root)):
            continue
        if why := pictures.missing(rec["image"], root):
            raise ValueError(f"{root}: {why}")
        if declared(root, "") is None:
            raise ValueError(f"{root}: `{rec['image']}` is not in the ledger yet: "
                             "`uv run python tools/entity_images.py --commit` fetches it")
        if (path := pictures.source_path(rec["image"], root)) and not path.is_file():
            raise ValueError(f"{root}: `{rec['image']}` has no crop: "
                             "`harness views build fig-crops` builds them")

    out.mkdir(parents=True, exist_ok=True)
    (out / SITE_MARK).write_text("written by `harness site build`\n", encoding="utf-8")
    rep = SiteReport(out=out)
    dests = {r: out / layout.site_base(r).lstrip("/") for r in published}
    _withdraw(out, {d.resolve() for d in dests.values()}, rep)
    counts = _counted(published)

    for root in roots:
        name = layout.site_base(root).lstrip("/")
        if root not in dests:
            rep.rows.append({"text": name, "state": "unpublished",
                             "why": f"no `publish` in its {layout.PROJECT_JSON}"})
            continue
        dest, base = dests[root], layout.site_base(root)
        why = "--force" if force else stale(root, dest, base)
        if why is None:
            shutil.copytree(STATIC, dest / "static", dirs_exist_ok=True)
            rep.rows.append({"text": name, "state": "fresh", "why": ""})
            continue
        site = build(root, dest, base=base, jobs=jobs, tick=tick, home="/")
        if site.worker_log.get("stderr_lines"):
            rep.worker_logs.append({"text": name, **site.worker_log})
        if site.rows:
            # No stamp, so the next run takes this text again.
            rep.rows.append({"text": name, "state": "refused",
                             "why": f"{len(site.rows)} refused, after: {why}"})
            rep.refused += [{"text": name, **r} for r in site.rows]
            continue
        (dest / STAMP).write_text(_stamp_text(base), encoding="utf-8")
        rep.rows.append({"text": name, "state": "built", "why": why})

    _landing(repo, out, published, counts)
    return rep
