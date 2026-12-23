"""Screenshot of the emulator + list of visible elements.
Usage: python3 scripts/android/screen.py <dir> <NN>
Saves <dir>/<NN>.png at HALF size (cheaper to read) and prints each element
with its centre in REAL screen pixels, ready for `adb shell input tap X Y`.
Also prints crashes logged since the previous call, and an accessibility check
(controls with no name, touch targets under 48 dp) when the screen fails it, and
says when nothing changed since the previous call (scripts/same_screen.py)."""
import io, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import a11y  # noqa: E402
import color_filter  # noqa: E402
import ecr_trace  # noqa: E402
import same_screen  # noqa: E402


def adb(*a, raw=False):
    r = subprocess.run(["adb", *a], capture_output=True, timeout=60)
    return r.stdout if raw else r.stdout.decode("utf-8", "replace")


def parse_tree(xml):
    """Parse a uiautomator XML dump through the shared screen-tree guard."""
    idx = xml.find("<")
    if idx < 0:
        return None, ""
    body = xml[idx:]
    root = ecr_trace.parse_xml_bytes(body.encode("utf-8"))
    return (root, body) if root is not None else (None, "")


def godot_blank(root):
    """True for a Godot screen that lists nothing yet. Godot only starts its list when first asked, and answers
    with an empty window called "Godot Engine" until it is ready."""
    for top in root.iter("node"):
        if top.get("resource-id", "").endswith(":id/godot_fragment_container"):
            return not any(n.get("content-desc") not in (None, "", "Godot Engine") for n in top.iter("node"))
    return False


def is_godot(root):
    return any(n.get("resource-id", "").endswith(":id/godot_fragment_container") for n in root.iter("node"))


def read_tree(tries=3, pause=2):
    """The screen's element tree and its XML; (None, "") when uiautomator gave none."""
    for left in range(tries - 1, -1, -1):
        # The last list is deleted first: on a screen that never stops moving uiautomator gives up, and the
        # buttons of the screen before would be printed as if they were on this one
        adb("shell", "rm", "-f", "/data/local/tmp/ui.xml")
        adb("shell", "uiautomator", "dump", "/data/local/tmp/ui.xml")
        root, xml = parse_tree(adb("exec-out", "cat", "/data/local/tmp/ui.xml"))
        if root is None or not godot_blank(root) or not left:
            return root, xml
        time.sleep(pause)


def drop_godot_input(root):
    """Takes out the hidden box Godot types through: it covers the top of every screen and has no name.
    The game's own fields are never clickable in Godot's list; this one always is."""
    for top in root.iter("node"):
        if not top.get("resource-id", "").endswith(":id/godot_fragment_container"):
            continue
        for parent in list(top.iter("node")):
            for n in list(parent):
                if n.get("class", "").endswith("EditText") and n.get("clickable") == "true" \
                        and n.get("bounds", "").startswith("[0,0]"):
                    parent.remove(n)


def fix_godot_canvas(root):
    """Moves a Godot game's elements to where they are drawn, by the shift that scripts/build/godot_names.gd
    gives as an element's name. True when something moved."""
    for top in root.iter("node"):
        if not top.get("resource-id", "").endswith(":id/godot_fragment_container"):
            continue
        for n in top.iter("node"):
            m = re.fullmatch(r"TestersCanvas_(\d+)_(\d+)_(-?\d+)_(-?\d+)", n.get("content-desc", ""))
            if m:
                break
        else:
            return False
        sx, sy, dx, dy = int(m[1]) / 1e6, int(m[2]) / 1e6, int(m[3]), int(m[4])
        if (sx, sy, dx, dy) == (1, 1, 0, 0):
            return False
        for window in top.iter("node"):   # what is under Godot's window; the window itself is the whole screen
            if m[0] in [c.get("content-desc") for c in window]:
                for n in window.iter("node"):
                    b = re.findall(r"-?\d+", n.get("bounds", ""))
                    if n is not window and len(b) == 4:
                        x1, y1, x2, y2 = map(int, b)
                        n.set("bounds", f"[{round(x1 * sx + dx)},{round(y1 * sy + dy)}]"
                                        f"[{round(x2 * sx + dx)},{round(y2 * sy + dy)}]")
                return True
    return False


def elements(root, w, h):
    """Visible elements of a uiautomator tree, one formatted line each, in real screen pixels."""
    out = []
    for n in root.iter("node"):
        text = " ".join((n.get("text") or "").split())
        desc = " ".join((n.get("content-desc") or "").split())
        edit = n.get("class", "").endswith("EditText")
        b = re.findall(r"-?\d+", n.get("bounds", ""))
        if not (text or desc or edit) or len(b) != 4:
            continue
        x1, y1, x2, y2 = map(int, b)
        if x2 <= x1 or y2 <= y1:
            continue
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        if not (0 <= cx <= w and 0 <= cy <= h):
            continue
        # Godot names its buttons but never marks them clickable, so the class counts too
        button = n.get("clickable") == "true" or n.get("class", "").endswith(".Button")
        kind = "field" if edit else ("button" if button else "text")
        out.append(f'- {kind} "{(text or desc)[:70]}" centre=({cx},{cy})')
    return out


def main(argv=None):
    from PIL import Image

    args = sys.argv[1:] if argv is None else argv
    out, nn = Path(args[0]), args[1]
    out.mkdir(parents=True, exist_ok=True)
    png = adb("exec-out", "screencap", "-p", raw=True)
    png = png[png.find(b"\x89PNG"):] if b"\x89PNG" in png else png  # foldables print a warning first
    img = color_filter.apply(Image.open(io.BytesIO(png)).convert("RGB"))
    w, h = img.size
    half = img.resize((w // 2, h // 2))
    print(f"screenshot: {out}/{nn}.png (screen {w}x{h}; image is half size: multiply positions read on it by 2)")
    # Out of the shared storage: the app could show it in a file picker, and a path that picks it would not replay
    root, saved_xml = read_tree()
    if root is None or godot_blank(root):
        print("NO ELEMENT LIST this time (still loading, or never still): read positions off the picture.")
    if root is None:
        root = ET.Element("hierarchy")
    drop_godot_input(root)
    if fix_godot_canvas(root):
        saved_xml = ET.tostring(root, encoding="unicode")
    try:  # kept for scripts/ecr_trace.py, which turns the taps of this run into a replayable trace
        (out / f"{nn}.xml").write_text(saved_xml, encoding="utf-8")
        log = os.environ.get("ECR_ACTION_LOG")
        if log:
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"0\tscreen\t{out / (nn + '.xml')}\t{w}\t{h}\n")
    except Exception:  # noting the screen must never break seeing it
        pass
    lines = elements(root, w, h)
    try:   # compared with the last picture before this one is saved: the agent may reuse a number
        same = same_screen.note(out, nn, half, lines)
    except Exception:  # noticing a repeat must never break seeing the screen
        same = None
    half.save(out / f"{nn}.png")
    if same:
        print(same)
        same_screen.keep("same screen", nn)
    for line in lines:
        print(line)
    if lines and is_godot(root):
        print("This is a Godot game: the list can miss buttons that came up after the screen opened. "
              "If the picture shows one that is not listed, tap it by the picture; it is not a bug.")
    try:
        memo = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "density_dpi"
        if not memo.exists():
            dpi = re.findall(r"\d+", adb("shell", "wm", "density"))
            memo.write_text(dpi[-1] if dpi else "160")  # last one = override, if any
        check = a11y.android(root, int(memo.read_text()), w, h)
        if check:
            print(check)
    except Exception:  # the check must never break seeing the screen
        pass
    crash = adb("logcat", "-d", "-b", "crash") + adb("logcat", "-d", "AndroidRuntime:E", "ReactNativeJS:E", "*:S")
    adb("logcat", "-c")
    lines = [x for x in crash.splitlines() if x.strip() and not x.startswith("-----")]
    if lines:
        print("ERRORS SINCE LAST SCREENSHOT:\n" + "\n".join(lines[-15:]))


if __name__ == "__main__":
    main()
