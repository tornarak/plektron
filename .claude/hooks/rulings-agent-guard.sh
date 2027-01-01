#!/bin/bash
# PreToolUse guard for the agents that write rulings off the text: `layout`, `word` and
# `entry`, and `picture`, named by the first argument. Frontmatter hook, so nothing here constrains any other session.
#
#   1. THE BASH SURFACE IS AN ALLOWLIST, its own batch and what reads the text.
#      One plain command.
#   2. ONE WRITE TARGET: the batch files, scratch/rulings/*.md. The database is entered
#      only through `ruling add`, and the entries through `entity add`, which check the
#      batch and take it whole or not at all.
#   3. --commit ONLY ON THAT ONE COMMAND. A row already there is another's answer: `ruling
#      change` is the word agent's to try and the session's to write.
#   4. A MODEL NAMES ITSELF. The database reads `--by ed` as the editor's yes.
#   5. THE TEXT IS READ THROUGH ITS VERBS, with the errata in, and the scan only as the
#      pictures `reading zoom` cuts, which are the layout agent's alone, and the copies a
#      claim makes for the picture agent.
#
#   6. THE ENTRY AGENT KEEPS TO THE WORKSPACE IT CLAIMED IN: its first `ruling claim` says
#      which, and another copy's entries would answer its questions for it.
#
# What this hook CANNOT check: which pages are this agent's, or that a row is right.

WHO="${1:-}"
INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
. "$(dirname "$0")/tool-name.sh" || exit 2

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":%s}}\n' \
    "$(printf '%s' "$1" | jq -Rs .)"
  exit 0
}


case "$WHO" in
  layout) VERBS='(text (show|grep)|reading zoom|ruling (claim|add|about|list)|verbs show)'
          SAID='text show|grep, reading zoom, ruling claim|add|about|list, verbs show' ;;
  word)   VERBS='(text (show|grep)|reading lookup|entity (list|show)|ruling (claim|add|change|query|about|list)|verbs show)'
          SAID='text show|grep, reading lookup, entity list|show, ruling claim|add|change|query|about|list, verbs show' ;;
  entry)  VERBS='(text (show|grep)|reading lookup|apparatus authority|entity (list|show|add)|ruling (claim|query|about|list)|verbs show)'
          SAID='text show|grep, reading lookup, apparatus authority, entity list|show|add, ruling claim|query|about|list, verbs show' ;;
  picture) VERBS='(text (show|grep)|ruling (claim|add|about|list)|issue new|verbs show)'
          SAID='text show|grep, ruling claim|add|about|list, issue new --kind picture, verbs show' ;;
  *) echo "Blocked: this guard is called as 'rulings-agent-guard.sh layout', '… word', '… entry' or '… picture'." >&2; exit 2 ;;
esac
ADDS='ruling add'; [ "$WHO" = entry ] && ADDS='entity add'

# The workspace an entry agent claimed its batch in, by whoever is asking.
WS="${TMPDIR:-/tmp}/plektron-entry-agent-$(printf '%s' "$INPUT" | jq -r '.agent_id // .session_id // "nobody"' | tr -cd 'A-Za-z0-9_-')"
# One sent with its batch claimed is told where by whoever claimed it (`agents batch`).
[ -s "$WS" ] || [ -z "$PLEKTRON_CLAIMED_IN" ] || printf '%s\n' "$PLEKTRON_CLAIMED_IN" > "$WS"
workspace() { (cd "${CLAUDE_PROJECT_DIR:-.}" && realpath -m -- "$1/..") ; }

case "$TOOL" in
  Read)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in *..*) ;;
      */scratch/rulings/*.md|scratch/rulings/*.md) allow "rulings agent reading its batch" ;;
      */scratch/rulings/*.jpg|scratch/rulings/*.jpg) [ "$WHO" = picture ] && allow "picture agent looking at a picture" ;;
      */edition/entities/*.md)
        [ "$WHO" = word ] && allow "word agent reading an entity"
        if [ "$WHO" = entry ] && [ -s "$WS" ]; then
          case "$(cd "${CLAUDE_PROJECT_DIR:-.}" && realpath -m -- "$P")" in
            "$(cat "$WS")"/edition/entities/*) allow "entry agent reading an entity" ;;
          esac
        fi ;;
      */review/*.png) [ "$WHO" = layout ] && allow "layout agent looking at a zoom" ;;
    esac
    echo "Blocked: you read your batch files in scratch/rulings/, and the text through 'uv run harness text show PP-NNN --root …', which has the corrections in. If something you genuinely need is outside that, say so in your report." >&2
    exit 2 ;;

  Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      "$CLAUDE_PROJECT_DIR"/scratch/rulings/*.md|scratch/rulings/*.md) allow "rulings agent writing its batch" ;;
    esac
    echo "Blocked: you write your batch, scratch/rulings/ROUND-$WHO-KK.md, and nothing else. It goes in with 'uv run harness $ADDS', which checks it first. An error in the text or the zones goes in your report." >&2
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

if printf '%s' "$COMMAND" | grep -qE "^uv run harness $VERBS( |\$)"; then
  if printf '%s' "$COMMAND" | grep -qE -- "--by[= ]*[\"']?ed([\"' ]|\$)"; then
    echo "Blocked: a model names itself, --by model:NAME. 'ed' is the editor's act." >&2
    exit 2
  fi
  # A picture that is the wrong one is filed, and an issue is all this agent may file besides
  # its rows. What stands in quotes is what the issue says, and is no option.
  if printf '%s' "$COMMAND" | grep -qE '^uv run harness issue '; then
    BARE=$(printf '%s' "$COMMAND" | tr '\n' ' ' | sed "s/'[^']*'//g; s/\"[^\"]*\"//g")
    [ "$(printf '%s' "$BARE" | grep -oE -- '--(kind|by)' | wc -l)" = 2 ] \
      && printf '%s' "$BARE" | grep -qE -- '--kind[= ]picture( |$)' \
      && printf '%s' "$BARE" | grep -qE -- '--by[= ]model:[A-Za-z0-9._-]+( |$)' \
      || { echo "Blocked: you file one kind of issue, a wrong picture: issue new class:slug --kind picture --says '…' --by model:NAME --commit --root ROOT." >&2; exit 2; }
    allow "picture agent filing a wrong picture"
  fi
  case "$COMMAND" in
    *--commit*)
      printf '%s' "$COMMAND" | grep -qE "^uv run harness $ADDS " \
        || { echo "Blocked: --commit is yours only on '$ADDS'. A change to a row that is there goes in ROUND-$WHO-KK-change.md, tried without --commit; whoever sent you writes it." >&2; exit 2; } ;;
  esac
  if [ "$WHO" = entry ] && ! printf '%s' "$COMMAND" | grep -qE '^uv run harness verbs '; then
    ROOTS=$(printf '%s' "$COMMAND" | grep -oE -- '--root[= ]+[^ ]+' | sed -E 's/^--root[= ]+//')
    if [ "$(printf '%s\n' "$ROOTS" | grep -c .)" != 1 ] || printf '%s' "$ROOTS" | grep -q "[\"'\\\\]"; then
      echo "Blocked: name your book once in every command, --root ROOT, as your prompt spells it." >&2
      exit 2
    fi
    HERE=$(workspace "$ROOTS")
    if [ ! -s "$WS" ]; then
      printf '%s' "$COMMAND" | grep -qE '^uv run harness ruling claim ' \
        || { echo "Blocked: take your batch first, with the 'ruling claim' in your prompt." >&2; exit 2; }
      printf '%s\n' "$HERE" > "$WS"
    elif [ "$HERE" != "$(cat "$WS")" ]; then
      echo "Blocked: your batch is of the book under $(cat "$WS"), and what you read and write is there." >&2
      exit 2
    fi
  fi
  allow "rulings agent running a verb from its closed surface"
fi

echo "Blocked: your Bash surface is exactly: uv run harness {$SAID}, one plain command. Everything else (withdraw, review, answer, generate, git, python) is not yours. If a tool you need is missing, say so in your report." >&2
exit 2
