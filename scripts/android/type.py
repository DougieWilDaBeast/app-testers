"""Replaces the focused field's content. adb cannot type accents: they are
stripped. Then reads the field back from the screen and says whether the text landed.
Usage: python3 scripts/android/type.py "text" """
import os, shlex, subprocess, sys, time, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ecr_trace  # noqa: E402
import same_screen  # noqa: E402


def prepare_lines(text):
    """Strip accents and control characters, splitting newlines into separate lines."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    normalized = ascii_text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    cleaned = "".join(ch for ch in normalized if ch == "\n" or 32 <= ord(ch) < 127)
    return cleaned.split("\n")


def quote_adb_text(line):
    """Encode spaces for `adb shell input text` and quote for the device's /bin/sh."""
    return shlex.quote(line.replace(" ", "%s"))


def type_text(text, env=None):
    lines = prepare_lines(text)
    log = os.environ.get("ECR_ACTION_LOG")
    if log:  # one note for the whole typing, instead of one per key (see scripts/android/shim/adb)
        try:
            with open(log, "a", encoding="utf-8") as f:
                f.write("0\ttype\t" + " ".join(lines) + "\n")
        except OSError:
            pass
    run_env = dict(os.environ if env is None else env, ECR_SHIM_QUIET="1")
    subprocess.run(["adb", "shell", "input", "keyevent", "KEYCODE_MOVE_END"], env=run_env)
    subprocess.run(["adb", "shell", "input", "keyevent", *(["67"] * 40)], env=run_env)  # 40 backspaces
    for idx, line in enumerate(lines):
        if idx > 0:
            subprocess.run(["adb", "shell", "input", "keyevent", "KEYCODE_ENTER"], env=run_env)
        if line:
            subprocess.run(["adb", "shell", "input", "text", quote_adb_text(line)], env=run_env)


def focused_field():
    """The text field with the cursor, as a node of the screen tree. False when the screen has none, None when unknown."""
    # Out of the shared storage, like screen.py. Removed first: a failed dump must not leave the last one to read
    dump = "/data/local/tmp/typed.xml"
    try:
        subprocess.run(["adb", "shell", f"rm -f {dump}; uiautomator dump {dump}"], capture_output=True, timeout=30)
        xml = subprocess.run(["adb", "exec-out", "cat", dump], capture_output=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    root = ecr_trace.parse_xml_bytes(xml[xml.find(b"<"):] if b"<" in xml else b"")
    if root is None:
        return None
    for node in root.iter("node"):
        if node.get("focused") == "true" and node.get("class", "").endswith("EditText"):
            return node
    return False


def flat(text):
    return " ".join((text or "").split())


def verdict(sent, field):
    """What the field holds against what was sent: ok, unknown, no_field, empty, case, more or different."""
    if field is None:
        return "unknown"
    if field is False:
        return "no_field"
    want, got = flat(sent), flat(field.get("text"))
    if field.get("password") == "true":   # shown as dots: only the length can be compared
        return "ok" if len(got) == len(want) else "different"
    if got == want:
        return "ok"
    if not want:   # an emptied field shows its hint as its text: nothing to tell them apart on every Android
        return "unknown"
    if not got or got == flat(field.get("hint")):
        return "empty"
    if got.lower() == want.lower():
        return "case"
    return "more" if want.lower() in got.lower() else "different"


def report(sent, field):
    result, got = verdict(sent, field), "" if field in (None, False) else flat(field.get("text"))[:80]
    return {
        "ok": "typed and checked: the field holds exactly this text",
        "unknown": "typed: check it on the next screenshot",
        "no_field": "NOT CONFIRMED: no text field has the cursor. If the next screenshot does not show the text, "
                    "tap the field first, then type again.",
        "empty": "NOT TYPED: the field is still empty. Tap it, then type again.",
        "case": f"typed, with other capitals: the field holds {got!r} (a keyboard or the app may do this)",
        "more": f"typed, but the field holds more than that: {got!r}. Old text may be left in it, or the app added to it.",
        "different": f"DIFFERENT: the field holds {got!r}. Type it again once; if it happens again, the app changes "
                     "or refuses the text: say so in the report.",
    }[result]


if __name__ == "__main__":
    type_text(sys.argv[1])
    sent = "\n".join(prepare_lines(sys.argv[1]))
    if sent != sys.argv[1].replace("\r\n", "\n").replace("\r", "\n").replace("\t", " "):
        # adb types ASCII only: say so, so the change is never reported as an app bug
        print(f"typed as {sent!r}: this tool can't type accents or other scripts (a limit of the test "
              "machine, not the app). For such text, tap the letters on the on-screen keyboard.")
    time.sleep(0.5)   # the field shows the last letters a moment after they are sent
    field = focused_field()
    if verdict(sent, field) in ("different", "empty"):   # a slow phone may still be writing
        time.sleep(1.5)
        field = focused_field()
    same_screen.keep("typed", verdict(sent, field))
    print(report(sent, field))
