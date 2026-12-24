"""Screenshot of the iOS simulator + visible elements (AXe accessibility tree).
Usage: python3 scripts/ios/screen.py <dir> <NN>
The PNG is resized to the screen size in POINTS, so a position read on the
image goes straight to `bash scripts/ios/gesture.sh tap X Y`. Also warns
when the app is no longer running or a crash report just appeared, and prints an
accessibility check (controls with no name, touch targets under 44 pt), and says
when nothing changed since the previous call (scripts/same_screen.py)."""
import json, os, subprocess, sys, time
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import a11y  # noqa: E402
import color_filter  # noqa: E402
import same_screen  # noqa: E402

UDID, APP = os.environ["UDID"], os.environ.get("APP_ID", "")


def run(*a):
    return subprocess.run(list(a), capture_output=True, text=True, timeout=60).stdout


def walk(n, acc):
    if isinstance(n, list):
        for c in n:
            walk(c, acc)
        return
    if not isinstance(n, dict):
        return
    f, label = n.get("frame") or {}, (n.get("AXLabel") or n.get("title") or "").strip()
    value, kind = str(n.get("AXValue") or "").strip(), (n.get("type") or n.get("role_description") or "").strip()
    if f and (label or value or "Field" in kind or kind in ("Button", "TextArea")):
        acc.append((kind, label, value, f))
    walk(n.get("children") or [], acc)


out, nn = Path(sys.argv[1]), sys.argv[2]
out.mkdir(parents=True, exist_ok=True)
raw = out / f"{nn}-raw.png"
shot = subprocess.run(["xcrun", "simctl", "io", UDID, "screenshot", "--type=png", str(raw)], capture_output=True, text=True, timeout=60)
if not raw.exists():
    sys.exit("The screenshot failed (a problem of the test machine, not of the app): " + (shot.stderr or shot.stdout)[-400:])
try:
    tree = json.loads(run("axe", "describe-ui", "--udid", UDID))
except (json.JSONDecodeError, subprocess.TimeoutExpired):   # the picture is still worth having (run 43)
    print("The list of elements could not be read this time (a slow test machine, not the app): go by the picture.")
    tree = []
els = []
walk(tree, els)
img = color_filter.apply(Image.open(raw).convert("RGB"))
tmp = Path(os.environ.get("RUNNER_TEMP", "/tmp"))
memo = tmp / "width_points"
root = tree[0] if isinstance(tree, list) and tree else tree
rf = (root.get("frame") or {}) if isinstance(root, dict) else {}
wpt = int(rf.get("width", 0))
try:
    known = int((tmp / "screen_scale").read_text())   # written by create_sim.py from the device profile
except (OSError, ValueError):
    known = 0
if known:
    wpt = round(img.size[0] / known)
    memo.write_text(str(wpt))
elif wpt >= 300 and img.size[0] % wpt == 0:
    memo.write_text(str(wpt))           # app in front: trust its frame
elif memo.exists():
    wpt = int(memo.read_text())         # system alert / home screen: reuse
else:
    wpt = img.size[0] // 3
scale = img.size[0] / wpt
hpt = img.size[1] / scale
# An iPhone-only app on an iPad runs in a phone-sized window in the middle of the
# screen, and its elements come in that window's own points: move them to screen points.
ox = oy = 0.0
fw, fh = float(rf.get("width") or 0), float(rf.get("height") or 0)
if fw and fh and fw < wpt - 2 and fh < hpt - 2 and not rf.get("x") and not rf.get("y"):
    ox, oy = (wpt - fw) / 2, (hpt - fh) / 2
small = img.resize((round(img.size[0] / scale), round(hpt)))
raw.unlink()
print(f"screenshot: {out}/{nn}.png ({wpt}x{round(hpt)} points; positions on the image = positions to tap)")
if ox or oy:
    print(f"The app runs in a phone-sized window ({round(fw)}x{round(fh)}) in the middle of the screen: "
          "the centres below are already moved to screen positions.")
seen, lines = set(), []
for kind, label, value, f in els:
    if kind in ("Application", "Window", "ScrollBar") or f.get("width", 0) <= 0:
        continue
    cx, cy = round(ox + f["x"] + f["width"] / 2), round(oy + f["y"] + f["height"] / 2)
    if not (0 <= cx <= wpt and 0 <= cy <= hpt) or (label, value, cx, cy) in seen:
        continue
    seen.add((label, value, cx, cy))
    name = "field" if "Field" in kind or kind == "TextArea" else ("button" if kind in ("Button", "Link", "Switch", "Cell", "Tab") else "text")
    extra = f" value \"{value[:40]}\"" if value and value != label else ""
    lines.append(f"- {name} \"{(label or value)[:70]}\"{extra} centre=({cx},{cy})")
try:   # compared with the last picture before this one is saved: the agent may reuse a number
    same = same_screen.note(out, nn, small, lines)
except Exception:  # noticing a repeat must never break seeing the screen
    same = None
small.save(out / f"{nn}.png")
if same:
    print(same)
    same_screen.keep("same screen", nn)
for line in lines:
    print(line)
try:
    check = a11y.ios(tree, wpt, hpt)
    if check:
        print(check)
except Exception:  # the check must never break seeing the screen
    pass
if APP and APP not in run("xcrun", "simctl", "spawn", UDID, "launchctl", "list"):
    print("WARNING: the app is no longer running (crash or closed).")
reports = Path.home() / "Library/Logs/DiagnosticReports"
for p in (reports.glob("*.ips") if reports.exists() else []):
    if time.time() - p.stat().st_mtime < 120:
        print(f"CRASH REPORT: {p.name} (less than 2 min ago)")
