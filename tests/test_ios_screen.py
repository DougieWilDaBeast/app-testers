"""scripts/ios/screen.py with fake xcrun/axe: writes the point-sized PNG, removes the raw
one, and moves positions of an iPhone-only app on an iPad into its centred window."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


class IosScreen(unittest.TestCase):
    def shot(self, size, scale, root, kids):
        d = Path(tempfile.mkdtemp())
        (d / "bin").mkdir()
        Image.new("RGB", size).save(d / "src.png")
        (d / "bin/xcrun").write_text(f'#!/bin/bash\nfor a in "$@"; do last=$a; done\n[ "$2" = io ] && cp {d}/src.png "$last"\nexit 0\n')
        tree = [{"frame": root, "type": "Application", "AXLabel": "App", "children": kids}]
        (d / "bin/axe").write_text("#!/bin/bash\ncat <<'J'\n" + json.dumps(tree) + "\nJ\n")
        for f in ("xcrun", "axe"):
            os.chmod(d / "bin" / f, 0o755)
        (d / "screen_scale").write_text(str(scale))
        env = dict(os.environ, PATH=f"{d}/bin:" + os.environ["PATH"], UDID="x", APP_ID="", RUNNER_TEMP=str(d))
        out = subprocess.run([sys.executable, str(ROOT / "scripts/ios/screen.py"), str(d / "o"), "01"],
                             env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return d / "o", out.stdout

    def test_phone_writes_point_sized_png_and_no_raw(self):
        o, text = self.shot((750, 1334), 2, {"x": 0, "y": 0, "width": 375, "height": 667},
                            [{"frame": {"x": 10, "y": 600, "width": 100, "height": 40}, "type": "Button", "AXLabel": "Not now"}])
        self.assertEqual(Image.open(o / "01.png").size, (375, 667))
        self.assertFalse((o / "01-raw.png").exists())
        self.assertIn('"Not now" centre=(60,620)', text)

    def test_iphone_app_on_ipad_is_moved_into_its_window(self):
        o, text = self.shot((1640, 2360), 2, {"x": 0, "y": 0, "width": 375, "height": 667},
                            [{"frame": {"x": 138, "y": 609, "width": 100, "height": 40}, "type": "Button", "AXLabel": "Not now"}])
        self.assertEqual(Image.open(o / "01.png").size, (820, 1180))
        self.assertIn("phone-sized window", text)
        self.assertIn('"Not now" centre=(410,886)', text)


if __name__ == "__main__":
    unittest.main()
