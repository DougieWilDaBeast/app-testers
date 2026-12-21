"""Counts what a tester did with its fingers, from the notes its tools took, not from its own memory.

Usage: python3 scripts/count_actions.py <actions.tsv> <out.json> <persona>
Reads the notes of scripts/android/shim/adb and type.py, or of scripts/ios/gesture.sh and type.py, and
writes {"taps", "swipes", "typed", "keys", "total"}. Long presses count as taps; a missed tap counts too,
as it would for a person. scripts/summarize.py and scripts/compare.py read the file.
Prints counts only: the logs of a public repo are public."""
import json
import re
import sys
from pathlib import Path

from ecr_trace import input_args

IOS = {"tap": "taps", "long-press": "taps", "swipe": "swipes", "scroll": "swipes", "back": "swipes",
       "dismiss-sheet": "swipes", "enter": "keys", "home": "keys"}


def count(lines):
    n = {"taps": 0, "swipes": 0, "typed": 0, "keys": 0}
    for line in lines:
        fields = line.rstrip("\n").split("\t")
        if len(fields) < 2:
            continue
        if fields[1] == "type":
            n["typed"] += 1
        elif fields[1] == "gesture" and len(fields) > 2 and fields[2] in IOS:
            n[IOS[fields[2]]] += 1
        elif fields[1] == "adb":
            args = input_args(fields[2:])
            if args[:1] == ["tap"]:
                n["taps"] += 1
            elif args[:1] == ["swipe"]:
                ends = args[1:5]
                still = len(ends) == 4 and all(re.fullmatch(r"-?\d+", e) for e in ends) and \
                    abs(int(ends[2]) - int(ends[0])) <= 10 and abs(int(ends[3]) - int(ends[1])) <= 10
                n["taps" if still else "swipes"] += 1   # a swipe that stays in place is a long press
            elif args[:1] == ["text"]:
                n["typed"] += 1
            elif args[:1] == ["keyevent"]:
                n["keys"] += max(1, len(args) - 1)
    n["total"] = sum(n.values())
    return n


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__)
    try:
        lines = Path(argv[1]).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        print("actions: no notes, nothing counted")
        return
    n = count(lines)
    Path(argv[2]).write_text(json.dumps(n) + "\n", encoding="utf-8")
    persona = re.sub(r"[^\w.-]", "", argv[3]) or "agent"
    print(f"{persona}: {n['taps']} taps, {n['swipes']} swipes, {n['typed']} texts typed, {n['keys']} keys")


if __name__ == "__main__":
    main(sys.argv)
