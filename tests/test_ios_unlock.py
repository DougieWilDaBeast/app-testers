"""A phone that AXe has locked takes taps again, with a stand-in for AXe that locks the way AXe 2.2.0 does."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UDID = "11111111-2222-3333-4444-555555555555"
# Refuses while the lock file is there. lock_at: the numbers of the calls that lock the phone.
AXE = '''#!{py}
import json, os, sys
d = os.environ["T"]; lock = os.environ["LOCK"]; a = sys.argv[1:]
with open(d + "/calls", "a") as f: f.write(" ".join(a) + "\\n")
n = len(open(d + "/calls").readlines())
if os.environ.get("REFUSE"): sys.stderr.write("Error: The input was refused. No input was sent.\\n"); sys.exit(1)
if a[0] == "describe-ui":
    print(json.dumps([{{"AXValue": open(d + "/field").read()}}])); sys.exit(0)
if n in json.loads(os.environ["LOCK_AT"]) and not os.path.exists(lock):
    open(lock, "w").write(json.dumps({{"simulatorUDID": os.environ["LOCK_UDID"], "reason": "uncertainInputCleanup",
                                      "originalRequest": "SECRET"}}))
if os.path.exists(lock):
    sys.stderr.write("Error: Device input is quarantined; nothing was sent. Check the simulator, then delete " + lock + " to allow input again.\\n"); sys.exit(1)
if "25" in a: open(d + "/field", "w").write(open(d + "/board").read())
'''


class Unlock(unittest.TestCase):
    def go(self, *cmd, lock_at=(), lock_udid=UDID, folder="axe-hid-501"):
        t = self.enterContext(tempfile.TemporaryDirectory())
        b = Path(t)
        (b / folder).mkdir(); (b / "bin").mkdir(); (b / "results/noah").mkdir(parents=True)
        (b / "field").write_text("")
        for name, text in (("axe", AXE.format(py=sys.executable)), ("xcrun", '#!/bin/sh\ncat > "$T/board"\n'), ("sleep", "#!/bin/sh\n")):
            (b / "bin" / name).write_text(text); (b / "bin" / name).chmod(0o755)
        (b / "fast").mkdir(); (b / "fast/sitecustomize.py").write_text("import time\ntime.sleep = lambda s: None\n")
        self.b, self.lock = b, b / folder / "ab-cd-v3.sock.quarantine.json"
        env = dict(os.environ, PATH=f"{b}/bin:{os.environ['PATH']}", T=t, LOCK=str(self.lock), LOCK_AT=json.dumps(list(lock_at)),
                   LOCK_UDID=lock_udid, UDID=UDID, APP_ID="a.b", PERSONA="noah", ACTION_LOG=f"{b}/log", PYTHONPATH=f"{b}/fast")
        r = subprocess.run([*cmd], cwd=t, env=env, capture_output=True, text=True)
        self.calls = (b / "calls").read_text().splitlines()
        return r

    def tap(self, **k):
        return self.go("bash", str(ROOT / "scripts/ios/gesture.sh"), "tap", "10", "20", **k)

    def type(self, **k):
        return self.go(sys.executable, str(ROOT / "scripts/ios/type.py"), "Milk", **k)

    def test_a_tap_that_works_is_as_before(self):
        r = self.tap()
        self.assertEqual((r.returncode, r.stdout), (0, "done: tap 10 20\n"))
        self.assertEqual(self.calls, [f"tap -x 10 -y 20 --udid {UDID}"])
        self.assertEqual((self.b / "log").read_text(), "0\tgesture\ttap\n")

    def test_a_tap_on_a_locked_phone_unlocks_it_and_is_not_repeated(self):
        r = self.tap(lock_at=[1])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("take a screenshot, then repeat it", r.stdout)
        self.assertNotIn("quarantine", r.stdout)
        self.assertFalse(self.lock.exists())
        self.assertEqual([c.split()[0] for c in self.calls], ["tap", "key"])
        self.assertFalse((self.b / "log").exists())
        kept = (self.b / "results/noah/tool_locks.jsonl").read_text()
        self.assertIn("uncertainInputCleanup", kept); self.assertNotIn("SECRET", kept)

    def test_it_tries_again_when_the_phone_locks_once_more(self):
        self.assertIn("works again", self.tap(lock_at=[1, 2]).stdout)
        self.assertFalse(self.lock.exists())

    def test_another_phones_lock_and_other_files_are_left_alone(self):
        for k in ({"lock_udid": "99999999-2222-3333-4444-555555555555"}, {"folder": "other"}):
            r = self.tap(lock_at=[1], **k)
            self.assertIn("quarantined", r.stdout)
            self.assertTrue(self.lock.exists())
            self.assertEqual(len(self.calls), 1)

    def test_a_refused_tap_says_to_try_again_and_is_not_repeated(self):
        os.environ["REFUSE"] = "1"; self.addCleanup(os.environ.pop, "REFUSE")
        r = self.tap()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not a block", r.stdout)
        self.assertEqual(len(self.calls), 1)

    def test_typing_starts_again_after_a_lock_at_any_step(self):
        for step in (1, 2, 3, 4):
            r = self.type(lock_at=[step])
            self.assertIn("typed:", r.stdout, (step, r.stdout, r.stderr))
            self.assertEqual((self.b / "field").read_text(), "Milk")
            self.assertEqual((self.b / "log").read_text(), "0\ttype\t\n")

    def test_typing_without_a_lock_is_done_once(self):
        self.assertIn("typed:", self.type().stdout)
        self.assertEqual(len(self.calls), 5)


if __name__ == "__main__":
    unittest.main()
