import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time


RESET = b"\x1b[?1000l\x1b[?1002l\x1b[?1003l\x1b[?1004l\x1b[?1006l\x1b[?1049l"
ENABLE = re.compile(rb"\x1b\[\?(?:1000|1002|1003|1004|1006|1049|2004)h|\x1b\[>\d+u")
FULLSCREEN = b"\x1b[?1049h"
LIMIT = 45
MAX_OUTPUT = 8 * 1024 * 1024
FLAGS = ["--offline", "--no-session", "--no-extensions", "--no-skills",
         "--no-prompt-templates", "--no-themes", "--no-context-files", "--no-tools"]
CASES = [
    ("help", ["--help"], None),
    ("version", ["--version"], None),
    ("print", ["--print"], None),
    ("json", ["--mode", "json"], None),
    ("rpc", ["--mode", "rpc"], None),
    ("invalid", ["--mode", "pty-fixture-invalid"], None),
    ("regular", ["--tui-mode", "regular"], "regular"),
    ("fullscreen", ["--tui-mode", "fullscreen"], "fullscreen"),
]


def kill_group(pid, sig):
    try:
        os.killpg(pid, sig)
    except ProcessLookupError:
        pass


def run_pty(command, env, cwd, rpc=False):
    master, slave = pty.openpty()
    process = None
    started = time.monotonic()
    output = bytearray()
    query_offset = 0
    eof = False
    try:
        attrs = termios.tcgetattr(slave)
        attrs[3] &= ~termios.ECHO
        attrs[3] |= termios.ICANON
        attrs[6][termios.VEOF] = b"\x04"
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=slave,
                                   stdout=slave, stderr=slave, start_new_session=True,
                                   close_fds=True)
        os.close(slave)
        slave = None
        os.set_blocking(master, False)
        rpc_closed = False
        if rpc:
            os.write(master, b'{"id":"pty-state","type":"get_state"}\n')
        while not (eof and process.poll() is not None):
            remaining = LIMIT - (time.monotonic() - started)
            if remaining <= 0:
                raise RuntimeError("PTY case exceeded %ss; output=%r" % (LIMIT, bytes(output[-4000:])))
            ready, _, _ = select.select([master] if not eof else [], [], [], min(0.1, remaining))
            if not ready:
                continue
            try:
                chunk = os.read(master, 65536)
            except OSError as error:
                if error.errno == errno.EIO:
                    chunk = b""
                elif error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
                    continue
                else:
                    raise
            if not chunk:
                eof = True
                continue
            output.extend(chunk)
            if len(output) > MAX_OUTPUT:
                raise RuntimeError("PTY output exceeded %s bytes" % MAX_OUTPUT)
            data = bytes(output)
            if rpc and not rpc_closed:
                for line in data.splitlines():
                    try:
                        response = json.loads(line)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if response.get("id") == "pty-state" and response.get("success") is True:
                        os.write(master, b"\x04")
                        rpc_closed = True
            while True:
                query = re.search(rb"\x1b\[(?:0)?c", data[query_offset:])
                if query is None:
                    break
                query_offset += query.end()
                try:
                    os.write(master, b"\x1b[?1;2c")
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
        return process.wait(timeout=0.2), bytes(output), time.monotonic() - started
    finally:
        if process is not None:
            kill_group(process.pid, signal.SIGTERM)
            kill_group(process.pid, signal.SIGKILL)
            try:
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                raise RuntimeError("PTY child did not reap after SIGKILL")
        if slave is not None:
            os.close(slave)
        os.close(master)


def verify(name, code, output, interactive):
    if code < 0:
        raise AssertionError("child terminated by signal %s" % -code)
    if interactive:
        if code != 0:
            raise AssertionError("interactive startup failed: exit %s" % code)
        if output.count(RESET) != 1:
            raise AssertionError("expected exactly one complete inherited-mode reset, found %s" % output.count(RESET))
        reset_at = output.index(RESET)
        enable = ENABLE.search(output)
        if enable is None or reset_at + len(RESET) > enable.start():
            raise AssertionError("reset must precede the first native output-mode enable")
        if b"\x1b[?2004h" not in output:
            raise AssertionError("native bracketed-paste startup enable not observed")
        if interactive == "fullscreen":
            if FULLSCREEN not in output or output.index(FULLSCREEN) < reset_at + len(RESET):
                raise AssertionError("fullscreen entry must follow inherited-mode reset")
        elif FULLSCREEN in output:
            raise AssertionError("regular mode unexpectedly entered fullscreen")
    else:
        for match in re.finditer(rb"\x1b\[\?([0-9;]+)l", output):
            if set(match.group(1).split(b";")).intersection({b"1000", b"1002", b"1003", b"1004", b"1006", b"1049"}):
                raise AssertionError("non-interactive command emitted inherited-mode reset")
        if ENABLE.search(output):
            raise AssertionError("non-interactive command enabled native terminal output modes")
        if name in ("help", "version") and (code != 0 or not output.strip()):
            raise AssertionError("help/version must succeed with output")
        if name == "invalid" and (code == 0 or b"Invalid mode" not in output):
            raise AssertionError("invalid --mode must fail with its argument diagnostic")
        if name in ("print", "json", "rpc"):
            if code != 0 or b"Warning: No models available." not in output:
                raise AssertionError("empty non-interactive command must exit 0 with placeholder-model warning; actual exit=%s" % code)
            if name in ("rpc", "json"):
                responses = []
                for line in output.splitlines():
                    try:
                        responses.append(json.loads(line))
                    except (ValueError, UnicodeDecodeError):
                        pass
                if name == "json":
                    if not any(row.get("type") == "session" and row.get("id") for row in responses):
                        raise AssertionError("JSON mode did not emit its in-memory session header")
                elif not any(row.get("id") == "pty-state" and row.get("type") == "response" and row.get("command") == "get_state" and row.get("success") is True and row.get("data", {}).get("isStreaming") is False and row.get("data", {}).get("isCompacting") is False for row in responses):
                    raise AssertionError("RPC get_state did not report idle success before EOF shutdown")


def main():
    if len(sys.argv) != 4 or not all(os.path.isabs(arg) for arg in sys.argv[1:]):
        raise SystemExit("usage: python3 pi-terminal-pty.py /absolute/already-patched-disposable-runtime /absolute/source-launcher /absolute/bound-disposable-auth.json")
    runtime = Path(sys.argv[1]).resolve(strict=True)
    launcher = Path(sys.argv[2]).resolve(strict=True)
    auth = Path(sys.argv[3]).resolve(strict=True)
    temporary_root = Path(tempfile.gettempdir()).resolve()
    if temporary_root not in runtime.parents:
        raise SystemExit("runtime must be a disposable copy below the system temporary directory, never an installed or pristine runtime")
    node = shutil.which("node")
    if node is None:
        raise SystemExit("node is required")
    package = runtime / "node_modules/@earendil-works/pi-coding-agent"
    entries = [("modular", package / "dist/cli.js"),
               ("bundled", package / "dist/bundle/cli.js")]
    for _, entry in entries:
        if not entry.is_file():
            raise SystemExit("missing runtime CLI: %s" % entry)
    if not launcher.is_file():
        raise SystemExit("source launcher must be a file")
    with tempfile.TemporaryDirectory(prefix="pi-terminal-pty-") as trial:
        root = Path(trial)
        for kind, entry in entries:
            for wrapped in (False, True):
                route = kind + ("-wrapper" if wrapped else "-direct")
                for name, args, interactive in CASES:
                    home = root / (route + "-" + name)
                    agent = home / "agent"
                    work = home / "work"
                    for directory in (agent, work, home / "tmp", home / ".cache", home / ".config", home / ".local/share"):
                        directory.mkdir(parents=True, exist_ok=True)
                    (agent / "settings.json").write_text(json.dumps({"packages": [], "extensions": [], "skills": [], "prompts": [], "themes": []}))
                    env = {
                        "PATH": str(Path(node).parent) + ":/usr/local/bin:/usr/bin:/bin",
                        "HOME": str(home), "TMPDIR": str(home / "tmp"),
                        "XDG_CACHE_HOME": str(home / ".cache"),
                        "XDG_CONFIG_HOME": str(home / ".config"),
                        "XDG_DATA_HOME": str(home / ".local/share"),
                        "PI_CODING_AGENT_DIR": str(agent), "PI_CA_NATIVE_AUTH_STORAGE": str(auth), "PI_OFFLINE": "1",
                        "PI_SKIP_VERSION_CHECK": "1", "PI_TELEMETRY": "0",
                        "TERM": "xterm-256color", "LANG": "C", "LC_ALL": "C",
                        "JITI_FS_CACHE": "0", "JITI_MODULE_CACHE": "0",
                    }
                    if interactive:
                        env["PI_STARTUP_BENCHMARK"] = "1"
                    command = [node, str(entry)]
                    if wrapped:
                        generation = home / "generation"
                        generation.mkdir()
                        script = generation / "pi"
                        script.write_text("#!/bin/sh\nexec " + shlex.quote(node) + " " + shlex.quote(str(entry)) + ' "$@"\n')
                        script.chmod(0o700)
                        (home / ".local/share/vertrice-pi").mkdir()
                        (home / ".local/share/vertrice-pi/current").symlink_to(generation, target_is_directory=True)
                        command = ["/bin/sh", str(launcher)]
                    label = route + "/" + name
                    output = b""
                    try:
                        code, output, elapsed = run_pty(command + FLAGS + args, env, work, rpc=name == "rpc")
                        verify(name, code, output, interactive)
                    except Exception as error:
                        excerpt = repr(output[-4000:]) if "output" in locals() else "unavailable"
                        raise RuntimeError("%s: %s; output=%s" % (label, error, excerpt)) from error
                    print(json.dumps({"case": label, "status": "PASS", "exit": code,
                                      "elapsed_seconds": round(elapsed, 3), "bytes": len(output),
                                      "resets": output.count(RESET),
                                      "empty_machine_mode": name in ("print", "json", "rpc")}), flush=True)
    print("PASS actual modular/bundled CLI PTY startup and synthetic-HOME launcher matrix; no provider prompts or full onboarding exercised", flush=True)


if __name__ == "__main__":
    main()
