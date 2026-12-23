#!/bin/bash
# Pin the current Claude Code session to a PR number.
#
# Writes ~/.claude/session_pr_<session_id>, which the status line reads to show
# the session's PR from any folder.
#
# If CLAUDE_SESSION_REGISTRY_URL is set (e.g. http://127.0.0.1:8000), also
# registers the pin with that local session registry, best effort.
#
# Usage: pin-session-pr.sh <pr-number>
set -u
n="${1:-}"
sid="${CLAUDE_CODE_SESSION_ID:-}"
[ -z "$sid" ] && exit 0
case "$n" in ''|*[!0-9]*) exit 0 ;; esac
printf '%s' "$n" > "$HOME/.claude/session_pr_${sid}"
registry="${CLAUDE_SESSION_REGISTRY_URL:-}"
if [ -n "$registry" ]; then
  curl -s -m 3 -X POST "${registry}/api/sessions/register" \
    -H 'Content-Type: application/json' \
    -d "{\"session_id\":\"${sid}\",\"cwd\":\"${PWD}\",\"pr_number\":${n}}" \
    >/dev/null 2>&1 || true
fi
exit 0
