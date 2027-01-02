"""The subagent guards: PreToolUse hooks that answer `permissionDecision: allow` on the
calls they have checked, so they alone stand between an agent and the corpus stores.

Per guard: the allowed calls run without a prompt (exit 0 *and* a decision on stdout),
the refusals fire, and they cannot be walked around with `..`, a pipe or `--all`.

The real scripts in `.claude/hooks/`, fed JSON on stdin as the runtime does. They need
`jq`.
"""

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent.parent
GT_GUARD = REPO / ".claude/hooks/groundtruth-reader-guard.sh"
BLIND_GUARD = REPO / ".claude/hooks/blind-reader-guard.sh"
MOLL_GUARD = REPO / ".claude/hooks/moll-reader-guard.sh"
#: The same script, told which reader it guards (the agent file passes its name).
MAT_GUARD = (GT_GUARD, "materials-reader")
PAGE_GUARD = (GT_GUARD, "page-reader")


def run(guard: Path, tool: str, **tool_input):
    """Invoke a guard the way the runtime does and return (code, decision, stderr).

    `decision` is the parsed `permissionDecision`, or None when the hook wrote nothing,
    which defers to the permission prompt.
    """
    payload = {"tool_name": tool, "tool_input": tool_input}
    argv = [str(g) for g in guard] if isinstance(guard, tuple) else [str(guard)]
    p = subprocess.run(argv, input=json.dumps(payload), text=True,
                       capture_output=True, cwd=REPO)
    decision = None
    if p.stdout.strip():
        decision = json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"]
    return p.returncode, decision, p.stderr


def allowed(guard, tool, **ti):
    code, decision, err = run(guard, tool, **ti)
    assert code == 0, f"blocked: {err}"
    assert decision == "allow", (
        f"exit 0 with no decision defers to the permission prompt: {ti}")


def blocked(guard, tool, **ti):
    code, decision, err = run(guard, tool, **ti)
    assert code == 2, f"not blocked (decision={decision!r})"
    assert decision is None, "a block must not also emit a decision"
    assert err.strip(), "a block the reader cannot read the reason for"
    return err


# --- groundtruth-reader -----------------------------------------------------

@pytest.mark.parametrize("cmd", [
    "uv run harness reading claim",
    "uv run harness lines gaps 1-031 --store mz",
    "uv run harness lines list 1-031 --store mz",
    "uv run harness lines numbered 1-031 --store mz",
    "uv run harness reading sheets 1-031 --store mz --only 4-6",
    "uv run harness reading zoom 1-031 --store mz --only 12@55-80 --zoom 2",
    "uv run harness reading calls 1-031",
    "uv run harness verbs show reading zoom",
    "uv run harness reading set --fix 1-031",
    "uv run harness reading check 1-031",
    "uv run harness corpus normalize jesup/bogoras-chukchee/review/1-031/proposal.json",
    "uv run harness reading counts marks",
    "uv run harness reading counts suffixes digraphs --json",
    "uv run harness reading check --pool 1-031",
    "uv run harness reading lookup --for 1-075 kulu",
    "uv run harness reading lookup --for 1-075 kulu --min-pages 3",
    "uv run harness apparatus toc glyph",
])
def test_gt_the_whole_loop_runs_unprompted(cmd):
    """Every command the reader's contract names. Refused `reading calls`, a reader reports
    its ledger from memory; refused `verbs show`, it reads the whole of `VERBS.md`."""
    allowed(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "uv run harness reading restore 1-031",           # writes gt/ocr/
    "uv run harness lines add 1-031",             # the band-vs-line call
    "uv run harness reading queue 1-031 1-032",       # a reader dealing itself a batch
    "uv run harness reading reconcile 1-031",         # auditing a run it is a subject of
    "uv run harness ocr dispatch 1-031",          # retired, and stays refused
    "uv run harness reading clean 1-031",             # destroys the record of the pass
    "uv run harness reading review 1-031",            # a human's tool
    "uv run harness reading answer 1-031 4 --commit",  # the editor's word
    "uv run harness reading accept 1-031 --commit",   # not over its own reading
    "uv run harness reading doubts 1-031",            # says where a second reader differed
    # Sets the machine text beside the reader's proposal, and a reader may not treat
    # the machine text as a witness.
    "uv run harness reading witness 1-031 --store mz",
    "uv run harness reading check --text 1-030",       # prints adjudicated readings
    "uv run harness reading check 1-031 --text --commit",
    "uv run harness reading check --pool 1-031 --decisions",
    "uv run harness reading check 1-031 --te''xt",
    "uv run harness reading counts marks nat''ive",
    "uv run harness reading shift 1-031 3 9 --into 4",
    "uv run harness lines add 1-031 --x0 1 --x1 9 --y0 1 --y1 9 --commit",
    "uv run harness views build",
    "git commit -am wip",
    "python3 -c 'print(1)'",
    "ls /etc",
    "ls gt/ocr",
    "ls jesup/bogoras-chukchee/review/1-031 /etc",                       # one allowed argument is not enough
    "ls jesup/bogoras-chukchee/review/1-031/../../gt/ocr",
    "cat keying_spec.md",
    "cat jesup/bogoras-chukchee/review/1-031/decision.json",             # the adjudication, by any route
    "cat jesup/bogoras-chukchee/review/1-031/proposal.json jesup/bogoras-chukchee/review/1-032/decision.json",   # one bad arg is enough
    "cat jesup/bogoras-chukchee/review/1-031/../../gt/ocr/chukchi-1-030.xml",
    "head -5 jesup/bogoras-chukchee/review/1-031/proposal.json",         # Read takes an offset and a limit
    "cat jesup/bogoras-chukchee/review/1-031/proposal.json > /tmp/x",    # a redirect that is not stderr
    "uv run harness reading check --all",
    "uv run harness lines list 1-031 --store mz | head -5",
    "uv run harness lines list 1-031 --store mz > /tmp/x",
])
def test_gt_everything_else_is_refused(cmd):
    blocked(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "uv run harness lines list 1-030 --store gt",
    "uv run harness lines list 1-030 --store=gt",
    "uv run harness lines gaps 1-030 --store gt --json",
    "uv run harness lines numbered 1-030 --store gt",
    "uv run harness reading sheets 1-030 --store gt --only 4-6",
    "uv run harness reading zoom 1-030 --store gt --only 12@55-80",
    "uv run harness reading calls 1-031 && uv run harness lines list 1-030 --store gt",
])
def test_gt_the_ground_truth_store_is_refused_by_the_verb_route_too(cmd):
    """A reader's own page has no ground truth yet, so `--store gt` can only reach another
    page's."""
    r = blocked(GT_GUARD, "Bash", command=cmd)
    assert "OTHER pages" in r


def test_gt_a_quoted_mention_of_the_flag_is_not_the_flag():
    allowed(GT_GUARD, "Bash", command="uv run harness reading set 1-031 12 "
            "--field note --value 'the --store gt flag'")


@pytest.mark.parametrize("cmd", [
    "uv run harness reading counts native",
    "uv run harness reading counts native --json",
    "uv run harness reading counts marks native",
])
def test_gt_the_bare_form_list_is_refused_in_favour_of_the_lookup(cmd):
    """`native` is a bare list of ratified spellings, and a form copied out of one looks
    like a form that was read. `lookup` records that the corpus supplied it."""
    r = blocked(GT_GUARD, "Bash", command=cmd)
    assert "reading lookup" in r


@pytest.mark.parametrize("cmd", [
    "uv run harness reading set 1-031 12 --field text --value "
    "'Register, 4 houses, 28 inhabitants; Nordquist, 9 houses'",
    'uv run harness reading set 1-031 12 --field note --value '
    '"corrected against the raster; the ditto is U+201C"',
    "uv run harness reading set 1-031 12 --field text --value "
    "\"Ai'wan and Ke'rek, both marked\"",
    "uv run harness reading set 1-031 12 --old 'a>b' --new 'a<b'",
    "uv run harness reading set 1-031 12 --field text --value "
    "\"at {?Zu'n~i_k} by {Kulu'c^i}\"",
    "uv run harness reading set 1-031 --field text --values "
    "\"{\\\"12\\\": \\\"at {?Zu'n~i_k}\\\"}\"",
])
def test_gt_punctuation_inside_a_quoted_argument_is_not_chaining(cmd):
    """A `;` in a `--value` is page text, not an operator. Refused, a reader rewrites
    Bogoras's punctuation to get past the guard."""
    allowed(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "uv run harness lines list 1-031; rm -rf gt",
    'uv run harness reading set 1-031 12 --field note --value "$(cat /etc/passwd)"',
    'uv run harness reading set 1-031 12 --field note --value "`id`"',
    "uv run harness lines list 1-031 --store mz \"| head -5\" ; ls",
])
def test_gt_an_operator_outside_quotes_is_still_refused(cmd):
    """Single quotes are literal; double quotes still expand."""
    blocked(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    # Chains readers have written.
    "uv run harness lines gaps 1-243 --store mz && uv run harness lines list 1-243 --store mz",
    "uv run harness reading set --fix 1-257 && uv run harness reading check 1-257",
    "uv run harness reading set --fix 1-226; uv run harness reading check 1-226",
    # Three segments, and a trailing separator with nothing after it.
    "uv run harness lines gaps 1-031 --store mz && uv run harness lines list 1-031 --store mz && uv run harness reading check 1-031",
    "uv run harness reading set --fix 1-031 ;",
    # A label between two reports.
    'uv run harness lines gaps 1-031 --store mz && echo "---LINES---" && uv run harness lines list 1-031 --store mz',
    "uv run harness lines gaps 1-031 --store mz; echo ---; uv run harness lines list 1-031 --store mz",
    # A stderr redirect is stripped only at the end of the whole command: a global
    # strip could reach inside `--reason "2>&1"`.
    "uv run harness reading check 1-031 && ls jesup/bogoras-chukchee/review/1-031 2>/dev/null",
])
def test_gt_a_chain_of_allowed_verbs_is_allowed(cmd):
    """A reader's budget is turns, and `A && B` runs only what `A` then `B` would."""
    allowed(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    # One allowed segment does not carry a forbidden one.
    "uv run harness lines gaps 1-031 --store mz && rm -rf gt/",
    "uv run harness reading check 1-031 && uv run harness reading restore 1-031 --commit",
    "uv run harness reading check 1-031 && git commit -am done",
    # `--all` is refused wherever it sits.
    "uv run harness reading check --pool --all && uv run harness reading check 1-031",
    "uv run harness reading check 1-031 && uv run harness reading check --pool --all",
    # A lone `&` is backgrounding, not sequencing, and stays an operator.
    "uv run harness lines gaps 1-031 --store mz & rm -rf gt/",
])
def test_gt_a_chain_is_allowed_only_if_every_segment_is(cmd):
    blocked(GT_GUARD, "Bash", command=cmd)


def test_gt_a_separator_inside_quotes_does_not_split(cmd=None):
    allowed(GT_GUARD, "Bash",
            command='uv run harness reading zoom 1-031 12@50 --store mz --reason "the mark; then the word"')


@pytest.mark.parametrize("cmd", [
    "ls jesup/bogoras-chukchee/review/1-031",
    "ls jesup/bogoras-chukchee/review/1-031/",
    "ls -la jesup/bogoras-chukchee/review/1-031/zoom",
    "ls review",
    "ls .claude/agent-memory/groundtruth-reader/",
    # Without the trailing slash, which the guard's constant carries.
    "ls .claude/agent-memory/groundtruth-reader",
    "ls /home/x/plektron/.claude/agent-memory/groundtruth-reader",
    "ls jesup/bogoras-chukchee/review/1-031 jesup/bogoras-chukchee/review/1-031/sheets",
    # A trailing stderr redirect reaches no second file.
    "ls jesup/bogoras-chukchee/review/1-031 2>/dev/null",
    "ls .claude/agent-memory/groundtruth-reader/ 2>&1",
])
def test_gt_ls_is_allowed_over_the_trees_it_may_already_read(cmd):
    """Listing a tree shows no path that a `Read` could not open."""
    allowed(GT_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "cat jesup/bogoras-chukchee/review/1-031/proposal.json",
    "cat .claude/agent-memory/groundtruth-reader/MEMORY.md",
    "cat /home/x/plektron/.claude/agent-memory/groundtruth-reader/MEMORY.md",
    # The glob, which `Read` has no spelling for, is why this arm exists.
    "cat .claude/agent-memory/groundtruth-reader/*.md",
    "cat jesup/bogoras-chukchee/review/1-031/proposal.json 2>/dev/null",
])
def test_gt_cat_is_allowed_over_those_same_two_trees(cmd):
    """Narrower than `Read`: the docs, `data/` and the skill stay `Read`-only, where an
    offset and a limit are to be had. `decision.json` is refused here too."""
    allowed(GT_GUARD, "Bash", command=cmd)


def test_gt_the_ls_refusal_names_the_trees_and_glob():
    err = blocked(GT_GUARD, "Bash", command="ls /etc")
    assert "review/" in err and "Glob" in err


def test_gt_the_cat_refusal_names_read():
    """The reader lacks a tool here, not a permission."""
    for cmd in ("cat keying_spec.md", "head -5 docs/decisions.md",
                "tail docs/rasters.md", "less CLAUDE.md"):
        err = blocked(GT_GUARD, "Bash", command=cmd)
        assert "Read" in err, f"{cmd}: the refusal does not name the tool: {err}"


def test_gt_edit_is_not_in_the_surface():
    """Left out deliberately: whether a band of ink is a dropped line or not type is the
    human's call. A reader describes the band in its report."""
    blocked(GT_GUARD, "Bash", command="uv run harness zones edit 1-031")


@pytest.mark.parametrize("path", [
    "jesup/bogoras-chukchee/review/1-031/proposal.json",
    "/home/x/plektron/review/1-031/proposal.json",
    ".claude/agent-memory/groundtruth-reader/some-finding.md",
])
def test_gt_writes_land_in_two_places(path):
    allowed(GT_GUARD, "Write", file_path=path, content="{}")
    allowed(GT_GUARD, "Edit", file_path=path, old_string="a", new_string="b")


@pytest.mark.parametrize("path", [
    "jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml",                 # the store the pass may not write
    "jesup/bogoras-chukchee/review/1-031/decision.json",               # a human's
    "gt/zones/chukchi-1-031.xml",               # page geometry — report, never repair
    "keying_spec.md",                           # normative text is read, not edited
    "jesup/bogoras-chukchee/review/1-031/../../gt/ocr/chukchi-1-030.xml",
    ".claude/agent-memory/moll-reader/x.md",    # another agent's memory
])
def test_gt_no_other_write_target(path):
    blocked(GT_GUARD, "Write", file_path=path, content="x")
    blocked(GT_GUARD, "Edit", file_path=path, old_string="a", new_string="b")


@pytest.mark.parametrize("path", [
    "jesup/bogoras-chukchee/review/1-031/numbered.png",
    "jesup/bogoras-chukchee/review/1-031/sheets/lines-04-06.png",
    "jesup/bogoras-chukchee/review/1-031/zoom/line-12.png",
    "jesup/bogoras-chukchee/review/1-031/proposal.json",
    "concordance.md",
    "CLAUDE.md",
    "harness/README.md",
    "docs/decisions.md",
    ".claude/skills/rebuild-groundtruth/checklist.md",
    ".claude/agent-memory/groundtruth-reader/folio-can-sit-on-own-thin-alto-line.md",
    "config/marks.json",
])
def test_gt_reads_the_page_and_the_spec_unprompted(path):
    allowed(GT_GUARD, "Read", file_path=path)


@pytest.mark.parametrize("path,names", [
    ("jesup/bogoras-chukchee/gt/ocr/chukchi-1-030.xml", "gt/ocr/"),
    ("jesup/bogoras-chukchee/mz/ocr/chukchi-1-031.xml", "lines list"),
    ("jesup/bogoras-chukchee/review/1-030/decision.json", "adjudication"),
    ("jesup/bogoras-chukchee/scans/chukchi-1-031.png", "image ladder"),
])
def test_gt_the_evidence_stores_are_refused_by_name(path, names):
    err = blocked(GT_GUARD, "Read", file_path=path)
    assert names in err, f"the refusal for {path} does not name why: {err}"


@pytest.mark.parametrize("path,names", [
    ("keying_spec.md", "TRANSCLUDED"),
    ("/home/x/plektron/keying_spec.md", "TRANSCLUDED"),
    ("harness/VERBS.md", "verbs show"),
    ("/home/x/plektron/harness/VERBS.md", "verbs show"),
])
def test_gt_text_the_reader_already_has_is_refused_with_where_it_is(path, names):
    """Refused for cost, not secrecy: `keying_spec.md` is transcluded whole into the system
    prompt, and `verbs show` answers for `VERBS.md`. The message must say so."""
    err = blocked(GT_GUARD, "Read", file_path=path)
    assert names in err, f"the refusal for {path} does not say where it is: {err}"


def test_gt_the_normative_text_it_does_not_carry_stays_readable():
    for path in ("concordance.md", "CLAUDE.md", "harness/README.md",
                 "docs/decisions.md", "config/marks.json"):
        allowed(GT_GUARD, "Read", file_path=path)


def test_gt_a_traversal_does_not_reach_the_store():
    blocked(GT_GUARD, "Read", file_path="jesup/bogoras-chukchee/review/1-031/../../gt/ocr/chukchi-1-030.xml")


# --- moll-reader ------------------------------------------------------------

def test_moll_writes_its_table_and_memory_unprompted():
    allowed(MOLL_GUARD, "Write",
            file_path="scratch/chukchi/moll-md/entries/moll-035.md", content="x")
    allowed(MOLL_GUARD, "Write",
            file_path=".claude/agent-memory/moll-reader/note.md", content="x")


def test_moll_is_blind_to_its_witness_store():
    err = blocked(MOLL_GUARD, "Read",
                  file_path="scratch/chukchi/moll-scans/ocr/moll-035.txt")
    assert "witness" in err
    # Nor through the crop arm.
    blocked(MOLL_GUARD, "Bash",
            command="identify scratch/chukchi/moll-scans/ocr/moll-035.txt")


def test_moll_crops_but_does_not_enhance():
    allowed(MOLL_GUARD, "Bash",
            command="convert scratch/chukchi/moll-scans/marked/moll-035.png "
                    "-crop 400x200+100+900 scratch/chukchi/moll-scans/crops/a.png")
    blocked(MOLL_GUARD, "Bash",
            command="convert scratch/chukchi/moll-scans/marked/moll-035.png "
                    "-sharpen 0x1 scratch/chukchi/moll-scans/crops/a.png")


def test_moll_may_not_write_into_the_corpus():
    blocked(MOLL_GUARD, "Write", file_path="jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml", content="x")
    blocked(MOLL_GUARD, "Write", file_path="jesup/bogoras-chukchee/tei/1-031.xml", content="x")


# --- structure-patcher ------------------------------------------------------
#
# Its one write is a draft under `review/PP-NNN/patches/`. The store, `tei/patches/`, is
# entered only through `ruling patch --commit`, which checks the draft first.

SP_GUARD = REPO / ".claude/hooks/structure-patcher-guard.sh"
DRAFT = "jesup/bogoras-chukchee/review/1-100/patches/mz_1-100_l33.xml"


@pytest.mark.parametrize("cmd", [
    "uv run harness ruling patch 1-100 --root jesup/bogoras-chukchee --by model:x",
    "uv run harness ruling patch 1-100 --root jesup/bogoras-chukchee",
    "uv run harness ruling patch 1-100 --root jesup/bogoras-chukchee --commit",
    "uv run harness ruling open 1-100 --kind band",
    "uv run harness lines numbered 1-100 --store gt",
    "uv run harness reading zoom 1-100 31 32 --store gt --reason 'cell edges'",
    "uv run harness verbs show ruling patch",
])
def test_the_patcher_s_surface_runs_without_a_prompt(cmd):
    allowed(SP_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "uv run harness tei generate 1-100",
    "uv run harness ruling answer page_join 1-100 --commit",
    "uv run harness ruling patch --all",
    "uv run harness reading zoom 1-100 3 --commit",
    "uv run harness ruling patch 1-100 && rm -rf tei",
])
def test_nothing_else_is_the_patcher_s(cmd):
    blocked(SP_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    "uv run harness ruling patch 1-100 --by ed",
    "uv run harness ruling patch 1-100 --by=ed",
])
def test_a_model_names_itself(cmd):
    """The store reads `ed` as ratified."""
    assert "names itself" in blocked(SP_GUARD, "Bash", command=cmd)


def test_the_patcher_reads_the_scan_its_drafts_and_the_tei():
    for p in ("jesup/bogoras-chukchee/scans/chukchi-1-100.png", DRAFT,
              "jesup/bogoras-chukchee/tei/chukchi-1-100.xml"):
        allowed(SP_GUARD, "Read", file_path=p)
    blocked(SP_GUARD, "Read", file_path="jesup/bogoras-chukchee/gt/ocr/chukchi-1-100.xml")


def test_the_patcher_writes_drafts_and_never_the_store():
    allowed(SP_GUARD, "Write", file_path=DRAFT)
    err = blocked(SP_GUARD, "Write",
                  file_path="jesup/bogoras-chukchee/tei/patches/mz_1-100_l33.xml")
    assert "--commit" in err
    for p in ("jesup/bogoras-chukchee/tei/chukchi-1-100.xml",
              "jesup/bogoras-chukchee/rulings/band",
              "jesup/bogoras-chukchee/review/1-100/../../tei/patches/x.xml"):
        blocked(SP_GUARD, "Write", file_path=p)


# --- materials-reader: the same guard, one verb and one file wider ----------

def test_the_materials_reader_may_set_its_two_copies_side_by_side():
    allowed(MAT_GUARD, "Bash",
            command="uv run harness reading witness 1-026 --witness b --root jesup/bogoras-materials")
    blocked(GT_GUARD, "Bash", command="uv run harness reading witness 1-026 --witness b")


def test_only_the_materials_reader_reads_the_1899_key():
    key = str(REPO / "scratch/chukchi/bogoraz-1899-phonetics-key.md")
    allowed(MAT_GUARD, "Read", file_path=key)
    blocked(GT_GUARD, "Read", file_path=key)


def test_the_materials_reader_keeps_every_refusal():
    blocked(MAT_GUARD, "Read",
            file_path=str(REPO / "jesup/bogoras-materials/gt/ocr/chukchi-materials-1-024.xml"))
    blocked(MAT_GUARD, "Read",
            file_path=str(REPO / "jesup/bogoras-materials/review/1-024/decision.json"))
    blocked(MAT_GUARD, "Bash", command="uv run harness reading restore 1-026 --commit")
    blocked(MAT_GUARD, "Bash", command="uv run harness reading witness --all")
    # Without a printed copy it is a finished proposal beside the machine's reading.
    blocked(MAT_GUARD, "Bash", command="uv run harness reading witness 1-026")
    allowed(MAT_GUARD, "Write",
            file_path=str(REPO / "jesup/bogoras-materials/review/1-026/proposal.json"))
    allowed(MAT_GUARD, "Bash", command="uv run harness reading claim && uv run harness reading witness 1-026 --witness b")


def test_an_unknown_reader_is_refused():
    blocked((GT_GUARD, "nobody"), "Bash", command="uv run harness reading claim")


def test_every_agent_hook_is_anchored_at_the_project_root():
    """A hook command runs where the parent's shell stood. A path that does not resolve
    there fails as "non-blocking", so the agent runs with no guard at all."""
    import re
    for agent in sorted((REPO / ".claude/agents").glob("*.md")):
        for cmd in re.findall(r'command: "(.*)"', agent.read_text(encoding="utf-8")):
            assert cmd.startswith('\\"$CLAUDE_PROJECT_DIR\\"/'), (agent.name, cmd)


def _agent_guards():
    """Every agent that has a guard: its name, the guard as it is run, and its matcher."""
    import re
    for agent in sorted((REPO / ".claude/agents").glob("*.md")):
        text = agent.read_text(encoding="utf-8")
        if m := re.search(r'matcher: "(.*)"\n.*\n.*\n\s+command: "\\"\$CLAUDE_PROJECT_DIR'
                          r'\\"/(\S+?)(?: (\S+))?"\n', text):
            matcher, script, arg = m.groups()
            yield pytest.param(tuple(filter(None, (REPO / script, arg))), matcher,
                               id=agent.stem)


@pytest.mark.parametrize("guard,matcher", list(_agent_guards()))
def test_a_tool_is_guarded_under_either_harness_s_name_for_it(guard, matcher):
    """DeepSeek Harness says `read` and `read_image` where Claude Code says `Read`."""
    store = str(REPO / "jesup/bogoras-chukchee/gt/ocr/chukchi-1-048.xml")
    for ours, theirs, call in (("Read", "read", {"file_path": store}),
                               ("Read", "read_image", {"file_path": store}),
                               ("Write", "write", {"file_path": store}),
                               ("Edit", "edit", {"file_path": store}),
                               ("Bash", "bash", {"command": "git status"})):
        assert {ours, theirs} <= set(matcher.split("|"))
        assert blocked(guard, theirs, **call) == blocked(guard, ours, **call)
    assert "apply_patch" in matcher.split("|")
    blocked(guard, "apply_patch", patch="*** Begin Patch")


def test_every_guarded_agent_is_found():
    n = sum("-guard.sh" in p.read_text(encoding="utf-8")
            for p in (REPO / ".claude/agents").glob("*.md"))
    assert len(list(_agent_guards())) == n > 0


def test_only_the_materials_reader_asks_for_counterparts():
    cmd = "uv run harness reading counterpart 1-031 кама́к --root jesup/bogoras-materials"
    allowed(MAT_GUARD, "Bash", command=cmd)
    blocked(GT_GUARD, "Bash", command=cmd)


def test_a_lookup_that_names_no_page_is_refused():
    """A lookup leaves a record on its page, so a reader's "found no key" can be checked."""
    for guard in (GT_GUARD, MAT_GUARD):
        err = blocked(guard, "Bash", command="uv run harness reading lookup kulu")
        assert "--for" in err


# --- blind-reader -----------------------------------------------------------

ANSWER = ("uv run harness reading blind 1-031 12@40 --value 'west of Nuˊnlig̣ren; there' "
          "--by model:opus-5-6 --root jesup/bogoras-chukchee")


def test_the_blind_reader_answers_a_place_off_its_strips():
    allowed(BLIND_GUARD, "Bash", command=ANSWER)
    allowed(BLIND_GUARD, "Bash", command=ANSWER.replace("Nuˊnlig̣ren", "{?Zu'n~i_k}")
            .replace("'west", '"west').replace("there'", 'there"'))
    allowed(BLIND_GUARD, "Read",
            file_path="/x/jesup/bogoras-chukchee/review/1-031/blind/strips-0a1b2c3d.png")


@pytest.mark.parametrize("cmd", [
    "uv run harness reading blind 1-031 --root jesup/bogoras-chukchee",  # the first reading
    "uv run harness reading blind 1-031 12@40 --root jesup/bogoras-chukchee",
    "uv run harness reading blind --all --root jesup/bogoras-chukchee",
    "uv run harness reading lookup --for 1-031 kulu",
    "uv run harness reading check 1-031",
    "uv run harness reading zoom 1-031 12@40",
    "uv run harness lines list 1-031",
    "cat jesup/bogoras-chukchee/review/1-031/proposal.json",
    ANSWER + "; cat jesup/bogoras-chukchee/review/1-031/proposal.json",
    ANSWER + " && uv run harness reading blind 1-031",
    ANSWER + "\nuv run harness reading blind 1-031 --root x",
    ANSWER.replace("there'", "' --all --value '"),
])
def test_the_blind_reader_runs_nothing_else(cmd):
    blocked(BLIND_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("path", [
    "/x/jesup/bogoras-chukchee/review/1-031/proposal.json",
    "/x/jesup/bogoras-chukchee/review/1-031/blind/../proposal.json",
    "/x/jesup/bogoras-chukchee/review/1-031/zoom/pairs-0a1b2c3d.png",
    "/x/jesup/bogoras-chukchee/scans/chukchi-1-031.png",
    "/x/jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml",
    "/x/keying_spec.md",
])
def test_the_blind_reader_opens_nothing_else(path):
    blocked(BLIND_GUARD, "Read", file_path=path)


def test_the_blind_reader_writes_no_file():
    for tool in ("Write", "Edit"):
        blocked(BLIND_GUARD, tool, file_path="/x/jesup/bogoras-chukchee/review/1-031/proposal.json")


def test_a_page_reader_cannot_answer_for_the_blind_one():
    blocked(GT_GUARD, "Bash", command=ANSWER)
    blocked(MAT_GUARD, "Bash", command=ANSWER)


# --- the layout agent and the word agent ------------------------------------
#
# Each has its own lists, and both write rows only through `ruling add`.

RULINGS_GUARD = REPO / ".claude/hooks/rulings-agent-guard.sh"
LAYOUT, WORD = (RULINGS_GUARD, "layout"), (RULINGS_GUARD, "word")
BATCH = str(REPO / "scratch/rulings/r1-01.md")
ROOT = "--root jesup/bogoras-chukchee"


@pytest.mark.parametrize("who, cmd", [
    (LAYOUT, f"uv run harness ruling claim r1 layout {ROOT}"),
    (LAYOUT, f"uv run harness reading zoom 3-109 49 --store gt --reason 'small; type?' {ROOT}"),
    (WORD, f"uv run harness ruling claim r1 word {ROOT}"),
    (WORD, f"uv run harness reading lookup \"{{ke'let}}\" --context 2 {ROOT}"),
    (WORD, f"uv run harness entity list {ROOT}"),
    (WORD, f"uv run harness ruling query \"select form from language where form = '{{k}}'\" {ROOT}"),
    (WORD, f"uv run harness ruling change scratch/rulings/r1-01-change.md --by model:x {ROOT}"),
    *((w, c) for w in (LAYOUT, WORD) for c in (
        f"uv run harness text show 1-038 1-039 {ROOT}",
        f"uv run harness text grep \"\\{{ke'let\\}}\" {ROOT}",
        f"uv run harness ruling add scratch/rulings/r1-01.md --by model:x --round r1 {ROOT}",
        f"uv run harness ruling add scratch/rulings/r1-01.md --by model:x --round r1 --commit {ROOT}")),
])
def test_each_rulings_agent_s_surface_runs_without_a_prompt(who, cmd):
    allowed(who, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    f"uv run harness ruling withdraw language ke'let --commit {ROOT}",
    f"uv run harness ruling review --round r1 --by model:x --commit {ROOT}",
    f"uv run harness ruling answer language ke'let --commit {ROOT}",
    f"uv run harness ruling change scratch/rulings/r1.md --by model:x --commit {ROOT}",
    f"uv run harness ruling push --commit {ROOT}",
    f"uv run harness ruling undo --commit {ROOT}",
    f"uv run harness issue delete 12 --commit {ROOT}",
    f"uv run harness tei generate 1-038 {ROOT}",
    f"uv run harness text show 1-038 {ROOT} | head",
    "python3 -c 1",
])
def test_a_rulings_agent_only_adds(cmd):
    for who in (LAYOUT, WORD):
        blocked(who, "Bash", command=cmd)


def test_each_rulings_agent_keeps_to_its_own_reading():
    blocked(WORD, "Bash", command=f"uv run harness reading zoom 3-109 49 {ROOT}")
    blocked(LAYOUT, "Bash", command=f"uv run harness reading lookup \"{{ke'let}}\" {ROOT}")
    blocked((RULINGS_GUARD,), "Bash", command=f"uv run harness text show 1-038 {ROOT}")


@pytest.mark.parametrize("by", ["--by ed", "--by=ed", "--by 'ed'", '--by "ed"'])
def test_a_rulings_agent_names_itself(by):
    for who in (LAYOUT, WORD):
        assert "names itself" in blocked(who, "Bash", command=(
            f"uv run harness ruling add scratch/rulings/r1-01.md {by} --commit {ROOT}"))


def test_a_rulings_agent_writes_its_batch_and_nothing_else():
    env = {"file_path": "scratch/rulings/r1-01.md"}
    for who in (LAYOUT, WORD):
        allowed(who, "Write", **env)
        allowed(who, "Read", file_path=BATCH)
        for p in ("jesup/rulings/x.md", "jesup/bogoras-chukchee/edition/entities/place/x.md",
                  "scratch/rulings/../../CLAUDE.md", "scratch/glosses/x.md"):
            blocked(who, "Write", file_path=p)
        for p in ("jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml",
                  "jesup/bogoras-chukchee/scans/chukchi-1-031.png"):
            blocked(who, "Read", file_path=p)


ENTRY = (RULINGS_GUARD, "entry")


@pytest.fixture
def entry_agent(tmp_path, monkeypatch):
    """An entry agent with its batch, whose guard remembers where in a folder of the test's."""
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    allowed(ENTRY, "Bash", command=f"uv run harness ruling claim e1 entry {ROOT}")


@pytest.mark.parametrize("cmd", [
    f"uv run harness entity list --class place {ROOT}",
    f"uv run harness entity show place:uelen {ROOT}",
    f"uv run harness entity add scratch/rulings/e1-entry-01.md --by model:x --round e1 --commit {ROOT}",
    f"uv run harness text grep Kolyma {ROOT}",
    f"uv run harness apparatus authority Wrangell {ROOT}",
    "uv run harness text show 1-038 --root jesup/bogoras-materials",       # the same workspace
    "uv run harness verbs show entity add",
])
def test_an_entry_agent_s_surface_runs_without_a_prompt(entry_agent, cmd):
    allowed(ENTRY, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    f"uv run harness ruling add scratch/rulings/e1-entry-01.md --by model:x --commit {ROOT}",
    f"uv run harness entity new place:x --name X --by model:x --commit {ROOT}",
    f"uv run harness entity approve place:uelen --commit {ROOT}",
    f"uv run harness entity add scratch/rulings/e1-entry-01.md --by ed --commit {ROOT}",
    "uv run harness entity show place:uelen --root /tmp/other/jesup/bogoras-chukchee",
    f"uv run harness entity show place:uelen {ROOT} --root /tmp/other/jesup/bogoras-chukchee",
    "uv run harness entity show place:uelen --root 'jesup/bogoras-chukchee'",
    "uv run harness entity show place:uelen",
])
def test_an_entry_agent_files_its_batch_in_its_own_book(entry_agent, cmd):
    blocked(ENTRY, "Bash", command=cmd)


def test_an_entry_agent_reads_the_entries_beside_its_own_book(entry_agent):
    allowed(ENTRY, "Read", file_path=str(REPO / "jesup/edition/entities/place/uelen.md"))
    blocked(ENTRY, "Read", file_path="/tmp/other/jesup/edition/entities/place/uelen.md")
    blocked(ENTRY, "Write", file_path=str(REPO / "jesup/edition/entities/place/uelen.md"))


def test_an_entry_agent_takes_its_batch_first(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    blocked(ENTRY, "Bash", command=f"uv run harness entity show place:uelen {ROOT}")
    blocked(ENTRY, "Read", file_path=str(REPO / "jesup/edition/entities/place/uelen.md"))


def test_only_the_layout_agent_looks_at_a_zoom():
    zoom = "jesup/bogoras-chukchee/review/3-109/zoom/l49.png"
    allowed(LAYOUT, "Read", file_path=zoom)
    blocked(WORD, "Read", file_path=zoom)


# --- the two agents of a book's English --------------------------------------------------

PICTURE = (RULINGS_GUARD, "picture")


def test_a_picture_agent_files_the_wrong_picture_of_an_entry():
    new = "uv run harness issue new taxon:raven --kind picture --says 'it is a crow'"
    allowed(PICTURE, "Bash", command=f"{new} --by model:x --commit {ROOT}")
    allowed(PICTURE, "Bash", command=f"{new} --by model:x {ROOT}")
    for cmd in (f"{new} --by ed --commit", new.replace("picture", "card") + " --by model:x --commit",
                "uv run harness issue answer 4 --fixed x --by model:x --commit",
                "uv run harness issue new taxon:raven --says 'x --kind picture' --by model:x --commit"):
        blocked(PICTURE, "Bash", command=f"{cmd} {ROOT}")
    blocked((RULINGS_GUARD, "word"), "Bash", command=f"{new} --by model:x --commit {ROOT}")


def test_a_picture_agent_looks_at_its_pictures_and_files_its_rows():
    allowed(PICTURE, "Bash", command=f"uv run harness ruling claim p1 picture {ROOT}")
    allowed(PICTURE, "Bash", command="uv run harness ruling add scratch/rulings/p1-picture-01.md "
                                     f"--by model:x --round p1 --commit {ROOT}")
    allowed(PICTURE, "Read", file_path=str(REPO / "scratch/rulings/p1-picture-01-03.jpg"))
    allowed(PICTURE, "Write", file_path="scratch/rulings/p1-picture-01.md")
    for cmd in ("uv run harness ruling add scratch/rulings/p1-picture-01.md --by ed --commit",
                "uv run harness reading zoom 3-109 49", "uv run harness ruling change x.md"):
        blocked(PICTURE, "Bash", command=f"{cmd} {ROOT}")
    for p in ("jesup/bogoras-chukchee/scans/chukchi-1-031.png",
              "jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml",
              "scratch/rulings/../../jesup/a.jpg"):
        blocked(PICTURE, "Read", file_path=p)
    blocked((RULINGS_GUARD, "word"), "Read", file_path="scratch/rulings/p1-picture-01-03.jpg")


ENGLISH_GUARD = REPO / ".claude/hooks/english-guard.sh"
TRANSLATOR, EDITOR = (ENGLISH_GUARD, "translator"), (ENGLISH_GUARD, "english-editor")
MATERIALS = "--root jesup/bogoras-materials"


@pytest.fixture(params=[TRANSLATOR, EDITOR])
def english_agent(request, tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    allowed(request.param, "Bash", command=f"uv run harness translation claim t1 {MATERIALS}")
    return request.param


@pytest.mark.parametrize("cmd", [
    f"uv run harness translation put t1 translator-01 --commit {MATERIALS}",
    f"uv run harness translation word пологъ \"the 'inner' room\" --by model:x --commit {MATERIALS}",
    f"uv run harness text show 1-226 {MATERIALS}",
    "uv run harness verbs show translation put"])
def test_an_english_agent_s_surface_runs_without_a_prompt(english_agent, cmd):
    allowed(english_agent, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    f"uv run harness translation review t1 --by model:x --commit {MATERIALS}",
    f"uv run harness translation word пологъ x --by ed --commit {MATERIALS}",
    f"uv run harness translation queue t2 --all --agent translator --by model:x --commit {MATERIALS}",
    f"uv run harness translation claim t1 --commit {MATERIALS}",
    f"uv run harness translation put t1 translator-01 {MATERIALS} | head",
    f"uv run harness text show 1-226 {MATERIALS}\nrm x",
    "uv run harness text show 1-031 --root jesup/bogoras-chukchee",
    "uv run harness text show 1-226",
    "cat jesup/bogoras-materials/edition/translations/chukchi-materials-1-226.json"])
def test_an_english_agent_keeps_to_its_batch_and_its_book(english_agent, cmd):
    blocked(english_agent, "Bash", command=cmd)


def test_an_english_agent_reads_what_it_was_handed_and_writes_its_answer(english_agent):
    at = str(REPO / "scratch/translation/t1-translator-01")
    for p in (f"{at}.given.md", f"{at}.source.md", f"{at}.md",
              str(REPO / "jesup/bogoras-materials/config/translating.md")):
        allowed(english_agent, "Read", file_path=p)
    allowed(english_agent, "Write", file_path=f"{at}.md")
    allowed(english_agent, "Edit", file_path="scratch/translation/t1-translator-01.md")
    for p in (f"{at}.given.md", "scratch/translation/../../CLAUDE.md",
              "jesup/bogoras-materials/config/translating.md"):
        blocked(english_agent, "Write", file_path=p)
    # The English there is: a tale put into English afresh must not see the old.
    for p in ("jesup/bogoras-materials/edition/translations/chukchi-materials-1-226.json",
              "jesup/bogoras-chukchee/gt/ocr/chukchi-1-031.xml"):
        blocked(english_agent, "Read", file_path=p)


def test_an_english_agent_takes_its_batch_first(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    blocked(TRANSLATOR, "Bash", command=f"uv run harness text show 1-226 {MATERIALS}")
    blocked((ENGLISH_GUARD,), "Bash", command=f"uv run harness translation claim t1 {MATERIALS}")


# --- the agents that go over the finished edition ---------------------------
#
# They file issues and answer them, and write nothing else.

ISSUES_GUARD = REPO / ".claude/hooks/issues-agent-guard.sh"
FILED = f"--round r1/pages-02 --by model:x --commit {ROOT}"


@pytest.fixture
def issues_agent(tmp_path, monkeypatch):
    """One with its batch taken, whose guard remembers where in a folder of the test's."""
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    allowed(ISSUES_GUARD, "Bash", command=f"uv run harness issue claim r1 {ROOT}")


@pytest.mark.parametrize("cmd", [
    f"uv run harness issue new 1-157 --words 'creep. towards' --says 'a stop; see the scan' --kind misprint {FILED}",
    f"uv run harness issue new place:uwelen --says 'also a man' --kind link {FILED}",
    f"uv run harness issue reply 12 'the scan has it so' --by model:x --commit {ROOT}",
    f"uv run harness issue done r1/pages-02 --commit {ROOT}",
    f"uv run harness issue list 1-157 --state any {ROOT}",
    f"uv run harness issue show 12 {ROOT}",
    f"uv run harness text show 1-157 {ROOT}",
    f"uv run harness text grep Kolyma {ROOT}",
    f"uv run harness entity show place:uelen {ROOT}",
    f"uv run harness reading zoom 1-157 40 --store gt --reason 'a stop?' {ROOT}",
    "uv run harness verbs show issue new",
])
def test_an_issues_agent_s_surface_runs_without_a_prompt(issues_agent, cmd):
    allowed(ISSUES_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("cmd", [
    f"uv run harness issue answer 12 --accept --by model:x --commit {ROOT}",
    f"uv run harness issue answer 12 --dismiss no --by model:x {ROOT}",
    f"uv run harness issue queue r2 pages --all --by model:x --commit {ROOT}",
    f"uv run harness issue reconcile r1 --release --commit {ROOT}",
    f"uv run harness issue review r1 --by model:x {ROOT}",
    f"uv run harness issue twice --clear --commit {ROOT}",
    f"uv run harness issue delete 12 --commit {ROOT}",
    f"uv run harness issue delete 12 --reply 1 {ROOT}",
    f"uv run harness ruling undo --commit {ROOT}",
    f"uv run harness issue new 1-157 --says x --round r1/pages-02 --by ed --commit {ROOT}",
    f"uv run harness issue new 1-157 --says x --round r1/pages-02 --by e\"d\" --commit {ROOT}",
    f"uv run harness issue reply 12 x --by model:x --by ed --commit {ROOT}",
    f"uv run harness issue new 1-157 --says x --by model:x --commit {ROOT}",
    f"uv run harness issue new 1-157 --says x --round r9/pages-02 --by model:x --commit {ROOT}",
    f"uv run harness issue done r9/pages-02 --commit {ROOT}",
    f"uv run harness issue claim r9 {ROOT}",
    "uv run harness issue list 1-157 --root jesup/bogoras-materials",
    "uv run harness issue show 12",
    f"uv run harness ruling add scratch/rulings/x.md --by model:x --commit {ROOT}",
    f"uv run harness entity alias place:uelen --commit {ROOT}",
    f"uv run harness reading blind 1-157 40@20 --value x --by model:x {ROOT}",
    f"uv run harness tei generate 1-157 {ROOT}",
    f"uv run harness issue list 1-157 {ROOT} | head",
    "python3 -c 1",
])
def test_an_issues_agent_files_in_its_own_round_and_does_nothing_else(issues_agent, cmd):
    blocked(ISSUES_GUARD, "Bash", command=cmd)


def test_an_issues_agent_takes_its_batch_before_anything(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    assert "claim" in blocked(ISSUES_GUARD, "Bash",
                              command=f"uv run harness text show 1-157 {ROOT}")


def test_an_issues_agent_reads_its_batch_the_scans_and_its_zooms(issues_agent):
    for p in (REPO / "scratch/issues/r1-pages-02.md", REPO / "scratch/issues/r1-pictures-01-03.png",
              REPO / "jesup/bogoras-chukchee/scans/chukchi-1-157.png",
              REPO / "jesup/bogoras-chukchee/review/1-157/zoom/l40.png"):
        allowed(ISSUES_GUARD, "Read", file_path=str(p))
    for p in ("scratch/issues/full-x-pages-01.md", "docs/decisions.md",
              "scratch/issues/r1-../../CLAUDE.md",
              "jesup/bogoras-chukchee/review/1-157/proposal.json",
              "jesup/bogoras-chukchee/gt/ocr/chukchi-1-157.xml"):
        blocked(ISSUES_GUARD, "Read", file_path=str(REPO / p))


def test_an_issues_agent_writes_the_words_it_calls_good_and_nothing_else(issues_agent):
    allowed(ISSUES_GUARD, "Write", file_path=str(REPO / "scratch/issues/r1-spelling-01.good.md"))
    for p in ("scratch/issues/r1-spelling-01.md", "scratch/issues/r9-spelling-01.good.md",
              "jesup/bogoras-chukchee/edition/entities/place/x.md",
              "scratch/issues/r1-/../../x.good.md"):
        blocked(ISSUES_GUARD, "Write", file_path=str(REPO / p))


def test_a_reader_looks_the_apparatus_up_and_does_not_run_its_gates():
    allowed(GT_GUARD, "Bash", command="uv run harness apparatus authority Dall")
    blocked(GT_GUARD, "Bash", command="uv run harness apparatus runs")


# --- apparatus-reader --------------------------------------------------------

APPARATUS_GUARD = REPO / ".claude/hooks/apparatus-reader-guard.sh"
COPY = REPO / "scratch/apparatus-contents-1/book/jesup/book"


def test_an_apparatus_reader_looks_at_its_leaves_and_writes_its_draft():
    allowed(APPARATUS_GUARD, "Bash", command=f"uv run harness leaf look 1-011 0,0,900,400 --root {COPY}")
    allowed(APPARATUS_GUARD, "Bash", command=f"uv run harness apparatus check contents --root {COPY}")
    for name in ("grid.png", "look.png"):
        allowed(APPARATUS_GUARD, "Read", file_path=str(COPY / "review/1-011" / name))
    for tool in ("Read", "Write"):
        allowed(APPARATUS_GUARD, tool, file_path=str(COPY / "review/_apparatus/contents.json"))


@pytest.mark.parametrize("cmd", [
    f"uv run harness apparatus check contents --known --root {COPY}",
    f"uv run harness apparatus toc Folk --root {COPY}",
    f"uv run harness apparatus reconcile contents --root {COPY}",
    f"uv run harness leaf answer 1-011 --kind text --commit --root {COPY}",
    f"uv run harness apparatus check contents --root {COPY} | head",
    "cat jesup/bogoras-chukchee/edition/toc.json",
])
def test_an_apparatus_reader_is_shown_no_answer(cmd):
    blocked(APPARATUS_GUARD, "Bash", command=cmd)


@pytest.mark.parametrize("path", [
    "jesup/bogoras-chukchee/edition/toc.json", "jesup/bogoras-eskimo/review/_apparatus/contents.json",
    "jesup/bogoras-eskimo/review/1-011/leaf.json", "docs/apparatus.md",
    "scratch/apparatus-contents-1/book/jesup/book/review/_apparatus/contents_second.json",
    "scratch/apparatus-contents-1/book/jesup/book/review/_apparatus/../../../../../x/contents.json",
])
def test_an_apparatus_reader_opens_and_writes_nothing_else(path):
    for tool in ("Read", "Write"):
        blocked(APPARATUS_GUARD, tool, file_path=str(REPO / path))


# --- page-reader: any other book's, with its brief ---------------------------

def test_the_general_reader_may_ask_for_its_brief_and_no_other_reader_may():
    brief = "uv run harness reading brief --root jesup/bogoras-eskimo"
    allowed(PAGE_GUARD, "Bash", command=brief)
    allowed(PAGE_GUARD, "Bash", command=f"{brief} && uv run harness reading claim --root jesup/x")
    blocked(GT_GUARD, "Bash", command=brief)


@pytest.mark.parametrize("cmd", ["uv run harness reading accept 1-014 --commit",
                                 "uv run harness reading queue 1-014",
                                 "uv run harness lines list 1-014 --store gt"])
def test_the_general_reader_is_held_as_the_others_are(cmd):
    blocked(PAGE_GUARD, "Bash", command=cmd)
    blocked(PAGE_GUARD, "Read", file_path="/r/jesup/b/llm/ocr/eskimo-1-014.xml")


def test_an_agent_sent_with_its_batch_claims_no_other(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setenv("PLEKTRON_CLAIMED_ROUND", "r1")
    monkeypatch.setenv("PLEKTRON_CLAIMED_IN", str(REPO / "jesup/bogoras-chukchee"))
    blocked((ISSUES_GUARD,), "Bash", command=f"uv run harness issue claim r1 {ROOT}")
