#!/usr/bin/env bash
# Creates and boots the persona's Simulator with its language; leaves UDID and DEVICE in $RUNNER_TEMP/sim.env.
# Env: MODEL_NAME, IOS_MAJOR, LOCALE
set -e
# Software keyboard on screen, like a real phone
defaults write com.apple.iphonesimulator ConnectHardwareKeyboard -bool false
python3 scripts/ios/create_sim.py "$MODEL_NAME" "$IOS_MAJOR" > "$RUNNER_TEMP/sim.env"
UDID=$(grep '^UDID=' "$RUNNER_TEMP/sim.env" | cut -d= -f2)
xcrun simctl boot "$UDID" && xcrun simctl bootstatus "$UDID" -b >/dev/null
d() { xcrun simctl spawn "$UDID" defaults write "$@"; }
L="${LOCALE:-en-US}"
d -g AppleLanguages -array "$L"; d -g AppleLocale -string "${L/-/_}"
# Synthetic key events are US key codes: keep a US QWERTY layout,
# otherwise on AZERTY "a" becomes "q" and Cmd+A becomes Cmd+Q (quits the app)
d -g AppleKeyboards -array "en_US@sw=QWERTY;hw=US"
d com.apple.Preferences KeyboardLastUsed -string "en_US@sw=QWERTY;hw=US"
for k in KeyboardAutocapitalization KeyboardAutocorrection KeyboardPrediction KeyboardCheckSpelling; do d com.apple.Preferences $k -bool NO; done
# No keyboard tips on first typing ("slide to type"): recent iOS reads com.apple.keyboard.preferences
for k in DidShowContinuousPathIntroduction KeyboardDidShowProductivityTutorial DidShowGestureKeyboardIntroduction; do
  d com.apple.Preferences $k -bool YES; d com.apple.keyboard.preferences $k -bool YES
done
[ "$IOS_MAJOR" -lt 27 ] || bash scripts/ios/quiet_sim.sh "$UDID"   # takes effect with the restart below
xcrun simctl shutdown "$UDID" && xcrun simctl boot "$UDID" && xcrun simctl bootstatus "$UDID" -b >/dev/null
