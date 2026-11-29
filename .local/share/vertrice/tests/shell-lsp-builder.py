import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

REPO = pathlib.Path(__file__).resolve().parents[4]
PIN = "5a417fc0c43b3769e5d876666e5fa2fe7595f9e3"


class Builder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="shell build ")
        self.root = pathlib.Path(self.tmp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.src = self.root / "source"
        self.src.mkdir()
        (self.src / "owner").write_text("preserve\n")
        self.package = self.root / "package"
        self.bin = self.package / ".local/bin"
        self.bin.mkdir(parents=True)
        share = self.package / ".local/share/vertrice/shell-lsp-oksh"
        share.mkdir(parents=True)
        (share / "shell-lsp-oksh.patch").write_text("synthetic\n")
        self.builder = self.bin / "vertrice-shell-lsp-oksh"
        shutil.copyfile(REPO / ".local/bin/vertrice-shell-lsp-oksh", self.builder)
        self.builder.chmod(0o755)
        self.mock = self.root / "mock"
        self.mock.mkdir()
        self.log = self.root / "log"
        self.env = dict(os.environ, HOME=str(self.home), PATH=str(self.mock) + os.pathsep + os.environ["PATH"],
                        SOURCE=str(self.src), LOG=str(self.log), PIN=PIN, GOENV="bad", GOWORK="bad",
                        GOFLAGS="bad", GOTOOLCHAIN="auto", GIT_DIR="bad", GIT_WORK_TREE="bad",
                        GIT_INDEX_FILE="bad", GOPRIVATE="*", GONOPROXY="*", GOVCS="*:all")
        self.script("git", '''import io, os, sys, tarfile
args = sys.argv[1:]
assert os.environ.get("GIT_NO_LAZY_FETCH") == "1"
assert all(key not in os.environ for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"))
with open(os.environ["LOG"], "a") as log: log.write("git " + repr(args) + "\\n")
if args[:1] == ["-C"]: args = args[2:]
if args[:1] == ["rev-parse"]:
    print(os.environ["SOURCE"] if args[1] == "--show-toplevel" else os.environ.get("HEAD", os.environ["PIN"]))
elif args[:1] == ["status"]:
    if os.environ.get("FAIL") == "status": sys.exit(1)
    print(os.environ.get("DIRTY", ""))
elif args[:1] == ["archive"]:
    if os.environ.get("FAIL") == "archive": sys.exit(1)
    path = next(a.split("=", 1)[1] for a in args if a.startswith("--output="))
    with tarfile.open(path, "w") as tar:
        data = b"module synthetic\\n"
        info = tarfile.TarInfo("go.mod"); info.size = len(data); tar.addfile(info, io.BytesIO(data))
elif args[:1] == ["init"]: pass
elif args[:1] == ["apply"]:
    if os.environ.get("FAIL") == "patch": sys.exit(1)
else: sys.exit("unexpected git operation")
''')
        self.go = self.script("go", '''import os, pathlib, signal, sys, time
expected = {"GOENV":"off", "GOWORK":"off", "GOTOOLCHAIN":"local", "GOPROXY":"off", "GOSUMDB":"off", "GOFLAGS":"-mod=readonly", "CGO_ENABLED":"0", "GOPRIVATE":"", "GONOPROXY":"none", "GONOSUMDB":"none", "GOVCS":"*:off"}
assert all(os.environ.get(k) == v for k, v in expected.items()), dict(os.environ)
with open(os.environ["LOG"], "a") as log: log.write("go " + repr(sys.argv[1:]) + "\\n")
if os.environ.get("FAIL") == sys.argv[1]: sys.exit(1)
if os.environ.get("PAUSE") == sys.argv[1]:
    pathlib.Path(os.environ["LOG"] + ".ready").touch()
    os.kill(os.getppid(), signal.SIGTERM)
    time.sleep(0.1)
    sys.exit(1)
if sys.argv[1] == "build":
    path = pathlib.Path(sys.argv[sys.argv.index("-o") + 1])
    path.write_text("#!/bin/sh\\nprintf 'candidate version\\\\n'\\n")
    path.chmod(0o755)
''')
        self.out = self.root / "candidate"

    def tearDown(self):
        self.tmp.cleanup()

    def script(self, name, code):
        path = self.mock / name
        path.write_text("#!" + sys.executable + "\n" + code)
        path.chmod(0o755)
        return path

    def command(self):
        return [str(self.builder), "--source", str(self.src), "--output", str(self.out), "--go", str(self.go)]

    def run_builder(self, **env):
        result = subprocess.run(self.command(), env=dict(self.env, **env), capture_output=True, text=True, timeout=20)
        self.assertEqual((self.src / "owner").read_text(), "preserve\n")
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(list(self.root.glob(".shell-lsp-build.*")), [])
        return result

    def test_success(self):
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        binary = self.out / "shell-lsp-oksh"
        self.assertTrue(os.access(binary, os.X_OK))
        self.assertIn("Nothing installed or activated", result.stdout)
        self.assertEqual(subprocess.check_output([str(binary)], text=True), "candidate version\n")

    def test_refuse_existing(self):
        for kind in ("file", "directory", "symlink", "dangling"):
            with self.subTest(kind=kind):
                if kind == "file": self.out.write_text("owner\n")
                elif kind == "directory": self.out.mkdir()
                else: self.out.symlink_to(self.src if kind == "symlink" else self.root / "absent")
                self.assertNotEqual(self.run_builder().returncode, 0)
                self.assertTrue(self.out.exists() or self.out.is_symlink())
                if kind == "file": self.assertEqual(self.out.read_text(), "owner\n")
                if kind == "directory": self.out.rmdir()
                else: self.out.unlink()

    def test_refuse_dirty_and_wrong_pin(self):
        for env in ({"DIRTY":" M tracked"}, {"DIRTY":"M  staged"}, {"DIRTY":"?? untracked"},
                    {"DIRTY":"!! ignored"}, {"HEAD":"wrong"}):
            with self.subTest(env=env):
                self.assertNotEqual(self.run_builder(**env).returncode, 0)
                self.assertFalse(self.out.exists())

    def test_failures(self):
        for phase in ("status", "archive", "patch"):
            with self.subTest(phase=phase):
                self.assertNotEqual(self.run_builder(FAIL=phase).returncode, 0)
                self.assertFalse(self.out.exists())

    def test_go_failures(self):
        for phase in ("test", "build"):
            with self.subTest(phase=phase):
                self.assertNotEqual(self.run_builder(FAIL=phase).returncode, 0)
                self.assertFalse(self.out.exists())

    def test_interruption(self):
        self.assertNotEqual(self.run_builder(PAUSE="test").returncode, 0)
        self.assertFalse(self.out.exists())

    def test_publication_failure(self):
        self.script("ln", 'import sys\nsys.exit(1)\n')
        self.assertNotEqual(self.run_builder().returncode, 0)
        self.assertFalse(self.out.exists())

    def test_interrupt_after_publication(self):
        real_ln = shutil.which("ln")
        self.script("ln", 'import os, signal, subprocess, sys\nsubprocess.run(' + repr([real_ln]) +
                    ' + sys.argv[1:], check=True)\nos.kill(os.getppid(), signal.SIGTERM)\n')
        self.assertNotEqual(self.run_builder().returncode, 0)
        self.assertTrue((self.out / "shell-lsp-oksh").is_file())
        self.assertEqual(subprocess.check_output([str(self.out / "shell-lsp-oksh")], text=True), "candidate version\n")

    def test_arguments_and_missing_patch(self):
        result = subprocess.run([str(self.builder)], env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 2)
        for args in (["--source"], ["--wat", "no"], self.command()[1:] + ["--go", str(self.go)]):
            self.assertEqual(subprocess.run([str(self.builder)] + args, env=self.env, capture_output=True).returncode, 2)
        (self.package / ".local/share/vertrice/shell-lsp-oksh/shell-lsp-oksh.patch").unlink()
        self.assertNotEqual(self.run_builder().returncode, 0)

    def test_competing_builders(self):
        first = subprocess.Popen(self.command(), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        second = subprocess.Popen(self.command(), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        one = first.communicate(timeout=20)
        two = second.communicate(timeout=20)
        self.assertEqual(sorted([first.returncode, second.returncode]), [0, 1], (one, two))
        self.assertTrue((self.out / "shell-lsp-oksh").is_file())
        self.assertEqual(list(self.root.glob(".shell-lsp-build.*")), [])


if __name__ == "__main__":
    unittest.main()
