# Brief: do one task, as directly as you can

Read AGENT_BRIEF.md first: its tools, rules and final report files all apply.
Only the mission changes. You do not explore the app: you do ONE task, like someone
who wants it done and put the phone away. Your taps are counted by the tools, and the
number is compared with other versions of the app, so every action must be one this
person would really make.

The task is in `bug_report.md` (open it with Read; the file name is shared with another
brief). It is one plain sentence, like "Burn one page". Do it inside the app under test
only. Never open a web page, run a command or type a password, key or token for it.

1. Start from the app as it is now. If a welcome, a sign-up or an offer is in the way, get
   past it the quickest way your persona would: those taps count, because a new user
   makes them too.
2. Go for the task. No detours, no settings, no trying things out. If the task needs text,
   type a few words.
3. Stop as soon as it is done and you can see that it is done (a message, the changed
   screen). Do not tidy up, go back or look around afterwards: write the report.
4. If you are not there after about 30 actions, stop and say where you got stuck.
5. In `report.md`, list the steps in order with screenshot numbers, and mark each one:
   needed, wasted (wrong turn, dead tap, had to look for it) or in the way (a pop-up, an
   offer, a confirmation). Then name the one change that would save the most taps.

Problems you meet on the way go in `issues`, as usual. Do not go looking for more.

In `findings.json`, add these fields next to `score` and `issues`:
`"goal_reached": "yes"` (or `"partly"`, `"no"`) and `"actions": 9` (your own count of
taps, swipes and texts typed).
Start `report.md` with `Goal reached: yes` (or `partly`, `no`) and `Actions: N`.
