import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time


def run(*args, **kwargs):
    return subprocess.run(args, check=True, timeout=8, **kwargs)


def wait_for(check):
    end = time.monotonic() + 5
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        time.sleep(.05)
    raise AssertionError("timed out waiting for terminal state")


root = Path(sys.argv[1]).resolve()
for tool in ("Xvfb", "xauth", "xrdb", "xterm", "xdotool", "xclip"):
    if not shutil.which(tool):
        raise SystemExit("missing tool: " + tool)

with tempfile.TemporaryDirectory(prefix="vertrice-clipboard-") as directory:
    work = Path(directory)
    processes = []
    env = os.environ.copy()
    env["XAUTHORITY"] = str(work / "authority")
    display = next(number for number in range(170, 270)
                   if not Path(f"/tmp/.X11-unix/X{number}").exists()
                   and not Path(f"/tmp/.X{number}-lock").exists())
    env["DISPLAY"] = f":{display}"
    run("xauth", "-f", env["XAUTHORITY"], "add", env["DISPLAY"],
        "MIT-MAGIC-COOKIE-1", secrets.token_hex(16), capture_output=True)
    fixture = work / "fixture"
    fixture.write_text("#!" + sys.executable + "\n" + '''import os
import signal
import tty
from pathlib import Path

tty.setraw(0)
signal.signal(signal.SIGUSR1, lambda *_: os.write(1, b"\\x1b[?1000h"))
signal.signal(signal.SIGUSR2, lambda *_: os.write(1, b"\\x1b[?1000l"))
os.write(1, b"\\x1b[?2004hTerminalCopyToken\\r\\nShiftCopyToken\\r\\n")
with open(os.environ["CAPTURE"], "ab", buffering=0) as output:
    Path(os.environ["READY"]).write_text(str(os.getpid()))
    while True:
        data = os.read(0, 4096)
        if not data:
            break
        output.write(data)
''')
    fixture.chmod(0o755)
    try:
        server = subprocess.Popen(["Xvfb", env["DISPLAY"], "-screen", "0", "1024x768x24",
                                   "-noreset", "-nolisten", "tcp", "-auth", env["XAUTHORITY"]],
                                  env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        processes.append(server)
        wait_for(lambda: subprocess.run(["xdotool", "getdisplaygeometry"], env=env,
                                         capture_output=True).returncode == 0)
        run("xrdb", "-merge", str(root / ".config/x11/xresources"), env=env)
        (work / "pi").symlink_to(fixture)
        env["PATH"] = str(work) + os.pathsep + env["PATH"]
        env["TERMINAL"] = "xterm"

        def key(*args):
            run("xdotool", *args, env=env, capture_output=True)

        def selection(name):
            return subprocess.run(["xclip", "-selection", name, "-o"], env=env,
                                  capture_output=True, timeout=8).stdout

        def own_clipboard(value):
            owner = subprocess.Popen(["xclip", "-quiet", "-selection", "clipboard"],
                                     stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, env=env)
            processes.append(owner)
            owner.stdin.write(value)
            owner.stdin.close()
            wait_for(lambda: selection("clipboard") == value)

        for name, command in (
            ("ordinary", ["xterm", "-e", str(fixture)]),
            ("Pi", ["/bin/sh", str(root / ".local/bin/pi-term")]),
        ):
            capture = work / (name + "-input")
            ready = work / (name + "-ready")
            env["CAPTURE"] = str(capture)
            env["READY"] = str(ready)
            own_clipboard(b"clipboard-untouched")
            terminal = subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.PIPE)
            processes.append(terminal)
            wait_for(ready.exists)
            window = wait_for(lambda: subprocess.run(
                ["xdotool", "search", "--pid", str(terminal.pid), "--class", "XTerm"],
                env=env, capture_output=True, text=True).stdout.strip())
            window = window.splitlines()[0]
            key("windowfocus", "--sync", window)
            key("mousemove", "--window", window, "20", "12")
            key("click", "--repeat", "2", "--delay", "120", "1")
            wait_for(lambda: selection("primary").strip() == b"TerminalCopyToken")
            assert selection("clipboard") == b"clipboard-untouched", name
            key("key", "--clearmodifiers", "ctrl+shift+c")
            wait_for(lambda: selection("clipboard").strip() == b"TerminalCopyToken")
            assert capture.read_bytes() == b"", (name, "copy leaked input")
            payload = "paste café\nsecond line".encode()
            own_clipboard(payload)
            key("key", "--clearmodifiers", "ctrl+shift+v")
            plain = payload.replace(b"\n", b"\r")
            wait_for(lambda: plain in capture.read_bytes())
            pasted = capture.read_bytes()
            assert pasted in (plain, b"\x1b[200~" + plain + b"\x1b[201~"), (name, pasted)
            paste_mode = "bracketed" if pasted != plain else "unbracketed"
            capture.write_bytes(b"")
            key("key", "--clearmodifiers", "shift+Insert")
            wait_for(lambda: b"TerminalCopyToken" in capture.read_bytes())
            capture.write_bytes(b"")
            key("key", "--clearmodifiers", "ctrl+c")
            wait_for(lambda: capture.read_bytes() == b"\x03")
            capture.write_bytes(b"")
            os.kill(int(ready.read_text()), signal.SIGUSR1)
            time.sleep(.1)
            key("keydown", "Shift_L")
            try:
                key("mousemove", "--window", window, "20", "32")
                key("click", "--repeat", "2", "--delay", "120", "1")
            finally:
                key("keyup", "Shift_L")
            wait_for(lambda: selection("primary").strip() == b"ShiftCopyToken")
            # The wheel report must be the first input: Shift's clicks, had they
            # reached the application late, would come before it.
            key("click", "4")
            wait_for(lambda: len(capture.read_bytes()) >= 4)
            assert capture.read_bytes().startswith(b"\x1b[M`"), (name, "Shift selection reached application", capture.read_bytes())
            capture.write_bytes(b"")
            os.kill(int(ready.read_text()), signal.SIGUSR2)
            time.sleep(.1)
            key("click", "2")
            if name == "Pi":
                time.sleep(.2)
                assert capture.read_bytes() == b"", "Pi middle paste was not suppressed"
            else:
                wait_for(lambda: b"ShiftCopyToken" in capture.read_bytes())
            terminal.terminate()
            terminal.wait(timeout=5)
            print("PASS", name, "PRIMARY, explicit CLIPBOARD, Unicode multiline", paste_mode,
                  "paste, Ctrl+C, Shift selection, wheel, middle-button policy")
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
