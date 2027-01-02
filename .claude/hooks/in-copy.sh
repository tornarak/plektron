#!/bin/bash
# An agent sent to work in a copy of the book, and its own guard after this one:
#
#   in-copy.sh GUARD [ARG…]
#
# The copy links to the live book for what does not concern the page, so a path printed resolved
# leads there, where the answer may be (17 of 30 reviewers followed one). Nothing of the repository outside the
# copy may be named, its top folder included, and nothing by `../`. What a call says of itself is no
# path it asks for: an agent quoting an error was refused for the path in it.
INPUT=$(cat)
COPY=$CLAUDE_PROJECT_DIR
LIVE=${COPY%%/scratch/*}
SAID=$(printf '%s' "$INPUT" | jq -r '.tool_input | if type == "object" then del(.justification, .description) else . end | tostring')
# The live folder itself, or anything in it, and no folder beside it of a longer name.
AT="$(printf '%s' "$LIVE" | sed 's/[][\.*^$+?(){}|]/\\&/g')([^A-Za-z0-9._-]|\$)"
if [ "$LIVE" != "$COPY" ] && { [[ ${SAID//"$COPY"/} =~ $AT ]] || [[ $SAID == *../* ]]; }; then
  echo "Blocked: that is outside your copy of the book. Name files, and ROOT, as your first message gives them, and no other folder to work in." >&2
  exit 2
fi
printf '%s' "$INPUT" | "$@"
