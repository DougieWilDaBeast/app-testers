"""scripts/android/screen.py: element parsing, off-screen/zero-size filtering, and label cleanup."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location("android_screen", ROOT / "scripts" / "android" / "screen.py")
android_screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(android_screen)

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

GODOT_XML = """<hierarchy><node resource-id="com.godot.game:id/godot_fragment_container" bounds="[0,0][1080,2400]">
  <node content-desc="Game" bounds="[0,0][1080,2400]">
    <node class="android.widget.Button" content-desc="Note" bounds="[100,100][300,200]" /></node></node></hierarchy>"""

SAMPLE_XML = """<hierarchy rotation="0">
  <node class="android.widget.Button" clickable="true" text="Hidden Left Card" bounds="[-900,400][-100,600]" />
  <node class="android.widget.Button" clickable="true" text="Partial Card" bounds="[-200,700][400,900]" />
  <node class="android.widget.Button" clickable="true" text="Invisible Ghost" bounds="[0,0][0,0]" />
  <node class="android.widget.Button" clickable="true" text="Inverted Box" bounds="[500,300][200,400]" />
  <node class="android.widget.Button" clickable="true" content-desc="Send&#10;Tab 2 of 3" bounds="[360,2100][720,2300]" />
  <node class="android.widget.Button" clickable="true" text="Below Fold" bounds="[100,2600][980,2800]" />
  <node class="android.widget.Button" clickable="true" text="Off Right" bounds="[1200,400][1800,600]" />
  <node class="android.widget.Button" clickable="true" text="Above Top" bounds="[100,-500][500,-100]" />
  <node class="android.widget.EditText" clickable="true" text="" bounds="[80,1000][1000,1120]" />
  <node class="android.widget.TextView" clickable="false" text="  Welcome&#13;&#10;  back  " bounds="[80,120][500,200]" />
  <node class="android.widget.Button" clickable="true" text="Continue" bounds="[100,1800][980,1960]" />
</hierarchy>"""

FAKE_ADB = """#!/usr/bin/env bash
if [ "$1" = "exec-out" ] && [ "$2" = "screencap" ]; then
  cat "$FAKE_PNG"
elif [ "$1" = "exec-out" ] && [ "$2" = "cat" ]; then
  cat "$FAKE_XML"
elif [ "$1" = "shell" ] && [ "$2" = "wm" ] && [ "$3" = "density" ]; then
  echo "Physical density: 420"
fi
"""


class AndroidScreenElements(unittest.TestCase):
    def test_negative_offscreen_zero_size_and_multiline_filtering(self):
        lines = android_screen.elements(ET.fromstring(SAMPLE_XML), 1080, 2400)
        self.assertEqual(lines, [
            '- button "Partial Card" centre=(100,800)',
            '- button "Send Tab 2 of 3" centre=(540,2200)',
            '- field "" centre=(540,1060)',
            '- text "Welcome back" centre=(290,160)',
            '- button "Continue" centre=(540,1880)',
        ])

    def test_godot_buttons_are_buttons_though_never_clickable(self):
        # As Godot 4.8 gives them with accessibility_support=1 (The Proving Ground's title screen)
        xml = ('<hierarchy><node class="android.view.View" clickable="false" content-desc="Sound0" bounds="[0,0][0,0]"/>'
               '<node class="android.widget.Button" clickable="false" content-desc="Settings" bounds="[570,681][846,768]"/>'
               '<node class="android.widget.TextView" clickable="false" content-desc="PROSPECTS" bounds="[282,930][450,964]"/>'
               '</hierarchy>')
        self.assertEqual(android_screen.elements(ET.fromstring(xml), 2280, 1080), [
            '- button "Settings" centre=(708,724)', '- text "PROSPECTS" centre=(366,947)'])

    def test_godots_hidden_typing_box_is_left_out(self):
        box = '<node class="android.widget.EditText" clickable="true" text="" bounds="[0,0][2280,132]"/>'
        own = '<node class="android.widget.EditText" clickable="false" text="My Academy" bounds="[258,684][888,765]"/>'
        godot = ET.fromstring('<hierarchy><node resource-id="com.godot.game:id/godot_fragment_container" bounds="[0,0][2280,1080]">'
                              f'<node class="android.widget.FrameLayout" bounds="[0,0][2280,1080]">{own}{box}</node></node></hierarchy>')
        other = ET.fromstring(f"<hierarchy><node>{box}</node></hierarchy>")
        for root in (godot, other):
            android_screen.drop_godot_input(root)
        self.assertEqual(android_screen.elements(godot, 2280, 1080), ['- field "My Academy" centre=(573,724)'])
        self.assertEqual(len(android_screen.elements(other, 2280, 1080)), 1)   # any other app keeps its fields

    def test_godot_positions_are_moved_by_the_shift_the_game_reports(self):
        def screen(name):
            return ET.fromstring(
                '<hierarchy><node resource-id="com.godot.game:id/godot_fragment_container" bounds="[0,0][2280,1080]">'
                '<node class="android.view.View" content-desc="My Game" bounds="[0,0][2280,1080]">'
                f'<node class="android.view.View" content-desc="{name}" bounds="[0,0][0,0]"/>'
                '<node class="android.widget.ListView" bounds="[162,18][1140,102]">'
                '<node class="android.widget.Button" content-desc="FOOTBALL" bounds="[162,18][339,102]"/></node>'
                '<node class="android.widget.Button" content-desc="Settings" bounds="[390,681][666,768]"/>'
                '</node></node></hierarchy>')
        root = screen("TestersCanvas_1000000_1000000_180_0")
        self.assertTrue(android_screen.fix_godot_canvas(root))
        self.assertEqual(android_screen.elements(root, 2280, 1080), [
            '- text "My Game" centre=(1140,540)', '- button "FOOTBALL" centre=(430,60)', '- button "Settings" centre=(708,724)'])
        root = screen("TestersCanvas_1500000_1500000_300_40")
        android_screen.fix_godot_canvas(root)
        self.assertIn('- button "FOOTBALL" centre=(675,130)', android_screen.elements(root, 2280, 1080))
        for same in ("TestersCanvas_1000000_1000000_0_0", "GameState"):
            root = screen(same)
            self.assertFalse(android_screen.fix_godot_canvas(root))
            self.assertIn('- button "Settings" centre=(528,724)', android_screen.elements(root, 2280, 1080))

    def read(self, answers):
        """read_tree() against a phone whose lists come from answers, one per dump (None: uiautomator gives up)."""
        phone, calls = {"file": "<hierarchy><node text='the screen before'/></hierarchy>"}, []

        def adb(*a, raw=False):
            calls.append(a)
            if a[1] == "rm":
                phone["file"] = ""
            elif a[1:3] == ("uiautomator", "dump"):
                phone["file"] = answers.pop(0) or phone["file"]
            return phone["file"] if a[0] == "exec-out" else ""

        real, android_screen.adb = android_screen.adb, adb
        self.addCleanup(setattr, android_screen, "adb", real)
        return android_screen.read_tree(pause=0)

    def test_a_failed_list_is_never_the_last_one(self):
        self.assertEqual(self.read([None]), (None, ""))

    def test_a_godot_list_that_is_still_waking_up_is_asked_for_again(self):
        def godot(name):
            return ('<hierarchy><node resource-id="com.godot.game:id/godot_fragment_container">'
                    f'<node content-desc="{name}"/></node></hierarchy>')
        answers = [godot(""), godot("Godot Engine"), godot("My Game"), "unused"]
        self.assertIn("My Game", self.read(answers)[1])
        self.assertEqual(answers, ["unused"])
        self.assertTrue(android_screen.godot_blank(self.read([godot("")] * 3)[0]))   # it stops asking
        answers = ["<hierarchy><node/></hierarchy>", "unused"]
        self.read(answers)
        self.assertEqual(answers, ["unused"])   # any other app is asked once

    def test_negative_left_bounds_are_not_parsed_as_positive(self):
        xml = '<hierarchy><node clickable="true" text="Off Left" bounds="[-900,400][-100,600]"/></hierarchy>'
        self.assertEqual(android_screen.elements(ET.fromstring(xml), 1080, 2400), [])

    def test_partially_visible_negative_bounds_keep_true_centre(self):
        xml = '<hierarchy><node clickable="true" text="Peek" bounds="[-200,700][400,900]"/></hierarchy>'
        self.assertEqual(
            android_screen.elements(ET.fromstring(xml), 1080, 2400),
            ['- button "Peek" centre=(100,800)'],
        )

    def test_zero_size_and_inverted_bounds_are_skipped(self):
        xml = (
            '<hierarchy>'
            '<node clickable="true" text="Zero" bounds="[0,0][0,0]"/>'
            '<node clickable="true" text="Flat" bounds="[100,200][100,300]"/>'
            '<node clickable="true" text="Inverted" bounds="[400,200][100,300]"/>'
            '</hierarchy>'
        )
        self.assertEqual(android_screen.elements(ET.fromstring(xml), 1080, 2400), [])

    def test_whitespace_only_text_falls_back_to_content_desc(self):
        xml = '<hierarchy><node clickable="true" text="  &#10;  " content-desc="Open&#10;menu" bounds="[0,0][200,100]"/></hierarchy>'
        self.assertEqual(
            android_screen.elements(ET.fromstring(xml), 1080, 2400),
            ['- button "Open menu" centre=(100,50)'],
        )

    @unittest.skipUnless(HAS_PIL, "Pillow is not installed")
    def test_cli_says_a_godot_list_can_miss_things(self):
        self.run_cli(GODOT_XML, lambda out: self.assertIn("the list can miss buttons", out))
        self.run_cli(SAMPLE_XML, lambda out: self.assertNotIn("the list can miss buttons", out))

    def run_cli(self, xml, check):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            adb_bin = tmp / "adb"
            adb_bin.write_text(FAKE_ADB, encoding="utf-8")
            adb_bin.chmod(0o755)
            Image.new("RGB", (1080, 2400)).save(tmp / "in.png")
            (tmp / "ui.xml").write_text(xml, encoding="utf-8")
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", RUNNER_TEMP=str(tmp),
                       FAKE_PNG=str(tmp / "in.png"), FAKE_XML=str(tmp / "ui.xml"))
            env.pop("COLOR_FILTER", None)
            env.pop("ECR_ACTION_LOG", None)
            done = subprocess.run([sys.executable, str(ROOT / "scripts/android/screen.py"), str(tmp / "out"), "01"],
                                  cwd=ROOT, env=env, capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, 0, done.stderr)
            check(done.stdout)

    def test_cli_with_stub_adb(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            adb_bin = bin_dir / "adb"
            adb_bin.write_text(FAKE_ADB, encoding="utf-8")
            adb_bin.chmod(0o755)
            fake_png = tmp / "in.png"
            Image.new("RGB", (1080, 2400), (240, 240, 240)).save(fake_png)
            fake_xml = tmp / "ui.xml"
            fake_xml.write_text(SAMPLE_XML, encoding="utf-8")
            out_dir = tmp / "out"
            env = dict(
                os.environ,
                PATH=f"{bin_dir}:{os.environ['PATH']}",
                RUNNER_TEMP=str(tmp),
                FAKE_PNG=str(fake_png),
                FAKE_XML=str(fake_xml),
            )
            env.pop("COLOR_FILTER", None)
            env.pop("ECR_ACTION_LOG", None)
            done = subprocess.run(
                [sys.executable, str(ROOT / "scripts/android/screen.py"), str(out_dir), "01"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            out_lines = done.stdout.splitlines()
            self.assertEqual(
                out_lines[0],
                f"screenshot: {out_dir}/01.png (screen 1080x2400; image is half size: multiply positions read on it by 2)",
            )
            self.assertEqual(out_lines[1:6], [
                '- button "Partial Card" centre=(100,800)',
                '- button "Send Tab 2 of 3" centre=(540,2200)',
                '- field "" centre=(540,1060)',
                '- text "Welcome back" centre=(290,160)',
                '- button "Continue" centre=(540,1880)',
            ])
            self.assertNotIn("Hidden Left Card", done.stdout)
            self.assertNotIn("Invisible Ghost", done.stdout)
            self.assertNotIn("Below Fold", done.stdout)
            with Image.open(out_dir / "01.png") as saved:
                self.assertEqual(saved.size, (540, 1200))
            self.assertTrue((out_dir / "01.xml").exists())

    def test_parse_tree_strips_prefix_and_parses_valid_xml(self):
        root, body = android_screen.parse_tree("adb warning\n" + SAMPLE_XML)
        self.assertIsNotNone(root)
        self.assertTrue(body.startswith("<hierarchy"))
        self.assertEqual(len(android_screen.elements(root, 1080, 2400)), 5)

    def test_parse_tree_refuses_doctype_entity_nul_and_oversized(self):
        doctype = '<!DOCTYPE x [<!ENTITY a "secret">]><hierarchy><node clickable="true" text="&a;" bounds="[0,0][200,100]"/></hierarchy>'
        root, body = android_screen.parse_tree(doctype)
        self.assertIsNone(root)
        self.assertEqual(body, "")

        entity_only = '<!entity x "y"><hierarchy/>'
        self.assertEqual(android_screen.parse_tree(entity_only), (None, ""))

        nul = '<hierarchy><node text="a\x00b"/></hierarchy>'
        self.assertEqual(android_screen.parse_tree(nul), (None, ""))

        self.assertEqual(android_screen.parse_tree("no xml here"), (None, ""))

        oversized = "<hierarchy>" + ("a" * (5_000_000 + 1)) + "</hierarchy>"
        self.assertEqual(android_screen.parse_tree(oversized), (None, ""))

    @unittest.skipUnless(HAS_PIL, "Pillow is not installed")
    def test_cli_refuses_doctype_xml_from_adb(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            bin_dir = tmp / "bin"
            bin_dir.mkdir()
            adb_bin = bin_dir / "adb"
            adb_bin.write_text(FAKE_ADB, encoding="utf-8")
            adb_bin.chmod(0o755)
            fake_png = tmp / "in.png"
            Image.new("RGB", (1080, 2400), (240, 240, 240)).save(fake_png)
            fake_xml = tmp / "ui.xml"
            fake_xml.write_text(
                '<!DOCTYPE x [<!ENTITY a "Injected">]><hierarchy>'
                '<node class="android.widget.Button" clickable="true" text="&a;" bounds="[100,200][500,400]" />'
                '</hierarchy>',
                encoding="utf-8",
            )
            out_dir = tmp / "out"
            env = dict(
                os.environ,
                PATH=f"{bin_dir}:{os.environ['PATH']}",
                RUNNER_TEMP=str(tmp),
                FAKE_PNG=str(fake_png),
                FAKE_XML=str(fake_xml),
            )
            env.pop("COLOR_FILTER", None)
            env.pop("ECR_ACTION_LOG", None)
            done = subprocess.run(
                [sys.executable, str(ROOT / "scripts/android/screen.py"), str(out_dir), "01"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertNotIn("Injected", done.stdout)
            self.assertEqual((out_dir / "01.xml").read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()
