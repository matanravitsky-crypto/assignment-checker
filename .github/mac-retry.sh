#!/usr/bin/env bash
# Runs the jobs of a "Mac" workflow run again when GitHub had no Mac machine for them (workflows/mac-retry.yml says why).
# A job that ran and failed (a test, connect.sh) is never run again: that is the code, and it stays red.
#   bash .github/mac-retry.sh <owner/repo> <run id>      DRY_RUN=1 only says what it would do
set -euo pipefail
repo=$1
run=$2

no_mac=()
other=()
while read -r id name; do
  [ -n "$id" ] || continue
  if gh api "repos/$repo/check-runs/$id/annotations" -q '.[].message' | grep -q "not acquired by Runner"; then
    no_mac+=("$id")
    echo "$name: GitHub had no Mac for it"
  else
    other+=("$id")
    echo "$name: ran and failed, not run again"
  fi
done < <(gh api "repos/$repo/actions/runs/$run/jobs" \
  -q '.jobs[] | select(.conclusion == "failure" or .conclusion == "cancelled" or .conclusion == "timed_out") | "\(.id) \(.name)"')

if [ ${#no_mac[@]} -eq 0 ]; then
  echo "nothing to run again"
  exit 0
fi

# Only the newest commit of the branch: an older one was replaced by a newer push (or the branch is gone, merged)
read -r sha branch < <(gh api "repos/$repo/actions/runs/$run" -q '"\(.head_sha) \(.head_branch)"')
now=$(gh api "repos/$repo/branches/$branch" -q .commit.sha 2>/dev/null || true)
if [ "$now" != "$sha" ]; then
  echo "$branch is no longer at ${sha:0:7}: not run again"
  exit 0
fi

if [ ${#other[@]} -eq 0 ]; then
  echo "running the failed jobs of run $run again"
  [ -n "${DRY_RUN:-}" ] || gh api -X POST "repos/$repo/actions/runs/$run/rerun-failed-jobs"
else
  # one job at a time: GitHub refuses a second while the first runs; its end brings this here again
  echo "running job ${no_mac[0]} of run $run again"
  [ -n "${DRY_RUN:-}" ] || gh api -X POST "repos/$repo/actions/jobs/${no_mac[0]}/rerun"
fi
