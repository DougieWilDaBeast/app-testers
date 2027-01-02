"""Replaces the focused field's content on the iOS simulator. The text is
pasted (simulator pasteboard + Cmd+V), so accents and symbols survive and iOS
autocorrect cannot change it. Usage: python3 scripts/ios/type.py "text" """
import json, os, subprocess, sys, time

from unlock import unlock

UDID, t = os.environ["UDID"], sys.argv[1]


locked = ""   # what AXe said when it locked the phone


def axe(*a):
    global locked
    r = subprocess.run(["axe", *a, "--udid", UDID], capture_output=True, text=True)
    if r.returncode and "quarantine" in r.stdout + r.stderr:
        locked = r.stdout + r.stderr
    return r


def replace():
    """Empties the field and pastes the text: (the pasteboard's result, the last step's result)."""
    axe("key-combo", "--modifiers", "227", "--key", "4")   # Cmd+A
    axe("key", "42")                                        # delete
    axe("key-sequence", "--keycodes", ",".join(["42"] * 60), "--delay", "0.02")
    paste = subprocess.run(["xcrun", "simctl", "pbcopy", UDID], input=t, text=True, capture_output=True)
    return paste, axe("key-combo", "--modifiers", "227", "--key", "25") if paste.returncode == 0 else paste  # Cmd+V


paste, r = replace()
if locked and unlock(locked, UDID):   # safe to do again: it starts by emptying the field
    locked = ""
    paste, r = replace()


def landed():
    """True when a field on screen now holds the text (checked in the accessibility tree)."""
    try:
        tree = json.loads(axe("describe-ui").stdout or "[]")
    except json.JSONDecodeError:
        return None   # cannot tell
    want, stack = t.strip()[:20], [tree]
    while stack:
        n = stack.pop()
        if isinstance(n, list):
            stack.extend(n)
        elif isinstance(n, dict):
            if want and want in str(n.get("AXValue") or ""):
                return True
            stack.extend(n.get("children") or [])
    return False


time.sleep(0.5)
ok = r.returncode == 0 and landed() is not False
if not ok and t.isascii():   # fallback: key by key (US layout)
    r = axe("type", t)
    ok = r.returncode == 0
if ok and os.environ.get("ACTION_LOG"):   # noted for scripts/count_actions.py, never the text
    try:
        with open(os.environ["ACTION_LOG"], "a", encoding="utf-8") as f:
            f.write("0\ttype\t\n")
    except OSError:
        pass
if locked and not ok and unlock(locked, UDID):
    print("The tap tool had locked itself and works again. Take a screenshot, tap the field and type again.")
elif ok:
    print("typed: check it on the next screenshot")
elif paste.returncode == 0:
    # Accents, Arabic, Japanese, emoji: no key codes exist for them, so never type them key by key
    print("The paste did not reach the field. The text is on the simulator's clipboard: long-press "
          "the field, tap Paste in the menu, then check it on the next screenshot.")
else:
    print("failed: " + (r.stderr or r.stdout or paste.stderr)[-300:])
