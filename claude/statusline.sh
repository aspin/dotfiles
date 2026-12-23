#!/usr/bin/env bash
# Status line: location, model, context bar, tokens, cost, PR link and an optional
# per-session status line. Needs jq; the PR lookup needs a logged-in gh.
#
# STATUSLINE_BRANCH_PREFIX, if set, is stripped from branch and worktree names
# (e.g. "me/" turns "me/fix-login" into "fix-login").
input=$(cat)
field() { jq -r "$1 // empty" <<<"$input"; }

model=$(field '.model.display_name')
dir=$(field '.workspace.current_dir')
[ -z "$dir" ] && dir=$(field '.cwd')
session_id=$(field '.session_id')
prefix="${STATUSLINE_BRANCH_PREFIX:-}"

# --- Location: branch, plus the folder or linked worktree it's in ---
branch=""
location=""
if [ -n "$dir" ]; then
  branch=$(git -C "$dir" branch --show-current 2>/dev/null)
  [ -n "$prefix" ] && branch="${branch#"$prefix"}"
  git_dir=$(git -C "$dir" rev-parse --absolute-git-dir 2>/dev/null)
  common_dir=$(cd "$dir" 2>/dev/null && cd "$(git rev-parse --git-common-dir 2>/dev/null)" 2>/dev/null && pwd -P)
  if [ -n "$git_dir" ] && [ "$git_dir" != "$common_dir" ]; then
    # Linked worktree: name it unless it just repeats the branch
    wt_name=$(basename "$(git -C "$dir" rev-parse --show-toplevel)")
    [ -n "$prefix" ] && wt_name="${wt_name#"$prefix"}"
    [ "$wt_name" != "$branch" ] && location="wt:${wt_name}"
  else
    location=$(basename "$dir")
  fi
fi
out=""
for part in "$location" "$branch" "${model:-Claude}"; do
  [ -n "$part" ] && out="${out:+$out  }$part"
done

# --- Context usage bar ---
used=$(field '.context_window.used_percentage')
if [ -n "$used" ]; then
  filled=$(printf '%.0f' "$(bc <<<"$used / 10")")
  bar=""
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if [ "$i" -le "$filled" ]; then bar="${bar}█"; else bar="${bar}░"; fi
  done
  out="$out  [$bar] $(printf '%.0f' "$used")%"
fi

# --- Tokens and cost ---
tokens_in=$(field '.context_window.total_input_tokens')
tokens_out=$(field '.context_window.total_output_tokens')
if [ -n "$tokens_in" ] && [ -n "$tokens_out" ]; then
  total=$((tokens_in + tokens_out))
  if [ "$total" -ge 1000000 ]; then
    out="$out  $(bc <<<"scale=1; $total / 1000000")M tok"
  elif [ "$total" -ge 1000 ]; then
    out="$out  $(bc <<<"scale=1; $total / 1000")k tok"
  else
    out="$out  $total tok"
  fi
fi
cost=$(field '.cost.total_cost_usd')
[ -n "$cost" ] && [ "$cost" != "0" ] && out="$out  $(printf '$%.2f' "$cost")"

# --- PR link ---
# 1. A PR pinned to this session (~/.claude/session_pr_<session id>, written by
#    pin-session-pr.sh), so a session shows its PR from any folder.
# 2. Claude Code's own .pr.url.
# 3. The branch's open PR from gh, looked up in the background and cached, so the
#    status line never waits on the network.
url=""
pin="$HOME/.claude/session_pr_${session_id}"
if [ -n "$session_id" ] && [ -f "$pin" ] && [ -n "$dir" ]; then
  pr_num=$(head -n 1 "$pin")
  origin=$(git -C "$dir" remote get-url origin 2>/dev/null)
  slug="${origin#*github.com[:/]}"
  slug="${slug%.git}"
  case "$slug" in
    */*) url="https://github.com/${slug}/pull/${pr_num}" ;;
    *) url="#${pr_num}" ;;
  esac
fi
[ -z "$url" ] && url=$(field '.pr.url')
if [ -z "$url" ] && [ -n "$branch" ]; then
  cache_dir="$HOME/.cache/claude-statusline"
  mkdir -p "$cache_dir"
  key=$(printf '%s\n%s' "$dir" "$branch" | md5 -q)
  cache="$cache_dir/$key"
  if [ -z "$(find "$cache" -mmin -1 2>/dev/null)" ]; then
    touch "$cache"
    (
      cd "$dir" || exit
      gh pr view --json url,state --jq 'select(.state == "OPEN").url' >"$cache.$$" 2>/dev/null
      mv -f "$cache.$$" "$cache"
    ) >/dev/null 2>&1 </dev/null &
  fi
  url=$(cat "$cache" 2>/dev/null)
fi
[ -n "$url" ] && out="$out  $url"

# --- Optional per-session status (~/.claude/session_status_<session id>) ---
# For example a progress line written by a long-running job. Delete the file to hide it.
status="$HOME/.claude/session_status_${session_id}"
[ -n "$session_id" ] && [ -f "$status" ] && out="$out  $(head -n 1 "$status")"

printf '%s' "$out"
