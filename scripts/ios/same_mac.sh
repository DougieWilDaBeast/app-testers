#!/usr/bin/env bash
# The iPhone testers one after another on the Mac that built the app (personas written "clara@27").
# Env: ROWS (rows of scripts/matrix.py as JSON), APP_ID, BRIEF, MODEL, BLOCK_HOSTS and the AI key.
# Each tester's results are encrypted into results.ios/ as soon as it finishes.
set -uo pipefail
ROOT=$PWD
# Nothing of the build may stay beside the AI key: its background processes, the app's source, its log.
for p in node ruby java watchman gradle; do pkill -9 -x "$p" 2>/dev/null || true; done
rm -rf src results results.enc app; mkdir -p app results.ios
tar xzf app-ios.tgz -C app || { echo "::error::no app to test"; exit 1; }
field() { python3 -c 'import json,os,sys; print(json.loads(os.environ["ROW"]).get(sys.argv[1], ""))' "$1"; }
N=$(python3 -c 'import json,os; print(len(json.loads(os.environ["ROWS"])))')
AXE=""; DONE=0
for i in $(seq 0 $((N - 1))); do
  ROW=$(I=$i python3 -c 'import json,os; print(json.dumps(json.loads(os.environ["ROWS"])[int(os.environ["I"])]))'); export ROW
  PERSONA=$(field persona); export PERSONA
  THEME=$(field theme); LOCALE=$(field locale); GEO=$(field geo); TEXT_SIZE=$(field text_size)
  INCREASE_CONTRAST=$(field increase_contrast); REDUCE_MOTION=$(field reduce_motion); COLOR_FILTER=$(field color_filter)
  MODEL_NAME=$(field simulator); IOS_MAJOR=$(field ios)
  export THEME LOCALE GEO TEXT_SIZE INCREASE_CONTRAST REDUCE_MOTION COLOR_FILTER MODEL_NAME IOS_MAJOR
  # What the last tester left would mislead this one
  rm -rf results results.enc "$RUNNER_TEMP"/{screen_scale,width_points,same_screen.json,warmup,sim.env}
  # The report to reproduce goes with each tester's results, as on a Mac of its own
  if [ -f bug_report.md ]; then mkdir -p results && cp bug_report.md results/; fi
  START=$(date +%s); touch "$RUNNER_TEMP/started"
  echo "$PERSONA: starting the Simulator"
  if ! bash scripts/ios/boot_sim.sh; then echo "::warning::$PERSONA: the Simulator didn't start"; continue; fi
  UDID=$(grep '^UDID=' "$RUNNER_TEMP/sim.env" | cut -d= -f2-); DEVICE=$(grep '^DEVICE=' "$RUNNER_TEMP/sim.env" | cut -d= -f2-)
  export UDID DEVICE
  echo "$PERSONA: $DEVICE ready after $(( $(date +%s) - START )) s"
  if ! python3 scripts/ios/wait_ready.py "$RUNNER_TEMP/axe-${AXE:-2.2.0}/axe" "$UDID"; then
    echo "::error::$PERSONA was not started: the Simulator is never ready to be used"
    xcrun simctl shutdown "$UDID" 2>/dev/null; xcrun simctl delete "$UDID" 2>/dev/null; continue
  fi
  if [ -z "$AXE" ]; then   # once per run, before any model credit is spent
    for v in 2.2.0 2.3.0; do
      if python3 scripts/ios/tap_check.py "$RUNNER_TEMP/axe-$v/axe" "$UDID"; then AXE=$v; break; fi
      echo "AXe $v doesn't tap on $DEVICE"
    done
    if [ -z "$AXE" ]; then   # no model credit spent; the next tester's phone may do better
      echo "::error::No version of AXe can tap on $DEVICE: $PERSONA was not started"
      xcrun simctl shutdown "$UDID" 2>/dev/null; xcrun simctl delete "$UDID" 2>/dev/null; continue
    fi
    echo "Using AXe $AXE"; export PATH="$RUNNER_TEMP/axe-$AXE:$PATH"
  fi
  bash scripts/ios/run_agent.sh || echo "::warning::$PERSONA: the tester stopped early"
  mkdir -p "results/$PERSONA/crash"
  find "$HOME/Library/Logs/DiagnosticReports" -maxdepth 1 -type f -name '*.ips' -newer "$RUNNER_TEMP/started" 2>/dev/null \
    | head -20 | while IFS= read -r f; do cp -P "$f" "results/$PERSONA/crash/"; done
  cd "$ROOT" && git checkout -q -- scripts results_public.pem   # the agent can write: use our own scripts
  bash scripts/encrypt_results.sh "$PERSONA" && mv results.enc/* results.ios/ && DONE=$((DONE + 1))
  xcrun simctl shutdown "$UDID" 2>/dev/null; xcrun simctl delete "$UDID" 2>/dev/null
  echo "$PERSONA: done after $(( ($(date +%s) - START) / 60 )) minutes"
done
echo "$DONE of $N testers finished"
[ "$DONE" -eq "$N" ]
