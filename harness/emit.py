"""The print boundary. Nothing here knows what a page is.

Every verb's payload is either a flat uniform table (the ledger, detector flags,
ToC hits), which TOON sets as a header row plus data rows, or one nested record
(the page context), set as YAML-ish indentation.

  - Records in a list must have **identical key sets**, and flat values. A ragged
    list silently degrades to the verbose nested form; it does not error. So a
    payload is a list of records carrying `ref` as a field, not a dict keyed by
    ref, and the detectors emit one `token` key for every flag type.
  - Values containing the delimiter are quoted by the encoder, so Tier-1 spans
    survive a round trip intact.

Anything that parses harness output as a contract should pass `--json`:
`toon-format` is beta and says its API may change before 1.0.
"""
from __future__ import annotations

import json

from toon_format import encode


def emit(obj, as_json: bool = False) -> str:
    """Serialize a payload for stdout. TOON unless `as_json`."""
    if as_json:
        return json.dumps(obj, ensure_ascii=False, indent=2)
    return encode(obj)


def emit_lines(items) -> str:
    """Bare newline-separated values, for payloads that are pipe targets
    (`ledger --untranscribed` into xargs)."""
    return "\n".join(str(i) for i in items)
