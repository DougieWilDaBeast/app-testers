"""Tells an agent, from screen.py, that nothing changed since its last screenshot.

A tap that does nothing looks like a slow app or a bad aim, and an agent often repeats it
without noticing. Code notices for it: the new picture is compared with the last one, without
the status bar (its clock moves by itself), and so are the elements on the screen. Both must be
the same, so an app drawn as one picture (a canvas, a game) is judged on its pixels too.
A blinking cursor or an animation counts as a change: the line stays silent when unsure."""
import json
import os
from pathlib import Path

STATUS_BAR = 0.06   # top share of the screen left out: clock, battery, signal
SHADE = 12          # a pixel must move by more than this (of 255) to count as changed


def _state_file():
    return Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "same_screen.json"


def same_picture(a, b):
    """True when two pictures show the same thing below the status bar."""
    from PIL import ImageChops

    if a.size != b.size:
        return False
    box = (0, round(a.size[1] * STATUS_BAR), a.size[0], a.size[1])
    diff = ImageChops.difference(a.convert("RGB").crop(box), b.convert("RGB").crop(box))
    return all(channel.point(lambda v: 255 if v > SHADE else 0).getbbox() is None for channel in diff.split())


def keep(what, value):
    """Keeps, in checks.tsv next to the action log, what a tool told the agent: the agent's own output is
    not in the results. Its own file, so the notes a trace is built from stay as they were. Never a text."""
    log = os.environ.get("ECR_ACTION_LOG") or os.environ.get("ACTION_LOG")   # Android, iOS
    if log:
        try:
            with open(Path(log).parent / "checks.tsv", "a", encoding="utf-8") as f:
                f.write(f"{what}\t{value}\n")
        except OSError:
            pass


def note(folder, number, picture, lines):
    """The line to print, or None. Call it before the new picture is saved in folder.
    picture: the image about to be saved; lines: the elements screen.py found on it."""
    from PIL import Image

    if not number.isdigit():   # scripts/repair.py looks at the same screen again on purpose
        return None
    folder, state = str(Path(folder)), {}
    try:
        state = json.loads(_state_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    looks, first = 0, number
    if state.get("folder") == folder and state.get("lines") == lines:
        try:
            with Image.open(Path(folder) / f"{state['number']}.png") as last:
                if same_picture(last, picture):
                    looks, first = state["looks"] + 1, state["first"]
        except (OSError, KeyError, TypeError):
            pass
    _state_file().write_text(json.dumps({"folder": folder, "number": number, "lines": lines,
                                         "looks": looks, "first": first}), encoding="utf-8")
    if not looks:
        return None
    if looks == 1:
        return (f"SAME SCREEN: nothing changed since {first}.png. If you just tapped or swiped, it had no visible "
                "effect: wait a moment and look once more, then check your position against the element list.")
    return (f"SAME SCREEN: nothing changed since {first}.png, {looks} looks in a row. Stop repeating it: try another way. "
            "If the position was right and it is a control a user would expect to work, report it as a dead tap.")
