"""Waits until a freshly booted Simulator answers quickly: its screen read twice in a row within
FAST seconds. Exit 0 = ready. A phone that never gets there would only cost a tester's AI credit
(run 43: three testers gave up on phones that took over a minute to answer).
Usage: python3 scripts/ios/wait_ready.py <axe binary> <udid> [longest wait in seconds]"""
import json
import subprocess
import sys
import time

FAST = 15


def read_time(axe, udid):
    """Seconds one look at the screen took, or None when it failed or took over a minute."""
    start = time.monotonic()
    try:
        out = subprocess.run([axe, "describe-ui", "--udid", udid], capture_output=True, text=True, timeout=60).stdout
        return time.monotonic() - start if json.loads(out) else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def main(axe, udid, longest=600, pause=10):
    start, good, last = time.monotonic(), 0, None
    while time.monotonic() - start < longest:
        last = read_time(axe, udid)
        good = good + 1 if last is not None and last <= FAST else 0
        if good == 2:
            print(f"the phone answers in {last:.0f} s, after waiting {time.monotonic() - start:.0f} s")
            return 0
        time.sleep(pause)
    print("the phone never answered quickly; last look:", "none" if last is None else f"{last:.0f} s")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], *(float(a) for a in sys.argv[3:5])))
