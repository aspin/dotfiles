# Claude Code hooks, mods and status line

`hooks/`: PreToolUse guards for Bash calls that keep commands simple enough to auto-approve.
Each blocked call explains why on stderr.

- `no-var-expansion.py`: rejects `$VAR` / `${VAR}` expansion
- `deny-text-tools.py`: rejects sed/awk/cat/head/tail/... in favour of grep and the Read/Edit tools
- `deny-complex-commands.py`: rejects pipes, chaining, redirects, substitution and subshells
- `deny-venv-bin.py`: rejects running tools via `.venv/bin/...` paths

`statusline.sh`: shows on one row the folder or linked worktree, the git branch, the model,
a context-usage bar, tokens, cost and the full link to the PR. The PR is the one pinned to
the session, else the branch's open PR. It needs `jq` and a logged-in `gh`. Set
`STATUSLINE_BRANCH_PREFIX` (e.g. in `settings.json`'s `env`) to drop a prefix such as `me/`
from branch names. To hide Claude Code's own PR badge, turn off "Show PR status footer" in
`/config`; that setting lives in `~/.claude.json`, so it isn't tracked here.

`scripts/pin-session-pr.sh <N>`: pins the current session to PR `N` for the status line.
With `CLAUDE_SESSION_REGISTRY_URL` set, it also registers the pin with that local service.

`mods/pinned-note`: gives each session its own note in a pane beside the chat. Ask Claude to pin
something and it writes the note with the mod's `pin` tool; a pop-up says when it changes. The note is
kept in the conversation, so a resume brings it back and `/clear` starts without it. The pane opens by
itself in a wide terminal once something is pinned; `/pinned` opens it at any width.
Run the tests with `claude plugin test claude/mods/pinned-note`.

`../agents/install.zsh` symlinks the hooks into `~/.claude/hooks`, the mods into
`~/.claude/skills`, the scripts into `~/.claude/scripts` and the status line into `~/.claude`. It also copies `settings.json`, which wires them up, but only when
`~/.claude/settings.json` doesn't exist yet. Otherwise it prints a reminder to merge the
`hooks` and `statusLine` blocks by hand.
