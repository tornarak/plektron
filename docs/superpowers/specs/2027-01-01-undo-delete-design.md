# Undo and delete, for what the editor saves

Agreed with the editor, 2027-01-01.

## Why

Every save in the reading view is at once a commit in the rulings database, and `ruling push`
publishes the history with it. A stray note could only be taken out by resetting the database by
hand. An issue and a reply have no delete at all.

**Goals**: take back the last save, and remove any issue or reply, from the reading view and the
command line, without touching anything else.
**Not goals**: undo of entries, annotations and translations, which are files in git (a second
round); a redo; erasing what has been pushed; a change to `ruling withdraw`.
**It would fail** if an undo took back something other than what it showed, if it took an agent's
work with the editor's, or if it left the built pages saying what the database no longer does.

## Approaches

| | for | against |
|---|---|---|
| **undo drops the newest save; delete is an ordinary new save** (chosen) | simple; rewrites nothing under other work | text deleted later than it was filed stays in the history, and is pushed |
| delete rewrites the unpushed history | nothing stray is published | replays every later save; slow, and can fail half way |
| a bin: deleted things are hidden | always reversible | the text is still published, and every reader of the tables must know to skip it |

## Undo

- It takes back the newest save in the workspace's database, and says which book it was in: the
  books share one history.
- It shows what will go (the rows, in words, and the pages to be built again) before it does it.
  The yes names the commit that was shown; if another save has come since, it is refused and
  shown anew.
- **Not pushed**: the commit is dropped, so it is in no history that can be pushed. Dolt may keep
  the bytes on this machine until it cleans up.
- **Pushed**: a new save puts the rows back as they were and names the commit it undoes. The
  screen says that the old text stays public.
- Pressed again, it goes one further back. It passes over its own undoing saves and what they undid.
- It stops, and says why, at a save whose author is not `ed`, at a merge, and at the harness's own
  upkeep.
- The pages the rows reach are built again.

**One press is one save.** Accepting an issue today commits twice, the ruling and then
`issue N: fixed`, and some rulings are two as well. Each action of the editor's is to leave one
commit, so that one undo takes back all of it. Saves from before this change are undone a commit
at a time.

**Fixes kept in files.** Accepting a misprint, a language, a page join or an ordinary link writes
the database, and undo takes back the whole of it. Accepting a **misreading, an English wording, a
paragraph opening, or a link that adds a spelling** writes a file that git tracks. Undoing only the
database would reopen the issue and leave the fix in place, so undo **refuses** these, and names
the file and the screen where it is put right. The save must record that it wrote a file. They
belong with entries and translations in the second round.

## Delete

- On each issue and each reply, whatever its state or age. Deleting an issue lists its replies and
  takes them with it.
- It is a new save. Where the text stays in the history it says so, and offers undo instead where
  the thing is the newest save.
- Deleting a fixed issue leaves its fix. Deleting a dismissed one lets a later round raise it again;
  the confirmation says so.
- A deleted issue's number is not given out again, since a ruling's note may cite it (`issue #12`).
  An undone one's is. A new reply's number is one past the highest, not the count, or it would
  collide after a deletion.

## Who

Both are the editor's alone. The agents' guards already refuse `--commit` on anything but what each
lists; tests are to hold that for these two.

## Surface

`harness undo`-like action in the `ruling` group and `issue delete ID [--reply N]`, both reporting
until `--commit`. In the reading view, one undo button on the issues page and beside a page's
issues, and a delete on each issue and reply. None of it is in the static build.

## Left to the builder

The names of the actions; how several commits become one; how the pages a set of rows reaches are
found. Every test that writes does so on a copy of the database, never the live one.
