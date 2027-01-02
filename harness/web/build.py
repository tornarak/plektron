"""`edition build` — the reading view written to disk as a static site.

**The build is the served output, never a second renderer.** It drives the router
`edition serve` mounts, through a `TestClient`, and writes each response where a static
host will find it.

**It crawls from `/`; the stores do not seed it.** It follows the hrefs, and the URLs the
scripts build out of `data-` attributes (`_derived`). The stores are read only afterwards,
to ask what was *not* reached: seeded from them, a site would publish an orphan and hide
that nobody can find it. **Every page also answers at its number and its scan**, linked or
not (`_doors`): `/page/28`, the address a reader types, and `/folio/28` and `/page/1-048`,
those it has had.

What gates — exit 1, one row each:

  * a URL the pages link to that answers with no page (a 404 that is not a
    refusal page, a 400, a query string a host cannot serve);
  * **a file name outside `addresses.SAFE`**, lowercase `[a-z0-9._/-]`: a writer that went
    around `harness/addresses.py`, which alone makes an address. No two such names fold
    together on any disk, and none needs encoding;
  * two URLs that would land on one file;
  * an orphan.

A 3xx is written as a stub that forwards, fragment and all. A locator's refusal
(`/folio/N` that no witness places) is an HTML page answered with 404 or 300, and is
written as the page it is.

**Two builds of one tree must be byte-identical**, so a refactor can be checked by
diffing: the crawl is breadth-first over sorted links, and nothing written carries a time.
"""
from __future__ import annotations

import json
import multiprocessing
import shutil
import tempfile
import threading
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from html import escape
from itertools import chain
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from lxml import html as LH

from .. import addresses, apparatus, layout, parallel, rulings_db
from ..annotations import ANNOTATION_CLASSES
from ..entities import ENTITY_CLASSES
from ..epub import make, package
from ..epub.make import NO_CHECKER
from . import STATIC, cache, iiif, stores

#: The file that marks a directory as a build's own to clear.
OUT_MARK = ".edition-build"



def norm_base(base: str) -> str:
    """`/bogoras/` → `/bogoras`, `/` → `` — a prefix every path is appended to."""
    b = "/" + base.strip("/")
    return "" if b == "/" else b


def site_app(root: Path, base: str,
             home: str | None = None) -> FastAPI:
    """The reading view alone, mounted at `base`, rendering for a static host.

    Not `create_app`, whose port middleware reads the first path segment as an editor's
    name; a site may sit at the host's root. `home` is the landing page above this text,
    where there is one (`web/site.py`).
    """
    from . import edition

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.root = Path(root)
    app.state.base = base
    app.state.assets = f"{base}/static"
    app.state.static = True
    app.state.home = home
    app.include_router(edition.router, prefix=base)
    return app


@dataclass
class Site:
    """What a build wrote and what it refused, keyed by URL path."""

    out: Path
    base: str
    #: URL path → the file written for it, relative to `out`.
    files: dict[str, str] = field(default_factory=dict)
    #: URL path → the pages that link to it, for a row to name its referrer.
    linked_from: dict[str, set[str]] = field(default_factory=dict)
    rows: list[dict] = field(default_factory=list)
    #: `parallel.worker_output` of a pooled build: what its workers wrote to
    #: stderr, which a pool must not let reach the terminal while it draws.
    worker_log: dict = field(default_factory=dict)

    def refuse(self, url: str, why: str) -> None:
        self.rows.append({"url": url, "why": why,
                          "from": sorted(self.linked_from.get(url, ()))[:3]})


def _derived(tree, base: str) -> list[str]:
    """The URLs the scripts build out of a page, rule by rule.

    Each rule is the script's own, restated: a change to one of them has to land here too.
    """
    out = []

    def card(ident: str) -> str | None:
        # `map.js` `click`, through the atlas's `path`, which
        # `addresses.entity` wrote.
        try:
            return addresses.partial(f"{base}/{addresses.entity(ident)}", base)
        except ValueError:
            return None

    for el in tree.iter():
        a = el.attrib
        cls = f" {a.get('class', '')} "
        # `edition.js` `PREVIEWED` (`a[data-ref], a.lex[data-key]`), `urlFor`,
        # `openEntity`, `openLexicon`: a card's fragment is its link's own
        # address with `/partial` after the base (`addresses.partial`).
        if el.tag == "a" and ("data-ref" in a or (" lex " in cls and "data-key" in a)):
            path = urlsplit(a.get("href", "")).path
            if path.startswith(f"{base}/"):
                out.append(addresses.partial(path, base))
        if "data-places" in a:                                  # `omnibar.js` `open`
            out += [a["data-places"], a["data-words"]]
        if "data-atlas" in a:                                   # `mapdata.js` `facts`
            out.append(a["data-atlas"])
        if "data-ent" in a and a["data-ent"]:
            out.append(card(a["data-ent"]))
        if "data-fig" in a:                                     # `edition.js` `openFigure`
            out += [f"{base}/fig/{p}.png" for p in a["data-fig"].split(",") if p]
        if "data-audio" in a:                                   # `edition.js`, the speak button
            out.append(a["data-audio"])
        if "data-full" in a:                                    # the lightbox
            out.append(a["data-full"])
        if "data-lightbox" in a:                                # `edition.js`, the same
            out.append(a["data-lightbox"])
        if "data-lightbox-under" in a:
            out.append(a["data-lightbox-under"])
        if "data-modal" in a:                                   # `edition.js` `openModal`
            out.append(a["data-modal"])
        if "data-scan" in a:                                    # `edition.js` `openScan`
            out.append(f"{base}/page/{a['data-scan']}.png")
        if el.tag == "meta" and a.get("property") == "og:image":   # `meta.head`
            # Absolute, since a preview is read off somebody else's page.
            path = urlsplit(a.get("content", "")).path
            if path.startswith(f"{base}/"):
                out.append(path)
    return [u for u in out if u]


def _shapes(atlas: dict, base: str) -> list[str]:
    """Every shape `geomap.js` can ask for: the coastline and lakes the store
    has, and each shape an entity names or draws beneath it. A container's outline
    is some other entity's own shape, so it is in here already.
    Each at the address the atlas records for it (`files`), as `mapdata.js` fetches."""
    sids = set(atlas["base"])
    for e in atlas["entities"].values():
        sids.update(e["shapes"])
        sids.update(sid for _ent, sid in e["members"])
    return [f"{base}/{atlas['files'][s]}" for s in sorted(sids) if s in atlas["files"]]


def _links(text: str, base: str) -> list[str]:
    tree = LH.fromstring(text)
    found = [link for _el, _attr, link, _pos in tree.iterlinks()]
    return found + _derived(tree, base)


def _internal(link: str, base: str) -> str | None:
    """The path a link names on this site, or None for one that leaves it. Taken as
    written: an encoded one is refused at `_write`, never reconciled here."""
    parts = urlsplit(link)
    if parts.scheme or parts.netloc or not parts.path.startswith("/"):
        return None
    if base and not (parts.path == base or parts.path.startswith(base + "/")):
        return None
    return parts.path + (f"?{parts.query}" if parts.query else "")


def _disk(path: str, base: str, html: bool) -> str:
    """Where a URL path is written: a page becomes `index.html` in a directory
    of its own name, so `/leaf/1-361` and `/leaf/1-361/colour.jpg` could both be
    pages and files at once; anything else keeps its name."""
    rel = path[len(base):].lstrip("/")
    if html:
        return (rel.rstrip("/") + "/index.html").lstrip("/")
    return rel


def _stub(target: str) -> str:
    """A redirect a static host can serve. The target's own fragment wins, as it
    does on a 302; where it has none, the one the reader arrived with survives."""
    t = escape(target, quote=True)
    # `noindex`: the stub is an address, not a page; its target is the one to list.
    return ("<!doctype html>\n<meta charset='utf-8'>\n<title>Redirecting</title>\n"
            "<meta name='robots' content='noindex'>\n"
            f"<meta http-equiv='refresh' content='0; url={t}'>\n"
            f"<link rel='canonical' href='{t}'>\n"
            f"<script>const t = {json.dumps(target)};\n"
            "location.replace(t.includes('#') ? t : t + location.hash);</script>\n"
            f"<p><a href='{t}'>{t}</a></p>\n")


def _expected(root: Path, base: str) -> set[str]:
    """What the stores say exists and a reader should be able to reach, as the
    URL each is served at. The orphan check is against this."""
    from . import edition

    out = {f"{base}/", f"{base}/atlas", f"{base}/entities",
           f"{base}/annotations", f"{base}/lexicon"}
    out |= {base + apparatus.run_url(r) for r in stores.runs(root) if r.get("id")}
    out |= {f"{base}/{addresses.entity(i)}" for i in stores.load(root)}
    # Every class page, and `entity/disambig/` among them only where there are cards:
    # with none, the encyclopedia links no list.
    from ..entities import DISAMBIG, alias_index, disambiguations
    cards = disambiguations(alias_index(stores.load(root)))
    out |= {f"{base}/{addresses.entity_class(c)}" for c in ENTITY_CLASSES
            if c != DISAMBIG or cards}
    out |= {f"{base}/{addresses.annotation(i)}" for i in stores.annotations(root)}
    out |= {f"{base}/{addresses.annotation_class(c)}" for c in ANNOTATION_CLASSES}
    # One address per form, as every link to it is written (`addresses.lexicon`).
    out |= {f"{base}/{addresses.lexicon(r['form'])}" for r in edition._forms(root)}
    out |= {f"{base}/{addresses.lexicon(p)}" for p in stores.phrases(root)}
    return out


def _trims(base: str) -> set[str]:
    """What a reader trims an entry's or an annotation's address to. Each forwards to an
    index, and is no link to it: the crawl must still say where no page leads there."""
    return {f"{base}/entity", f"{base}/annotation"}


def _doors(root: Path, base: str) -> list[str]:
    """The addresses no link has to use: those a page is known by, and `_trims`."""
    named = stores.page_names_of(root)
    ns = {n.n.lower() for n in named.values() if n.n}
    return sorted(_trims(base)
                  | {f"{base}/page/{ref}" for ref, n in named.items() if n.url}
                  | {f"{base}/{at}/{n}" for n in ns for at in ("page", "folio")})


class _Fetched(NamedTuple):
    """One response, reduced to what the crawl acts on. Plain data, so a worker
    process can hand it back."""

    html: bool
    ctype: str
    body: bytes
    links: list[str]
    #: Why the crawl refuses this URL, or "" for a response it writes.
    refused: str = ""
    #: The response was a 3xx, and `body` is the stub that forwards.
    redirect: bool = False


def _fetch(client: TestClient, url: str, base: str) -> _Fetched:
    """Ask the router for one URL. Everything here is a function of the URL and
    the snapshot, which is what lets it run in any process in any order."""
    r = client.get(url, follow_redirects=False)
    ctype = r.headers.get("content-type", "")
    html = ctype.startswith("text/html")
    if "location" in r.headers:         # not every 3xx: a number two pages share is a 300
        target = r.headers["location"]
        return _Fetched(True, ctype, _stub(target).encode(), [target], redirect=True)
    if r.status_code == 200 or (html and r.status_code in (300, 404)):
        links = (_links(r.text, base) if html
                 else _shapes(r.json(), base) if url == f"{base}/geo/atlas.json"
                 # Its addresses are absolute, and every scan it names has to be there.
                 else [f"{base}/page/{c['id'].rsplit('/', 1)[1]}.png" for c in r.json()["items"]]
                 if url == f"{base}/{iiif.NAME}"
                 else [])
        return _Fetched(html, ctype, r.content, links)
    return _Fetched(html, ctype, b"", [],
                    f"HTTP {r.status_code}: {r.text.strip()[:160]}")


def _clearable(root: Path, out: Path) -> None:
    """Refuse an `out` this build did not write, before anything is deleted.

    By `OUT_MARK`, never by a guess at what a site looks like. Absent or empty is fine, and
    so is an earlier build, however far it got, since the mark goes down first.
    """
    if out.resolve() == Path(root).resolve() or out.resolve() in Path(root).resolve().parents:
        raise ValueError(f"{out} holds the text's own stores: refusing to clear it. "
                         "Name a directory of its own for the site")
    if (out.exists() and any(out.iterdir()) and not (out / OUT_MARK).is_file()):
        raise ValueError(f"{out} is not empty and holds no {OUT_MARK}, so no build "
                         "wrote it: refusing to clear it. Name a directory of its "
                         "own, or delete this one yourself if it is an older site")


def build(root: Path, out: Path, base: str = "",
          jobs: int | None = 1, tick=None, home: str | None = None) -> Site:
    """Write the site under `out` and say what failed. `out` is cleared first:
    a file left over from an earlier build would be served as though this one
    had written it. `_clearable` says what may be cleared. `jobs=None` sizes the
    pool to the cores, as `--jobs` does when it is not given; the default here is
    the serial crawl."""
    base = norm_base(base)
    out = Path(out)
    _clearable(root, out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / OUT_MARK).write_text("written by `harness edition build`, which clears "
                                "this directory\n", encoding="utf-8")
    # What files issues is the live view's, and a host has nowhere to send one.
    shutil.copytree(STATIC, out / "static",
                    ignore=shutil.ignore_patterns("README.md", "issues.js", "issues.css"))
    site = Site(out=out, base=base)
    # The static files are copied rather than crawled, so the alphabet is held
    # over them here; everything else meets it in `_write`.
    for p in sorted((out / "static").rglob("*")):
        rel = p.relative_to(out).as_posix()
        if p.is_file() and not addresses.is_safe(rel):
            site.refuse(f"{base}/{rel}", _UNSAFE)
    # One snapshot of the stores for the whole crawl: `cache.frozen`'s contract.
    with cache.frozen():
        n = parallel.cpu_workers(jobs, MAX_LEVEL)
        if n == 1:
            with TestClient(site_app(root, base, home)) as client:
                seen = _crawl(lambda urls: (_fetch(client, u, base) for u in urls),
                              site, tick, _doors(root, base))
        else:
            seen = _pooled(root, base, home, n, site, tick)
        # Not reached, as distinct from reached and refused: that row is written.
        for url in sorted(_expected(root, base) - seen):
            site.refuse(url, "nothing links to it")
        # The index shows no link to an EPUB that cannot be checked, so nothing above asks
        # for it, and a site built without one would pass for whole.
        if layout.epub(root) and stores.readable(root) and package.checker() is None:
            for text in make.texts(root):
                site.refuse(f"{base}/{make.file_name(root, text)}", NO_CHECKER)
    return site


# ------------------------------------------------------------------ the pool
#
# **Processes, because the work is the renderer's own Python** and holds the GIL.
# **Byte-identical to the serial crawl**: the parent sends out one breadth-first level at a
# time in queue order, takes the answers back in that order, and alone touches `seen`,
# refuses and writes.
#
# **Forked after warming**, so the corpus-wide joins (~15 s a process) are built once and
# inherited. Fork is only safe in a process with one thread, so the parent warms through
# `stores` directly, never through a client, whose portal is a thread; if anything else
# has started one, the pool is a cold `forkserver`.
#
# **The workers' client is unentered**: an entered `TestClient` keeps a portal thread
# alive, which a pool worker would wait on forever at shutdown.

#: Passed to `cpu_workers` as the amount of work, which is not known before the crawl:
#: the cores and `MAX_WORKERS` are the real bound.
MAX_LEVEL = 1 << 20

_WORKER: tuple | None = None


def _warm(root: Path) -> None:
    """Build the corpus-wide caches in this process, before it forks.

    Only an optimisation: one left off this list is built by the first worker that needs
    it, and one that fails here fails again, with its own traceback, on the request that
    needs it."""
    for fn in (stores.load, stores.annotations, stores.dictionary, stores.runs,
               stores.heads, stores.folio_index, stores.folio_by_ref,
               stores.heading_urls, stores.native,
               stores.occurrences, stores.atlas, stores.mapshots,
               stores.readable, stores.exempt, stores.leaf_kinds, stores.page_names_of):
        try:
            fn(root)
        except Exception:      # noqa: BLE001 — see the docstring; not swallowed
            pass


def _worker_init(root: str, base: str, home: str | None,
                 log_dir: str, rulings: dict) -> None:
    global _WORKER
    parallel.capture_stderr(log_dir)
    # Joins the snapshot a fork inherited; starts one in a `forkserver` worker.
    snapshot = cache.frozen()
    snapshot.__enter__()
    rulings_db.adopt(rulings)          # every worker, the rulings the build started with
    _WORKER = (TestClient(site_app(Path(root), base, home)), base, snapshot)


def _work(urls: list[str]) -> list[_Fetched]:
    assert _WORKER is not None
    client, base, _ = _WORKER
    return [_fetch(client, u, base) for u in urls]


def _pooled(root: Path, base: str, home: str | None, n: int, site: Site,
            tick) -> set[str]:
    _warm(Path(root))
    method = "fork" if threading.active_count() == 1 else "forkserver"
    log_dir = tempfile.mkdtemp(prefix="edition-build-")
    with ProcessPoolExecutor(n, mp_context=multiprocessing.get_context(method),
                             initializer=_worker_init,
                             initargs=(str(root), base, home, log_dir,
                                       rulings_db.copies(Path(root)))) as pool:
        def fetch(urls: list[str]):
            # Chunks several times the worker count, so a slow page does not
            # own a level's tail; `buffersize` bounds the bodies held unread.
            size = max(1, min(32, len(urls) // (n * 4)))
            chunks = [urls[i:i + size] for i in range(0, len(urls), size)]
            return chain.from_iterable(pool.map(_work, chunks, buffersize=2 * n))
        seen = _crawl(fetch, site, tick, _doors(Path(root), base))
    site.worker_log = parallel.worker_output(log_dir)
    return seen


def _crawl(fetch, site: Site, tick, doors: list[str] = ()) -> set[str]:
    """Breadth-first from the index over sorted links, writing as it goes.
    `fetch` maps a level's URLs to their `_Fetched`, lazily and in order.
    `doors` are written after the rest, whether or not anything links to them. Returns every
    URL it reached."""
    out, base = site.out, site.base
    assets = f"{base}/static/"

    start = f"{base}/"
    queue, seen = deque([start]), {start}
    by_disk: dict[str, str] = {}

    def follow(src: str, links) -> None:
        for link in sorted(set(links)):
            path = _internal(link, base)
            if path is None:
                continue
            site.linked_from.setdefault(path, set()).add(src)
            if path.startswith(assets):
                if not (out / path[len(base):].lstrip("/")).is_file():
                    if path not in seen:
                        seen.add(path)
                        site.refuse(path, "no such static file")
                continue
            if path not in seen:
                seen.add(path)
                queue.append(path)

    done = 0
    while queue:
        level = list(queue)
        queue.clear()
        fetched = iter(fetch([u for u in level if "?" not in u]))
        for url in level:
            done += 1
            if tick:
                tick(url, done, len(seen))
            if "?" in url:
                site.refuse(url, "a query string, which a static host ignores")
                continue
            f = next(fetched)
            if f.refused:
                site.refuse(url, f.refused)
                continue
            if url not in _trims(base):
                follow(url, f.links)
            _write(site, url, f, by_disk)
        if not queue and doors:
            queue.extend(sorted(set(doors) - seen))
            seen |= set(doors)
            doors = []
    return seen


_UNSAFE = ("an address outside [a-z0-9._/-] — every address is written by "
           "harness/addresses.py, and this one went around it")


def _write(site: Site, url: str, f: _Fetched, by_disk: dict[str, str]) -> None:
    rel = _disk(url, site.base, f.html)
    if not addresses.is_safe(rel):
        site.refuse(url, _UNSAFE)
        return
    if not f.html and not Path(rel).suffix:
        site.refuse(url, f"{f.ctype} at an address with no extension")
        return
    clash = by_disk.get(rel)
    if clash is not None:
        site.refuse(url, f"lands on {rel}, which {clash} already holds")
        return
    by_disk[rel] = url
    dest = site.out / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(f.body)
    site.files[url] = rel
