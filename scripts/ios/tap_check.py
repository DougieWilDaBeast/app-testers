"""Does this version of AXe read and tap on the booted Simulator? Opens Apple's Settings app, taps
General (or Accessibility) and checks that the screen changed. Exit 0 = yes.
Usage: python3 scripts/ios/tap_check.py <axe binary> <udid>"""
import json
import subprocess
import sys
import time

NAMES = ("General", "Accessibility")


def find(tree, names=NAMES):
    """Centre of the first element with one of these names, or None."""
    todo = list(tree) if isinstance(tree, list) else [tree]
    while todo:
        n = todo.pop(0)
        if not isinstance(n, dict):
            continue
        f = n.get("frame") or {}
        if (n.get("AXLabel") or "").strip() in names and f.get("width", 0) > 0:
            return round(f["x"] + f["width"] / 2), round(f["y"] + f["height"] / 2)
        todo += n.get("children") or []
    return None


def main(axe, udid):
    def run(*a):
        return subprocess.run(a, capture_output=True, text=True, timeout=90)

    def look():
        out = run(axe, "describe-ui", "--udid", udid)
        try:
            return json.loads(out.stdout)
        except json.JSONDecodeError:
            print("can't read the screen:", (out.stderr or out.stdout)[-200:].strip())
            return None

    run("xcrun", "simctl", "terminate", udid, "com.apple.Preferences")
    run("xcrun", "simctl", "launch", udid, "com.apple.Preferences")
    before = spot = None
    for _ in range(6):   # a fresh Simulator can take a while to open its first app
        time.sleep(8)
        before = look()
        spot = find(before) if before else None
        if spot:
            break
    if not spot:
        print("found no General or Accessibility row in Settings")
        return 1
    tap = run(axe, "tap", "-x", str(spot[0]), "-y", str(spot[1]), "--udid", udid)
    time.sleep(5)
    after = look()
    run("xcrun", "simctl", "terminate", udid, "com.apple.Preferences")
    if after is None or after == before:
        print("the tap changed nothing:", (tap.stderr or tap.stdout)[-200:].strip())
        return 1
    print("taps work")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
