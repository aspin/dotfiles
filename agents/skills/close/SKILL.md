---
name: close
description: Use when the user types /close or asks to close out, wrap up or clean up a session or a git worktree after its PR has merged. Stops the session's loops, removes its worktree and branches, clears its PR pin, updates project memory, then closes its herdr tab or pane. Takes an optional worktree path or branch name; defaults to the worktree the session is in.
---

# close

Close out finished work: the worktree, its branches and, when the session runs in herdr,
the session itself. Run this only when the user asks for it, or as the last step of
`open-and-merge-pr`, never on your own.

Remove a worktree only when its PR is merged and nothing in it is left over. If a check
fails, stop, report which one and why, and remove nothing. Never use `--force`.

Closing the herdr tab ends this agent, so it is always the last step and the report goes
out before it. In Codex, skip the session id, the `session_pr_*` pin file and Step 3:
none of them exist there.

Run each command as its own Bash call. Read values from printed output and paste them as
literals; don't use `$(...)` or `$VAR`. Write every path out in full.

## 1. Gather

Run these in parallel:

- `git worktree list`. The first line is the main worktree (`<MAIN>`).
- `herdr pane current`, if the session runs in herdr. It gives `pane_id` and `tab_id`.
  If it fails with `pane_not_found`, find the session with `herdr session list` and
  `herdr --session <name> pane current`, then pass `--session <name>` to every herdr
  command below.
- `printenv CLAUDE_CODE_SESSION_ID` (Claude Code only).

Then pick the target:

- **Worktree.** An argument (a worktree path or a branch name), else the worktree holding
  the session's working directory. Its line in `git worktree list` gives `<PATH>` and
  `<BRANCH>`. If the target is the main worktree, a detached HEAD or not in the list, there
  is no worktree to remove: skip Steps 4 and 5.
- **PR.** The number in `<HOME>/.claude/session_pr_<session id>` if that file exists, else
  the one named in the conversation, else
  `gh pr list --head <BRANCH> --state all --json number,state,headRefOid,url` run in
  `<MAIN>`. If more than one PR matches, use the newest merged one only if its
  `headRefOid` equals the branch tip; otherwise ask. If there is none, ask the user which
  PR this was for, or whether there was none.

## 2. Gate on the PR

```bash
gh pr view <N> --repo <OWNER/REPO> --json state,mergedAt,headRefName,headRefOid,baseRefName,url
```

- `MERGED`: continue.
- `OPEN`, or `CLOSED` without merging: the worktree stays. Tell the user what blocks it.
  If they still want the session closed, do Steps 3, 6 and 7 only.

## 3. Stop loops

`CronList`, then `CronDelete` every job. Stop any background Monitor or task this session
started (`TaskStop`).

## 4. Check the worktree is safe to delete

All must pass:

| Check | Command | Passes when |
|---|---|---|
| Nothing committed after the merge | `git -C <MAIN> rev-parse <BRANCH>` | Equals the PR's `headRefOid`. |
| Nothing uncommitted | `git -C <PATH> status --porcelain` | Empty. Untracked files count: they may be unfinished work. |
| No stashes | `git -C <MAIN> stash list` | No entry says `On <BRANCH>:` or `WIP on <BRANCH>:`. |
| Remote branch matches | `git -C <MAIN> ls-remote --heads origin <BRANCH>` | No output (already deleted), or its SHA equals `headRefOid`. |

The SHA comparison is what proves the work is in: squash and rebase merges leave the
branch unreachable from the base, so `git branch --merged` is not evidence either way.

If a check fails, show the user what is there and remove nothing.

## 5. Remove the worktree and branches, in order

1. If the shell's working directory is inside `<PATH>`, `cd <MAIN>` first: removal fails
   from inside it, and the shell must still have a directory afterwards. Otherwise use
   `git -C` and never `cd` into `<PATH>`.
2. `git -C <MAIN> worktree remove <PATH>`. If git refuses, stop and report.
3. `git -C <MAIN> branch -D <BRANCH>`. `-D` is safe because the tip matched the merged
   PR's head; `-d` refuses squash-merged branches.
4. If the remote branch still existed in Step 4: `git -C <MAIN> push origin --delete <BRANCH>`.
5. `git -C <MAIN> fetch --prune origin`, then `git -C <MAIN> worktree prune`.
6. If `<MAIN>` is on the PR's base branch and `git -C <MAIN> status --porcelain` is empty:
   `git -C <MAIN> pull --ff-only`. Otherwise skip it and say so.
7. If the session entered the worktree with EnterWorktree, call ExitWorktree.

## 6. Clear session state

- `rm -f <HOME>/.claude/session_pr_<session id>`.
- If a project memory file covers this work, record the merge (date, merge commit) and any
  open follow-up. If the work is fully finished with no follow-ups, delete the file and
  its index line instead.

## 7. Report, then close the tab

Write the report as text **before** the final tool call, because that call ends this
session. Keep it short:

- the PR (number and URL) and its state
- what was removed: worktree path, local branch, remote branch or "already gone"
- whether the main worktree was updated
- loops stopped
- any follow-up still open, and anything left alone and why

Never close a session named `main`: it is the user's primary session and outlives any one
branch. Its name is `terminal_title_stripped` in `herdr pane current`. For it, stop after the
report.

Otherwise, if the session runs in herdr, close the tab when this pane is its only pane (`pane_count`
1 in `herdr tab list`), else close just the pane:

```bash
herdr tab close <tab_id>
```
```bash
herdr pane close <pane_id>
```

If the close is refused, ask the user to close it by hand.

## Local overrides

If `~/.agents/skills-work/close.md` exists, read it and apply it as additional rules for this skill; where it conflicts with the text above, it wins.
