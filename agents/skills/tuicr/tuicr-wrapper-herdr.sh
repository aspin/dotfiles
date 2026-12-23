#!/usr/bin/env bash
set -e -u -o pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_tuicr-common.sh"

TUICR_PANE_DIRECTION="${TUICR_PANE_DIRECTION:-left}"
TUICR_PANE_RATIO="${TUICR_PANE_RATIO:-}"
HERDR_BIN="${HERDR_BIN:-herdr}"
JQ_BIN="${JQ_BIN:-jq}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
  printf "%b[tuicr]%b %s\n" "$GREEN" "$NC" "$*"
}

log_warn() {
  printf "%b[tuicr]%b %s\n" "$YELLOW" "$NC" "$*"
}

log_error() {
  printf "%b[tuicr]%b %s\n" "$RED" "$NC" "$*" >&2
}

usage() {
  cat <<EOF
Usage: $(basename "$0") [directory] [-- tuicr-args...]

Launch tuicr in a Herdr split pane.

Arguments:
  directory    Repository directory to review (default: current directory)
  tuicr-args   Extra arguments passed through to tuicr (e.g. -w, -r <revset>)

Environment variables:
  TUICR_PANE_DIRECTION  Review placement: left, right, or down (default: left)
  TUICR_PANE_RATIO      Override automatic sizing (default: max(140 columns, 50%))
  HERDR_BIN             Path to the Herdr executable (default: herdr)
  JQ_BIN                Path to the jq executable (default: jq)
  TUICR_INCLUDE_WORKTREE  Include local edits with revision ranges (default: 1)
  TUICR_CARRY_FORWARD     Restore unchanged file review marks (default: 1)

Examples:
  $(basename "$0")
  $(basename "$0") ~/project
  $(basename "$0") . -- -w
  TUICR_PANE_DIRECTION=down $(basename "$0")
EOF
}

require_command() {
  local command_name="$1"
  local display_name="$2"

  if ! command -v "$command_name" &>/dev/null; then
    log_error "$display_name not found on PATH"
    return 1
  fi
}

new_pane_id=""
completion_file=""
ready_file=""

cleanup() {
  local status=$?

  if [[ -n "$completion_file" ]]; then
    rm -f "$completion_file"
  fi
  if [[ -n "$ready_file" ]]; then
    rm -f "$ready_file"
  fi
  if [[ -n "$new_pane_id" ]]; then
    "$HERDR_BIN" pane close "$new_pane_id" >/dev/null 2>&1 || true
  fi

  return "$status"
}

launch_tuicr_pane() {
  local target_dir="$1"
  shift
  local tuicr_args=("$@")

  case "$TUICR_PANE_DIRECTION" in
    left|right|down) ;;
    *)
      log_warn "Unknown TUICR_PANE_DIRECTION '$TUICR_PANE_DIRECTION'; using 'left'"
      TUICR_PANE_DIRECTION="left"
      ;;
  esac

  log_info "Launching tuicr in a Herdr pane split $TUICR_PANE_DIRECTION"
  log_info "Directory: $target_dir"

  local split_direction="$TUICR_PANE_DIRECTION"
  if [[ "$split_direction" == "left" ]]; then
    split_direction="right"
  fi
  local review_ratio="$TUICR_PANE_RATIO"
  if [[ -z "$review_ratio" ]]; then
    if [[ "$TUICR_PANE_DIRECTION" == "down" ]]; then
      review_ratio="0.5"
    else
      local source_pane_id
      source_pane_id=$("$HERDR_BIN" pane current | \
        "$JQ_BIN" -er '.result.pane.pane_id')
      review_ratio=$("$HERDR_BIN" pane layout --pane "$source_pane_id" | \
        "$JQ_BIN" -er --arg pane "$source_pane_id" \
        '.result.layout.panes[] | select(.pane_id == $pane) | .rect.width |
         if . < 2 then error("Pane is too narrow to split")
         else . as $columns |
           ([140, ($columns / 2 | ceil)] | max) |
           ([., ($columns - 1)] | min) / $columns
         end')
    fi
  fi
  local split_ratio
  split_ratio=$("$JQ_BIN" -ner \
    --argjson ratio "$review_ratio" \
    --arg direction "$TUICR_PANE_DIRECTION" \
    'if ($ratio | type) == "number" and $ratio > 0 and $ratio < 1
     then if $direction == "left" then $ratio else 1 - $ratio end
     else error("TUICR_PANE_RATIO must be between 0 and 1") end')

  local split_response
  split_response=$("$HERDR_BIN" pane split --current \
    --direction "$split_direction" \
    --ratio "$split_ratio" \
    --cwd "$target_dir" \
    --focus)

  new_pane_id=$(printf '%s\n' "$split_response" | \
    "$JQ_BIN" -er '.result.pane.pane_id')

  # Herdr creates right/down splits, so swap to place the review on the left.
  if [[ "$TUICR_PANE_DIRECTION" == "left" ]]; then
    "$HERDR_BIN" pane swap --pane "$new_pane_id" --direction left >/dev/null
  fi

  local tuicr_bin
  tuicr_bin=$(command -v tuicr)

  local quoted_tuicr
  local session_helper
  session_helper="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/_tuicr_session.py"
  if command -v python3 >/dev/null 2>&1 \
    && python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    ready_file=$(mktemp /tmp/tuicr-ready.XXXXXX)
    printf -v quoted_tuicr 'env TUICR_INCLUDE_WORKTREE=%q TUICR_CARRY_FORWARD=%q %q %q --repo %q --ready-file %q -- %q' \
      "${TUICR_INCLUDE_WORKTREE:-1}" "${TUICR_CARRY_FORWARD:-1}" \
      "$(command -v python3)" "$session_helper" "$target_dir" "$ready_file" "$tuicr_bin"
  else
    log_warn "Python 3.10+ not found; local-edit defaults and review carry-forward are disabled"
    printf -v quoted_tuicr '%q' "$tuicr_bin"
  fi
  quoted_tuicr="$quoted_tuicr$(tuicr_quote_args "${tuicr_args[@]+"${tuicr_args[@]}"}")"

  # Optional --stdout capture: skips tuicr's save & copy confirm dialog on
  # exit and writes the exported review straight to a file we print below.
  local output_file=""
  local use_stdout=false
  if tuicr_stdout_supported; then
    output_file=$(mktemp /tmp/tuicr-output.XXXXXX)
    # Unquoted on purpose: `herdr pane run` re-escapes single quotes, so a
    # quoted path reaches the pane's shell as an unterminated string. mktemp
    # paths contain no spaces or quotes, so no quoting is needed.
    quoted_tuicr="$quoted_tuicr --stdout > $output_file"
    use_stdout=true
    log_info "Using --stdout mode (output will be captured)"
  else
    log_warn "tuicr --stdout not supported, output will be copied to clipboard"
  fi

  local completion_suffix="_DONE_$$_${RANDOM}__"
  local completion_token="__TUICR${completion_suffix}"
  # `herdr pane run` injects this string into the pane's *interactive* shell,
  # which is not necessarily bash: `$?` and `VAR=value` are both parse errors
  # under fish. Wrap the payload in `bash -c` so the pane's shell only has to
  # forward one single-quoted argument -- single-quote semantics are identical
  # in bash, zsh and fish. bash (not sh) because $quoted_tuicr carries bash's
  # printf %q quoting, which can emit non-POSIX $'...' forms.
  # $completion_suffix needs no quoting: it is built from $$ and $RANDOM, so it
  # is digits and underscores by construction.
  local inner_script

  # $quoted_tuicr may itself contain a `'` (e.g. a -r revset with an
  # apostrophe, %q-escaped as \' for bash's own parsing). Embedding that raw
  # into the outer single-quoted argument below would close it early. Escape
  # every `'` as '\'' (close, escaped literal quote, reopen) so the pane's
  # shell reproduces $inner_script byte-for-byte as bash -c's one argument.
  local quoted_herdr quoted_pane quoted_status quoted_token
  printf -v quoted_herdr '%q' "$HERDR_BIN"
  printf -v quoted_pane '%q' "$new_pane_id"
  completion_file=$(mktemp /tmp/tuicr-status.XXXXXX)
  printf -v quoted_status '%q' "$completion_file"
  printf -v quoted_token '%q' "$completion_token"
  # Keep pane cleanup alive if the agent stops waiting.
  inner_script="$quoted_tuicr; tuicr_status=\$?; printf \"%s\\n\" \"\$tuicr_status\" > $quoted_status; printf \"\\n%s:%s\\n\" $quoted_token \"\$tuicr_status\"; (sleep 1; $quoted_herdr pane close $quoted_pane >/dev/null 2>&1) >/dev/null 2>&1 &"
  local escaped_inner_script="${inner_script//\'/\'\\\'\'}"

  local pane_command
  pane_command="bash -c '$escaped_inner_script'"

  "$HERDR_BIN" pane run "$new_pane_id" "$pane_command" >/dev/null

  if [[ -n "$ready_file" ]]; then
    local attempt
    for ((attempt = 0; attempt < 160; attempt++)); do
      [[ -s "$ready_file" || -s "$completion_file" ]] && break
      sleep 0.1
    done
    if [[ -s "$ready_file" ]]; then
      local restored warning
      restored=$("$JQ_BIN" -r '.restored' "$ready_file")
      warning=$("$JQ_BIN" -r '.warning' "$ready_file")
      [[ "$restored" == "0" ]] || log_info "Restored $restored unchanged reviewed files"
      [[ -z "$warning" ]] || log_warn "$warning"
    else
      log_warn "Review readiness was not reported; carry-forward may have been skipped"
    fi
    rm -f "$ready_file"
    ready_file=""
  fi

  log_info "tuicr is running in pane $new_pane_id"
  log_info "Waiting for tuicr to exit..."

  while [[ ! -s "$completion_file" ]]; do
    sleep 0.2
  done

  local tuicr_status=""
  IFS= read -r tuicr_status < "$completion_file" || true
  rm -f "$completion_file"
  completion_file=""
  if [[ ! "$tuicr_status" =~ ^[0-9]+$ ]]; then
    log_error "Could not read tuicr exit status from status file"
    return 1
  fi

  "$HERDR_BIN" pane close "$new_pane_id" >/dev/null 2>&1 || true
  new_pane_id=""

  if [[ "$tuicr_status" -eq 0 ]]; then
    log_info "tuicr finished"
  else
    log_error "tuicr exited with status $tuicr_status"
  fi

  tuicr_report_stdout_output "$use_stdout" "$output_file"

  return "$tuicr_status"
}

main() {
  if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    usage
    exit 0
  fi

  if [[ "${HERDR_ENV:-}" != "1" ]]; then
    log_error "Not running inside a Herdr-managed pane"
    echo "Run your coding agent inside Herdr, then invoke the tuicr skill again."
    exit 1
  fi

  require_command "$HERDR_BIN" "Herdr"
  require_command "$JQ_BIN" "jq"
  require_command "tuicr" "tuicr"

  tuicr_parse_args "$@"
  local target_dir="$TUICR_TARGET_DIR"
  if [[ ! -d "$target_dir" ]]; then
    log_error "Directory not found: $target_dir"
    exit 1
  fi
  target_dir=$(cd "$target_dir" && pwd)

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  launch_tuicr_pane "$target_dir" "${TUICR_PASSTHROUGH_ARGS[@]+"${TUICR_PASSTHROUGH_ARGS[@]}"}"
}

main "$@"
