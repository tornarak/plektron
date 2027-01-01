"""What the EPUB has at the back of the book, and the editor's blocks in it
(`harness/epub/back.py`)."""
from __future__ import annotations

import copy
from collections import Counter

import pytest
from lxml import etree

from harness.epub import back, xhtml
from harness.ns import TEI_NS, XML_ID, XML_LANG
from harness.tests import test_epub_xhtml as pages
from harness.tests.test_epub_xhtml import BOOKS, NS, T, _all, _said

RECORDS = """<standOff>
<listPerson type="person"><person xml:id="person.pavlutsky" resp="#ed" ana="#supplement.war">
  <persName>Pavlutsky</persName><persName type="form" xml:lang="ckt">Yäkuˊnnin</persName>
  <note type="gloss"><p>A major (<ref target="#leaf-1-044">1-044</ref>).</p></note>
  <note type="see"><ref target="https://w.example/Q1">wikidata</ref></note></person></listPerson>
<listPlace type="place">
  <place xml:id="place.markovo" resp="#llm"><placeName>Markovo</placeName>
    <placeName type="form">Mariinsky Post</placeName><location><geo>64.68 170.42</geo></location>
    <note type="within"><ref target="#river.anadyr">Anadyr</ref></note></place>
  <place xml:id="place.unnamed"><placeName>Unnamed</placeName></place></listPlace>
<listPlace type="river"><place xml:id="river.anadyr"><placeName>Anadyr</placeName></place></listPlace>
<listBibl type="source"><bibl xml:id="source.sauer"><title>Sauer</title><author>M. Sauer</author>
  <title type="full" xml:lang="ru">Опытъ</title><title type="translation">An Account</title>
  <pubPlace>London</pubPlace><date>1802</date>
  <note type="see" resp="#llm"><ref target="https://a.example/s">copy</ref></note></bibl></listBibl>
<list type="disambig"><item xml:id="disambig.post"><name>Post</name><list type="may-mean">
  <item><ref target="#place.markovo">Markovo</ref></item></list></item></list></standOff>"""


def _entry(name: str, form: str, more: str = "") -> str:
    return (f'<entry xml:id="word-{name}"><form><orth xml:lang="ckt" resp="#llm">{form}</orth>'
            f'<pron notation="ipa" resp="#mz">a</pron></form>{more}</entry>')


def _xr(kind: str, name: str, form: str, more: str = "") -> str:
    resp = "#mz" if kind in ("in-phrase", "has-word") else "#llm"
    return (f'<xr type="{kind}" resp="{resp}"><ref target="#word-{name}">{form}</ref>'
            f"{more}</xr>")


LEXICON = ('<div type="lexicon" xml:id="lexicon"><head>Lexicon</head>'
           + _entry("anqa-1", "aˊñqᴀ", '<sense resp="#llm"><gloss>“sea”</gloss></sense>'
                    '<note type="editor" resp="#ed"><p>As he says.</p></note>'
                    + _xr("in-phrase", "anqa-vai-4", "aˊñqᴀ vai"))
           + _entry("anqat-2", "aˊñqᴀt", '<gramGrp><gram resp="#llm">plural</gram></gramGrp>'
                    + _xr("form-of", "anqa-1", "aˊñqᴀ", "<gloss>“sea”</gloss>"))
           + _entry("anka-3", "aˊnkᴀ", _xr("spelling-of", "anqa-1", "aˊñqᴀ"))
           + _entry("anqa-vai-4", "aˊñqᴀ vai", '<sense resp="#llm"><def>a sea</def></sense>'
                    + _xr("has-word", "anqa-1", "aˊñqᴀ"))
           + "</div>")
NOTES = "".join(
    f'<div type="{kind}" xml:id="{kind}.{name}" resp="#ed"><head>{name.capitalize()}</head>'
    f'<div type="summary"><p>In short, {name}.</p></div>'
    f'<div type="full"><p>At length.</p></div></div>'
    for kind, name in (("notice", "souls"), ("supplement", "war")))
MARK = '<ref type="note" n="1" target="#note-1-045-1">¹</ref>'
FOOT = ('<note place="bottom" n="1" xml:id="note-1-045-1" corresp="#leaf-1-045">See '
        '<rs ref="source:sauer">Sauer</rs>.</note>')


def _doc(chapter: str, ana: str = ""):
    text = (f'<div xml:id="chI" n="I" type="chapter"{ana}>'
            f'<pb n="16" xml:id="leaf-1-044"/><head>I. Names</head>{chapter}</div>')
    return etree.fromstring(
        f'<TEI xmlns="{TEI_NS}">{RECORDS}<text xml:lang="en"><front/><body>{text}</body><back>'
        f'<div type="annotations" xml:id="annotations"><head>Notices</head>{NOTES}</div>'
        f"{LEXICON}</back></text></TEI>")


def _set(doc) -> dict[str, etree._Element]:
    """Every page of the book, as `package` will make them."""
    parts = xhtml.split(doc)
    for part in parts:
        back.place_annotations(part, doc)
    names, said = xhtml.leaf_names(doc), back.mentions(doc)
    parts += [*back.entity_parts(doc, said, names), *back.lexicon_parts(doc, said, names),
              *filter(None, [back.place_index(doc, said, names)])]
    places = xhtml.Places(parts, doc)
    return {p.name: xhtml.render(p, places) for p in parts}


def _by_id(page, ident: str):
    el, = _all(page, f"//h:*[@id='{ident}']")
    return el


# --------------------------------------------------------------------- the editor's blocks


def _where(doc) -> list[tuple]:
    """Each line set in the chapter: `(what it opens, the division it is in, its place there)`."""
    part, *_ = xhtml.split(doc)
    back.place_annotations(part, doc)
    return [(n.get("target"), n.getparent().get(XML_ID), n.getparent().index(n))
            for n in part.el.iter(T + "note") if n.get("type") in ("notice", "supplement")]


SECTIONS = ('<div type="section" xml:id="chI.1"{}><p>a</p></div>'
            '<div type="section" xml:id="chI.2"{}><p>b</p><p>c</p></div>')


def test_a_notice_and_a_supplement_head_the_narrowest_section_they_attach_to():
    doc = _doc(SECTIONS.format("", ' ana="#notice.souls #supplement.war"'),
               ' ana="#notice.souls"')
    assert _where(doc) == [("#notice.souls", "chI.2", 0), ("#supplement.war", "chI.2", 1)]


def test_each_section_one_attaches_to_has_it_and_no_page_beside_them():
    doc = _doc(SECTIONS.format(*[' ana="#notice.souls"'] * 2)
               + '<pb n="17" xml:id="leaf-1-045" ana="#notice.souls"/>')
    assert _where(doc) == [("#notice.souls", "chI.1", 0), ("#notice.souls", "chI.2", 0)]


def test_one_attached_to_pages_alone_heads_the_section_of_the_first():
    doc = _doc('<p>a<pb n="17" xml:id="leaf-1-045" ana="#notice.souls"/>b</p>')
    assert _where(doc) == [("#notice.souls", "chI", 2)]             # the page mark, the head


def test_it_is_a_line_that_links_to_the_whole_and_says_none_of_it():
    page = _set(_doc("<p>a</p>", ' ana="#notice.souls"'))["ch-i.xhtml"]
    line, = _all(page, "//h:p[@class='see made']")
    assert _said(line) == "i Notice: Souls"
    assert _all(line, ".//h:a/@href") == ["notice.souls.xhtml#notice.souls"]
    assert "In short" not in _said(page)


def test_each_annotation_is_a_page_of_its_own():
    pages = _set(_doc("<p>a</p>"))
    assert "annotations.xhtml" not in pages
    page = pages["supplement.war.xhtml"]
    assert _said(_all(page, "//h:h1")[0]) == "War"
    assert "At length." in _said(page) and "Souls" not in _said(page)


WORDS = '<foreign corresp="#word-anqa-1">aˊñqᴀ</foreign>{}<foreign>vai</foreign>'


@pytest.mark.parametrize("body", [
    "<figure><figDesc>Fig. 1. {}.</figDesc></figure>",
    "<figure><figDesc>Fig. 1.<list><item>{} (“a sea”)</item></list></figDesc></figure>",
    '<lg type="interlinear"><l>{}</l><l>a sea</l></lg>'])
def test_a_phrase_of_a_caption_or_a_gloss_is_one_link(body):
    doc = _doc(body.format(WORDS.format(" ")))
    back.join_links(doc)
    a, = _all(_set(doc)["ch-i.xhtml"], "//h:a[@class='word']")
    assert (_said(a), a.get("href")) == ("aˊñqᴀ vai", "lexicon-1.xhtml#word-anqa-vai-4")


def test_a_phrase_of_a_gloss_leaves_the_marks_beside_it_outside():
    doc = _doc('<lg type="interlinear"><l><seg>“<foreign>aˊñqᴀ</foreign></seg> '
               '<seg><foreign>vai</foreign>;”</seg> <seg><foreign>vai</foreign></seg></l></lg>')
    back.join_links(doc)
    phr, = doc.iter(T + "phr")
    assert (_said(phr), phr.tail) == ("aˊñqᴀ vai", ";” ")
    assert _said(phr.getparent()) == "“aˊñqᴀ vai;” vai"


def test_a_phrase_with_a_name_in_it_is_one_link():
    doc = _doc('<figure><figDesc><rs ref="place:markovo"><foreign>aˊñqᴀ</foreign></rs> '
               '<foreign>vai</foreign></figDesc></figure>')
    back.join_links(doc)
    a, = _all(_set(doc)["ch-i.xhtml"], "//h:figure//h:a")
    assert _said(a) == "aˊñqᴀ vai"


def test_words_something_parts_are_two_links():
    doc = _doc(f'<figure><figDesc>{WORDS.format(" or ")}</figDesc></figure>')
    back.join_links(doc)
    assert not list(doc.iter(T + "phr"))


def test_a_name_the_page_turn_cut_is_one_link_with_the_mark_in_it():
    half = '<rs ref="place:{}">{}</rs>'
    turn = '\n<pb n="17" xml:id="leaf-1-045"/>'
    doc = _doc(f'<p>At {half.format("markovo", "Mariinsky")}{turn}'
               f'{half.format("markovo", "Post")} now, {half.format("markovo", "Markovo")}'
               f'{turn.replace("045", "046")}{half.format("unnamed", "Unnamed")}.</p>')
    back.join_links(doc)
    page = _set(doc)["ch-i.xhtml"]
    assert [_said(a) for a in _all(page, "//h:p//h:a[contains(@class,'place')]")] == [
        "Mariinsky Post", "Markovo", "Unnamed"]
    assert _said(_all(page, "//h:section/h:p|//h:p[h:a]")[0]) == (
        "At Mariinsky Post now, Markovo Unnamed.")
    assert _all(page, "//h:a/h:span[@id='leaf-1-045']")


def test_a_name_the_page_turn_cut_inside_a_word_is_one_link():
    doc = _doc('<p><rs ref="place:markovo">Mari<pb n="17" xml:id="leaf-1-045"/>insky</rs>\n'
               '<rs ref="place:markovo">Post</rs>, so.</p>')
    back.join_links(doc)
    rs, = doc.iterfind(f".//{T}body//{T}rs")
    assert (" ".join(_said(rs).split()), rs.tail) == ("Mariinsky Post", ", so.")


def _pictured() -> dict[str, etree._Element]:
    doc = _doc('<p><rs ref="place:markovo">M</rs></p>')
    place, = doc.xpath("//*[@xml:id='place.markovo']")
    for kind, url, said in (
            ("picture", "https://x.example/entity/place/markovo/image-1920.jpg", "Jane · CC0"),
            ("map", "https://x.example/map/place/markovo.png", "Markovo, on the map")):
        place.append(etree.fromstring(
            f'<note xmlns="{TEI_NS}" type="{kind}" resp="#mz"><figure><graphic url="{url}"/>'
            f"<p>{said}</p></figure></note>"))
    return _set(doc)


def test_an_entry_shows_its_picture_with_its_credit_and_its_map():
    entry = _by_id(_pictured()["entities-place.xhtml"], "place.markovo")
    photo, chart = _all(entry, ".//h:figure")
    assert [(f.get("class"), _all(f, "h:img")[0].get("src"), _all(f, "h:img")[0].get("alt"),
             _said(f)) for f in (photo, chart)] == [
        ("portrait", "img/place-markovo-image-1920.jpg", "Markovo", "Jane · CC0"),
        ("map", "img/map-place-markovo.jpg", "Markovo, on the map", "")]


def test_a_name_and_a_word_are_coloured_by_what_they_are():
    page = _set(_doc('<p><rs ref="place:markovo">M</rs> <foreign corresp="#word-anqa-1">x'
                     "</foreign></p>"))["ch-i.xhtml"]
    assert [a.get("class") for a in _all(page, "//h:p/h:a")] == ["ent place", "word"]


@pytest.mark.parametrize("break_it, name", [
    (lambda doc: doc.xpath("//*[@xml:id='chI']")[0].set("ana", "#notice.gone"), "notice.gone"),
    (lambda doc: doc.xpath("//*[@xml:id='person.pavlutsky']")[0].set("ana", "#notice.gone"),
     "notice.gone"),
    (lambda doc: doc.xpath("//t:note[@place]", namespaces=NS)[0].set("corresp", "#leaf-9-999"),
     "9-999")])
def test_a_pointer_at_nothing_is_refused_by_name(break_it, name):
    doc = _doc(f"<p>a{MARK}</p>{FOOT}")
    break_it(doc)
    with pytest.raises(xhtml.Unknown, match=name):
        _set(doc)


@pytest.mark.parametrize("lang", ["ru", None])
@pytest.mark.parametrize("title, said", [("Acta Soc.etc", "Acta Soc.etc."),
                                         ("Acta Soc.", "Acta Soc.")])
def test_a_works_title_ends_in_one_full_stop(title, said, lang):
    doc = _doc('<p><rs ref="source:sauer">S</rs></p>')
    el, = doc.xpath("//t:title[@type='full']", namespaces=NS)
    el.getparent().remove(el.getnext())
    el.text = title
    if lang is None:
        del el.attrib[XML_LANG]
    work, = _all(_set(doc)["entities-source.xhtml"], "//h:p[@class='work']")
    assert said in _said(work) and ".." not in _said(work)


def test_two_boxes_of_one_class_are_refused():
    doc = _doc("<p>a</p>")
    stand = doc.find(T + "standOff")
    stand.append(etree.fromstring(f'<listPlace xmlns="{TEI_NS}" type="place"/>'))
    with pytest.raises(xhtml.Unknown, match="place"):
        back.entity_parts(doc, {}, {})


# ------------------------------------------------------------------------- where it is said


def test_a_mention_in_a_footnote_is_on_the_page_the_note_is_on():
    doc = _doc(f'<p><rs ref="person:pavlutsky">P</rs><pb n="17" xml:id="leaf-1-045"/>{MARK}'
               '<foreign corresp="#word-anqa-1">x</foreign></p><p><pb n="18" '
               'xml:id="leaf-1-046"/><choice><sic><rs ref="person:pavlutsky">Q</rs></sic>'
               f'<corr>q</corr></choice><rs ref="source:sauer">S</rs></p>{FOOT}',
               ' ana="#notice.souls"')
    for part in xhtml.split(doc):
        back.place_annotations(part, doc)
    assert back.mentions(doc) == {"person.pavlutsky": ["1-044"], "word-anqa-1": ["1-045"],
                                  "source.sauer": ["1-045", "1-046"]}


def test_runs_of_pages_are_closed_up():
    names = {f"1-{n:03}": str(n) for n in range(30, 60)} | {
        "1-060": "plate II", "1-061": "after p. 59", "1-062": "after p. 59", "1-005": "xii"}
    said = lambda *leaves: ", ".join(text for _, text in back.pages(leaves, names))
    assert said("1-030", "1-035", "1-036", "1-037", "1-038") == "30, 35–38"
    assert said("1-005", "1-035", "1-036", "1-060", "1-061", "1-062") == (
        "xii, 35, 36, plate II, after p. 59")


# --------------------------------------------------------------------------- the entries


@pytest.fixture
def book() -> dict[str, etree._Element]:
    return _set(_doc(
        '<p><rs ref="person:pavlutsky">P</rs> <name ref="place:markovo">M</name> '
        '<foreign corresp="#word-anqa-1">x</foreign> <rs ref="river:anadyr">A</rs>'
        f'<pb n="17" xml:id="leaf-1-045"/>{MARK}</p>{FOOT}'))


def test_an_entitys_entry_lists_its_spellings_and_pages(book):
    entry = _by_id(book["entities-person.xhtml"], "person.pavlutsky")
    lines = [_said(k) for k in entry]
    assert lines[:2] == ["Pavlutsky", "Also Yäkuˊnnin"]
    assert "A major (p. 16)." in lines and "Pages: 16" in lines
    assert "Supplement: War" in lines and "Elsewhere: wikidata" in lines
    assert _all(entry, ".//h:p[@class='pages']/h:a/@href") == ["ch-i.xhtml#leaf-1-044"]


def test_a_place_says_where_it_is_and_an_unchecked_entry_that_it_is(book):
    entry = _by_id(book["entities-place.xhtml"], "place.markovo")
    lines = [_said(k) for k in entry]
    assert lines[0] == "Markovo #llm"
    assert "64.68° N, 170.42° E" in lines and "Within Anadyr" in lines


def test_a_cited_work_has_its_full_title(book):
    entry = _by_id(book["entities-source.xhtml"], "source.sauer")
    assert _said(entry[1]) == "M. Sauer. Опытъ [An Account]. London, 1802."
    assert "Elsewhere: copy #llm" in [_said(k) for k in entry]


def test_a_contested_name_says_what_it_may_mean(book):
    entry = _by_id(book["entities-disambig.xhtml"], "disambig.post")
    assert [_said(k) for k in entry] == ["Post", "Markovo"]


def test_a_word_has_its_spellings_and_forms_under_it_and_what_the_pages_say(book):
    page = book["lexicon-1.xhtml"]
    line, note = _by_id(page, "word-anqa-1")
    assert _said(line) == "aˊñqᴀ “sea”; also aˊnkᴀ; plural aˊñqᴀt; 16"
    assert _said(note) == "As he says."
    assert _said(_by_id(page, "word-anka-3")) == "aˊnkᴀ"            # a link to it lands here
    assert len(_all(page, "//h:div[@class='entry word']")) == 2
    assert _said(_by_id(page, "word-anqa-vai-4")) == "aˊñqᴀ vai a sea; its words: aˊñqᴀ"
    assert "#llm" not in _said(page) and back.READINGS in _said(page)


def _lexicon(*entries: str, limit: int = back.LIMIT) -> list:
    doc = _doc("<p>a</p>")
    lexicon, = doc.xpath("//t:div[@type='lexicon']", namespaces=NS)
    lexicon[1:] = [etree.fromstring(e.replace("<entry", f'<entry xmlns="{TEI_NS}"'))
                   for e in entries]
    return back.lexicon_parts(doc, {}, xhtml.leaf_names(doc), limit=limit)


def _filed(part) -> dict[str, list[str]]:
    return {e.find(f".//{T}orth").text: [s.text for s in e.iter(T + "seg")]
            for e in part.el.iter(T + "entry")}


def test_two_that_differ_in_a_capital_are_one_word_unless_they_mean_two_things():
    says = '<sense resp="#llm"><gloss>“{}”</gloss></sense>'
    part, = _lexicon(_entry("ho-1", "Ho"), _entry("ho-2", "ho"),
                     _entry("ke-1", "Ke", says.format("left")), _entry("ke-2", "ke"),
                     _entry("mra-1", "Mra", says.format("a man")),
                     _entry("mra-2", "mra", says.format("right")))
    assert _filed(part) == {"ho": ["Ho"], "Ke": ["ke"], "Mra": [], "mra": []}


def test_a_small_lettered_spelling_of_a_word_that_says_nothing_is_under_it_alone():
    """`Aiˊwan`, which no row explains, and `aiˊwan`, said to be a spelling of it."""
    of = '<xr type="spelling-of" resp="#llm"><ref target="#word-ho-1">Ho</ref></xr>'
    for entries in ((_entry("ho-1", "Ho"), _entry("ho-2", "ho", of)),
                    (_entry("ho-2", "ho", of), _entry("ho-1", "Ho"))):
        part, = _lexicon(*entries)
        assert _filed(part) == {"Ho": ["ho"]}


def test_a_gloss_is_quoted_without_the_stop_its_line_had():
    part, = _lexicon(_entry("a-1", "aa", '<sense><gloss>“ship;” or “boat.”</gloss></sense>'))
    assert part.el.find(f".//{T}gloss").text == "“ship” or “boat”"


def test_two_places_of_one_name_say_which_each_is():
    refs = [back._make("ref", n) for n in ("Kihini", "Kihini", "Anadyr")]
    refs[0].tail = ", "
    back._apart(list(zip(refs, ("place.kihini", "land.kihini", "river.anadyr"), strict=True)))
    assert [r.tail for r in refs] == [" (settlement), ", " (land)", None]


def test_a_spelling_of_a_spelling_is_under_the_word():
    part, = _lexicon(_entry("a-1", "aa"), _entry("a-2", "ab", _xr("spelling-of", "a-1", "aa")),
                     _entry("a-3", "ac", _xr("spelling-of", "a-2", "ab")))
    assert _filed(part) == {"aa": ["ab", "ac"]}


def test_a_word_is_filed_by_its_own_first_letter_in_either_notation():
    """The 1900 book's ӄ, ђ, ј and ӈ went unread, and Ӄаӄа́ stood under A."""
    words = ["Ӄаӄа́", "Ја́јаӄ", "Ђо́", "-ӈ", "һу́нӓ", "ʟaˊul", "Čaˊan", "Щучья", "1-я"]
    assert [back._key(w)[0][:1] for w in words] == ["q", "i", "g", "n", "h", "l", "c", "s", "1"]


def test_a_long_language_is_cut_at_its_letters_and_the_short_ones_follow():
    many = [_entry(f"{c}{n:02}-1", f"{c}{chr(97 + n)}") for c in "bdk" for n in range(25)]
    parts = _lexicon(*many, _entry("z-9", "zz").replace('"ckt"', '"kpy"'), limit=5000)
    assert [p.title for p in parts] == ["Lexicon: Chukchi, B", "Lexicon: Chukchi, D",
                                        "Lexicon: Chukchi, K", "Lexicon: other languages"]
    assert [p.name for p in parts[:2]] == ["lexicon-1.xhtml", "lexicon-2.xhtml"]
    assert sum(len(list(p.el.iter(T + "entry"))) for p in parts) == 76


def test_prefixes_and_suffixes_stand_together_after_the_letters():
    """A suffix has its hyphen in print; `čiq` has none, and what is said of it tells."""
    says = '<sense resp="#llm"><def>{}</def></sense>'
    many = [_entry(f"{c}{n:02}-1", f"{c}{chr(97 + n)}") for c in "bdk" for n in range(25)]
    parts = _lexicon(
        *many, _entry("ciq-1", "čiq", says.format("a superlative prefix")),
        _entry("den-1", "dena", says.format("two prefixes, as in dena-ba")),
        _entry("kac-1", "kača", says.format("a spear; the suffix is a plural’s")),
        _entry("ret-1", "-ret"),
        _entry("rat-1", "-rat", _xr("spelling-of", "ret-1", "-ret")), limit=9000)
    heads = [h.text for p in parts for h in p.el.iterfind(f".//{T}div[@type='letter']/{T}head")]
    assert heads == ["B", "D", "K", "Prefixes and suffixes"]
    last = parts[-1].el.findall(f".//{T}div[@type='letter']")[-1]
    assert [e.find(f".//{T}orth").text for e in last.iter(T + "entry")] == ["čiq", "dena", "-ret"]
    assert parts[-1].title == "Lexicon: Chukchi, K, prefixes and suffixes"


def test_a_short_language_keeps_its_suffixes_among_its_words():
    part, = _lexicon(_entry("a-1", "aa"), _entry("ret-1", "-ret"), _entry("z-1", "zz"))
    assert list(_filed(part)) == ["aa", "-ret", "zz"]


def test_the_place_index_files_every_spelling(book):
    page = book["places.xhtml"]
    assert [_said(h) for h in _all(page, "//h:h2")] == ["A", "M"]
    rows = [_said(li) for li in _all(page, "//h:li")]
    assert rows == ["Anadyr, 16", "Mariinsky Post, see Markovo", "Markovo, 16"]
    assert "Unnamed" not in rows                       # the text never names it


# -------------------------------------------------------------------------- the whole books


@pytest.mark.parametrize("name", BOOKS)
def test_the_whole_book_is_set_and_every_link_lands(name):
    doc, _ = pages._live(name)
    doc = copy.deepcopy(doc)
    out = _set(doc)
    ids = {f: Counter(p.xpath("//@id")) for f, p in out.items()}
    assert [i for c in ids.values() for i, n in c.items() if n > 1] == []
    for file, page in out.items():
        for href in page.xpath("//@href"):
            to, hash_, ident = href.partition("#")
            assert href.startswith("http") or not hash_ or ident in ids[to or file], href
    # Every record and every entry of the document is in one of them.
    held = {i for c in ids.values() for i in c}
    want = {e.get(XML_ID) for e in doc.iter(T + "entry", T + "person", T + "org", T + "place")}
    assert want <= held
    # A map's caption is its picture's `alt`.
    words = lambda el: {w.strip(".,[]()") for w in " ".join(
        [*el.itertext(), *el.xpath(".//@alt")]).split()}
    for box in doc.find("t:standOff", NS):
        for geo in list(box.iter(T + "geo")):
            geo.text = ""
        for longer in box.iterfind(".//t:desc[@type='longer']", NS):
            longer.text = ""                    # an entry's picture says its `alt` alone here
        for ref in box.iter(T + "ref"):
            if xhtml.names_a_scan(ref):
                ref.text = ""
        assert words(box) - words(out[f"entities-{box.get('type')}.xhtml"]) == set()
    assert all(o.get(XML_LANG) for o in doc.iter(T + "orth"))


@pytest.mark.parametrize("gloss, shown", [
    ("“mammoth ivory.”", "“mammoth ivory”"),
    ("“very weak,” “good for nothing.”", "“very weak”, “good for nothing”"),
    ("“a tusk” “a tooth”; “ivory”", "“a tusk”, “a tooth”; “ivory”")])
def test_a_gloss_loses_the_stop_of_its_line_and_two_keep_apart(gloss, shown):
    assert back._unstopped(gloss) == shown
