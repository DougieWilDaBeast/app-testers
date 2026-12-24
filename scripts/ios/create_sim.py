"""Creates the wanted simulator and prints UDID=... and DEVICE=... (for $GITHUB_ENV).
Usage: python3 scripts/ios/create_sim.py "<model>" <iOS major>
Falls back to the closest model of the same family / newest runtime, and says so."""
import json, os, plistlib, subprocess, sys
from pathlib import Path


def simctl(*a):
    return subprocess.run(["xcrun", "simctl", *a], capture_output=True, text=True, check=True).stdout


wanted, major = sys.argv[1], sys.argv[2]
d = json.loads(simctl("list", "-j", "devicetypes", "runtimes"))
rts = sorted((r for r in d["runtimes"] if r.get("isAvailable") and ".SimRuntime.iOS" in r["identifier"]),
             key=lambda r: [int(x) for x in r["version"].split(".")])
if not rts:
    sys.exit("No iOS runtime on this Mac")
same = [r for r in rts if r["version"].split(".")[0] == str(major)] or rts
# The newest one that has the wanted model: the xcode-27 image lists iOS 27.2 twice, the second
# time with only the foldable iPhone Duo, whose two screens break the screenshots (run 11, noah)
rt = ([r for r in same if any(t["name"] == wanted for t in r.get("supportedDeviceTypes") or [])] or same)[-1]
types = {t["name"]: t for t in rt.get("supportedDeviceTypes") or d["devicetypes"]}
model = wanted if wanted in types else [n for n in types if n.startswith("iPad" if wanted.startswith("iPad") else "iPhone")][-1]
if model != wanted:
    print(f"{wanted} not available for iOS {rt['version']}: using {model}", file=sys.stderr)
# Points-to-pixels scale of the device (2 on iPads and most iPhones, 3 on Pro iPhones):
# screen.py needs it to turn a screenshot into screen points, which axe taps in.
try:
    prof = Path(types[model]["bundlePath"]) / "Contents/Resources/profile.plist"
    # Xcode 27 took the scale out of the profile (run 42). Every iPad and the iPhone SE have 2, the other iPhones we use 3.
    scale = int(plistlib.loads(prof.read_bytes()).get("mainScreenScale") or (2 if model.startswith(("iPad", "iPhone SE")) else 3))
    (Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "screen_scale").write_text(str(scale))
except Exception as e:  # screen.py falls back to guessing from the app's frame
    print(f"Could not read the screen scale of {model}: {e}", file=sys.stderr)
print("UDID=" + simctl("create", "Tester", types[model]["identifier"], rt["identifier"]).strip())
print(f"DEVICE={model}, iOS {rt['version']}")
