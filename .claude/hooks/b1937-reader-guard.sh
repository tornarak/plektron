#!/bin/bash
# PreToolUse guard for the b1937-reader subagent (Bogoraz 1937, pilot).
# Frontmatter hook: it constrains that agent and nothing else.
#
#   1. BLIND TO THE TEXT LAYER. The PDF's own text layer is the witness each
#      keyed page is diffed against; it lives in the PDF and in whatever the
#      coordinator dumps from it, and neither is inside a readable tree. The
#      readable world is an allowlist, so a new dump anywhere stays shut.
#   2. WRITES LAND IN THE ENTRY STORE or the agent's own memory.
#   3. THE BASH SURFACE IS ONE VERB: b1937.py zoom. It crops from the raster
#      and magnifies by pixel replication with a cap, so there is no reason
#      for identify/convert, and no enhancement route to refuse.
#
# Allowlisted calls are decided here (permissionDecision=allow) so a batch
# does not prompt the human per crop; everything else exits 2 with the
# replacement named.

INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty')
. "$(dirname "$0")/tool-name.sh" || exit 2

ENTRIES='scratch/chukchi/b1937-md/entries/'
MEMORY='.claude/agent-memory/b1937-reader/'

readable() {
  case "$1" in *..*) return 1 ;; esac
  case "$1" in
    *scratch/chukchi/b1937-scans/*.png) return 0 ;;
    *"$ENTRIES"*|*"$MEMORY"*) return 0 ;;
  esac
  return 1
}

allow() {
  printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","permissionDecisionReason":%s}}\n' \
    "$(printf '%s' "$1" | jq -Rs .)"
  exit 0
}

case "$TOOL" in
  Read)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    readable "$P" && allow "b1937-reader reading its raster, zooms, table or memory"
    echo "Blocked: you read the page rasters and zooms under scratch/chukchi/b1937-scans/, your table under $ENTRIES, and your memory under $MEMORY (start at $MEMORY/MEMORY.md). Nothing else is evidence about your page; the PDF's text layer is the witness you are diffed against. If you need something outside this, say so in your report." >&2
    exit 2 ;;
  Write|Edit)
    P=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty')
    case "$P" in
      *..*) ;;
      *"$ENTRIES"*|*"$MEMORY"*) allow "b1937-reader writing its table or memory" ;;
    esac
    echo "Blocked: you write your page's table under $ENTRIES and notes under $MEMORY, nowhere else. Nothing this pass produces enters gt/, tei/ or any corpus store." >&2
    exit 2 ;;
esac

COMMAND=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
[ -z "$COMMAND" ] && exit 0

case "$COMMAND" in
  *';'*|*'&&'*|*'||'*|*'|'*|*'`'*|*'$('*|*'>'*|*'<'*|*'for '*|*'{'*|*'..'*)
    echo "Blocked: one plain command per call — no pipes, chaining, substitution, redirection or loops." >&2
    exit 2 ;;
esac

# The script by its repo-relative path, or by its absolute path in this
# project: a reader inherits the coordinator's cwd, and from anywhere but the
# repo root the relative path does not resolve (batch 14 lost every zoom).
ZOOM_ARGS=' zoom b1937-[0-9]{3} [LR] [0-9]+ [0-9]+( --scale [1-4])?$'
SCRIPT_ABS=$(printf '%s' "$CLAUDE_PROJECT_DIR/scratch/chukchi/b1937.py" | sed 's/[.[\*^$/]/\\&/g')
if printf '%s' "$COMMAND" | grep -qE "^uv run python (scratch/chukchi/b1937\\.py|$SCRIPT_ABS)$ZOOM_ARGS"; then
  allow "b1937.py zoom on a page raster"
fi

echo "Blocked. Your Bash surface is exactly: uv run python $CLAUDE_PROJECT_DIR/scratch/chukchi/b1937.py zoom b1937-NNN L|R Y0 Y1 [--scale 1-4] (the relative scratch/chukchi/b1937.py works from the repo root). Read answers what is in a file and zoom prints the path it wrote; there is no ls, cat, grep, convert or python here. If something you need is missing, say so in your report." >&2
exit 2
