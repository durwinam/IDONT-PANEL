#!/usr/bin/env bash
# Run acme.sh --issue while treating its explicit "Domains not changed" skip
# response as a reusable-certificate state. All other failures remain fatal.
run_acme_issue_or_reuse() {
  if (($# == 0)); then
    echo "run_acme_issue_or_reuse requires an ACME command" >&2
    return 2
  fi
  local output rc
  if output="$("$@" 2>&1)"; then
    [[ -z "$output" ]] || printf '%s\n' "$output"
    return 0
  else
    rc=$?
    [[ -z "$output" ]] || printf '%s\n' "$output"
    if grep -Fqi 'Domains not changed' <<<"$output" && \
       grep -Eqi 'Skipping\. Next renewal time is:' <<<"$output"; then
      printf '%s\n' "Existing ACME certificate is unchanged; continuing to install/reuse it."
      return 0
    fi
    return "$rc"
  fi
}
