#!/bin/bash
input=$(cat)
dir=$(jq -r '.workspace.current_dir // .cwd // "."' <<<"$input")
branch=$(git -C "$dir" branch --show-current 2>/dev/null)
[ -z "$branch" ] && exit 0

url=$(jq -r '.pr.url // empty' <<<"$input")

# Claude Code omits .pr when its own PR badge is turned off, so look it up with
# gh in the background and show the last known answer.
if [ -z "$url" ]; then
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

echo "$branch${url:+ · $url}"
