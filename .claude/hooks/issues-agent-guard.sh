#!/bin/bash
# PreToolUse guard for the agents that go over the finished edition, `proofreader` and
# `list-reader`. Frontmatter hook, so nothing here constrains any other session.
#
#   1. THEY FILE ISSUES AND REPLY TO THEM. --commit goes on `issue new`, `issue reply` and
#      `issue done`, and on nothing else: settling one is the session's or the editor's.
#      `issue done` takes in the words a spelling batch calls good, which it checks.
#   2. ONE WRITE TARGET: the file of those words, scratch/issues/ROUND-BATCH.good.md.
#   3. A MODEL NAMES ITSELF, and names its round, so that what it filed is read over.
#   4. THE FIRST COMMAND IS `issue claim`, which fixes the book and the round. Whoever reads
#      pages a second time works in a copy with no issue in it, and may not look at the first
#      reading's issues or batches.
#
# What this hook CANNOT check: which pages are this agent's, or that an issue is right.

INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
. "$(dirname "$0")/tool-name.sh" || exit 2

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":%s}}\n' \
    "$(printf '%s' "$1" | jq -Rs .)"
  exit 0
}
block() { echo "Blocked: $1" >&2; exit 2; }

# Two lines: the book the batch was claimed in, and the round, by whoever is asking.
MINE="${TMPDIR:-/tmp}/plektron-issues-agent-$(printf '%s' "$INPUT" | jq -r '.agent_id // .session_id // "nobody"' | tr -cd 'A-Za-z0-9_-')"
# One sent with its batch claimed is told both by whoever claimed it (`agents batch`).
[ -s "$MINE" ] || [ -z "$PLEKTRON_CLAIMED_ROUND" ] \
  || printf '%s\n%s\n' "$PLEKTRON_CLAIMED_IN" "$PLEKTRON_CLAIMED_ROUND" > "$MINE"
BOOK=$(sed -n 1p "$MINE" 2>/dev/null)
ROUND=$(sed -n 2p "$MINE" 2>/dev/null)
book() { (cd "${CLAUDE_PROJECT_DIR:-.}" && realpath -m -- "$1") ; }

case "$TOOL" in
  Read|Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      */scratch/issues/"${ROUND:-?none}"-*.good.md|scratch/issues/"${ROUND:-?none}"-*.good.md)
        allow "issues agent on the words it calls good" ;;
      */scratch/issues/"${ROUND:-?none}"-*|scratch/issues/"${ROUND:-?none}"-*|*/scans/*.png|*/review/*/zoom/*.png)
        [ "$TOOL" = Read ] && allow "issues agent reading its batch or the scan" ;;
    esac
    [ "$TOOL" = Read ] && block "you read the files 'issue claim' named, the scans, and what 'reading zoom' cut. The text of any page is 'uv run harness text show PP-NNN --root …'."
    block "you write one file, and only for a spelling batch: the one 'issue claim' named under 'write'. What is wrong is filed with 'issue new'." ;;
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

is() { printf '%s' "$COMMAND" | grep -qE -- "$1"; }

is '^uv run harness (issue (claim|new|reply|done|list|show)|text (show|grep)|entity (list|show)|reading zoom|verbs show)( |$)' \
  || block "your Bash surface is exactly: uv run harness {issue claim|new|reply|done|list|show, text show|grep, entity list|show, reading zoom, verbs show}, one plain command. Settling an issue, and every other store, is not yours. If something you need is missing, say so in your report."
is '^uv run harness verbs ' && allow "issues agent reading a verb"
if is '^uv run harness issue (new|reply) '; then
  [ "$(printf '%s' "$COMMAND" | grep -oE -- '--by' | wc -l)" = 1 ] && is '--by[= ]model:[A-Za-z0-9._-]+( |$)' \
    || block "a model names itself, once: --by model:NAME. 'ed' is the editor's act."
fi

ROOTS=$(printf '%s' "$COMMAND" | grep -oE -- '--root[= ]+[^ ]+' | sed -E 's/^--root[= ]+//')
if [ "$(printf '%s\n' "$ROOTS" | grep -c .)" != 1 ] || printf '%s' "$ROOTS" | grep -q "[\"'\\\\]"; then
  block "name your book once in every command, --root ROOT, as your prompt spells it."
fi
HERE=$(book "$ROOTS")
if is '^uv run harness issue claim '; then
  # A second claim takes another agent's pages: one read pages-45 so, and never its own.
  [ -z "$PLEKTRON_CLAIMED_ROUND" ] || block "your batch is claimed: it is in your first message."
  R=$(printf '%s' "$COMMAND" | sed -nE 's/^uv run harness issue claim ([A-Za-z0-9_.-]+) .*/\1/p')
  [ -n "$R" ] || block "it is: uv run harness issue claim ROUND --root ROOT"
  [ -z "$ROUND" ] || { [ "$R" = "$ROUND" ] && [ "$HERE" = "$BOOK" ]; } \
    || block "you have a batch of round $ROUND already."
  printf '%s\n%s\n' "$HERE" "$R" > "$MINE"
  allow "issues agent taking its batch"
fi
[ -n "$ROUND" ] || block "take your batch first, with the 'issue claim' in your prompt."
[ "$HERE" = "$BOOK" ] || block "your batch is of the book at $BOOK, and what you read and file is there."

if is '^uv run harness issue new ' && ! is "--round[= ]$ROUND/[A-Za-z0-9-]+( |\$)"; then
  block "say which batch it was found in: --round $ROUND/BATCH, as 'issue claim' printed it."
fi
if is '^uv run harness issue done ' && ! is "^uv run harness issue done $ROUND/[A-Za-z0-9-]+( |\$)"; then
  block "only your own batch is yours to finish: $ROUND/BATCH."
fi
if is '--commit' && ! is '^uv run harness issue (new|reply|done) '; then
  block "--commit is yours on 'issue new', 'issue reply' and 'issue done' only."
fi
allow "issues agent running a verb from its closed surface"
