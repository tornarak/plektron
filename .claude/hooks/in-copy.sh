#!/bin/bash
# An agent sent to work in a copy of the book, and its own guard after this one:
#
#   in-copy.sh GUARD [ARG…]
#
# The copy links to the live book for what does not concern the page, so a path printed resolved
# leads there, where the answer may be (17 of 30 reviewers followed one). Nothing of the repository outside the
# copy may be named, and nothing by `../`.
INPUT=$(cat)
COPY=$CLAUDE_PROJECT_DIR
LIVE=${COPY%%/scratch/*}
SAID=$(printf '%s' "$INPUT" | jq -r '.tool_input | tostring')
if [ "$LIVE" != "$COPY" ] && { [[ ${SAID//"$COPY"/} == *"$LIVE/"* ]] || [[ $SAID == *../* ]]; }; then
  echo "Blocked: that is outside your copy of the book. Name files from where you stand: jesup/BOOK/review/PP-NNN/…" >&2
  exit 2
fi
printf '%s' "$INPUT" | "$@"
