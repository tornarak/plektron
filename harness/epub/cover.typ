// The cover of an EPUB, one page of 700 by 1050 points. `cover.json` says what is on it:
// `names`, `author`, `sub`, `series`, `ground` and `ink` (its two colours), how tall the
// picture stands, and what share of that its upper edge fades over.
#let book = json("cover.json")
#let ground = rgb(book.ground)
#let ink = rgb(book.ink)

#set page(width: 700pt, height: 1050pt, margin: 0pt, fill: ground)
#set text(font: "C059", fill: ink, hyphenate: false)
#set par(leading: .32em, justify: false)

// The picture across the foot, and its upper edge drawn out into the ground.
#place(bottom, image("picture.png", width: 700pt))
#place(top, dy: 1050pt - book.tall * 1pt - 1pt, rect(
  width: 700pt, height: book.tall * book.fade * 1pt, stroke: none,
  fill: gradient.linear(angle: 90deg, (ground, 0%), (ground.transparentize(35%), 40%),
                        (ground.transparentize(100%), 100%))))

#let across = 590pt
// The largest size at which a name breaks no word and keeps to its height.
#let fitted(name, lang, sizes, most) = context {
  let set-at(size) = block(width: across, text(size: size, lang: lang, weight: "bold", name))
  let fits(size) = {
    let wide = calc.max(..name.split(" ").map(w => measure(
      text(size: size, weight: "bold", w)).width))
    wide <= across and measure(set-at(size)).height <= most
  }
  set-at(sizes.find(fits))
}
#let sizes = range(104, 20, step: -2).map(n => n * 1pt)

#place(top + left, dx: 55pt, dy: 58pt, block(width: across, {
  for (i, name) in book.names.enumerate() {
    if i > 0 { v(34pt, weak: true) }
    fitted(name.at(0), name.at(1), if i == 0 { sizes } else { sizes.slice(32) },
           if book.names.len() > 1 { 190pt } else { 215pt })
  }
  v(40pt, weak: true)
  text(size: 27pt, book.author)
  v(24pt, weak: true)
  text(size: 17pt, book.sub)
  if book.series != "" {
    v(13pt, weak: true)
    text(size: 17pt, book.series)
  }
}))
