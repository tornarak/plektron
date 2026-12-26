"""XML namespace URIs, once.

**Imports nothing from this package**, so anything may take it at module scope without an
import cycle; `test_leaf_modules.py` enforces it.

Not a general "constants" module: namespace URIs are fixed by somebody else's standard.
Two similar-looking tables of the project's own can be two different scopes, as the
lookalike tables are, and must not be merged here.
"""
from __future__ import annotations

#: TEI P5.
TEI_NS = "http://www.tei-c.org/ns/1.0"

#: ALTO 4.2, the dialect eScriptorium exports and every store here speaks.
ALTO_NS = "http://www.loc.gov/standards/alto/ns-v4#"

#: The XML namespace itself, for `@xml:lang` and `@xml:id`.
XML_NS = "http://www.w3.org/XML/1998/namespace"

XML_LANG = f"{{{XML_NS}}}lang"
XML_ID = f"{{{XML_NS}}}id"
