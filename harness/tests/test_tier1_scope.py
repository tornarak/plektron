"""Which languages are native is each book's manifest's (`layout.native_langs`), and what
restates it agrees: the languages its `tei/corpus-header.xml` declares, and the table in
`.claude/agents/lang-reader.md`, which gives the codes the language pass may write.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from harness.langs import LANGS, NOT_LANGUAGES, base, is_tier1, name, script
from harness.layout import native_langs, prose_langs, texts

REPO = Path(__file__).resolve().parent.parent.parent
READER = REPO / ".claude" / "agents" / "lang-reader.md"
NATIVE = frozenset({"ckt"})


@pytest.mark.parametrize("text", texts(REPO), ids=lambda p: p.name)
def test_the_corpus_header_agrees_with_the_manifest(text):
    """The header marks a native language with the words "Tier-1"."""
    body = (text / "tei/corpus-header.xml").read_text(encoding="utf-8")
    said = {base(m[1]): "Tier-1" in m[2] for m in re.finditer(
        r'<language ident="([^"]+)"[^>]*>(.*?)</language>', body, re.DOTALL)}
    assert {c for c, native in said.items() if not native} == prose_langs(text)
    assert {c for c, native in said.items() if native} - NOT_LANGUAGES == native_langs(text)


def _reader_codes() -> set[str]:
    """Every code in the language reader's table: `| `ckt` | Chukchi | …`."""
    import re
    body = READER.read_text(encoding="utf-8")
    return {c for row in re.findall(r"^\|.*\|$", body, re.MULTILINE)
            for c in re.findall(r"`([a-z]{2,4})`", row)}


def test_the_language_reader_can_write_every_code():
    """All but `mul`, which the page writes for a ruling of several codes."""
    listed = frozenset().union(*map(native_langs, texts(REPO)))
    missing = sorted((listed | {"und"}) - _reader_codes())
    assert not missing, f"the language reader's table omits {missing}"


def test_the_reader_offers_no_code_langs_does_not_know():
    """The store refuses such a code, after the pass has done its reading."""
    unknown = sorted(_reader_codes() - set(LANGS) - {"none"})
    assert not unknown, f"the language reader offers codes langs.py lacks: {unknown}"


# --- a tag with a script subtag is still its language ----------------------


def test_a_script_subtag_keeps_the_base_in_tier1():
    assert is_tier1("ckt", NATIVE) and is_tier1("ckt-Cyrl", NATIVE)
    assert not is_tier1("ru", NATIVE) and not is_tier1("ru-Latn", NATIVE)
    assert not is_tier1(None, NATIVE) and not is_tier1("", NATIVE)
    assert (base("ckt-Cyrl"), script("ckt-Cyrl"), script("ckt")) == ("ckt", "Cyrl", None)
    assert script("ipk-x-cited") is None


def test_a_subtagged_name_reads_as_its_language_and_script():
    assert name("ckt-Cyrl") == "Chukchi (Cyrillic)"
    assert name("zz-Cyrl") == "zz-Cyrl"


def test_resp_is_required_on_a_subtagged_tier1_span():
    """Under a bare membership test a `ckt-Cyrl` span would need no rank."""
    from lxml import etree

    from harness.validate import Report, _rule_provenance
    doc = etree.fromstring('<p xmlns="http://www.tei-c.org/ns/1.0">'
                           '<foreign xml:lang="ckt-Cyrl">қаават</foreign></p>')
    r = Report()
    _rule_provenance(doc, None, None, r)
    assert any("ckt-Cyrl" in e and "PROVENANCE" in e for e in r.errors), r.errors


#: The membership tests no caller may spell, and the one module allowed to.
_BARE = re.compile(r"\bnot in (?:langs\.)?ALIAS_LANGS\b"
                   r"|\bin (?:langs\.)?ALIAS_LANGS\b")


def test_no_caller_tests_a_language_set_directly():
    """`"ckt-Cyrl" in ALIAS_LANGS` is False, so the sets are asked through `langs.is_tier1` and
    `langs.is_known`, which read the base."""
    harness = REPO / "harness"
    found = [f"{p.relative_to(REPO)}:{i}"
             for p in sorted(harness.rglob("*.py"))
             if p.name != "langs.py" and "tests" not in p.parts
             for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if not ln.lstrip().startswith("#") and _BARE.search(ln)]
    assert not found, ("bare language-set membership; ask `langs.is_tier1` or "
                       f"`langs.is_known`: {found}")


def test_a_page_in_a_language_the_book_does_not_list_fails(tmp_path):
    from conftest import write_project
    from lxml import etree

    from harness.validate import Report, _rule_foreign_lang
    r = Report()
    doc = etree.fromstring('<p xmlns="http://www.tei-c.org/ns/1.0"><foreign xml:lang="niv">a'
                           '</foreign><foreign xml:lang="ckt">b</foreign></p>')
    _rule_foreign_lang(doc, lambda t: f"{{http://www.tei-c.org/ns/1.0}}{t}",
                       {"root": str(write_project(tmp_path))}, r)
    assert len(r.errors) == 1 and "'niv'" in r.errors[0]
