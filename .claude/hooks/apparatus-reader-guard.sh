#!/bin/bash
# PreToolUse guard for the apparatus-reader subagent: the standing rules made mechanical.
# Frontmatter hook, so nothing here constrains any other session.
#
#   1. THE BASH SURFACE IS AN ALLOWLIST: leaf look, apparatus check. No --known, which would
#      show it a book's own answers.
#   2. ONE WRITE TARGET: review/_apparatus/LIST.json, in its copy of the book.
#   3. IT READS ITS LEAVES AND ITS OWN DRAFT. Another reader's draft, or a store of edition/,
#      would make its reading a copy.
#
# What this hook CANNOT check: which list is this agent's.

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
    case "$P" in
      *..*) ;;
      */scratch/apparatus-*/review/[0-9]-[0-9][0-9][0-9]/grid.png|*/scratch/apparatus-*/review/[0-9]-[0-9][0-9][0-9]/look.png)
        allow "apparatus reader looking at its leaf" ;;
      */scratch/apparatus-*/review/_apparatus/contents.json|*/scratch/apparatus-*/review/_apparatus/illustrations.json|*/scratch/apparatus-*/review/_apparatus/works.json|*/scratch/apparatus-*/review/_apparatus/alphabet.json)
        allow "apparatus reader reading its draft" ;;
    esac
    echo "Blocked: you read review/PP-NNN/grid.png and look.png and your own draft, all under the ROOT your prompt names. Nothing else about this book is yours to open; if you need something more, say so in your report." >&2
    exit 2 ;;

  Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      */scratch/apparatus-*/review/_apparatus/contents.json|*/scratch/apparatus-*/review/_apparatus/illustrations.json|*/scratch/apparatus-*/review/_apparatus/works.json|*/scratch/apparatus-*/review/_apparatus/alphabet.json)
        allow "apparatus reader writing its draft" ;;
    esac
    echo "Blocked: you write exactly one file, review/_apparatus/LIST.json, under the ROOT your prompt names. A doubt you cannot settle is a note in it." >&2
    exit 2 ;;
esac

COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
[ -z "$COMMAND" ] && exit 0

# One plain invocation, scanned with quote state, so an operator inside a quoted
# argument (a printed citation's semicolon) is not mistaken for one outside it.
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

if printf '%s' "$COMMAND" | grep -qE '^uv run harness (leaf look|apparatus check)( |$)'; then
  case "$COMMAND" in
    *--known*)
      echo "Blocked: no --known; it shows a book's own list, and yours is a reading made without it." >&2
      exit 2 ;;
  esac
  allow "apparatus reader running a verb from its closed surface"
fi

echo "Blocked: your Bash surface is exactly: uv run harness leaf look, and uv run harness apparatus check without --known, one plain command. If a tool you need is missing, say so in your report." >&2
exit 2
