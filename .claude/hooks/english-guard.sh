#!/bin/bash
# PreToolUse guard for the two agents that work on a book's English, `translator` and
# `english-editor`, named by the first argument. Frontmatter hook, so nothing here
# constrains any other session.
#
#   1. THEY READ WHAT THEY WERE HANDED: their batch, the book's conventions, and the text of
#      the book they claimed in. Never the stored English, which a tale translated afresh
#      must not see, and never another book.
#   2. ONE WRITE TARGET: the answer, scratch/translation/ROUND-BATCH.md. The English is
#      entered only through `translation put`, which judges each block.
#   3. --commit ONLY ON `translation put` AND `translation word`.
#   4. A MODEL NAMES ITSELF: `ed` is the editor's act.
#
# What this hook CANNOT check: that the English says what the source says.

WHO="${1:-}"
case "$WHO" in translator|english-editor) ;;
  *) echo "Blocked: this guard is called as 'english-guard.sh translator' or '… english-editor'." >&2; exit 2 ;;
esac
INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
. "$(dirname "$0")/tool-name.sh" || exit 2
allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":%s}}\n' \
    "$(printf '%s' "$1" | jq -Rs .)"
  exit 0
}
block() { echo "Blocked: $1" >&2; exit 2; }

# The book an agent claimed its batch in, by whoever is asking.
HERE="${TMPDIR:-/tmp}/plektron-english-$(printf '%s' "$INPUT" | jq -r '.agent_id // .session_id // "nobody"' | tr -cd 'A-Za-z0-9_-')"
full() { (cd "${CLAUDE_PROJECT_DIR:-.}" && realpath -m -- "$1"); }

case "$TOOL" in
  Read|Write|Edit)
    P=$(full "$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')")
    FILES="$(full scratch/translation)"
    if [ "$TOOL" = Read ]; then
      case "$P" in
        "$FILES"/*.md) allow "the agent reading its batch" ;;
        */config/translating.md) allow "the agent reading how the book is put into English" ;;
      esac
      block "you read the files 'translation claim' named, and the book's text through 'uv run harness text show PP-NNN --root …'. If something you need is outside that, say so in your report."
    fi
    case "$P" in
      "$FILES"/*.given.md|"$FILES"/*.source.md|"$FILES"/*.read.md) ;;
      "$FILES"/*.md) allow "the agent writing its answer" ;;
    esac
    block "you write the one file 'translation claim' named, and nothing else. It goes in with 'translation put', which judges each block." ;;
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
    if (NR > 1 || q != "") { print "op"; exit }
  }')
[ -n "$BAD" ] && block "run one plain command at a time, on one line: no pipes, chaining, substitution or redirection."

SAID='translation claim|put|word, text show|grep, entity list, verbs show'
printf '%s' "$COMMAND" | grep -qE '^uv run harness (translation (claim|put|word)|text (show|grep)|entity list|verbs show)( |$)' \
  || block "your Bash surface is exactly: uv run harness {$SAID}, one plain command. If a tool you need is missing, say so in your report."
printf '%s' "$COMMAND" | grep -qE -- "--by[= ]*[\"']?ed([\"' ]|\$)" \
  && block "a model names itself, --by model:NAME. 'ed' is the editor's act."
case "$COMMAND" in
  *--commit*) printf '%s' "$COMMAND" | grep -qE '^uv run harness translation (put|word) ' \
    || block "--commit is yours only on 'translation put' and 'translation word'." ;;
esac
if ! printf '%s' "$COMMAND" | grep -qE '^uv run harness verbs '; then
  ROOTS=$(printf '%s' "$COMMAND" | grep -oE -- '--root[= ]+[^ ]+' | sed -E 's/^--root[= ]+//')
  if [ "$(printf '%s\n' "$ROOTS" | grep -c .)" != 1 ] || printf '%s' "$ROOTS" | grep -q "[\"'\\\\]"; then
    block "name your book once in every command, --root ROOT, as your prompt spells it."
  fi
  AT=$(full "$ROOTS")
  if [ ! -s "$HERE" ]; then
    printf '%s' "$COMMAND" | grep -qE '^uv run harness translation claim ' \
      || block "take your batch first, with the 'translation claim' in your prompt."
    printf '%s\n' "$AT" > "$HERE"
  elif [ "$AT" != "$(cat "$HERE")" ]; then
    block "your batch is of the book $(cat "$HERE"), and you open no other."
  fi
fi
allow "the agent running a verb from its closed surface"
