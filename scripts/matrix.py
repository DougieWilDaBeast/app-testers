"""Builds the job matrix: one row per requested persona, with its device.
Env: PERSONAS (comma-separated ids, "all" for every persona of the platform, "none" or empty to skip it), PLATFORM (android | ios | web).
Prints <platform>=<json> for $GITHUB_OUTPUT."""
import json
import os

COLOR_FILTERS = ("protanopia", "deuteranopia", "tritanopia")
NETWORK_CONDITIONS = ("slow", "flaky")

# "clara@27": the same person on the closest phone with iOS 27, tested on the Mac that built the
# app (xcode-27), so the run needs one Mac instead of one more per person. That Mac has no iOS 18.
IOS27 = {"iPhone SE (3rd generation)": "iPhone 17e", "iPhone 16e": "iPhone 17e", "iPhone 16": "iPhone 17",
         "iPhone 16 Plus": "iPhone Air", "iPhone 16 Pro": "iPhone 18 Pro", "iPhone 16 Pro Max": "iPhone 18 Pro Max",
         "iPad Air 11-inch (M2)": "iPad Air 11-inch (M4)", "iPad Pro 13-inch (M4)": "iPad Pro 13-inch (M5)",
         "iPad mini (A17 Pro)": "iPad mini (A17 Pro)"}

platform = os.environ.get("PLATFORM", "android")
wanted = [p.strip() for p in os.environ.get("PERSONAS", "").split(",") if p.strip()]
personas = {p["id"]: p for p in json.load(open("personas.json", encoding="utf-8"))}
if wanted == ["none"]:
    wanted = []
elif wanted == ["all"]:
    wanted = [pid for pid, p in personas.items() if p.get("platform") == platform]
on_build_mac = {p[:-3] for p in wanted if p.endswith("@27")}
if on_build_mac and platform != "ios":
    raise SystemExit("@27 is for iOS personas only.")
wanted = [p.removesuffix("@27") for p in wanted]
if len(set(wanted)) != len(wanted):
    raise SystemExit("The same persona is named twice.")
missing = [p for p in wanted if p not in personas]
if missing:
    raise SystemExit(f"Unknown personas: {missing}")
other = [p for p in wanted if personas[p].get("platform", platform) != platform]
if other:  # its device settings would be silently replaced by defaults
    raise SystemExit(f"Not {platform} personas: {other}. Put them in the other platform's list.")
rows = []
for pid in wanted:
    p = personas[pid]
    d = p.get("device", {})
    geo = p.get("geo") or [48.8566, 2.3522]
    row = {"persona": pid, "theme": d.get("theme", "light"), "locale": p.get("locale", "en-US"),
           "geo": f"{geo[0]},{geo[1]}",
           "increase_contrast": "true" if d.get("increase_contrast") else "false"}
    raw_filter = d.get("color_filter")
    color_filter = "" if raw_filter is None else raw_filter
    if raw_filter is not None and raw_filter != "":
        if not isinstance(raw_filter, str) or raw_filter not in COLOR_FILTERS:
            raise SystemExit(
                f"Unknown color_filter for {pid}: {raw_filter!r}. "
                f"Use one of: {', '.join(COLOR_FILTERS)}."
            )
    row["color_filter"] = color_filter
    raw_network = d.get("network")
    network = "" if raw_network is None else raw_network
    if raw_network is not None and raw_network != "":
        if platform != "android":
            raise SystemExit(
                f"network is Android-only for now (persona {pid} is {platform})."
            )
        if not isinstance(raw_network, str) or raw_network not in NETWORK_CONDITIONS:
            raise SystemExit(
                f"Unknown network for {pid}: {raw_network!r}. "
                f"Use one of: {', '.join(NETWORK_CONDITIONS)}."
            )
    interrupt = d.get("interrupt", False)
    if not isinstance(interrupt, bool):
        raise SystemExit(f"interrupt must be true or false for {pid}, not {interrupt!r}.")
    if interrupt and platform != "android":   # a Simulator has no phone line
        raise SystemExit(f"interrupt is Android-only (persona {pid} is {platform}).")
    if platform == "web":  # a mobile browser: Playwright device profile, see scripts/web/browser.py
        row.update({"emulate": d.get("emulate", "iPhone 15"), "device": d.get("name", d.get("emulate", "iPhone 15")),
                    "reduce_motion": "true" if d.get("reduce_motion") else "false"})
    elif platform == "ios":
        row.update({"simulator": d.get("simulator", "iPhone 16"), "ios": str(d.get("ios", "18")),
                    "text_size": d.get("text_size", "large"),
                    "reduce_motion": "true" if d.get("reduce_motion") else "false",
                    # iOS 27 simulators come with Xcode 27 (the build's image); macos-15 has the iOS 18 ones
                    "runner": d.get("runner") or ("xcode-27" if int(d.get("ios", 18)) >= 27 else "macos-15")})
        if pid in on_build_mac:
            row.update({"simulator": IOS27.get(row["simulator"], row["simulator"]), "ios": "27", "runner": "build-mac"})
        if row["runner"] not in ("macos-15", "xcode-27", "build-mac"):
            raise SystemExit(f"Unknown runner for {pid}: {row['runner']!r}. Use macos-15 or xcode-27.")
    else:
        row.update({"profile": d.get("profile", "pixel_6"), "api": d.get("android_api", 34),
                    "font_scale": str(d.get("font_scale", 1.0)), "device": d.get("name", "Pixel 6, Android 14"),
                    "network": network, "interrupt": "true" if interrupt else "false"})
    rows.append(row)
if platform == "ios":   # tested in build-ios itself, not in a job of their own
    print("ios_build_mac=" + json.dumps([r for r in rows if r["runner"] == "build-mac"], ensure_ascii=False))
    rows = [r for r in rows if r["runner"] != "build-mac"]
print(f"{platform}=" + json.dumps(rows, ensure_ascii=False))
