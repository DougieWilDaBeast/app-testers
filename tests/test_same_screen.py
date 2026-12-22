"""scripts/same_screen.py, and what both phones' screen.py print when nothing changed."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import same_screen  # noqa: E402
from test_android_screen import FAKE_ADB, SAMPLE_XML  # noqa: E402


def picture(clock=0, dot=False):
    img = Image.new("RGB", (540, 1200), (240, 240, 240))
    d = ImageDraw.Draw(img)
    d.rectangle((10 + clock, 10, 40 + clock, 30), fill=(0, 0, 0))   # inside the status bar
    if dot:
        d.rectangle((300, 600, 306, 606), fill=(200, 30, 30))
    return img


class SameScreen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = mock.patch.dict(os.environ, {"RUNNER_TEMP": self.tmp.name})
        env.start()
        self.addCleanup(env.stop)

    def look(self, number, img, lines=("a",), folder="anna"):
        out = Path(self.tmp.name) / folder
        out.mkdir(exist_ok=True)
        said = same_screen.note(out, number, img, list(lines))
        img.save(out / f"{number}.png")
        return said

    def test_a_dead_tap_is_noticed_even_when_the_clock_moved(self):
        self.assertIsNone(self.look("01", picture()))
        self.assertIn("nothing changed since 01.png", self.look("02", picture(clock=5)))
        third = self.look("03", picture(clock=9))
        self.assertIn("since 01.png, 2 looks in a row", third)
        self.assertIn("dead tap", third)

    def test_any_change_on_the_screen_starts_again(self):
        self.look("01", picture())
        self.assertIsNone(self.look("02", picture(dot=True)))               # pixels only, as in a canvas app
        self.assertIsNone(self.look("03", picture(dot=True), lines=["b"]))   # elements only
        self.assertIn("since 03.png.", self.look("04", picture(dot=True), lines=["b"]))

    def test_a_reused_number_is_compared_with_the_picture_it_replaces(self):
        self.look("01", picture())
        self.assertIsNone(self.look("01", picture(dot=True)))
        self.assertIsNotNone(self.look("01", picture(dot=True)))

    def test_silent_for_another_folder_a_named_shot_or_a_lost_picture(self):
        self.look("01", picture())
        self.assertIsNone(self.look("01", picture(), folder="map"))
        self.assertIsNone(self.look("screen", picture(), folder="map"))
        (Path(self.tmp.name) / "map/01.png").unlink()
        self.assertIsNone(self.look("02", picture(), folder="map"))

    def test_android_screen_says_it_between_the_screenshot_line_and_the_elements(self):
        tmp = Path(self.tmp.name)
        (tmp / "adb").write_text(FAKE_ADB, encoding="utf-8")
        (tmp / "adb").chmod(0o755)
        (tmp / "ui.xml").write_text(SAMPLE_XML, encoding="utf-8")
        Image.new("RGB", (1080, 2400), (240, 240, 240)).save(tmp / "in.png")
        env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", FAKE_PNG=str(tmp / "in.png"), FAKE_XML=str(tmp / "ui.xml"))
        env["ECR_ACTION_LOG"] = str(tmp / "actions.tsv")
        said = [subprocess.run([sys.executable, str(ROOT / "scripts/android/screen.py"), str(tmp / "o"), n], env=env,
                               capture_output=True, text=True, check=True).stdout.splitlines() for n in ("01", "02")]
        self.assertFalse(any("SAME SCREEN" in line for line in said[0]))
        self.assertTrue(said[1][1].startswith("SAME SCREEN: nothing changed since 01.png"))
        self.assertEqual(said[1][2:], said[0][1:])
        self.assertTrue((tmp / "o/02.png").exists())
        self.assertEqual((tmp / "checks.tsv").read_text(), "same screen\t02\n")


if __name__ == "__main__":
    unittest.main()
