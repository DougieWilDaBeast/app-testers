# This copy: hardened app testers for Will's phone apps

A frozen copy of [pierridotite/mobile-agent-testers](https://github.com/pierridotite/mobile-agent-testers)
(MIT, see LICENSE and NOTICE) at the upstream commit in `UPSTREAM_COMMIT`, read line by line
before copying. Upstream changes are not pulled in automatically: update only after reading the diff.

The repo is public so GitHub's runners (including the macOS ones for iOS) are free. Everything an
outsider could see is kept to run names, timings and step names.

## What was changed from upstream

| Risk | What this copy does |
|---|---|
| Someone else starts a run, or a pushed branch reads the secrets | Only `workflow_dispatch` (people with write access). Every run waits for Will's approval (environment `approve`). All secrets are environment secrets in `testers`, which only the `main` branch can use. |
| Outside pull requests run code | Every other workflow (tests on pull requests, Pages, releases) is deleted. Fork pull request workflows need approval in the repo settings. |
| The private app repo's name shows in logs | Runs take `app: burnpage`; the repo name comes from the `APP_REPO_BURNPAGE` secret, masked in logs. |
| The app build leaks | Fetched with a fine-grained read-only token limited to the app repos (`SOURCE_REPO_TOKEN`). The APK / Simulator app is encrypted before upload and deleted by the `cleanup` job when the testers finish (1-day expiry as a backstop). |
| Screenshots, reports and build logs are public | Encrypted to `results_public.pem` before upload (upstream design). The private key is not in this repo. Results expire after 3 days; `scripts/collect_and_delete.sh` deletes the whole run after decrypting. |
| A third-party action is changed under us | Every action is pinned to a commit SHA. |
| Model spend | Dedicated Anthropic API key with its own spend limit, in the `testers` environment only. |

Upstream already: agents get only adb / simulator tools and can write only to `results/`; scripts are
restored from git before anything runs after the agent; analytics hosts are blocked in the phones;
the app id read from the build is checked before it reaches a shell.

## One-time setup (Will, in GitHub settings)

1. **Environments** (Settings > Environments): `approve` with Will as required reviewer; `testers`
   with deployment branches limited to `main`.
2. **Secrets in `testers`**: `ANTHROPIC_API_KEY`, `ARTIFACT_PASSPHRASE`, `SOURCE_REPO_TOKEN`,
   `APP_REPO_BURNPAGE` (= `DougieWilDaBeast/burn-notes`), one `APP_REPO_<NAME>` per further app.
3. **Actions settings** (Settings > Actions > General): allow GitHub actions plus the pinned
   `reactivecircus/android-emulator-runner` and `gradle/actions`; fork pull request workflows:
   require approval for all outside collaborators; workflow permissions: read-only, no pull request
   creation.
4. Make the repo public only after 1-3.

## A run

```
gh workflow run agent-testers.yml -f app=burnpage -f app_dir=. -f app_id=com.willtoforge.burnnotes \
  -f framework=expo -f android_personas=anna,malik -f ios_personas=clara,jonas
```

Approve it in the Actions tab, then after it finishes:

```
bash scripts/collect_and_delete.sh <run id> <path to results_private.pem>
```

## Changes after the copy (16 Dec 2026, Eisenhower Matrix / Expo SDK 58)

| Change | Why |
|---|---|
| `build-android` and `build-ios` use Node 22 (was 20), PR #1 | Expo SDK 58 / React Native 0.88 need Node ^22.13, and Node 20 is end of life |
| `build-ios` Xcode pick: tried newest below 26.3 (PR #2), then Xcode 16 (PR #3). Now Xcode 26.0 by default, with the `IOS_XCODE` repo variable to override | Xcode 26.3 (run 4) stops on a Swift data-race error in `expo-modules-jsi` 58.0.23 (`JavaScriptObject.swift:946`). Xcode 26.2 (run 5) also failed. Xcode 16.4 (run 7) has Swift tools 6.1, where Expo needs 6.2 |
| `build-ios` runs on GitHub's `xcode-27` runner image (macOS 27, Apple Silicon) with Xcode 27 by default (`IOS_XCODE` still overrides) | Run 8 (burnpage, also Expo SDK 58) failed on Xcode 26.0.1 with the same `expo-modules-jsi` data-race error, so every Xcode 26 fails. EAS builds these apps with Xcode 27 |
| iOS testers install AXe v2.2.0 from its release archive, checked against the SHA-256 in its Homebrew formula (was `brew install` of whatever is newest) | AXe v2.3.0 refuses every tap on the iOS 18 simulators the personas use ("The input was refused. No input was sent."), so every iPhone tester in runs 2, 9 and 10 stopped on the first screen. A pinned version also can't change under us next to the API key |
| Claude Code (npm) is pinned for every job (`CLAUDE_CODE_VERSION`), and the iOS testers' Xcode is pinned (16.4 on macos-15, 27 on xcode-27; repo vars IOS_SIM_XCODE / IOS_XCODE) | A new release can't break a run or run beside the API key unseen. Each iOS job writes its macOS, Xcode, AXe and Claude Code versions to the run summary |
| An iOS persona's `ios` version picks its Mac: 27 runs on the xcode-27 image, older ones on macos-15. noah is now an iOS 27 iPhone | The other iOS personas keep the iOS 18 simulators that are known to work with AXe 2.2.0 |
| iOS screens: the device's real point scale comes from its simulator profile, and an iPhone-only app on an iPad has its positions moved into the phone-sized window | jonas (iPad) got a 546-point-wide screenshot for an 820-point screen and missed every tap |
| iOS typing checks the text reached the field; text with accents or other scripts is never typed key by key (it was stripped), the tester is told to long-press and Paste | |
| Brief: don't start iOS purchases or trials (Apple sign-in can't be finished), and run each command on its own (joined commands are blocked) | Runs 9 and 10 |
| The Simulator .app is built "Sign to Run Locally" (identity -), falling back to unsigned (scripts/build/ios.sh) | Unsigned, Keychain saves fail (run 11). Re-signing with codesign --entitlements made the Simulator kill the app at launch (run 12, Code Signature Invalid) |
| iOS 27 personas: none for now (noah back on iOS 18) | Run 11 on xcode-27: simctl screenshots failed and the simulator took 9 minutes to boot; screen.py now prints the screenshot error |
| `screen.py` (Android and iOS) prints `SAME SCREEN` when nothing changed since the last look (`scripts/same_screen.py`), and `type.py` on Android reads the field back | Ideas from phone assistants like zerotap (toolbox: phone agent playbook). A dead tap is often a real bug, and testers used to repeat it without noticing |
| `briefs/task.md` + `scripts/count_actions.py`: one task, taps counted by the tools, shown in SUMMARY.md and compare.py. The task goes in the existing `bug_report` input (25-input limit) | A number to follow from one release to the next (`docs/one-task.md`) |
| Persona `nadia` and `device.interrupt`: a text message after 8 actions, a call after 16 (`scripts/android/interrupt.sh`) | Real phones interrupt, the emulators never did |
| Encrypted build logs are kept for a day | When `build-ios` failed, `cleanup` deleted the only log within seconds |
| Android animations stay on for `briefs/burn.md` (PR #11); off for every other run | With animations off an app sees reduced motion: two rounds of testers (runs 31 and 37) went through a falling-ash ending that their phones could never show |
| iOS personas written `clara@27` are tested in `build-ios` itself, one after another, on the Mac that built the app (iOS 27, closest current phone). Without `@27` nothing changes | 20 to 22 Dec: the build got a Mac in 7 of 13 tries, the testers' second Mac (`macos-15`) came in 2 of 15. **Cost:** the AI key is then used on a Mac where the app's npm packages and pods ran their install scripts. It goes only to the one step that runs the testers, after the build's processes are stopped and the app's source is deleted; those packages could still have left something behind. Keep the key's spend limit low |
| `build-ios` asks for a Mac up to four times in one approved run (`build-ios-2` to `-4`, same steps through a YAML anchor) | GitHub drops a job after 15 minutes without a Mac, and run 40 ended there. Before each new try `scripts/mac_again.sh` reads GitHub's own message on the last one and goes on only if it says there was no Mac (an `if:` on the job's result never started the second try in run 41), so a build that failed or a tester that ran is never repeated. One approval then covers up to an hour of waiting |
| iOS 27 Simulators start with about 60 background services off (`scripts/ios/quiet_sim.sh`), and a tester only starts once its phone answers quickly (`wait_ready.py`) | Run 43, the first on one Mac: taps work with AXe 2.2.0, but three of four testers gave up because reading the screen took over a minute. Siri and Apple Intelligence services were crashing and restarting all along |
| A phone's screen is only read once AXe can read its displays, before anything else is asked of it, and one that doesn't get there in 5 minutes is restarted, at most twice (`wait_ready.py`) | Run 45: the tap check came first, while the three phones were still starting. No tester began |
| Security check, 23 Dec 2026: no checkout keeps GitHub's token in `.git/config`; a tester that could not work (key refused, no credit, usage limit, no result) ends red; `cleanup` ends red when it can't list or delete an app build | The app's build runs other people's install scripts, and runs with nothing tested looked like passes. A `@27` tester on the build's Mac still shows only a warning, because red there would stop the other iPhone testers |
| `@27` testers also get `bug_report` and follow `briefs/reproduce.md`. The report is written before the app's source is fetched | Run 48, 1 Jan 2027: the iPhone tester explored the app and never saw the four named checks, because only testers with a Mac of their own got them. The report step can use `SOURCE_REPO_TOKEN`, so it runs before any of the app's code |
| A test iPhone that AXe has locked is unlocked by our own tools (`scripts/ios/unlock.py`), and why it locked is kept with the results in `tool_locks.jsonl` | Runs 47 and 51: on a busy Mac AXe couldn't tell if a key was still down, wrote a lock file and refused every later tap, so noah stopped early twice and clara once. AXe says to check the phone and delete the file. These Simulators are thrown away after one tester, so the tools do it, for that phone's own lock only. The tester still may not. A tap is never repeated by itself |

Notes for the next app or person:
- A tester says the app froze? The emulators draw about one frame a second, and a heavy shader can hold the first opening of a screen for 20 to 40 s. A tap during that brings "isn't responding". Compare with older runs and a real phone before you log it as an app bug. `record_video` shows the length of a stall.
- Briefs that judge an animation need animations on: add the brief to the `disable-animations` line in the workflow.
- Check the app's Expo SDK before a run. SDK 58 needs Node 22, and it builds on EAS with the iOS 27.1 SDK (Xcode 27). `build-ios` therefore runs on `xcode-27` (generally available since Oct 2026). The `ios` tester job stays on `macos-15`, because a Simulator build runs there fine.
- To read a failed build, download `build-log-ios` (`gh api repos/<repo>/actions/runs/<id>/artifacts`, then `.../artifacts/<artifact id>/zip`) and decrypt it like the results (`scripts/collect.sh` method).
- The workflow is at GitHub's limit of 25 `workflow_dispatch` inputs, so new settings go in repo variables (like `IOS_XCODE`), not inputs.
- The public job logs show only step names, the selected Xcode and timings. Everything from the build stays encrypted.
- iPhone testers often get no Mac in busy hours: GitHub's free Macs ran short on 22 Dec 2026, and a tester that waits 15 minutes is dropped. "No Mac" says nothing about the app. Start Android and iPhone as separate runs, so one doesn't hold up the other, and try iPhone again at a quieter time.
- For testers that were dropped, start a new run. "Re-run failed jobs" can't work once the run has deleted its app build.
- Read each persona's `goal` in `personas.json` before testing another app. Some were written for one app (`helga` is asked to burn a note), and that tester then looks for something the app doesn't have.
- **What these testers can't tell you.** Checks on real phones on 24 Dec 2026 found things simulated ones had missed: a taller keyboard covered a text box, and speed on a long list. Before a release, also try one slow phone and one with another keyboard. Heat, battery, sounds, fingerprint, camera and speech need a real device and a person too.
- **Own graphics code (shaders) needs a real iPad or iPhone.** On 24 Dec 2026 a real iPad refused a shader that Android phones and an iOS 18 Simulator had drawn without trouble: the picture was simply missing. A newer iPhone, whose screen shows a wider range of colours (P3), drew the corrected one scrambled while the iPad was right. When a tester reports a missing or black picture on iOS 27, do not put it down to the Simulator: that report was the same fault. Look for "Compiler failed to build request" in the log.
- An old phone may be 32-bit only: build it a copy with `armeabi-v7a`. The builds made here for the testers don't show that fault.

## Godot games (17 Dec 2026, The Proving Ground)

`framework=godot` builds a debug APK of a Godot 4 project for the x86_64 emulator
(`scripts/build/godot_android.sh`). It needs nothing from the game's repo but `project.godot`: it adds
its own throwaway export preset, signs with a debug key made in the job, and downloads Godot and its
Android template from Godot's releases, checked against pinned SHA-512s (kept between runs in the
`~/.godot-ci` cache). Android only; iPhone for Godot is not set up.

```
gh workflow run agent-testers.yml -f app=provingground -f app_dir=. -f framework=godot \
  -f app_id=com.testers.godotgame -f android_personas=anna -f ios_personas=none
```

Pass `framework=godot` by name (not `auto`): the emulator then uses `-gpu swangle_indirect`, because
Godot's canvas shaders need more uniforms than plain SwiftShader gives. The phone's text size doesn't
change Godot's text. Secrets: `APP_REPO_PROVINGGROUND` =
`douglas-brothers-projects/the-proving-grounds`, and `SOURCE_REPO_TOKEN` must be able to read it.

**Button names (23 Dec 2026).** From Godot 4.8, test builds list the buttons and texts on the screen by
name, so `screen.py` prints them like any other app's. The build turns on Godot's accessibility support
(`accessibility/general/accessibility_support=1`; by default it only works while a screen reader runs) and
adds `scripts/build/godot_names.gd`, which reports how far the game shifts its canvas. `screen.py` moves
the positions by that much: without it, on a 2280x1080 phone, a tap on "Settings" opened "The 300". Both
go into the throwaway checkout, never into the game.

What still needs the picture: controls the game draws itself (listed without a name, or not at all),
things added to a screen that is already up (the "Set up my facility" button on the intro's last page is
not listed in any of three looks, though it works; why is not known, so `screen.py` says the list can miss things),
layers that don't follow the viewport, a screen that prints `NO ELEMENT LIST` (still loading, or never
still), and everything in Godot 4.7 and older. A crash that mentions `accesskit` comes from the list, not
from the game: check it on a build without the setting before you log it.
