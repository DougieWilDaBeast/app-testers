"""scripts/count_actions.py, its notes on iOS, scripts/android/interrupt.sh, and the counts in both reports."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import compare  # noqa: E402
import count_actions  # noqa: E402
import summarize  # noqa: E402

ANDROID = """1\tadb\tshell\tinput\ttap\t10\t20
1\tadb\tshell\tinput tap 10 20
0\tscreen\tx.xml\t1080\t2400
1\ttree\ttree-3.xml
1\tadb\tshell\tinput\tswipe\t500\t1500\t500\t500\t400
1\tadb\tshell\tinput\tswipe\t500\t900\t500\t900\t1200
0\ttype\thello there
1\tkeyboard\tshown
1\tadb\tshell\tinput\tkeyevent\tKEYCODE_BACK
1\tadb\tshell\tmonkey\t-p\tcom.app\t1"""


def write_run(base, persona, findings, taps=None):
    d = Path(base, persona, "results", persona)
    d.mkdir(parents=True)
    (d / "findings.json").write_text(json.dumps(findings), encoding="utf-8")
    if taps is not None:
        (d / "taps.json").write_text(json.dumps({"taps": taps}), encoding="utf-8")


class Count(unittest.TestCase):
    def test_android_notes(self):
        self.assertEqual(count_actions.count(ANDROID.splitlines()),
                         {"taps": 3, "swipes": 1, "typed": 1, "keys": 1, "total": 6})

    def test_command_prints_counts_only(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.tsv").write_text(ANDROID, encoding="utf-8")
            out = subprocess.run([sys.executable, str(ROOT / "scripts/count_actions.py"), f"{d}/a.tsv", f"{d}/t.json", "anna"],
                                 capture_output=True, text=True, check=True).stdout
            self.assertEqual(out, "anna: 3 taps, 1 swipes, 1 texts typed, 1 keys\n")
            self.assertEqual(json.loads(Path(d, "t.json").read_text())["total"], 6)

    def test_ios_gestures_are_noted_only_when_they_worked(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d, "actions.tsv")
            for code in (0, 1):
                Path(d, "axe").write_text(f"#!/bin/sh\nexit {code}\n")
                Path(d, "axe").chmod(0o755)
                subprocess.run(["bash", str(ROOT / "scripts/ios/gesture.sh"), "tap", "1", "2"], capture_output=True, check=False,
                               env=dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", UDID="x", APP_ID="y", ACTION_LOG=str(log)))
            self.assertEqual(log.read_text(), "0\tgesture\ttap\n")
            self.assertEqual(count_actions.count(log.read_text().splitlines())["taps"], 1)

    def test_reports_show_the_counted_taps_not_the_agents(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            said = {"goal_reached": "yes", "actions": 5, "taps": 1, "issues": []}
            write_run(a, "anna", said, 9)
            write_run(b, "anna", said, 6)
            write_run(b, "malik", said)
            md = summarize.render([], [], [], False, ([], ""), summarize.load_walkthrough(b))
            self.assertIn("| Score | Taps counted |", md)
            self.assertIn("| yes | 5 |  | 6 |", md)
            self.assertIn("| yes | 5 |  |  |", md)   # no notes: empty, not the agent's own number
            self.assertIn("| anna | 9 | 6 | -3 |", compare.render(compare.load(a), compare.load(b)))


class Interrupt(unittest.TestCase):
    def test_message_then_call_after_enough_actions(self):
        with tempfile.TemporaryDirectory() as d:
            calls, log, sent = Path(d, "calls"), Path(d, "actions.tsv"), Path(d, "sent.txt")
            Path(d, "adb").write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n')
            Path(d, "adb").chmod(0o755)
            log.write_text("0\tscreen\tx\n1\tadb\tshell\tinput\ttap\t1\t2\n")
            env = dict(os.environ, PATH=f"{d}:{os.environ['PATH']}", INTERRUPT_SMS_AT="2", INTERRUPT_CALL_AT="3",
                       INTERRUPT_RING="0", INTERRUPT_POLL="0.05")
            run = subprocess.Popen(["bash", str(ROOT / "scripts/android/interrupt.sh"), str(log), str(sent)], env=env)
            try:
                time.sleep(0.4)
                self.assertFalse(calls.exists(), "one action is not enough")
                with log.open("a") as f:
                    f.write("0\ttype\thi\n1\tadb\tshell\tinput tap 3 4\n")
                self.assertEqual(run.wait(timeout=10), 0)
            finally:
                run.kill()
            self.assertEqual([c.split()[1:3] for c in calls.read_text().splitlines()],
                             [["sms", "send"], ["gsm", "call"], ["gsm", "cancel"]])
            self.assertEqual([s.split()[0] for s in sent.read_text().splitlines()], ["sms", "call"])

    def test_run_script_starts_it_only_for_that_persona_and_ends_it(self):
        run = (ROOT / "scripts/android/run_agent.sh").read_text(encoding="utf-8")
        self.assertLess(run.index('"${INTERRUPT:-false}" = true'), run.index("interrupt.sh"))
        self.assertLess(run.index("interrupt.sh"), run.index('kill "$INT"'))


if __name__ == "__main__":
    unittest.main()
