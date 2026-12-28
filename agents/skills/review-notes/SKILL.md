---
name: review-notes
description: Use when the user says "check my notes", "check my comments" or "I left comments", or mentions review notes or comments they left in tuicr, or in RustRover or another JetBrains IDE (Air's "Add Note for Agent"), or invokes /review-notes.
---

# Review Notes

The user reviews code locally in two places, often both at once:

- **Air**, a plugin for JetBrains IDEs, where they leave notes on lines. `air_notes.py`, beside this
  file, reads and deletes them.
- **tuicr**, a terminal review tool, where they leave comments. Its own command line reads and
  deletes them.

Always check both. Below, "note" means either kind.

## 1. Read the notes

Run from the root of the checkout the user is reviewing. `<HOME>` is the home folder and `<REPO>`
the checkout's root, both written out in full: shell hooks may reject `~` and `$VAR`.

```bash
python3 -B <HOME>/.claude/skills/review-notes/air_notes.py list
tuicr review list --repo <REPO>
```

**Air:** `text` is what the user wrote. `anchor` says where: `file`, `startLine` and `endLine`
(counted from 1), with the `code` it was on and the lines `before` and `after`.

**tuicr:** the second command lists sessions, not comments. Use the one with `"active": true`. If
none is, use the most recently updated one whose `anchor` is the current branch. If several are
active, read each. Skip a session whose `comment_count` is 0. Then:

```bash
tuicr review comments --repo <REPO> --session <slug>
```

`content` is what the user wrote, and `path`, `start_line` and `end_line` say where. `side` is `old`
for a removed line, which is numbered as in the old version. Handle only comments whose `author` is
`user`; others were left by agents.

If a file has changed since, find the spot by the code or the meaning, not the line number.

If both are empty but the user expected notes, they may have a different folder open, such as the
main checkout instead of a worktree. Try that folder with `--project <folder>` before `list` for Air
and `--repo <folder>` for tuicr. A tuicr comment is only visible once saved, so ask them to run `:w`.

## 2. Handle each note

| Note                     | Do                                                       | Then       |
| ------------------------ | -------------------------------------------------------- | ---------- |
| Asks for a change        | Make it, and run the checks the repo requires            | Delete it  |
| Asks a question          | Answer it in the report                                  | Delete it  |
| You disagree             | Say why in the report                                    | Keep it    |
| Unclear, or not finished | Ask, or say what is left                                 | Keep it    |

## 3. Delete the handled notes

Delete by ID, only after the change is made and checked or the answer is written:

```bash
python3 -B <HOME>/.claude/skills/review-notes/air_notes.py delete <id> <id>
tuicr review delete --repo <REPO> --session <slug> --comment-id <id>
```

tuicr takes one ID at a time. Both can stay open: they pick up the change within seconds.

The user may add notes while you work. Delete only IDs you handled. Never use `tuicr review clear`,
`clearc` or `rm`: they would take new comments, and `clear` and `rm` the reviewed marks too.

## 4. Report

Deleting a note removes the only copy, so the report is the record. For each note give:

- the location, as `path:line`
- the note, quoted in full
- what you changed, or the full answer to the question
- whether it was deleted or kept

Put the kept ones first, since they need the user.

## If it stops working

Air's file format is its own and undocumented, so an update may change it. If the script reports an
unknown format or finds nothing where it should, look in `<IDE config folder>/air/code-notes/`.
