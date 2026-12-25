---
name: air-notes
description: Use when the user says "check my notes" or "air notes", or mentions review notes, code notes or comments they left in RustRover or another JetBrains IDE (Air's "Add Note for Agent"), or invokes /air-notes.
---

# Air Notes

The user reviews code in a JetBrains IDE and leaves notes on lines with the Air plugin. Air keeps
them in a JSON file per project folder, which `air_notes.py` (beside this file) reads and edits.

## 1. Read the notes

Run from the checkout the user is reviewing:

```bash
python3 -B ~/.claude/skills/air-notes/air_notes.py list
```

An empty list means there are no notes for this folder. If the user expected some, they probably
have a different folder open in the IDE, such as the main checkout instead of a worktree. Pass that
folder with `--project /path/to/folder` before `list`.

For each note, `text` is what the user wrote. `anchor` says where: `file`, `startLine` and `endLine`
(counted from 1), with the `code` it was on and the lines `before` and `after`. If the file has
changed since, find the spot by its `code`, not its line number.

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
python3 -B ~/.claude/skills/air-notes/air_notes.py delete <id> <id>
```

The user may add notes while you work. Delete only IDs you handled, never every note in the file.

## 4. Report

Deleting a note removes the only copy, so the report is the record. For each note give:

- the location, as `path:line`
- the note, quoted in full
- what you changed, or the full answer to the question
- whether it was deleted or kept

Put the kept ones first, since they need the user.

## If it stops working

The file format is Air's own and undocumented, so an update may change it. If the script reports an
unknown format or finds nothing where it should, look in `<IDE config folder>/air/code-notes/`.
