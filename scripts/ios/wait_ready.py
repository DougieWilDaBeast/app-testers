"""Waits until a freshly booted Simulator can be used: AXe can read its displays, then its screen
twice in a row within FAST seconds. Restarts it when that doesn't come, at most twice. Exit 0 = ready.
A phone that never gets there would only cost a tester's AI credit (run 43), and one that is asked
too early makes every later check fail (run 45: no tester started).
Usage: python3 scripts/ios/wait_ready.py <axe binary> <udid> [longest wait per start, in seconds]"""
import json
import os
import subprocess
import sys
import time

FAST = 15
STARTS = 3


def run(*a, timeout=100):   # AXe itself waits up to 60 s for a phone that is still starting
    try:
        return subprocess.run(a, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None


def displays(axe, udid):
    """Can AXe read the phone's displays yet? Until then it must not be asked for the screen."""
    out = run(axe, "displays", "--udid", udid)
    return out is not None and out.returncode == 0


def read_time(axe, udid):
    """Seconds one look at the screen took, or None when it failed."""
    start = time.monotonic()
    out = run(axe, "describe-ui", "--udid", udid)
    try:
        return time.monotonic() - start if out and json.loads(out.stdout) else None
    except json.JSONDecodeError:
        return None


def restart(udid):
    run("xcrun", "simctl", "shutdown", udid, timeout=120)
    run("xcrun", "simctl", "boot", udid, timeout=120)
    run("xcrun", "simctl", "bootstatus", udid, "-b", timeout=600)


def settle(axe, udid, longest, pause):
    start, good, last = time.monotonic(), 0, "its displays could not be read"
    while time.monotonic() - start < longest:
        if displays(axe, udid):
            took = read_time(axe, udid)
            last = "its screen could not be read" if took is None else f"one look took {took:.0f} s"
            good = good + 1 if took is not None and took <= FAST else 0
            if good == 2:
                print(f"the phone is ready after {time.monotonic() - start:.0f} s: {last}")
                return True
        else:
            good = 0
        time.sleep(pause)
    print(f"the phone isn't ready after {time.monotonic() - start:.0f} s: {last}; load {os.getloadavg()[0]:.0f}")
    return False


def main(axe, udid, longest=300, pause=10):
    for n in range(1, STARTS + 1):
        if settle(axe, udid, longest, pause):
            return 0
        if n < STARTS:
            print(f"restarting it ({n} of {STARTS - 1})", flush=True)
            restart(udid)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], *(float(a) for a in sys.argv[3:5])))
