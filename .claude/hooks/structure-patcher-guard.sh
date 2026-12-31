#!/bin/bash
# PreToolUse guard for the structure-patcher subagent: the standing rules made
# mechanical. Frontmatter hook, so nothing here constrains any other session.
#
# Four rules, each one this pass needs:
#
#   1. THE BASH SURFACE IS AN ALLOWLIST: ruling patch, ruling open, lines numbered,
#      zoom and lines, verbs show. One plain command, no --all.
#   2. ONE WRITE TARGET: a draft under review/PP-NNN/patches/. The store,
#      tei/patches/, is entered only through `ruling patch --commit`, which checks
#      the draft first; a file written there directly would skip the check.
#   3. A MODEL NAMES ITSELF. `--by ed` would draft at a human's rank, and the
#      store reads `ed` as ratified.
#   4. gt/ AND THE RULINGS ARE READ THROUGH THEIR VERBS, or not at all. The text
#      a patch is checked against is the generator's, which the draft already
#      holds; the raw ALTO is a different string (no hyphen joins).
#
# Allow decisions are returned rather than deferred: an enumerated surface is
# checked here, and handing it back to the permission flow asks a human about
# every call of a batch.
#
# What this hook CANNOT check: which page is this agent's, or that a draft's
# structure is what the scan sets. `ruling patch` checks the text; the editor, the
# reading.

INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
. "$(dirname "$0")/tool-name.sh" || exit 2

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":%s}}\n' \
    "$(printf '%s' "$1" | jq -Rs .)"
  exit 0
}

case "$TOOL" in
  Read)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in *..*) ;;
      # The page images, the drafts, the generated pages and the patches beside them.
      */review/*|*/scans/*|*/tei/*) allow "structure patcher reading a page image, a draft or the TEI" ;;
    esac
    echo "Blocked: you read the scan (scans/), the images and drafts under review/, and the TEI under tei/. The band's text is in your draft already, as the generator builds it; gt/ and the rulings are not yours to read. If something you genuinely need is outside that, say so in your report." >&2
    exit 2 ;;

  Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      */review/[0-9]-[0-9][0-9][0-9]/patches/*.xml) allow "structure patcher writing a draft" ;;
    esac
    echo "Blocked: you write drafts, review/PP-NNN/patches/<first>.xml, and nothing else. A draft enters tei/patches/ through 'uv run harness ruling patch PP-NNN --commit', which checks it first. A word the scan sets differently, or an order the lines get wrong, is a finding for your report: gt/ is a human's." >&2
    exit 2 ;;
esac

COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
[ -z "$COMMAND" ] && exit 0

# One plain invocation, scanned with quote state, so an operator inside a quoted
# argument is not mistaken for one outside it.
BAD=$(printf '%s' "$COMMAND" | awk '
  BEGIN { q = "" }
  {
    n = length($0)
    for (i = 1; i <= n; i++) {
      c = substr($0, i, 1)
      if (q != "\x27" && c == "\\") { i++; continue }
      if (q == "") {
        if (c == "\x27" || c == "\"") { q = c; continue }
        if (c ~ /[;|&<>`]/) { print "op"; exit }
        if (c == "$" && substr($0, i + 1, 1) == "(") { print "sub"; exit }
      } else if (c == q) {
        q = ""
      } else if (q == "\"") {
        if (c == "`") { print "sub"; exit }
        if (c == "$" && substr($0, i + 1, 1) == "(") { print "sub"; exit }
      }
    }
  }')
if [ -n "$BAD" ]; then
  echo "Blocked: run one plain command at a time — no pipes, chaining, substitution or redirection. The verbs print everything you need; read their output whole." >&2
  exit 2
fi

if printf '%s' "$COMMAND" | grep -qE '^uv run harness (ruling (patch|open)|lines (list|numbered)|reading zoom|verbs show)( |$)'; then
  case "$COMMAND" in
    *--all*)
      echo "Blocked: no --all form of anything; you set the pages your prompt names, one at a time." >&2
      exit 2 ;;
    *"--by ed"*|*"--by=ed"*|*"--by 'ed'"*|*'--by "ed"'*)
      echo "Blocked: a model names itself, --by model:NAME. 'ed' is a human's act, and the store reads it as ratified." >&2
      exit 2 ;;
    *--commit*)
      printf '%s' "$COMMAND" | grep -qE '^uv run harness ruling patch ' \
        || { echo "Blocked: --commit is yours only on 'ruling patch', which installs a draft after checking it." >&2; exit 2; } ;;
  esac
  allow "structure patcher running a verb from its closed surface"
fi

echo "Blocked: your Bash surface is exactly: uv run harness {ruling patch|open, lines list|numbered, reading zoom, verbs show}, one plain command, no --all. Everything else (generate, seam, rulings, git, python) is not yours. If a tool you need is missing, say so in your report." >&2
exit 2
