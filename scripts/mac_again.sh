#!/bin/bash
# Did the last build try end because GitHub had no Mac for it? Writes again=1 if so.
# GitHub calls such a job "cancelled", the same as one that a person stopped, and run 41 showed that
# an `if:` on the job can't tell them apart. The message GitHub leaves on the job can.
# Needs REPO, RUN, LAST (the job's name, e.g. build-ios-2), GH_TOKEN and GITHUB_OUTPUT.
set -euo pipefail
job=$(gh api "repos/$REPO/actions/runs/$RUN/jobs?per_page=100" --jq ".jobs[] | select(.name == \"$LAST\") | .id")
why=$(gh api "repos/$REPO/check-runs/$job/annotations" --jq '.[].message')
case "$why" in
  *"not acquired by Runner"*) echo "$LAST got no Mac: asking again"; echo "again=1" >> "$GITHUB_OUTPUT" ;;
  *) echo "$LAST ended for another reason: not asking again" ;;
esac
