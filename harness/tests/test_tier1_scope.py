"""The Tier-1 set, `validate.TIER1`, agrees with the three documents that state it.

`keying_spec.md` §1 scopes the ASCII policy by listing it, the table in
`.claude/agents/lang-reader.md` gives the codes the language pass may write, and
`tei/corpus-header.xml` declares it in `langUsage`. CLAUDE.md names only the count.
"""

from __future__ import annotations

import re
from pathlib import Path

from harness.langs import base, is_tier1, name, script
from harness.validate import TIER1

REPO = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO / "jesup" / "bogoras-chukchi"
SPEC = REPO / "keying_spec.md"
READER = REPO / ".claude" / "agents" / "lang-reader.md"
HEADER = PROJECT / "tei" / "corpus-header.xml"


def declared_tier1() -> set[str]:
    """The codes `langUsage` marks Tier-1, by the sentence it marks them with."""
    import re
    return {m.group(1) for m in re.finditer(
        r'<language ident="([^"]+)"[^>]*>(.*?)</language>',
        HEADER.read_text(encoding="utf-8"), re.DOTALL)
        if "Tier-1" in m.group(2)}


def test_the_spec_scopes_the_ascii_policy_by_naming_every_code():
    """Read as a whole bullet, so that rewrapping it does not fail the test."""
    lines = SPEC.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines)
                 if "ASCII policy, scoped to Tier-1" in ln)
    end = next(i for i in range(start + 1, len(lines))
               if lines[i].startswith("- ") or not lines[i].strip())
    bullet = " ".join(lines[start:end])
    missing = sorted(c for c in TIER1 if f"`{c}`" not in bullet)
    assert not missing, f"keying_spec §1 scopes the policy without naming {missing}"


def _reader_codes() -> set[str]:
    """Every code in the language reader's table: `| `ckt` | Chukchi | …`."""
    import re
    body = READER.read_text(encoding="utf-8")
    return {c for row in re.findall(r"^\|.*\|$", body, re.MULTILINE)
            for c in re.findall(r"`([a-z]{2,4})`", row)}


def test_the_language_reader_can_write_every_code():
    """All but `mul`, which the page writes for a ruling of several codes."""
    missing = sorted(TIER1 - {"mul"} - _reader_codes())
    assert not missing, f"the language reader's table omits {missing}"


def test_the_corpus_header_declares_exactly_the_set():
    """Both directions: a code only the header calls Tier-1 is one the gate does not
    enforce."""
    assert declared_tier1() == TIER1


def test_the_reader_offers_no_code_langs_does_not_know():
    """The store refuses such a code, after the pass has done its reading."""
    from harness.langs import LANGS
    unknown = sorted(_reader_codes() - set(LANGS) - {"none"})
    assert not unknown, f"the language reader offers codes langs.py lacks: {unknown}"


# --- a tag with a script subtag is still its language ----------------------


def test_a_script_subtag_keeps_the_base_in_tier1():
    assert is_tier1("ckt") and is_tier1("ckt-Cyrl")
    assert not is_tier1("ru") and not is_tier1("ru-Latn")
    assert not is_tier1(None) and not is_tier1("")
    assert (base("ckt-Cyrl"), script("ckt-Cyrl"), script("ckt")) == ("ckt", "Cyrl", None)
    assert script("ipk-x-cited") is None


def test_only_the_languages_of_print_are_not_native():
    """A people's language is native in whichever book writes it down, so a volume on
    another people needs no change here."""
    from harness.langs import LANGS
    assert set(LANGS) - TIER1 == {"de", "en", "la", "ru", "sv"}


def test_a_subtagged_name_reads_as_its_language_and_script():
    assert name("ckt-Cyrl") == "Chukchi (Cyrillic)"
    assert name("zz-Cyrl") == "zz-Cyrl"


def test_resp_is_required_on_a_subtagged_tier1_span():
    """Under a bare `in TIER1` a `ckt-Cyrl` span would need no rank."""
    from lxml import etree

    from harness.validate import Report, _rule_provenance
    doc = etree.fromstring('<p xmlns="http://www.tei-c.org/ns/1.0">'
                           '<foreign xml:lang="ckt-Cyrl">қаават</foreign></p>')
    r = Report()
    _rule_provenance(doc, None, None, r)
    assert any("ckt-Cyrl" in e and "PROVENANCE" in e for e in r.errors), r.errors


#: The membership tests no caller may spell, and the one module allowed to.
_BARE = re.compile(r"\bnot in (?:langs\.)?(?:TIER1|LEXICON_LANGS|ALIAS_LANGS)\b"
                   r"|\bin (?:langs\.)?(?:TIER1|LEXICON_LANGS|ALIAS_LANGS)\b")


def test_no_caller_tests_a_language_set_directly():
    """`ckt-Cyrl in TIER1` is False, so the sets are asked through `langs.is_tier1` and
    `langs.is_known`, which read the base."""
    harness = REPO / "harness"
    found = [f"{p.relative_to(REPO)}:{i}"
             for p in sorted(harness.rglob("*.py"))
             if p.name != "langs.py" and "tests" not in p.parts
             for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if not ln.lstrip().startswith("#") and _BARE.search(ln)]
    assert not found, ("bare language-set membership; ask `langs.is_tier1` or "
                       f"`langs.is_known`: {found}")
