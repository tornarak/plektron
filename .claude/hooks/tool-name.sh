# Sourced by every guard, right after it reads $TOOL. One name for a tool, whichever
# harness calls it: Claude Code says `Read`, DeepSeek Harness `read` and `read_image`, and
# a guard that knew only the first let the others through to `gt/ocr/` unasked.
#
# A tool not named here is refused. The guards decide by name, so one they cannot name is
# one they have not checked; `apply_patch` is such a one, its paths being inside the patch.
case "${TOOL,,}" in
  read|read_image) TOOL=Read ;;
  write) TOOL=Write ;;
  edit) TOOL=Edit ;;
  bash) TOOL=Bash ;;
  *) echo "Blocked: this guard knows no tool '$TOOL'. Yours are Bash, Read, Write and Edit." >&2
     exit 2 ;;
esac
