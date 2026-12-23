---
name: tuicr
description: Use tuicr's review CLI to read and add comments in active TUI review sessions, and launch tuicr in cmux, tmux, Zellij, or Herdr when a user needs an interactive review pane.
---

# tuicr Review Workflow

Use `tuicr review` as the default agent interface. The TUI is where the human
reviews code; the CLI is how the agent discovers active sessions, reads user
comments, and, only when appropriate, adds agent-authored comments.

## Core Rule

First decide which workflow the user is asking for:

1. **User-led review of agent-generated changes**
   - The user wants to inspect the patch and write comments in tuicr.
   - Your job is to open or find the session, then retrieve the user's comments
     with `tuicr review comments` when they say comments are ready. If you are
     explicitly waiting while the user reviews, poll the same command
     periodically and look for new comment IDs.
   - Do not add your own review comments, do not preemptively review your own
     patch, and do not impersonate the user's comments.

2. **Agent review of an AI-generated patch**
   - The user wants you to understand, critique, or summarize a patch.
   - You may inspect the patch and propose findings.
   - If you can confidently identify this workflow and the target session, add
     findings directly with `tuicr review add` and an explicit `--username`
     identifying the agent. Ask first when the workflow or session is ambiguous.

If the user's intent is ambiguous, ask which workflow they want.

## Attach To A Session

1. Determine the repository directory from the user's request, current working
   directory, or recent file operations. Ask if it is ambiguous.

2. List persisted sessions:

   ```bash
   tuicr review list --repo /path/to/repo   # checkout + its repo's PR sessions
   tuicr review list --repo owner/repo      # all sessions for a forge repo
   tuicr review list --all                  # every session across all repos
   ```

   `--repo` is a selector: a checkout path also surfaces PR sessions for that
   checkout's `origin` repo, and a forge coordinate like `owner/repo` matches
   local and PR sessions by owner/repo. Each row carries a `kind` (`local` or
   `pr`) and a usable `slug`. Use `--all` when you don't know the repo.

   `[]` with exit 0 also means "not a repo root" — a subdirectory returns it
   too. Pass the root, then `--all`, before concluding nothing is open.

3. Choose the session:
   - If the CLI clearly reports exactly one relevant active session with
     `"active": true`, attach to it.
   - If multiple sessions are active, or the correct session is not clear, ask
     the user which slug to use. One repo can hold a worktree and a
     commit-range session at once, and adding to the wrong one exits 0.
   - If the user provided a slug or session JSON path, use it directly.
   - For a PR review, pass the PR slug from the listing (e.g.
     `gh:owner/repo/pr/N`) to `--session`; it is self-contained and needs no
     `--repo`.
   - If there is no active session, start or wait for one as described below.
   - Until active-session discovery is formalized as a stable protocol, treat
     `"active": true` as a convenience signal. If slug resolution fails, ask the
     user for the slug or repo path used by the session.

The CLI works even if the agent is not running inside tmux, Zellij, or Herdr,
so do not require a multiplexer just to connect to an existing active session.

## Start A Session

When the user needs an interactive tuicr pane and no active session exists:

Check each marker with its own `printenv <NAME>` call. macOS `printenv` takes one
name; given several, it prints nothing and exits 1 even when they are set.

| Environment | Action |
|-------------|--------|
| `$CMUX_WORKSPACE_ID` is set | Run `tuicr-wrapper-cmux.sh /path/to/repo -- <scope>` |
| `$TMUX` is set | Run `tuicr-wrapper.sh /path/to/repo -- <scope>` |
| `$ZELLIJ` is set | Run `tuicr-wrapper-zellij.sh /path/to/repo -- <scope>` |
| `$HERDR_ENV` is `1` | Run `tuicr-wrapper-herdr.sh /path/to/repo -- <scope>` |
| None is set | Tell the user you are waiting for them to start `tuicr` in the repo, then attach with `tuicr review list` after they say it is ready |

`<scope>` is `-w` for uncommitted changes or `-w -r <revset>` for a local
branch review that includes edits made during review. For committed content only,
use `-r <revset>` alone and, in Herdr, set `TUICR_INCLUDE_WORKTREE=0`.
Always pass a scope.

If more than one multiplexer marker is set, prefer the innermost multiplexer if
that is clear; otherwise ask. cmux hosts a Ghostty terminal, so `$TERM_PROGRAM`
reads `ghostty` inside cmux — check `$CMUX_WORKSPACE_ID`, not the terminal name.

tuicr supports both git and Jujutsu (jj) repositories, and jj workspaces may
have no `.git` directory at all. Do not pre-check the directory with
`git rev-parse` or refuse to launch because git does not recognize it; always
run the wrapper and let it validate the repository.

Wrapper paths are relative to this skill directory:

```bash
<skill-directory>/tuicr-wrapper-cmux.sh /path/to/repo -- -w
<skill-directory>/tuicr-wrapper.sh /path/to/repo -- -w
<skill-directory>/tuicr-wrapper-zellij.sh /path/to/repo -- -w
<skill-directory>/tuicr-wrapper-herdr.sh /path/to/repo -- -w
```

The Herdr wrapper requires `jq`. Python 3.10 or later enables local-edit defaults
and reviewed-file carry-forward; without Python it opens the supplied scope
and reports that those helpers are disabled.

It opens and focuses tuicr on the left. The review gets 140 columns or half the
available width, whichever is larger, subject to Herdr's minimum pane sizes. Set
`TUICR_PANE_DIRECTION=right` or `down` to change placement.
`TUICR_PANE_RATIO` overrides automatic sizing with a fixed fraction.
Down splits default to half the height.

Every wrapper accepts pass-through tuicr arguments after `--`, which is how
you scope the review instead of leaving the scope selector for the user to
fill in — for example `-- -w` for uncommitted working-tree changes or
`-- -w -r <revset>` for a branch review. Always pass a scope explicitly when
launching a review pane.

If your tool supports command timeouts, use a long timeout, such as 10 minutes,
because the tmux, Zellij, and Herdr wrappers wait for the TUI to exit. The cmux
wrapper is the exception: it returns as soon as the pane is running and prints
the new surface ref between `=== TUICR SURFACE ===` markers. Capture that ref —
it is how you close the pane later with `cmux close-surface --surface <ref>`.
Once the TUI creates its active session, use
`tuicr review list --repo /path/to/repo` to capture the slug. If your
environment cannot run another command while a blocking wrapper is waiting,
read the comments after the user exits tuicr.

## Local Edits And Reviewed Files

The Herdr wrapper adds `-w` to local revision-range reviews so edits made with
`e` in Vim appear when Vim exits. `:reload` (or `:e`) reloads manually. Set
`TUICR_INCLUDE_WORKTREE=0` when the user wants committed content only. Explicit
file/path scopes and pull request reviews keep their supplied scope.

For a new local commit-range session, the wrapper carries reviewed-file marks
from the latest review for the same canonical worktree and branch. It supports
commit-only and commits-plus-local-edits sessions. Only matching paths, file
statuses, and diff-content hashes carry marks. Changed and new files stay
unread. Existing target sessions retain their own progress, even when empty.
Comments and hunk marks stay in the original session; they are not copied.

The helper matches the new process through tuicr's active-session registry,
takes tuicr's storage lock, and backs up the target session and index before an
atomic update. Backups are under `carry-forward-backups/` beside `sessions/`.
It supports session format 1.3 and index format 2.0; incompatible formats or
busy storage skip the transfer and leave the review usable. Set
`TUICR_CARRY_FORWARD=0` to disable transfer. The wrapper reports readiness and
the number of restored marks before printing the pane ID. Do not edit saved
sessions by hand or move marks into another already-open review.

Pull request mode (`tuicr pr <number-or-url>`) has native carry-forward for
either your own or someone else's pull request. Opening it publishes nothing;
`:submit` is a separate action and requires user authorization.

Tell the user to close tuicr with `:wq`, never `:q`: up to at least 0.31.0, `:q`
discards reviewed marks unless the saved session holds comments. `:w` saves
without closing.

## Pre-mark Low-Value Files (Herdr, default on)

Right after launching a Herdr pane, and before telling the user it is open,
mark the low-value files as reviewed so the user lands on the files worth
reading. By default these are lock files only (`*.lock`, `package-lock.json`,
`pnpm-lock.yaml`). Leave test files unmarked: the user reviews them. The local
overrides file can add patterns, such as generated or build files. Skip this only when the user asks for the
untouched pane, or names a different set to pre-mark. The CLI has no mark command (`tuicr review` only lists, adds,
deletes and clears comments), so drive the TUI by keystrokes:

1. The wrapper prints `tuicr is running in pane <PANE_ID>` (run it with
   `run_in_background` so the next commands can run while it blocks).
2. `herdr pane read <PANE_ID>` shows the Files panel in tree order, the
   `Files · N/M` reviewed count, and the current file in the right-hand
   header. Already-marked files show `▣`, unmarked `▢`. Build the ordered
   list of files from the tree and locate the current file. A commit-message
   entry may appear when one commit is selected; do not assume it is present.
3. Keys, normal mode only: `}` next file, `{` previous file, `r` toggles the
   current file's reviewed mark and leaves the cursor on it. Quote the
   braces for zsh: `herdr pane send-keys <PANE_ID> '}' r '}' r`.
4. Walk the list with "next, mark" pairs, skipping files that are already
   marked (`r` would unmark them) and skipping files to review with a
   bare `}`. Send at most ~10 pairs per command, then `herdr pane read`
   and check the `Files · N/M` count and the current-file header before
   the next batch. A mismatch means a stray keystroke: fix the position
   with `{`/`}` and the mark with `r`.
5. Finish with the cursor on the first unmarked file and tell
   the user which files remain.

Only send keys while the pane is idle. Your keys share the user's input
stream: a key of theirs between `}` and `r` marks the wrong file, and if
they are typing a comment your keys become comment text. If the user says
they are in the pane, stop and resume when they say they are done. Marks
are unsaved until `:w`, so send `:w` once pre-marking is done. A wrecked pane can
then be closed and reopened on the same scope without losing them. On a new scope, the
carry-forward helper runs before this pre-marking step. Skip its restored marks.

## Reconstruct The Diff

To review a patch yourself, rebuild the diff the user sees. The slug's source
segment says which:

| Slug segment | Diff |
|--------------|------|
| `worktree/<head>`, `staged-and-unstaged/<head>` | `git diff HEAD` |
| `staged/<head>` | `git diff --cached` |
| `unstaged/<head>` | `git diff` |
| `commits/<...>` | `git diff <oldest-selected-commit>^ <newest-selected-commit>` |
| `staged-and-unstaged-and-commits/<...>` | `git diff <oldest-selected-commit>^` |
| `pr/<n>` | `gh pr diff <n>` |
| `pristine` | none; every tracked file shown in full |

Saved range endpoints may print newest-first; resolve their order with Git.
For launch arguments, Git's `<base>..HEAD` excludes the base: use the actual
merge-base, not the first feature commit. Check the file count against the
listing row's `file_count`; a mismatch means derived line numbers may be wrong.

## Read User Comments

This is the main review loop for user-led review.

There is no push stream from tuicr to the agent. Read comments by running the
CLI on demand. After the user says comments are ready, or after the TUI exits,
run:

```bash
tuicr review comments --repo /path/to/repo --session <slug>
```

The command emits JSON. Each comment includes fields like:

- `id`
- `location`
- `path`
- `start_line`
- `end_line`
- `side`
- `comment_type`
- `author`
- `lifecycle_state`
- `content`

Treat these comments as the user's review feedback:

- `issue`: blocking problem to fix first
- `suggestion`: consider implementing or explain why not
- `note`: answer or acknowledge
- `praise`: no action required

If you are waiting during an active review, poll this command about every 30
seconds and compare comment IDs with the previous result. Read immediately when
the user says comments are ready. Stop polling once the user says the review is
done or your tooling would block other work.

An empty result does not by itself mean the review didn't happen. On exit,
tuicr always prints a line like `tuicr-summary: reviewed 3/3 files, 0 comments
added` to stderr (visible in the pane's scrollback), and `tuicr review list`
reports the same `reviewed_count`/`file_count` for the session. If
`reviewed_count` equals `file_count`, zero comments is a legitimate "nothing to
flag" outcome — treat the review as complete, don't ask the user to confirm.
Only ask whether the user saved comments in the intended session, or whether
another active session should be selected, when `reviewed_count` is less than
`file_count` (the user quit before reviewing everything) or you can't find a
`tuicr-summary:` line at all. If the review may have continued while you were
working, rerun `tuicr review comments` before claiming completion.

When the TUI exits with comments, start addressing them straight away — even
if `reviewed_count` is less than `file_count`. Do not ask "do you want to
review the other files first, or shall I start?". Quitting tuicr with comments is the signal to act; the
user reopens it later for the rest. If the user quit only to restart tuicr
(for example to change version or theme) and says so, reopen it instead.

Commit fixes from a local tuicr round as a **separate local commit** so the
user can review the delta. Preserve review comments. For clear, small fixes,
use judgment to push after verification without asking for separate approval.
Hold publication when the user requests local-only work or review before
pushing, or when scope or design still needs their decision.

Local tuicr comments are not pull request review. When publishing to an open
pull request, follow the repository's own rules for new commits versus
rewriting the published one.

## Add Agent Comments

Only add comments when the workflow allows it and, for agent-authored review,
after the user approves writing them into tuicr.

Defaults:

- Prefer line comments when a specific file and line are known.
- Use file comments for file-scoped feedback.
- Use review-level comments only for whole-review summaries.
- Use `--type issue` for problems by default.
- Use `suggestion`, `note`, or `praise` when that better matches the intent.
- Pass `--username` so agent comments are visually distinguishable.

Examples:

```bash
tuicr review add --repo /path/to/repo --session <slug> \
  --target-file src/main.rs \
  --line 42 \
  --side new \
  --type issue \
  --username "Codex" \
  "Handle the empty case here."
```

```bash
tuicr review add --repo /path/to/repo --session <slug> \
  --target-file src/main.rs \
  --type suggestion \
  --username "Codex" \
  "Consider splitting this file-level concern into a helper."
```

Omit `--target-file` for a review-level comment. Add `--end-line` for a range
comment. Use `--side old` for removed lines and `--side new` for added or
unchanged lines in the new file.

For structured input, use `--input` with literal JSON, `@path/to/file.json`, or
`-` for stdin. Supported target types are `review`, `file`, `line`, and
`line_range`. One object per call — an array is a parse error. The file key is
`file`, not `path`. `target.type` is inferred from the fields present:

```bash
tuicr review add --session <slug> --username "Codex" --input \
  '{"file":"src/main.rs","line":42,"side":"new","comment_type":"issue","content":"Handle the empty case."}'
```

Then verify. A line outside the diff stores, prints back, and exits 0, but
never renders — invisible to the user, successful-looking to you. Re-read
`tuicr review comments` and check each `start_line` exists on the side you gave
(`new` for added or unchanged, `old` for removed). Check `author` to distinguish
your comments from the user's, and keep the returned `id`s to identify the exact
comments in later reads.

## Legacy Export Output

Older wrapper-driven flows may emit:

```text
=== TUICR INSTRUCTIONS ===
...
=== END TUICR INSTRUCTIONS ===
```

If present, process those instructions. Otherwise prefer
`tuicr review comments`; it is the primary source of review feedback. If the
wrapper mentions clipboard export, ask the user to paste it only when the CLI
comments are unavailable.

## Multiplexer Tips

cmux:

- Switch panes: click the pane, or `cmux focus-pane --pane <ref>`
- Close tuicr: enter `:wq`; the pane closes itself. Force it with `cmux close-surface --surface <ref>`
- List panes: `cmux list-panes`
- Read a pane without focusing it: `cmux read-screen --surface <ref>`

tmux:

- Switch panes: `Ctrl-b` then arrow keys
- Close tuicr: enter `:wq`
- Resize panes: `Ctrl-b` then `Ctrl-arrow`
- Zoom pane: `Ctrl-b` then `z`

zellij:

- Switch panes: `Alt` + arrow keys
- Close tuicr: enter `:wq`
- Resize panes: `Ctrl-n`, then arrow keys
- Toggle fullscreen: `Alt-f`
- Cycle stacked panes: `Alt` + `[` / `]`

Herdr:

- Select a pane: click it in the Herdr UI
- Close tuicr: enter `:wq`; the wrapper then closes the review pane

## Error Handling

| Situation | Action |
|-----------|--------|
| Multiple plausible active sessions | Ask which session slug to use |
| No active session, cmux/tmux/Zellij/Herdr available | Start a new tuicr pane with the matching wrapper |
| No active session, no multiplexer | Tell the user you are waiting for them to start `tuicr` |
| cmux wrapper printed no surface ref | Run `cmux list-panes` to find the pane, or ask the user to start `tuicr` themselves |
| `tuicr` not installed | Tell the user to install tuicr |
| Not a repository | Ask for the correct repo directory |
| Comments are empty, but `reviewed_count` == `file_count` | Treat as a completed review with nothing to flag — don't ask |
| Comments are empty and `reviewed_count` < `file_count` | Confirm the selected session or ask the user to save/add comments |
| Comments exist and `reviewed_count` < `file_count` | Address the comments now — don't ask whether to wait for the rest of the review |

## When Not To Use

- The user only wants raw `git diff` output.
- The user explicitly asks for a non-tuicr review workflow.
- The task is remote PR review and no tuicr PR session is involved.

## Local overrides

If `~/.agents/skills-work/tuicr.md` exists, read it and apply it as additional rules for this skill; where it conflicts with the text above, it wins.
