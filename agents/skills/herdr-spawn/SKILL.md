---
name: herdr-spawn
description: Spawn a new herdr tab running an interactive Claude Code or Codex session for one coding task, giving the tab and agent the same short descriptive name. Use when the user wants to dispatch a new agent/tab in herdr for a specific task (e.g. /herdr-spawn).
---

# herdr-spawn

Dispatch a new **herdr tab** with an **interactive Claude Code or Codex session** for a
single coding task. The tab and the agent get the same short name describing the task, so
the tab is easy to find in `herdr agent list`.

## Naming

Give each session a **short descriptive name** for its task.

- Lowercase kebab-case, terse (2–4 words), e.g. `notion-cleanup`, `fix-login-redirect`.
- Keep the whole name **32 characters or fewer** — `herdr agent start <NAME>` rejects
  agent names over 32 chars (the tab `--label` accepts longer, but use the same <=32
  name for both so the tab and agent match). Trim if needed, e.g.
  `future-properties-time-filter` -> `future-props-time-filter`.
- Do **not** add a status glyph — herdr prepends its own (✳ / ◐).

## Inputs

- **The coding task** (required) — a one-line description of what the session should do.
- **Harness** (optional) — `claude` (default) or `codex`. Use `codex` when the user asks for
  a Codex session; otherwise start Claude Code regardless of which harness you are.
- **cwd** (optional) — defaults to the current session's working directory. Pass another
  path (e.g. a worktree) when the task lives elsewhere.
- **Browser** (optional, Claude Code only) — turn on Claude in Chrome when the task needs a
  browser: building or checking web UI, testing in the browser, or using a website. Decide
  from the task; the user doesn't have to ask. Leave it off otherwise.

## Target session (confirm before Step 1)

Every `herdr` socket command (`tab create`, `agent start`, `agent prompt`,
`agent list`, `agent focus`) talks to the **`default`** session unless you pass the
global `--session <name>` flag (before the subcommand). More than one herdr session
can run at once, each with its own socket, so a bare command can silently spawn into
the wrong window. Confirm which session *this* agent is in and thread it through every
command:

1. Run `herdr pane current`. On success it returns the pane this agent runs in —
   verify its `agent` kind is your harness and, when you know your session id, that
   `agent_session.value` matches it. Success means you are in the `default` session;
   run all the Steps commands bare.
2. If it fails with `pane_not_found`, you are in a non-default session. Run
   `herdr session list`, then `herdr --session <name> pane current` for each name
   until one returns your pane; that `<name>` is your session.
3. When your session is **not** `default`, prefix **every** herdr command in the
   Steps with `--session <name>`, e.g. `herdr --session <name> tab create …`,
   `herdr --session <name> agent start …`, `herdr --session <name> agent prompt …`,
   `herdr --session <name> agent list`. Otherwise the duplicate check, the tab, and
   the seeded prompts all land in the wrong session.

## Steps

1. **Derive the name** per the Naming rules above.

2. **Check for a duplicate** so you don't spawn a second tab for the same work:
   ```
   herdr agent list
   ```
   If a tab with the same name (`terminal_title_stripped`) already exists, focus it
   (`herdr agent focus <pane_id>`) instead of creating a new one, and stop.

3. **Create the tab** (this also creates one shell pane at an interactive prompt):
   ```
   herdr tab create --cwd <CWD> --label <NAME> --focus
   ```
   From the JSON result, read two literal values:
   - `result.root_pane.pane_id`  → the pane to start the agent in (e.g. `w1:p25`)
   - `result.tab.tab_id`          → the tab id (e.g. `w1:t21`), for later rename/close

   Do **not** use shell command substitution (`$(...)`) to capture these — the Bash
   hooks reject it. Read them from the printed JSON and paste the literal ids into the
   next command. Use `--no-focus` instead of `--focus` to spawn in the background.

4. **Start the interactive session** in that pane:
   ```
   herdr agent start <NAME> --kind claude --pane <PANE_ID>
   herdr agent start <NAME> --kind claude --pane <PANE_ID> -- --chrome
   herdr agent start <NAME> --kind codex --pane <PANE_ID> -- --no-daemon
   ```
   Use the `--chrome` form when the task needs a browser (see Inputs).
   Codex needs `--no-daemon`: by default its shell commands run under a shared app-server
   daemon that lacks the pane's `HERDR_ENV`, so herdr-aware tools (the tuicr wrapper) fail.
   This returns once the agent is detected and ready for input (it waits up to 30s;
   raise with `--timeout <MS>` if needed).

   **If it times out, don't just retry — look at the pane first.** A new pane can
   open with stray text already at the prompt, leaving zsh in a `quote>`
   continuation so the typed `claude`/`codex` never runs. Diagnose and recover with:
   ```
   herdr pane read <PANE_ID>
   herdr pane send-keys <PANE_ID> C-c
   ```
   The key name is `C-c` (tmux style); `ctrl-c` is rejected as an unsupported key.
   Confirm the pane shows a fresh prompt with another `herdr pane read`, then rerun
   `herdr agent start`.

   **Reopening a closed session.** When the user asks to reopen or resume an earlier
   session, resume it instead of starting fresh. Find its id by the title it was renamed
   to (Codex: `codex resume` lists past sessions):
   ```
   grep -rl '"customTitle":"<NAME>"' <HOME>/.claude/projects --include=*.jsonl
   ```
   Write `<HOME>` out in full. The file name is the session id. Create the tab in the session's original working
   directory, then pass the id through:
   ```
   herdr agent start <NAME> --kind claude --pane <PANE_ID> --timeout 60000 -- --resume <SESSION_ID>
   ```
   Add `--chrome` after the session id if the work needs a browser.
   A resumed session keeps its title, so skip step 5.

   **Wait for an empty input box before prompting.** `herdr agent start` can return
   before a resumed session has finished loading its conversation, and prompts sent then
   are dropped. Run `herdr pane read <PANE_ID>` and send prompts only once the input
   box at the bottom is empty and the old conversation is shown. After seeding, read the
   pane again to confirm the prompt landed and the session is working.

5. **Rename the session to match the tab** by submitting the literal slash command as its
   own prompt (both Claude Code and Codex have `/rename`):
   ```
   herdr agent prompt <PANE_ID> "/rename <NAME>"
   ```
   herdr types this into the input and submits it exactly as if the user typed it, so the
   CLI harness executes it as a slash command — the model itself never "invokes" `/rename`.
   Do **not** instead ask the model in prose to "run /rename": it will refuse (rename is
   user-typed only) and the tab and session labels drift apart. Send it before the task so
   the label is set even if the task prompt queues behind a long first turn.

6. **Enable remote control** (Claude Code only; skip for Codex) so the spawned session
   joins the user's remote-control set, by submitting the slash command as its own prompt
   (same mechanism as `/rename` in step 5):
   ```
   herdr agent prompt <PANE_ID> "/remote-control"
   ```
   Send it after the rename and before the task. If `remoteControlAtStartup: true` is set
   in `~/.claude/settings.json`, this is a safeguard — herdr-launched sessions have been
   seen `offline` in the remote-control list, and the explicit call makes sure the session
   connects. If `/remote-control` turns out to toggle rather than only ensure-on (and so
   disables a session that startup already connected), drop this step and rely on the
   startup flag instead.

7. **Seed the task** (preferred, unless the user wants to type it themselves) as a
   prompt:
   ```
   herdr agent prompt <PANE_ID> "<the coding task>"
   ```

8. **Report** the tab name, `tab_id`, `pane_id`, which harness is running, whether
   Chrome is on, and (if seeded) that it's working on the task.

## Notes

- Rename after the fact: `herdr tab rename <TAB_ID> <NAME>` and `herdr agent rename <PANE_ID> <NAME>`.
- Verify anytime with `herdr agent list` — the new session shows `terminal_title` = `<NAME>`.
- `herdr agent start` requires the pane to be at a fresh shell prompt; a tab created in
  step 3 satisfies this.

## Local overrides

If `~/.agents/skills-work/herdr-spawn.md` exists, read it and apply it as additional rules for this skill; where it conflicts with the text above, it wins.
