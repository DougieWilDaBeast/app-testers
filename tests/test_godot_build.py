"""scripts/build/godot_android.sh: what a test build adds to the throwaway checkout, with a stand-in for Godot."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAKE_GODOT = """#!/usr/bin/env bash
for last; do :; done
case " $* " in *" --export-debug "*) echo apk > "$last" ;; esac
"""


class GodotBuild(unittest.TestCase):
    def build(self, version):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        home, sdk, game = d / "home", d / "sdk", d / "game"
        kept = home / ".godot-ci" / version
        for folder in (kept, sdk / "build-tools/36.1.0", sdk / "platforms/android-36", game):
            folder.mkdir(parents=True)
        (kept / "godot").write_text(FAKE_GODOT)
        (kept / "godot").chmod(0o755)
        (kept / "android_debug.apk").write_text("template")
        (kept / "version.txt").write_text(version)
        (home / ".godot-ci" / "debug.keystore").write_text("key")
        (game / "project.godot").write_text('[autoload]\n\nGameState="*res://game_state.gd"\n')
        env = {"PATH": os.environ["PATH"], "HOME": str(home), "ANDROID_HOME": str(sdk), "JAVA_HOME": str(d),
               "GODOT_VERSION": version}
        r = subprocess.run(["bash", str(ROOT / "scripts/build/godot_android.sh")], cwd=game, env=env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((game / "build/testers/app.apk").exists())
        return game

    def test_names_are_on_from_4_8(self):
        for version in ("4.8-stable", "4.10.1-stable"):
            game = self.build(version)
            project = (game / "project.godot").read_text()
            self.assertIn("general/accessibility_support=1", project)
            self.assertIn('TestersGodotNames="*res://testers_godot_names.gd"', project)
            self.assertIn('GameState="*res://game_state.gd"', project)   # the game's own is kept
            self.assertTrue((game / "testers_godot_names.gd").exists())

    def test_older_godot_is_left_alone(self):
        game = self.build("4.7.2-stable")
        self.assertNotIn("accessibility", (game / "project.godot").read_text())
        self.assertFalse((game / "testers_godot_names.gd").exists())


if __name__ == "__main__":
    unittest.main()
