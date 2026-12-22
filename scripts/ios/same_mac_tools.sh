#!/usr/bin/env bash
# The testers' tools on the Mac that built the app. No secret is in this step.
# Two versions of AXe, both pinned by checksum: 2.2.0 is the one that taps on iOS 18; which of the
# two taps on iOS 27 is tried by same_mac.sh on a real Simulator before any tester starts.
set -euo pipefail
get() { # version sha256
  curl -fsSL -o axe.tgz "https://github.com/cameroncooke/AXe/releases/download/v$1/AXe-macOS-homebrew-v$1.tar.gz"
  echo "$2  axe.tgz" | shasum -a 256 -c -
  local d="$RUNNER_TEMP/axe-$1"
  mkdir -p "$d" && tar xzf axe.tgz -C "$d" && rm axe.tgz
  codesign --force --sign - --timestamp=none "$d/Frameworks/FBControlCore.framework" "$d/Frameworks/FBSimulatorControl.framework" "$d/axe"
}
get 2.2.0 66a8696752fe14266a111a231510ac233ce113ba39585aecf945b1e93ee899c1
get 2.3.0 557bdd7b2b97e1f84ec316e45ab5614f00f37b43f20283a23a50173d039d6c8e
python3 -m pip install -q --break-system-packages pillow
npm install -g --silent "@anthropic-ai/claude-code@$CLAUDE_CODE_VERSION"
echo "Versions: macOS $(sw_vers -productVersion), $(xcodebuild -version | head -1), Claude Code $(claude --version)" | tee -a "$GITHUB_STEP_SUMMARY"
