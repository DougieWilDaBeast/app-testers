#!/usr/bin/env bash
# Hardened copy: download and decrypt a run's results, then delete the whole run from GitHub
# (logs and remaining artifacts), so nothing about it stays on the public repo.
# Usage: bash scripts/collect_and_delete.sh <run_id> <private_key.pem> [out_dir]
set -euo pipefail
RUN=$1; KEY=$2; OUT=${3:-runs/$1}
REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
bash "$(dirname "$0")/collect.sh" "$RUN" "$KEY" "$OUT"
ls "$OUT"/*/results >/dev/null 2>&1 || { echo "Nothing decrypted: the run is kept so you can retry"; exit 1; }
gh api -X DELETE "repos/$REPO/actions/runs/$RUN" && echo "Run $RUN deleted from GitHub (logs and artifacts)"
