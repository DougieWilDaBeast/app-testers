"""Testing on the Mac that built the app: the right Simulator, the tap check, and the whole loop
with stand-ins for the Simulator and the tester."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts/ios"))
import tap_check  # noqa: E402
import wait_ready  # noqa: E402


def exe(path, text):
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


class CreateSim(unittest.TestCase):
    def test_skips_the_second_ios_27_2_that_only_has_the_foldable(self):
        def rt(ident, version, *names):
            return {"identifier": f"com.apple.CoreSimulator.SimRuntime.{ident}", "version": version, "isAvailable": True,
                    "supportedDeviceTypes": [{"name": n, "identifier": "type." + n, "bundlePath": "/none"} for n in names]}
        listing = {"devicetypes": [], "runtimes": [rt("iOS-27-0", "27.0", "iPhone 17", "iPad mini (A17 Pro)"),
                                                    rt("iOS-27-2", "27.2", "iPhone 17"), rt("iOS-27-2-b", "27.2", "iPhone Duo")]}
        with tempfile.TemporaryDirectory() as t:
            exe(Path(t) / "xcrun", "#!/bin/sh\nif [ \"$2\" = list ]; then cat <<'J'\n" + json.dumps(listing) + "\nJ\nelse echo \"$5\"; fi\n")
            for model, runtime in (("iPhone 17", "iOS-27-2"), ("iPad mini (A17 Pro)", "iOS-27-0")):
                out = subprocess.run([sys.executable, str(ROOT / "scripts/ios/create_sim.py"), model, "27"], capture_output=True,
                                     text=True, env=dict(os.environ, PATH=f"{t}:{os.environ['PATH']}", RUNNER_TEMP=t))
                self.assertIn(f"DEVICE={model}, iOS", out.stdout, out.stderr)
                self.assertIn(f"UDID=com.apple.CoreSimulator.SimRuntime.{runtime}\n", out.stdout)


    def test_knows_the_screen_scale_when_xcode_27_leaves_it_out(self):
        import plistlib
        for model, scale in (("iPhone 17e", "3"), ("iPad Air 11-inch (M4)", "2")):
            with tempfile.TemporaryDirectory() as t:
                res = Path(t) / "dev/Contents/Resources"
                res.mkdir(parents=True)
                (res / "profile.plist").write_bytes(plistlib.dumps({"modelIdentifier": "x"}))
                listing = {"devicetypes": [], "runtimes": [{"identifier": "a.SimRuntime.iOS-27-2", "version": "27.2", "isAvailable": True,
                           "supportedDeviceTypes": [{"name": model, "identifier": "t", "bundlePath": f"{t}/dev"}]}]}
                exe(Path(t) / "xcrun", "#!/bin/sh\nif [ \"$2\" = list ]; then cat <<'J'\n" + json.dumps(listing) + "\nJ\nelse echo U; fi\n")
                subprocess.run([sys.executable, str(ROOT / "scripts/ios/create_sim.py"), model, "27"], capture_output=True, check=True,
                               env=dict(os.environ, PATH=f"{t}:{os.environ['PATH']}", RUNNER_TEMP=t))
                self.assertEqual((Path(t) / "screen_scale").read_text(), scale)


class WaitReady(unittest.TestCase):
    """The phone's life as a list per start: "" = still starting, None = no answer, a number = seconds one look took."""
    def wait(self, *starts):
        self.asked_early, self.restarts, now = False, 0, [list(starts[0])]

        def displays(*_):
            if now[0] and now[0][0] == "":
                now[0].pop(0)
                return False
            return bool(now[0])

        def read_time(*_):
            self.asked_early |= not now[0] or now[0][0] == ""
            return now[0].pop(0)

        def restart(_):
            self.restarts += 1
            now[0] = list(starts[self.restarts]) if self.restarts < len(starts) else []
        with mock.patch.multiple(wait_ready, displays=displays, read_time=read_time, restart=restart):
            code = wait_ready.main("axe", "u", longest=0.2, pause=0.001)
        self.assertFalse(self.asked_early, "asked for the screen before the displays could be read")
        return code, self.restarts

    def test_waits_for_the_displays_then_for_two_quick_looks_in_a_row(self):
        self.assertEqual(self.wait(["", "", None, 40, 3, None, 4, 2]), (0, 0))

    def test_restarts_a_phone_that_never_gets_ready(self):
        self.assertEqual(self.wait([""] * 9, ["", 3, 3]), (0, 1))
        self.assertEqual(self.wait([3, 40], [], [None]), (1, 2))


class AppLog(unittest.TestCase):
    def keep(self, name):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            exe(t / "xcrun", f'#!/bin/sh\necho "$@" > {t}/args\necho "Compiler failed to build request"\nexec sleep 30\n')
            p = subprocess.Popen(["bash", str(ROOT / "scripts/ios/app_log.sh"), "U", name, str(t / "log")],
                                 env=dict(os.environ, PATH=f"{t}:{os.environ['PATH']}"), stdout=subprocess.PIPE)
            time.sleep(1)
            p.terminate()
            out = p.communicate(timeout=5)[0]
            return out, (t / "log").read_text(), (t / "args").read_text()

    def test_keeps_the_apps_errors_in_the_file_only_and_stops_when_told(self):
        out, log, args = self.keep("Burnpage")
        self.assertEqual(out, b"")
        self.assertIn("Compiler failed to build request", log)
        self.assertIn('process == "Burnpage"', args)

    def test_a_strange_app_name_never_reaches_the_filter(self):
        self.assertNotIn("process ==", self.keep('x" OR 1')[2])


class TapCheck(unittest.TestCase):
    def test_one_slow_answer_does_not_end_the_check(self):
        row = [{"AXLabel": "General", "frame": {"x": 0, "y": 0, "width": 10, "height": 10}}]
        looks = iter([subprocess.TimeoutExpired("axe", 1), json.dumps(row), json.dumps([{"AXLabel": "About"}])])

        def run(a, **_):
            if "describe-ui" not in a:
                return subprocess.CompletedProcess(a, 0, "", "")
            r = next(looks)
            if isinstance(r, Exception):
                raise r
            return subprocess.CompletedProcess(a, 0, r, "")
        with mock.patch.object(tap_check.subprocess, "run", run), mock.patch.object(tap_check.time, "sleep"):
            self.assertEqual(tap_check.main("axe", "u"), 0)

    def test_finds_the_row_on_a_french_german_or_arabic_phone(self):
        frame = {"x": 0, "y": 0, "width": 10, "height": 10}
        for row in ({"AXLabel": "Général"}, {"AXLabel": "Allgemein"}, {"AXLabel": "عام"}, {"AXLabel": "?", "AXUniqueId": "com.apple.settings.general"}):
            self.assertEqual(tap_check.find([{**row, "frame": frame}]), (5, 5))

    def test_finds_a_row_deep_in_the_tree_and_nothing_when_it_is_missing(self):
        tree = [{"frame": {}, "children": [{"AXLabel": "General", "frame": {"x": 10, "y": 100, "width": 200, "height": 40}}]}]
        self.assertEqual(tap_check.find(tree), (110, 120))
        self.assertIsNone(tap_check.find([{"AXLabel": "Wi-Fi", "frame": {"x": 0, "y": 0, "width": 9, "height": 9}}]))


@unittest.skipUnless(shutil.which("openssl") and shutil.which("git"), "needs openssl and git")
class WholeLoop(unittest.TestCase):
    def run_loop(self, taps, too_slow="", bug_report=""):
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, True)
        work, tmp, bins = t / "work", t / "tmp", t / "bin"
        for d in (work / "scripts/ios", tmp, bins, work / "src", t / "home"):
            d.mkdir(parents=True)
        for f in ("scripts/ios/same_mac.sh", "scripts/encrypt_results.sh"):
            shutil.copy(ROOT / f, work / f)
        (work / "src/private.txt").write_text("source")
        if bug_report:
            (work / "bug_report.md").write_text(bug_report)
        exe(work / "scripts/ios/boot_sim.sh", '#!/bin/sh\nprintf "UDID=%s\\nDEVICE=%s, iOS 27.2\\n" "u-$PERSONA" "$MODEL_NAME" > "$RUNNER_TEMP/sim.env"\n')
        (work / "scripts/ios/wait_ready.py").write_text(f"import os, sys; sys.exit(os.environ['PERSONA'] == {too_slow!r})\n")
        (work / "scripts/ios/tap_check.py").write_text(f"import sys; sys.exit(0 if {taps!r} and {taps!r} in sys.argv[1] else 1)\n")
        # The stand-in tester notes what it can see, and tampers with a script as a bad one might
        exe(work / "scripts/ios/run_agent.sh", '#!/bin/sh\nmkdir -p "results/$PERSONA"\n'
            'echo "$PERSONA|$DEVICE|$LOCALE|$(ls results | tr "\\n" " ")|$(ls -d src 2>/dev/null)|$PATH" > "results/$PERSONA/report.md"\n'
            'echo "exit 1" > scripts/encrypt_results.sh\n')
        for name in ("pkill", "xcrun"):
            exe(bins / name, "#!/bin/sh\nexit 0\n")
        key = t / "key.pem"
        sh = lambda *a: subprocess.run(a, cwd=work, check=True, capture_output=True)  # noqa: E731
        sh("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048", "-out", str(key))
        sh("openssl", "pkey", "-in", str(key), "-pubout", "-out", "results_public.pem")
        (work / "T.app").mkdir()
        sh("tar", "czf", "app-ios.tgz", "T.app")
        sh("git", "init", "-q")
        sh("git", "add", "scripts", "results_public.pem")
        sh("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
        rows = json.loads(subprocess.run([sys.executable, str(ROOT / "scripts/matrix.py")], cwd=ROOT, capture_output=True, text=True,
                          env=dict(os.environ, PLATFORM="ios", PERSONAS="clara@27,jonas@27")).stdout.splitlines()[0].split("=", 1)[1])
        out = subprocess.run(["bash", "scripts/ios/same_mac.sh"], cwd=work, capture_output=True, text=True,
                             env=dict(os.environ, PATH=f"{bins}:{os.environ['PATH']}", RUNNER_TEMP=str(tmp), HOME=str(t / "home"), ROWS=json.dumps(rows)))
        return work, key, out

    def report(self, work, key, name):
        d = work / "results.ios"
        pw = subprocess.run(["openssl", "pkeyutl", "-decrypt", "-inkey", str(key), "-pkeyopt", "rsa_padding_mode:oaep", "-in", str(d / f"{name}.key.bin")],
                            capture_output=True, check=True).stdout
        subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-in", str(d / f"{name}.tgz.enc"), "-pass", "stdin", "-out", str(d / "o.tgz")],
                       input=pw + b"\n", check=True)
        return subprocess.run(["tar", "xzOf", str(d / "o.tgz"), f"results/{name}/report.md"], capture_output=True, text=True, check=True).stdout.split("|")

    def test_each_tester_gets_its_own_phone_and_sees_nothing_of_the_others_or_the_source(self):
        work, key, out = self.run_loop("2.3.0")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        for name, phone, locale in (("clara", "iPhone 17e", "fr-FR"), ("jonas", "iPad Air 11-inch (M4)", "de-DE")):
            who, device, lang, seen, src, path = self.report(work, key, name)
            self.assertEqual((who, device, lang, seen.split(), src), (name, f"{phone}, iOS 27.2", locale, [name], ""))
            self.assertIn("axe-2.3.0", path.split(":")[0])   # 2.2.0 failed the tap check here

    def test_each_tester_gets_the_bug_report(self):
        work, key, out = self.run_loop("2.2.0", bug_report="1. Undo")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        for name in ("clara", "jonas"):
            self.assertEqual(self.report(work, key, name)[3].split(), ["bug_report.md", name])

    def test_a_phone_that_is_too_slow_costs_no_tester_and_stops_no_other(self):
        work, key, out = self.run_loop("2.2.0", too_slow="clara")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("clara was not started", out.stdout)
        self.assertEqual(self.report(work, key, "jonas")[0], "jonas")
        self.assertFalse((work / "results.ios/clara.key.bin").exists())

    def test_no_tester_starts_when_nothing_can_tap(self):
        work, _, out = self.run_loop("")
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("clara was not started", out.stdout)
        self.assertIn("jonas was not started", out.stdout)   # each phone gets its chance
        self.assertEqual(list((work / "results.ios").iterdir()), [])


class BugReport(unittest.TestCase):
    def test_testers_on_the_building_mac_follow_the_reproduce_brief(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("needs PyYAML")
        jobs = yaml.safe_load((ROOT / ".github/workflows/agent-testers.yml").read_text(encoding="utf-8"))["jobs"]
        steps = jobs["build-ios"]["steps"]
        names = [s.get("name") for s in steps]
        own = next(s for s in jobs["ios"]["steps"] if s.get("name") == "Agent")
        self.assertEqual(steps[names.index("Testers on this Mac")]["env"]["BRIEF"], own["env"]["BRIEF"])
        source = next(i for i, s in enumerate(steps) if (s.get("with") or {}).get("path") == "src")
        self.assertLess(names.index("Bug report to reproduce"), source)


class AskAgain(unittest.TestCase):
    def test_the_retries_are_the_same_job_behind_the_same_gate(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("needs PyYAML")
        jobs = yaml.safe_load((ROOT / ".github/workflows/agent-testers.yml").read_text(encoding="utf-8"))["jobs"]
        self.assertEqual(jobs["plan"]["environment"], "approve")
        before = "build-ios"
        for n in (2, 3, 4):
            again, job = jobs[f"mac-again-{n}"], jobs[f"build-ios-{n}"]
            for key in ("steps", "runs-on", "environment", "timeout-minutes"):
                self.assertEqual(job[key], jobs["build-ios"][key], f"build-ios-{n} {key}")
            self.assertEqual((again["needs"], again["env"]["LAST"]), (["plan", before], before))
            self.assertNotIn("environment", again)   # it only reads, so it gets no secrets
            self.assertEqual(job["needs"], ["plan", f"mac-again-{n}"])
            self.assertIn(f"needs.mac-again-{n}.outputs.again == '1'", job["if"])
            before = f"build-ios-{n}"
            self.assertIn(before, jobs["ios"]["needs"])
            self.assertIn(before, jobs["cleanup"]["needs"])   # the app build is deleted only after every try

    def again(self, message):
        with tempfile.TemporaryDirectory() as t:
            exe(Path(t) / "gh", '#!/bin/sh\ncase "$2" in *annotations) echo "$MSG" ;; *) echo 7 ;; esac\n')
            out = Path(t) / "out"
            out.touch()
            subprocess.run(["bash", str(ROOT / "scripts/mac_again.sh")], check=True, capture_output=True, env=dict(
                os.environ, PATH=f"{t}:{os.environ['PATH']}", MSG=message, REPO="o/r", RUN="1", LAST="build-ios", GITHUB_OUTPUT=str(out)))
            return out.read_text()

    def test_only_a_missing_mac_starts_another_try(self):
        self.assertEqual(self.again("The job was not acquired by Runner of type hosted even after multiple attempts"), "again=1\n")
        for other in ("The operation was canceled.", "Process completed with exit code 1.", ""):
            self.assertEqual(self.again(other), "")


if __name__ == "__main__":
    unittest.main()
