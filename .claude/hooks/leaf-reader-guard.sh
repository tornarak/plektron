#!/bin/bash
# PreToolUse guard for the leaf-reader subagent: the standing rules made mechanical.
# Frontmatter hook, so nothing here constrains any other session.
#
#   1. THE BASH SURFACE IS AN ALLOWLIST: leaf claim, look, check. No --all.
#   2. ONE WRITE TARGET: review/PP-NNN/leaf.json.
#   3. IT READS ITS OWN PICTURES OF THE LEAF AND NOTHING ELSE. A human's boxes in gt/fig/
#      would make its verdict a copy, and the pass's measured rate is a blind one.
#
# What this hook CANNOT check: which leaf is this agent's.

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
      */review/[0-9]-[0-9][0-9][0-9]/grid.png|*/review/[0-9]-[0-9][0-9][0-9]/look.png|*/review/[0-9]-[0-9][0-9][0-9]/leaf.json)
        allow "leaf reader looking at its leaf" ;;
    esac
    echo "Blocked: you read review/PP-NNN/grid.png, look.png and your own leaf.json. Nothing else about this book is yours to open; if you need something more, say so in your report." >&2
    exit 2 ;;

  Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      */review/[0-9]-[0-9][0-9][0-9]/leaf.json) allow "leaf reader writing its verdict" ;;
    esac
    echo "Blocked: you write exactly one kind of file, review/PP-NNN/leaf.json, for a leaf 'leaf claim' gave you. A doubt you cannot settle is a note in it." >&2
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

if printf '%s' "$COMMAND" | grep -qE '^uv run harness leaf (claim|look|check)( |$)'; then
  case "$COMMAND" in
    *--all*)
      echo "Blocked: no --all; you read the leaves 'leaf claim' gives you, one at a time." >&2
      exit 2 ;;
  esac
  allow "leaf reader running a verb from its closed surface"
fi

echo "Blocked: your Bash surface is exactly: uv run harness leaf {claim|look|check}, one plain command, no --all. If a tool you need is missing, say so in your report." >&2
exit 2
