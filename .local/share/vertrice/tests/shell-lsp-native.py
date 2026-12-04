import json
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading

binary = pathlib.Path(sys.argv[1]).resolve(strict=True)
repo = pathlib.Path(__file__).resolve().parents[4]


def check(result, expected, label):
    if result.returncode != expected:
        raise AssertionError((label, result.returncode, result.stdout, result.stderr))


with tempfile.TemporaryDirectory(prefix="shell-lsp-native.") as scratch:
    root = pathlib.Path(scratch)
    home = root / "home"
    current = home / ".local/share/vertrice-shell-lsp/current"
    current.mkdir(parents=True)
    (current / "shell-lsp-oksh").symlink_to(binary)
    good = root / "good.ksh"
    good.write_text('#!/bin/ksh\nset -A names -- one two\nprint -r -- "${names[1]}"\n')
    bad = root / "bad.ksh"
    bad.write_text('#!/bin/ksh\ntypeset -A map\ntypeset -n ref=target\ntypeset -T Point_t=(integer x=0)\nprintf "%(%Y)T\\n" now\nlist=(a b)\n')
    env = dict(os.environ, HOME=str(home))
    wrapper = repo / ".local/bin/shell-check"
    check(subprocess.run([str(wrapper), str(good)], env=env, capture_output=True, text=True), 0, "wrapper clean")
    result = subprocess.run([str(wrapper), str(bad)], env=env, capture_output=True, text=True)
    check(result, 1, "wrapper diagnostics")
    for code in range(2101, 2106):
        assert f"SL{code}" in result.stdout + result.stderr, result
    subprocess.run(["/bin/ksh", "-n", str(good)], check=True)
    edge = root / "edge.ksh"
    edge.write_text('#!/bin/ksh\nset +A names -- one two\nprint -r -- "${names[1]}"\nprintf "%%(not a conversion)\\n"\n')
    check(subprocess.run([str(wrapper), str(edge)], env=env, capture_output=True, text=True), 0, "native array and printf")
    edge.write_text('#!/bin/ksh\n( set -A names -- one two )\nprint -r -- "${names[1]}"\n')
    result = subprocess.run([str(wrapper), str(edge)], env=env, capture_output=True, text=True)
    check(result, 1, "lost native array write")
    assert "SC2031" in result.stdout + result.stderr, result
    print("PASS native CLI, wrapper, ksh syntax, array flow and SL2101-SL2105")
    process = subprocess.Popen([str(binary), "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=env)
    messages = queue.Queue()

    def reader():
        try:
            while True:
                headers = {}
                while True:
                    line = process.stdout.readline()
                    if not line:
                        raise EOFError("LSP closed stdout")
                    if line == b"\r\n":
                        break
                    key, value = line.decode().split(":", 1)
                    headers[key.lower()] = value.strip()
                payload = process.stdout.read(int(headers["content-length"]))
                messages.put(json.loads(payload))
        except Exception as error:
            messages.put(error)

    threading.Thread(target=reader, daemon=True).start()

    def send(method, params=None, ident=None):
        value = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            value["params"] = params
        if ident is not None:
            value["id"] = ident
        payload = json.dumps(value).encode()
        process.stdin.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
        process.stdin.flush()

    def receive(predicate):
        for _ in range(100):
            value = messages.get(timeout=15)
            if isinstance(value, Exception):
                raise value
            if predicate(value):
                return value
        raise AssertionError("too many unrelated LSP messages")

    try:
        send("initialize", {"processId": os.getpid(), "rootUri": root.as_uri(), "capabilities": {}}, 1)
        result = receive(lambda value: value.get("id") == 1)
        assert "result" in result and "capabilities" in result["result"], result
        send("initialized", {})
        send("textDocument/didOpen", {"textDocument": {"uri": bad.as_uri(), "languageId": "shellscript",
                                                       "version": 1, "text": bad.read_text()}})
        result = receive(lambda value: value.get("method") == "textDocument/publishDiagnostics"
                         and value.get("params", {}).get("uri") == bad.as_uri())
        codes = {str(value.get("code")) for value in result["params"]["diagnostics"]}
        assert {f"SL{code}" for code in range(2101, 2106)} <= codes, result
        send("textDocument/didOpen", {"textDocument": {"uri": good.as_uri(), "languageId": "shellscript",
                                                       "version": 1, "text": good.read_text()}})
        result = receive(lambda value: value.get("method") == "textDocument/publishDiagnostics"
                         and value.get("params", {}).get("uri") == good.as_uri())
        assert not result["params"]["diagnostics"], result
        send("shutdown", None, 2)
        result = receive(lambda value: value.get("id") == 2)
        assert "error" not in result, result
        send("exit")
        process.stdin.close()
        assert process.wait(timeout=15) == 0, process.stderr.read().decode()
        print("PASS native stdio LSP initialization, diagnostics, shutdown and exit")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
