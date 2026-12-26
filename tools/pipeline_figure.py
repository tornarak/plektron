#!/usr/bin/env python3
"""Draw `docs/pipeline.png`, the README's opening figure, from one page's own stores.

    harness edition serve --no-open          # in jesup/bogoras-chukchi, left running
    uv run python tools/pipeline_figure.py   # writes docs/pipeline.png

Every panel is read when it is drawn: the scan, the keyed zones, the machine's lines
beside the checked ones, the language rulings, the generated TEI, and a screenshot of
the running reading view. The captions are the only text written here. Needs `bun` and
`chromium` (`tools/shot.mjs`).
"""
from __future__ import annotations

import argparse
import base64
import difflib
import html
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path

from lxml import etree
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
TEXT = REPO / "jesup" / "bogoras-chukchi"
STEM, REF = "chukchi-2-036", "2-036"
#: The native form the picture follows from panel to panel, and the card left open.
FORM, CARD = "milute\u02camk\u026an", "taxon:lepus"
FORMS = (FORM, "Pehi\u02cattin", "ven\u0303ke\u02canr\u030cu")

ZONES = {  # label: (what the legend calls it, colour)
    "RunningTitleZone": ("running title", "#6b1f9c"),
    "MainZone-Continued": ("continued ¶", "#0f7a6c"),
    "MainZone-P": ("paragraph", "#1546b0"),
    "MarginTextZone-Notes": ("footnotes", "#cf4a12"),
    "GraphicZone": ("figure", "#b3201b"),
    "GraphicZone-FigDesc": ("caption", "#a8126a"),
}
RANK = {"#mz": "#b3261e", "#llm": "#7a4b00", "#gt": "#1b5e20", "#ed": "#143c8c"}


def rank(r: str) -> str:
    return f'<b class="rank" style="background:{RANK[r]}">{r}</b>'


def data_url(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def boxes(store: str) -> list[tuple[str, int, int, int, int]]:
    t = etree.parse(str(TEXT / store / f"{STEM}.xml"))
    label = {o.get("ID"): o.get("LABEL") for o in t.iter("{*}OtherTag")}
    return [(label[b.get("TAGREFS")], *(int(float(b.get(k)))
             for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT")))
            for b in t.iter("{*}TextBlock")]


def lines(store: str) -> list[dict]:
    t = etree.parse(str(TEXT / store / f"{STEM}.xml"))
    return sorted(({"text": " ".join(s.get("CONTENT") for s in ln.iter("{*}String")),
                    **{k: int(float(ln.get(k)))
                       for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT")}}
                   for ln in t.iter("{*}TextLine")), key=lambda r: r["VPOS"])


def rect(box, view, colour, dash="", fill=.13, width=5) -> str:
    x, y, w, h = box
    return (f'<rect x="{x - view[0]}" y="{y - view[1]}" width="{w}" height="{h}" '
            f'fill="{colour}" fill-opacity="{fill}" stroke="{colour}" '
            f'stroke-width="{width}" {f"stroke-dasharray={dash!r}" if dash else ""}/>')


def drawn(scan: Image.Image, view, marks: str = "") -> str:
    x, y, w, h = view
    return (f'<svg viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" '
            f'href="{data_url(scan.crop((x, y, x + w, y + h)))}"/>{marks}</svg>')


def panel_zones(scan, view) -> str:
    marks, used = "", []
    for label, *box in boxes("gt/zones") + boxes("gt/fig"):
        name, colour = ZONES[label]
        graphic = label.startswith("Graphic")
        marks += rect(box, view, colour, "18 10" if graphic else "", 0 if graphic else .13, 7)
        if (name, colour) not in used:
            used.append((name, colour))
    keys = "".join(f'<span><i style="border-color:{c}"></i>{n}</span>' for n, c in used)
    return drawn(scan, view, marks) + f'<div class="legend">{keys}</div>'


def compared(mz: str, gt: str) -> tuple[str, str]:
    """Both readings of a line, the words that differ marked in each."""
    a, b = (re.findall(r"\s+|[^\s]+", s) for s in (mz, gt))
    out = ["", ""]
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, False).get_opcodes():
        for n, part in enumerate(("".join(a[i:j]), "".join(b[k:m]))):
            out[n] += html.escape(part) if op == "equal" else (
                f'<mark class="{"mg"[n]}">{html.escape(part)}</mark>' if part else "")
    return out[0], out[1]


def panel_lines(scan) -> str:
    gt, mz = lines("gt/ocr"), lines("mz/ocr")
    here = [r for r in gt if 560 < r["VPOS"] < 940 and r["text"].strip()]
    held = [r for r in here if any(f in r["text"] for f in (FORMS[0], FORMS[2]))]
    view = (400, 566, 1820, 385)
    marks = "".join(rect([r[k] for k in ("HPOS", "VPOS", "WIDTH", "HEIGHT")], view,
                         *(("#b3201b", "", .08, 5) if r in held else ("#4a78c8", "", 0, 3)))
                    for r in here)
    rows = ""
    for r in held:
        near = min(mz, key=lambda q: abs(q["VPOS"] - r["VPOS"]) + abs(q["HPOS"] - r["HPOS"]))
        a, b = compared(near["text"], r["text"])
        rows += (f'<div class="pair"><p>{rank("#mz")}<span>{a}</span></p>'
                 f'<p>{rank("#gt")}<span>{b}</span></p></div>')
    return drawn(scan, view, marks) + rows


def panel_rulings() -> str:
    names = {"ckt": "Chukchi"}
    head, rows = None, ""
    for ln in (REPO / "jesup/rulings/languages/forms.md").read_text("utf-8").splitlines():
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if ln.startswith("|") and head is None:
            head = cells
        rec = dict(zip(head or [], cells, strict=False))
        if cells[0] in FORMS:
            rows += (f'<tr><td class="native">{cells[0]}</td><td>{names[rec["lang"]]}</td>'
                     f'<td>{html.escape(rec.get("gloss", ""))}</td>'
                     f'<td>{rank("#" + rec["by"])}</td></tr>')
    return f"<table>{rows}</table>"


def tei_source() -> str:
    """The page's first two paragraphs and its figure, as they stand in `tei/`."""
    body = etree.parse(str(TEXT / "tei" / f"{STEM}.xml")).find(".//{*}body")

    def attrs(e) -> str:
        out = ""
        for k, v in e.attrib.items():
            k = k.replace("{http://www.w3.org/XML/1998/namespace}", "xml:")
            pair = f'<i class="a">{k}</i>=<i class="v">"{html.escape(v)}"</i>'
            out += " " + (f'<b class="resp" style="background:{RANK[v]}">{k}="{v}"</b>'
                          if k == "resp" else pair)
        return out

    def text(s) -> str:
        return html.escape(re.sub(r"\s+", " ", s or ""))

    def show(e, native=False, stop=None) -> str:
        tag = etree.QName(e).localname
        native = native or tag == "foreign"
        if tag == "pb":
            return f'<i class="t">&lt;pb</i>{attrs(e)}<i class="t">/&gt;</i>'
        inner = text(e.text)
        if native and inner.strip():
            inner = f'<span class="native">{inner}</span>'
        for n, c in enumerate(e):
            if isinstance(c.tag, str):
                inner += show(c, native) + text(c.tail)
            if stop is not None and n + 1 == stop:
                inner += "…"
                break
        return (f'<i class="t">&lt;{tag}</i>{attrs(e)}<i class="t">&gt;</i>{inner.strip()}'
                f'<i class="t">&lt;/{tag}&gt;</i>')

    paras, fig = body.findall("{*}p"), body.find("{*}figure")
    parts = [show(body.find("{*}pb")), show(paras[0]), show(paras[1], stop=2), show(fig)]
    return "".join(f"<div>{p}</div>" for p in parts)


def shot(**k) -> None:
    subprocess.run(["bun", str(REPO / "tools/shot.mjs"), json.dumps(k)], check=True,
                   timeout=90)


#: Opens the card from the passage's own link, then puts the passage at the top.
OPEN = """(async () => {
  const form = [...document.querySelectorAll('a, span, i, em')]
    .find(a => a.textContent.trim() === %s);
  const link = [...document.querySelectorAll('a[data-ref="%s"]')]
    .find(a => form.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING);
  for (const im of document.images) im.loading = 'eager';
  link.click();
  const until = Date.now() + 20000;
  while (!document.querySelector('.card img')?.naturalWidth) {
    if (Date.now() > until) throw new Error('the card never showed its picture');
    await new Promise(r => setTimeout(r, 100));
  }
  await Promise.all([...document.images].map(im => im.decode().catch(() => 0)));
  await new Promise(r => setTimeout(r, 1500));
  scrollTo({top: form.closest('p').getBoundingClientRect().top + scrollY - %d,
            behavior: 'instant'});
  for (let e = document.querySelector('.card'); e && e !== document.body && e !== document.documentElement;
       e = e.parentElement) e.scrollTop = 0;
  return {x: scrollX + 85, y: scrollY + 4, width: 1165, height: %d};
})()"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8734, help="the reading view's port [8734]")
    ap.add_argument("--out", type=Path, default=REPO / "docs/pipeline.png")
    a = ap.parse_args()
    scan = Image.open(TEXT / "scans" / f"{STEM}.png").convert("L")
    with tempfile.TemporaryDirectory(dir=Path.home() / ".cache") as tmp:
        view = Path(tmp) / "view.png"
        shot(url=f"http://127.0.0.1:{a.port}/edition/page/{REF}", width=1250, height=760,
             scale=2, js=OPEN % (json.dumps(FORM), CARD, 9, 610), out=str(view))
        page = Path(tmp) / "figure.html"
        page.write_text(TEMPLATE
            .replace("{{scan}}", drawn(scan, (230, 330, 2150, 2950)))
            .replace("{{zones}}", panel_zones(scan, (370, 440, 1860, 2720)))
            .replace("{{lines}}", panel_lines(scan))
            .replace("{{rulings}}", panel_rulings())
            .replace("{{tei}}", tei_source())
            .replace("{{view}}", f'<img src="{data_url(Image.open(view))}">')
            .replace("{{#mz}}", rank("#mz")).replace("{{#llm}}", rank("#llm"))
            .replace("{{#gt}}", rank("#gt")).replace("{{#ed}}", rank("#ed")), "utf-8")
        shot(url=page.as_uri(), width=1200, height=900, scale=2, out=str(a.out),
             js="document.fonts.ready.then(() => { const r = document.body"
                ".getBoundingClientRect(); return {x: 0, y: 0, width: r.width,"
                " height: Math.ceil(r.height)}; })")
    im = Image.open(a.out).convert("RGB")
    im.save(a.out, optimize=True)
    print(f"{a.out}: {im.width}x{im.height}, {a.out.stat().st_size // 1024} KB")


TEMPLATE = """<!doctype html><meta charset="utf-8"><style>
* { box-sizing: border-box; margin: 0 }
html, body { background: #fff }
body { width: 1200px; padding: 20px 24px 24px; font: 13px/1.4 "DejaVu Sans", sans-serif; color: #111 }
h1 { font: 500 24px/1.2 "EB Garamond", serif } h1 em { font-style: italic }
.sub { margin: 4px 0 16px; line-height: 1.75 }
.row { display: grid; align-items: stretch }
.one { grid-template-columns: 250px 26px 270px 26px 1fr }
.two { grid-template-columns: 500px 26px 1fr }
.p { border: 2px solid #222; display: flex; flex-direction: column; min-width: 0 }
.p > header { display: flex; align-items: center; gap: 8px; padding: 6px 10px; background: #eee;
  border-bottom: 2px solid #222; font-weight: 700; font-size: 15px }
.p > header s { text-decoration: none; background: #111; color: #fff; border-radius: 50%; width: 21px;
  height: 21px; font-size: 12px; display: grid; place-items: center }
.p > header span { margin-left: auto; font-size: 12px }
.p > div { padding: 9px 10px; flex: 1; min-width: 0 }
.p > footer { padding: 8px 10px; border-top: 1px solid #aaa }
.stack { display: flex; flex-direction: column; gap: 12px } .stack .p { flex: none } .stack .p:last-child { flex: 1 }
.go { display: grid; place-items: center; font-size: 22px }
.down { text-align: center; padding: 5px 0; font-weight: 700 }
svg, img { width: 100%; display: block }
.rank, .plain { color: #fff; font: 700 11.5px "DejaVu Sans Mono", monospace; padding: 2px 6px; border-radius: 3px;
  white-space: nowrap } .plain { background: #333 }
code { font: 12px "DejaVu Sans Mono", monospace; background: #eaeaea; padding: 1px 4px; border-radius: 2px }
.legend { display: flex; flex-wrap: wrap; gap: 3px 11px; margin-top: 8px }
.legend i { display: inline-block; width: 11px; height: 11px; border: 2px solid; margin-right: 4px }
.pair { font: 15px/1.35 "Source Serif Pro", serif; margin-top: 7px; padding-top: 7px; border-top: 1px solid #bbb }
.pair p { display: flex; gap: 8px; align-items: baseline; margin: 2px 0 }
mark { font-weight: 700; padding: 0 1px } mark.m { background: #ffd0cb; color: #8c120b } mark.g { background: #c9ecca; color: #0c4410 }
table { width: 100%; border-collapse: collapse } td { padding: 3px 8px 3px 0; border-bottom: 1px solid #ccc }
.native { font: 700 15px "Source Serif Pro", serif; color: #7a1f00 }
.tei { font: 11.6px/1.62 "DejaVu Sans Mono", monospace } .tei div { margin-bottom: 4px }
.tei i { font-style: normal } .t { color: #0b3f9c } .a { color: #7a3a00 } .v { color: #155d1b }
.tei .native { font-size: 14px } .resp { color: #fff; padding: 0 3px; border-radius: 2px; font-weight: 400 }
</style><body>
<h1>One page through the pipeline — Bogoras, <em>The Chukchee</em>, scan 2-036 (printed p. 310)</h1>
<p class="sub">Every panel is this page’s own data. A badge says who stands behind it: {{#mz}} a machine or a rule,
{{#llm}} a language model, {{#gt}} checked by a person against the scan.</p>
<div class="row one">
<section class="p"><header><s>1</s>Scan<span class="plain">source</span></header><div>{{scan}}</div>
<footer><code>scans extract</code> cuts the page out of the museum’s PDF, never re-rendered.</footer></section>
<div class="go">→</div>
<section class="p"><header><s>2</s>Zones<span>{{#gt}}</span></header><div>{{zones}}</div>
<footer>A small segmenter proposes; a person corrects in <code>zones edit</code>.</footer></section>
<div class="go">→</div>
<div class="stack">
<section class="p"><header><s>3</s>Lines<span>{{#mz}} → {{#gt}}</span></header><div>{{lines}}</div>
<footer>The machine misreads Bogoras’s phonetic alphabet. Agents re-read each line off the scan; a person
settles them in <code>ocr review</code>.</footer></section>
<section class="p"><header>Rulings<span>one answer, kept for every page</span></header><div>{{rulings}}</div>
<footer>What no rule can decide: a form’s language and meaning, line-end hyphens, misprints, paragraphs that
cross a page.</footer></section>
</div></div>
<div class="down">zones + lines + rulings ↓</div>
<div class="row two">
<section class="p"><header><s>4</s>TEI<span>built by rule</span></header><div class="tei">{{tei}}</div>
<footer><code>tei generate</code> builds the page from the ground truth and the rulings. Nobody edits it; it is
rebuilt on every run.</footer></section>
<div class="go">→</div>
<section class="p"><header><s>5</s>Reading view<span class="plain">edition</span></header><div>{{view}}</div>
<footer><code>edition serve</code> sets native forms apart and opens an encyclopedia card on any linked name.</footer></section>
</div></body>"""


if __name__ == "__main__":
    main()
