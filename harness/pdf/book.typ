// The book as Brill set it, one leaf a page, and the edition's own pages after the last.
// What is on each page is `book.json`'s (`book.py`): nothing here knows the book.

#let book = json("book.json")
// **No function below may name `book`**: one that does carries all of it, ten megabytes, and
// Typst reads them through at each call, which is minutes.
#let about = book.about
#let colours = book.colours
#let after = book.after
#let brown = rgb("#7a1f1f")
#let (across, down) = book.at("page", default: (612, 846)).map(n => n * 1pt)
#let facing = book.at("facing", default: false)

#set document(title: about.title, author: about.author, description: about.description)
#set page(width: across, height: down, margin: 0pt)
#set text(font: book.faces, size: 10.5pt, lang: about.lang, fallback: false, hyphenate: false)
#show heading: none

// Typst gives a letter, and a mark set lower than usual under it, the whole letter's text
// each, so that `g̣` is found and copied as `g̣g̣`. The two are set apart, and the dot as low
// as the face puts it. Not in a box: a word would break there.
#show "g\u{323}": { "g"; text(baseline: .23em, "\u{323}") }

// ------------------------------------------------------------- words, links and places

#let under = underline.with(stroke: .4pt, offset: 1.5pt)

// The number of one of the edition's own pages, on from the print's last. **Not Typst's page
// counter**: set anew on each leaf, it is counted through again for every link, minutes of it.
#let number(there) = after + there.page() - locate(<back>).page()

#let anchor(id) = [#metadata(none)#label(id)]

#let leads(to, cls, body, lined: true) = {
  let colour = cls.rev().find(c => c in colours)
  let plain = cls.any(c => c in ("xref", "noteref"))
  let body = if plain { body } else {
    text(fill: rgb(colours.at(if colour == none { "a" } else { colour })), body)
  }
  if lined and cls.any(c => c in ("xref", "ext", "made")) { body = under(body) }
  link(if to.starts-with("#") { label(to.slice(1)) } else { to }, body)
}

#let faced(words, face) = {
  if face == "gap" { return h(.22em) }
  let body = if "sc" in face { smallcaps(words) } else { words }
  if "it" in face { emph(body) } else { body }
}

#let runs(some, lined: true) = for (to, cls, parts) in some {
  let body = for (words, face) in parts [#faced(words, face)]
  if to == "" { body } else { leads(to, (cls,), body, lined: lined) }
}

// What starts on a page: its places, its bookmarks, and where in the file it is.
#let opens(name, ids, starts) = place(top + left, {
  anchor(name)
  for id in ids { anchor(id) }
  for (level, title) in starts { heading(level: level, bookmarked: true, title) }
  context [#metadata((name, here().page()))<at>]
})

// ------------------------------------------------------------------ a line of the print

// Its baseline is what a line is placed by.
#let on-line(size, body) = text(size: size * 1pt, top-edge: "baseline",
  bottom-edge: "baseline", body)
#let at(x, y, body) = place(top + left, dx: x * 1pt, dy: y * 1pt, body)
#let wide(body) = measure(body).width / 1pt
#let words-of(some) = some.map(r => r.at(2).map(p => p.at(0)).join()).join()

// A full line is spread to its width, or drawn together: first its spaces, then its letters.
#let line-of(ref, l) = context {
  let set-as(..how) = on-line(l.size, text(..how, runs(l.runs)))
  let nat = wide(set-as())
  if l.how == "right" { return at(l.x + l.w - nat, l.y, set-as()) }
  if l.how == "centre" { return at(l.x + (l.w - nat) / 2, l.y, set-as()) }
  let words = words-of(l.runs)
  let gaps = words.matches(" ").len()
  if l.how != "full" or gaps == 0 { return at(l.x, l.y, set-as()) }
  let (free, letters) = (l.w - nat, 0)
  let (n, least, most) = (words.clusters().len(), -.07 * l.size * gaps, .45 * l.size * gaps)
  if free < least { letters = (free - least) / n }
  else if free > most { letters = calc.min(.03 * l.size, (free - most) / n) }
  if letters != 0 { free = l.w - wide(set-as(tracking: letters * 1pt)) }
  if letters < -.02 * l.size {
    [#metadata((ref, calc.round(letters / l.size, digits: 3),
      words.clusters().slice(0, calc.min(60, n)).join()))<tight>]
  }
  at(l.x, l.y, set-as(tracking: letters * 1pt, spacing: 100% + free / gaps * 1pt))
}

// What stands over a page. The middle one gives way to the two at its sides.
#let over(some, left, right) = context {
  let set-as(o, k) = on-line(o.size * k, faced(o.words, o.face))
  let side(name) = {
    let o = some.find(o => o.at == name)
    if o == none or o.words == "" or some.any(p => p.y != o.y) { 0 } else { wide(set-as(o, 1)) + 10 }
  }
  for o in some {
    let nat = wide(set-as(o, 1))
    if o.at == "left" { at(left, o.y, set-as(o, 1)) }
    else if o.at == "right" { at(right - nat, o.y, set-as(o, 1)) }
    else {
      let (from, to) = (left + side("left"), right - side("right"))
      let k = calc.min(1, (to - from) / calc.max(nat, 1))
      at(calc.min(calc.max((left + right - nat * k) / 2, from), to - nat * k), o.y, set-as(o, k))
    }
  }
}

// ------------------------------------------------------------- pictures and their captions

// Rows in the middle of a caption's box, and past it at both ends alike where they are taller:
// in the box itself Typst would push the last up over the one before.
#let rows(c, tall, some) = place(center + horizon,
  box(width: c.w * 1pt, height: tall * 1pt, stack(spacing: 0pt, ..some)))

#let caption(c) = context {
  let size = 9.5
  let lines = c.caption.map(runs)
  let wides = lines.map(l => wide(text(size: size * 1pt, l)))
  if lines.len() == 1 {
    let set-as(size) = block(width: c.w * 1pt, text(size: size * 1pt,
      { set par(justify: true, leading: .5em); align(center, lines.first()) }))
    let tall = measure(set-as(size)).height / 1pt
    if tall > c.h * 1.15 { size *= calc.max(.8, calc.sqrt(c.h * 1.15 / tall)) }
    return align(horizon, set-as(size))
  }
  // More lines than the box has room for are a title and a list under it, which the print
  // sets in two columns.
  if lines.len() * size * .8 * 1.22 > c.h * 1.15 {
    let half = calc.ceil((lines.len() - 1) / 2)
    size = calc.min(size, c.h * 1.1 / (half + 1) / 1.22)
    // Each column as wide as its words ask, and both small enough to stand side by side.
    let (a, b) = (wides.slice(1, half + 1), wides.slice(half + 1)).map(some => calc.max(..some))
    size = calc.min(size, 9.5 * (c.w - 12) / (a + b))
    let even = calc.max(a, b) * size / 9.5 <= (c.w - 12) / 2
    let row(l) = box(height: size * 1.22pt, text(size: size * 1pt, l))
    return rows(c, (half + 1) * size * 1.22, (align(center, row(lines.first())),
      grid(columns: if even { (1fr, 1fr) } else { (a * 1fr, b * 1fr) }, column-gutter: 12pt,
        ..(lines.slice(1, half + 1), lines.slice(half + 1)).map(some =>
          stack(spacing: 0pt, ..some.map(row))))))
  }
  // The box is drawn a little outside the ink, and may reach into the text beside it.
  let room = c.w - 6
  size *= calc.min(1, calc.max(.8, room / calc.max(..wides)))
  rows(c, lines.len() * size * 1.22, lines.enumerate().map(((i, l)) => {
    let nat = wides.at(i) * size / 9.5
    let gaps = words-of(c.caption.at(i)).matches(" ").len()
    let full = i + 1 < lines.len() and nat > .85 * room and gaps > 0
    let extra = if full { (room - nat) / gaps * 1pt } else { 0pt }
    box(width: c.w * 1pt, height: size * 1.22pt, place(center + horizon,
      box(width: calc.max(c.w, nat) * 1pt, align(center, text(size: size * 1pt, spacing: 100% + extra, l)))))
  }))
}

// Turned about its middle by way of a box of no size: Typst would draw in one wider than the page.
#let shown(s) = at(s.x + s.w / 2, s.y + s.h / 2, rotate(s.turn * 1deg, box(width: 0pt, height: 0pt,
  place(top + left, dx: -s.w / 2 * 1pt, dy: -s.h / 2 * 1pt, box(width: s.w * 1pt, height: s.h * 1pt,
  if "picture" in s {
    image(s.picture, width: 100%, height: 100%, fit: "stretch",
      alt: if s.alt == "" { none } else { s.alt })
  } else { caption(s) })))))

// --------------------------------------------------------------------- the printed lists

#let dots = box(width: 1fr, inset: (left: .4em), line(length: 100%,
  stroke: (paint: luma(120), thickness: .8pt, cap: "round", dash: (0pt, 4pt))))

#let row(r) = {
  if "runs" in r {
    let lang = r.at("lang", default: "")
    let work = "work" in r
    return block(above: if work { .85em } else { .7em }, below: .7em,
      par(justify: true, hanging-indent: if work { 1.4em } else { 0pt },
        text(lang: if lang == "" { about.lang } else { lang }, runs(r.runs))))
  }
  // Every line of a list is a link, so none is underlined.
  let cells = r.cells.map(((kind, some)) => (kind, runs(some, lined: false)))
  let cell(kind) = cells.find(c => c.at(0) == kind).at(1)
  if r.row in ("sort", "labels") {
    let set-as = grid(columns: (5.6em, ..cells.slice(1, -1).map(_ => 5em), 1fr),
      ..cells.map(c => c.at(1)))
    return block(spacing: .5em, if r.row == "labels" { emph(set-as) } else { set-as })
  }
  let pic = r.row == "pic"
  let deep = if r.deep == none { 0 } else { r.deep }
  block(breakable: false, above: if r.row == "top" { 1em } else { .5em }, below: .5em,
    grid(columns: (if pic { 2.4em } else { 3.2em }, 1fr, ("auto": auto, "notes": 5em).at(r.at("wide", default: ""), default: 2.2em)), column-gutter: (.5em, 0em),
      align: (if pic { right } else { left }, left, right + bottom),
      cell("n"),
      pad(left: deep * 1.4em, par(hanging-indent: .8em,
        if "bare" in r { text(size: .85em, cell("t")) } else { cell("t") + dots })),
      cell("p")))
}

// A list is set as large as its leaf has room for.
#let listed(l) = {
  let first = l.title != ""
  let (x, w, y) = (across / 2pt - 190, 380, if first { 150 } else { 110 })
  let h = if first { 606 } else { 650 }
  if first {
    at(x, 132, box(width: w * 1pt, align(center, on-line(13, text(tracking: .03em, l.title)))))
    at(x, 780, box(width: w * 1pt, align(center, on-line(11, l.foot))))
  }
  let plates = l.at("plates", default: ())
  let gutter = 18pt
  let col = (w * 1pt - gutter) / 2
  let sized(size, body) = { set text(size: size * 1pt); set par(leading: .5em); body }
  let body(size) = {
    if l.list != "illustrations" { return sized(size, l.body.map(row).join()) }
    // `measure` goes by the type outside this function, so each thing measured is sized first.
    let tall = l.body.map(r => measure(sized(size, block(width: col, row(r) + v(.5em)))).height)
    let half = tall.sum(default: 0pt) / 2
    let (cut, so-far) = (0, 0pt)
    while so-far < half { so-far += tall.at(cut); cut += 1 }
    sized(size, {
      if cut > 0 {
        grid(columns: (1fr, 1fr), column-gutter: gutter, l.body.slice(0, cut).map(row).join(),
          grid.vline(stroke: .5pt, position: start), l.body.slice(cut).map(row).join())
      }
      if cut > 0 and plates.len() > 0 { block(spacing: 1.2em, width: 100%, align(center)[PLATES.]) }
      plates.map(row).join()
    })
  }
  at(x, y, block(width: w * 1pt, height: h * 1pt, context {
    let (least, most) = (5, 12.5)
    for _ in range(8) {
      let size = (least + most) / 2
      if measure(block(width: w * 1pt, body(size))).height <= h * 1pt { least = size }
      else { most = size }
    }
    body(least)
  }))
}

// ----------------------------------------------------------------- the edition's own pages

#let small = ("also", "pages", "see", "at", "within", "part-of", "lang", "ipa")

#let node(kind, in-entry, n) = {
  if type(n) == str { return n }
  let any-of(..c) = c.pos().any(c => c in n.c)
  let entry = in-entry or any-of("entry")
  let kids = n.k.map(node.with(kind, entry)).join()
  let body = if "id" in n { anchor(n.id) + kids } else { kids }
  let t = n.t
  if t == "a" { return leads(n.to, n.c, body) }
  if t == "b" or t == "th" { return strong(body) }
  if t in ("i", "em", "cite") { return emph(body) }
  if t == "sup" { return super(body) }
  if t == "img" { return image(n.src, width: n.w * 1pt, height: n.h * 1pt, alt: n.alt) }
  if t in ("span", "code") {
    if any-of("cp") { return text(size: .86em, fill: luma(70), body) }
    if any-of("rank") {
      return box(stroke: .4pt, radius: 2pt, inset: (x: 2pt), outset: (y: 2pt),
        text(size: .75em, body))
    }
    return if any-of("sc") { smallcaps(body) } else if any-of(..small) { text(size: .92em, body) } else { body }
  }
  if kind == "english" {
    if t == "tr" {
      // The names of columns the edition has not the words of.
      let cells = n.k.filter(k => type(k) != str)
      return block(width: 100%, above: .9em, below: .9em, grid(columns: (1fr,) * cells.len(), column-gutter: 1em, align: center + top,
        ..cells.map(k => text(size: .94em, k.k.map(node.with(kind, entry)).join()))))
    }
    if t in ("h1", "h2", "h3", "h4") {
      return block(width: 100%, above: 1.1em, below: .9em, sticky: true, align(center, text(size: 1.08em, body)))
    }
    if t == "p" {
      if any-of("commentary") { body = text(size: .94em, body) }
      let set-as = if any-of("continued", "foot") { par(first-line-indent: 0em, body) } else { par(first-line-indent: (amount: 1.4em, all: true), body) }
      if any-of("inote") { set-as = block(above: .5em, below: .7em, inset: (left: 1.4em), text(size: .88em, set-as)) }
      return set-as
    }
  }
  if t == "h1" {
    if kind == "title" { return v(130pt) + block(below: 20pt, text(size: 26pt, body)) }
    return place(top + center, scope: "parent", float: true, clearance: 12pt, text(size: 15pt, body))
  }
  if t in ("h2", "h3", "h4") {
    return if entry { block(sticky: true, above: 10pt, below: 5pt, strong(body)) }
    else { block(sticky: true, above: 14pt, below: 7pt, text(size: 1.15em, emph(body))) }
  }
  if t == "p" {
    if any-of("also") and kind == "title" { body = text(size: 1.4em, body) }
    else if any-of(..small) { body = text(size: .92em, body) }
    if any-of("author") { body = text(size: 1.2em, body) }
    return if entry or kind in ("title", "about", "sources") { block(above: .62em, below: .62em, body) }
    else { par(body) }
  }
  if t == "li" { return block(above: .6em, below: .6em, par(hanging-indent: 1em, body)) }
  if t == "ul" or t == "ol" {
    return block(above: .8em, below: .8em, pad(left: if kind == "index" { 0em } else { 1em }, body))
  }
  if t == "blockquote" { return block(above: 1em, below: 1em, pad(x: 1.5em, body)) }
  if t == "figure" { return block(breakable: false, above: .8em, below: .8em, body) }
  if t == "figcaption" { return block(above: .5em, text(size: .85em, body)) }
  if any-of("entry") { return block(above: 1.1em, below: 1.1em, body) }
  body
}

// ------------------------------------------------------------- the English of a page opposite

// As large as the room lets it be, and one size on nearly every page: at the top what the page
// says, and its footnotes at the foot.
// The talk on a page run on, one speech after another with a dash between, as the print sets it.
#let said(n) = if type(n) == str { n } else { n.k.map(said).join(default: "") }
#let run-on(some) = {
  let out = ()
  for k in some {
    let talk = k.t == "p" and k.c == () and said(k).starts-with("“")
    if talk and out.len() > 0 and out.last().t == "p" and "inote" not in out.last().c and (
      "commentary" not in out.last().c) and said(out.last()).trim().ends-with("”") {
      let was = out.pop()
      out.push(was + (k: was.k + (" — ", k + (t: "span"))))
    } else { out.push(k) }
  }
  out
}
#let english(l) = {
  let w = (l.right - l.left) * 1pt
  let (text-of, notes) = (l.node.k.filter(k => "foot" not in k.c), l.node.k.filter(k => "foot" in k.c))
  let sized(size, some) = block(width: w, {
    set text(size: size * 1pt, lang: "en", hyphenate: true)
    set par(justify: true, leading: .54em, spacing: .54em, first-line-indent: 1.4em)
    some.map(node.with("english", false)).join()
  })
  // What stands under each heading that has one opposite, and what is over the first.
  let parted(some) = {
    let parts = ()
    for k in some {
      if parts.len() == 0 or "y" in k { parts.push((k.at("y", default: none), ())) }
      parts.last().at(1).push(k)
    }
    parts
  }
  at(l.left, l.top, context {
    let room = (l.foot - l.top) * 1pt
    let high(size, parts) = parts.map(((_, some)) => measure(sized(size, some)).height)
    let under(size) = if notes.len() > 0 { measure(sized(size - 1, notes)).height + 14pt } else { 0pt }
    let gap(size) = size * 1.1pt
    let tall(size, parts) = high(size, parts).sum(default: 0pt) + gap(size) * calc.max(0, parts.len() - 1) + under(size)
    let sizes = (10, 9.75, 9.5, 9.25, 9)
    let parts = parted(text-of)
    let size = sizes.find(s => tall(s, parts) <= room)
    if size == none {
      parts = parted(run-on(text-of))
      size = sizes.find(s => tall(s, parts) <= room)
    }
    if size == none { [#metadata((l.ref, calc.round(tall(9, parts) / room, digits: 2)))<full>] }
    if size == none { size = 9 }
    if size < 10 { [#metadata((l.ref, size))<small>] }
    box(width: w, height: room, {
      // Each heading level with its own, or as near as what is over and under it allows.
      let highs = high(size, parts)
      let capital = measure(text(size: size * 1.08pt, bottom-edge: "baseline")[H]).height
      let down = 0pt
      for (i, (y, some)) in parts.enumerate() {
        if y != none {
          let rest = highs.slice(i).sum() + gap(size) * (parts.len() - 1 - i) + under(size)
          down = calc.max(down, calc.min((y - l.top) * 1pt - capital, room - rest))
        }
        place(top + left, dy: down, sized(size, some))
        down += highs.at(i) + gap(size)
      }
      if notes.len() > 0 {
        place(bottom + left, block(width: w, stack(spacing: 7pt,
          line(length: 60pt, stroke: .5pt), sized(size - 1, notes))))
      }
    })
  })
}

// A title leaf: each row at its own height, in the middle, and level with its English.
#let titled(l) = for r in l.rows {
  if "columns" in r {
    let column(some, side) = block(width: 182pt, align(left, {
      set text(size: r.size * 1pt, top-edge: "baseline", bottom-edge: "baseline")
      set par(leading: r.size * 1.32pt, hanging-indent: 1.6em, spacing: r.size * 1.32pt)
      for w in some { par(w) }
    }))
    at(across / 2pt - 191, r.y, column(r.columns.first(), left))
    at(across / 2pt + 9, r.y, column(r.columns.last(), right))
  } else if "words" in r {
    at(across / 2pt - 200, r.y, context {
      // A line a little too long for the page is set smaller; a long one is a paragraph.
      let nat = measure(text(size: r.size * 1pt, r.words)).width / 400pt
      let size = if nat > 1 and nat < 1.35 { r.size / nat } else { r.size }
      block(width: 400pt, align(center, {
        set text(size: size * 1pt, top-edge: "baseline", bottom-edge: "baseline")
        set par(leading: size * 1.32pt)
        r.words
      }))
    })
  } else {
    at(across / 2pt - 18, r.y, line(length: 36pt, stroke: .5pt))
  }
}

// ---------------------------------------------------------------------------- the leaves

// A `return` with a value drops what stands before it, so nothing here returns.
#let leaf(l) = if l.kind == "scan" {
  align(center + horizon, image(l.picture, width: across, height: down, fit: "contain"))
} else if l.kind != "blank" {
  over(l.over, l.at("left", default: across / 2pt - 190), l.at("right", default: across / 2pt + 190))
  if l.kind == "english" { english(l) }
  if l.kind == "list" { listed(l) }
  if l.kind == "title" { titled(l) }
  for s in l.at("shown", default: ()) { shown(s) }
  for ln in l.at("lines", default: ()) { line-of(l.ref, ln) }
  if l.at("rule", default: none) != none {
    at(l.left, l.rule, line(length: (l.right - l.left) * 1pt, stroke: .5pt))
  }
  if l.at("marks", default: none) != none {
    at(l.marks.x, l.marks.y, block(width: 74pt, {
      set text(size: 7.5pt)
      set par(leading: .4em, spacing: .8em)
      for (title, to) in l.marks.said {
        let there = label(to.slice(1))
        par(link(there, text(fill: brown)[◇ #title, p. #context number(locate(there))]))
      }
    }))
  }
}

#let own(group, first) = {
  let kind = group.kind
  let columns = (entities: 2, lexicon: 2, index: 3).at(kind, default: 1)
  set page(margin: (x: 92pt, top: 88pt, bottom: 72pt), columns: columns, header-ascent: 14pt,
    header: if group.over != "" {
      context {
        set text(top-edge: "baseline", bottom-edge: "baseline")
        place(bottom + center, text(size: 9pt, upper(group.over) + "."))
        place(bottom + right, text(size: 12pt, str(number(here()))))
      }
    })
  set std.columns(gutter: if columns == 3 { 14pt } else { 16pt })
  set text(size: if columns > 1 { 9pt } else { 10.5pt }, hyphenate: kind != "title")
  set par(justify: columns < 3 and kind != "title", leading: .52em, spacing: .52em,
    first-line-indent: if columns > 1 { 0em } else { 1.2em })
  show: body => if kind == "title" { align(center, body) } else { body }
  for (i, part) in group.parts.enumerate() {
    if i > 0 { pagebreak() }
    if first and i == 0 [#metadata(none)<back>]
    opens("part-" + str(kind) + "-" + str(i), (), part.starts)
    [#context [#metadata((part.id, here().page()))<at>]]
    node(kind, false, part.node)
  }
}

#for (i, group) in book.front.enumerate() {
  own(group, false)
  // Three pages before the first, so that the print is on the left and its English opposite.
  if facing and i == 0 { page([]) }
}
#for l in book.leaves {
  page({
    opens("leaf-" + l.ref, l.ids, l.starts)
    // In a block of its own, or every line in the book is fitted before the pages are parted
    // among the processors: a minute and a half for ten seconds.
    block(width: 100%, height: 100%, leaf(l))
  })
}
#for (i, group) in book.back.enumerate() { own(group, i == 0) }
