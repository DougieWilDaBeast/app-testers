"""Lets a test phone take taps again after AXe has locked it.

On a very busy Mac AXe can't tell whether a key or finger is still down. It then writes a lock file and
refuses every tap from then on. AXe's own way out is to check the phone and delete that file. Our
Simulators are made for one tester and thrown away, so that is done here, never by the tester: only for
this phone's own lock, and with Cmd pressed and let go afterwards, the key our tools hold most.
It never repeats a tap: AXe says "nothing was sent" even when something was, so the tester looks first.

Usage: <AXe's output> | python3 scripts/ios/unlock.py   exit 0: it was locked and works again"""
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

WAITS = (1, 5, 15)   # seconds before each try: AXe's helper needs a moment to see that the file is gone


def lock_file(text, udid):
    """The lock file AXe names in its message, if it is really this phone's lock."""
    m = re.search(r"delete (/.+?\.sock\.quarantine\.json) to allow input", text or "")
    if not m:
        return None
    f = Path(m.group(1))
    try:
        info = f.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or not f.parent.name.startswith("axe-hid-"):
            return None
        record = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return (f, record) if str(record.get("simulatorUDID", "")).upper() == udid.upper() else None


def note(record):
    """Keeps why it locked with the results (encrypted). Never what was being typed."""
    try:
        with open(Path("results") / os.environ["PERSONA"] / "tool_locks.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%H:%M:%S"), "reason": record.get("reason"),
                                "diagnostic": record.get("diagnostic")}) + "\n")
    except (OSError, KeyError):
        pass


def unlock(text, udid):
    """True when the phone was locked and takes input again."""
    for wait in WAITS:
        found = lock_file(text, udid)
        if not found:
            return False
        note(found[1])
        found[0].unlink(missing_ok=True)
        time.sleep(wait)
        r = subprocess.run(["axe", "key", "227", "--udid", udid], capture_output=True, text=True)
        if r.returncode == 0:
            return True
        text = r.stdout + r.stderr
    return False


if __name__ == "__main__":
    sys.exit(0 if unlock(sys.stdin.read(), os.environ["UDID"]) else 1)
