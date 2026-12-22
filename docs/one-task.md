# Count the taps of one task

One plain sentence, done as directly as the persona can, and the number of taps it took. Follow that number from one release to the next: "Burn one page" in 9 taps, then in 5.

```
gh api -X POST repos/<owner>/<testers repo>/actions/workflows/agent-testers.yml/dispatches -f ref=main \
  -f 'inputs[app]=burnpage' -f 'inputs[app_dir]=.' -f 'inputs[app_id]=com.willtoforge.burnnotes' -f 'inputs[framework]=expo' \
  -f 'inputs[brief]=briefs/task.md' -f 'inputs[bug_report]=Write a short note and burn it' \
  -f 'inputs[android_personas]=malik' -f 'inputs[ios_personas]=noah'
```

The sentence goes in `bug_report`, because the workflow has no room for another input. **It is public**, like every input: don't name an unreleased feature.

- `taps.json` in each tester's results holds the count (`taps`, `swipes`, `typed`, `keys`, `total`). The tools note it ([scripts/count_actions.py](../scripts/count_actions.py)), not the agent. Long presses count as taps, and so do misses.
- `SUMMARY.md` shows it as "Taps counted". `python3 scripts/compare.py <old run> <new run>` shows both and the change.
- `checks.tsv` holds what the tools told the tester: `same screen` (nothing changed since the last look) and, on Android, `typed` with the result of the typing check.
- `report.md` says which steps were needed, wasted or in the way, and the one change that would save the most taps.

Use the same sentence, personas and model each time. An agent wanders a little, so run it twice before you believe a small gap.
