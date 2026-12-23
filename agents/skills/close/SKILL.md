---
name: close
description: Use when the user types /close or asks to close out, clean up, or remove a git worktree and its branch after the work on it has shipped. Takes an optional worktree path or branch name; defaults to the worktree the session is in.
---

# close

Remove a finished worktree, its local branch and its remote branch. Close only when the
branch's PR is merged and nothing in the worktree is left over. If any check fails, stop,
report which one and why, and change nothing. Never force, never `--force`, never close a
worktree with an open or closed-unmerged PR, even if the user says the work is done; tell
them what blocks it instead.

## 1. Find the target

- Argument given: a path under a `.worktrees/` folder, or a branch name.
- No argument: the worktree holding the session's working directory.

Run `git worktree list`. The first line is the main worktree (`<MAIN>`); the target line
gives `<PATH>` and `<BRANCH>`. Stop if the target is the main worktree, a detached HEAD,
or not in the list.

Run every later command from `<MAIN>` with `git -C <MAIN>` or `git -C <PATH>`, never
`cd` into `<PATH>`: once it is removed, a shell sitting inside it breaks.

Read values from printed output and paste them as literals. Don't use `$(...)`.

## 2. Checks: all must pass

| Check | Command | Passes when |
|---|---|---|
| PR merged | `gh pr list --head <BRANCH> --state all --json number,state,headRefOid,baseRefName,url` (run in `<MAIN>`) | Exactly one PR with `state` `MERGED`. None, `OPEN` or `CLOSED` fails. |
| Nothing committed after the merge | `git -C <MAIN> rev-parse <BRANCH>` | Equals the PR's `headRefOid`. |
| Nothing uncommitted | `git -C <PATH> status --porcelain` | Empty output. Untracked files count: they may be unfinished work. |
| No stashes | `git -C <MAIN> stash list` | No entry says `On <BRANCH>:` or `WIP on <BRANCH>:`. |
| Remote branch matches | `git -C <MAIN> ls-remote --heads origin <BRANCH>` | No output (already deleted), or its SHA equals `headRefOid`. |

The SHA comparison is what proves the work is in: squash and rebase merges leave the
branch unreachable from the base, so `git branch --merged` is not evidence either way.

If more than one PR matches the branch, use the newest merged one only if its
`headRefOid` equals the branch tip; otherwise stop and ask.

## 3. Clean up, in order

1. `git -C <MAIN> worktree remove <PATH>`. No `--force`: if git refuses, stop and report.
2. `git -C <MAIN> branch -D <BRANCH>`. `-D` is safe here because the tip matched the
   merged PR's head; `-d` refuses squash-merged branches.
3. If the remote branch still existed in step 2: `git -C <MAIN> push origin --delete <BRANCH>`.
4. `git -C <MAIN> fetch --prune origin`.
5. If `<MAIN>` is on the PR's base branch and `git -C <MAIN> status --porcelain` is empty:
   `git -C <MAIN> pull --ff-only`. Otherwise skip it and say so.
6. If the session entered the worktree with EnterWorktree, call ExitWorktree.

## 4. Report

The PR (number and URL), what was removed (worktree path, local branch, remote branch or
"already gone"), and whether the main worktree was updated. If a check failed: the check,
what it saw, and what would make it pass (merge the PR, commit or delete the files, push).
