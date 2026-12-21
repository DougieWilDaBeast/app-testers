#!/usr/bin/env bash
# A phone that is never quiet: while the agent works, a text message arrives, then a call that
# rings for a while and gives up. Started in the background by run_agent.sh for a persona with
# "interrupt": true. It goes by what the agent did (its notes), not by the clock, so both land
# in the middle of the test whatever the speed of the model.
# Usage: interrupt.sh <actions.tsv> <file that says what was sent>
set -uo pipefail
LOG=$1 SENT=$2
SMS_AT=${INTERRUPT_SMS_AT:-8} CALL_AT=${INTERRUPT_CALL_AT:-16} RING=${INTERRUPT_RING:-25} POLL=${INTERRUPT_POLL:-2}
FROM=5550142   # 555-01xx numbers are reserved for fiction
done_so_far() { local n; n=$(grep -cE $'^[0-9]+\t(type\t|adb\tshell\tinput)' "$LOG" 2>/dev/null); echo "${n:-0}"; }
wait_for() { while [ "$(done_so_far)" -lt "$1" ]; do sleep "$POLL"; done; }
: > "$SENT"
wait_for "$SMS_AT"
adb emu sms send "$FROM" "Are you still coming tonight?" >/dev/null 2>&1 && echo "sms after $(done_so_far) actions" >> "$SENT"
wait_for "$CALL_AT"
if adb emu gsm call "$FROM" >/dev/null 2>&1; then
  echo "call after $(done_so_far) actions" >> "$SENT"
  sleep "$RING"
  adb emu gsm cancel "$FROM" >/dev/null 2>&1   # does nothing when the agent already declined it
fi
