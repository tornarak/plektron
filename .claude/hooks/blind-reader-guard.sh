#!/bin/bash
# PreToolUse guard for the blind-reader subagent: the standing rules made mechanical.
# Frontmatter hook, so nothing here constrains any other session.
#
#   1. IT SEES ITS STRIPS AND NOTHING ELSE. What it reads is a second witness to what
#      another reader wrote, and is one only while it cannot see that reading: not the
#      proposal, not the text, not another page.
#   2. THE BASH SURFACE IS ONE COMMAND, answering a place: reading blind REF PLACE --value.
#      Without --value the same command prints the first reading, so it is refused.
#   3. IT WRITES NO FILE.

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
      */review/[0-9]-[0-9][0-9][0-9]/blind/*.png) allow "blind reader looking at its strips" ;;
    esac
    echo "Blocked: you read the strips your prompt names, review/PP-NNN/blind/*.png, and nothing else. What anyone else made of these words is not yours to know." >&2
    exit 2 ;;

  Write|Edit)
    echo "Blocked: you write no file. Answer a place with: uv run harness reading blind REF PLACE --value 'WHAT YOU READ' --by model:NAME --root ROOT" >&2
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

if printf '%s' "$COMMAND" | grep -qE '^uv run harness reading blind [0-9]-[0-9]{3} [0-9]+@[0-9]+ --value ("[^"]*"|'\''[^'\'']*'\'') --by model:[A-Za-z0-9._-]+ --root [A-Za-z0-9/._-]+$' \
   && [ "$(printf '%s' "$COMMAND" | wc -l)" -eq 0 ]; then
  allow "blind reader answering a place"
fi

echo "Blocked: your Bash surface is exactly: uv run harness reading blind REF PLACE --value 'WHAT YOU READ' --by model:NAME --root ROOT, one plain command a place, the options in that order." >&2
exit 2
