#!/usr/bin/env python3
"""
Tiny CDP harness used to actually look at the page while building it.

    python3 tools/cdp.py <url> <wait-seconds> <out.png> [js-to-run-first]

Prints console output, page errors, failed requests and the result of the
optional expression, then writes a screenshot. Hand-rolled websocket client so
it needs nothing beyond the stdlib.
"""
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8123/"
WAIT = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
OUT = sys.argv[3] if len(sys.argv) > 3 else "tools/.shot.png"
ACTION = sys.argv[4] if len(sys.argv) > 4 else None
PORT = int(os.environ.get("CDP_PORT", "9333"))
HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(HERE, ".chrome")
WIDTH = int(os.environ.get("SHOT_W", "1440"))
HEIGHT = int(os.environ.get("SHOT_H", "900"))


class WS:
    def __init__(self, url):
        rest = url[5:]
        hostport, _, path = rest.partition("/")
        host, _, port = hostport.partition(":")
        self.s = socket.create_connection((host, int(port or 80)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((
            f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self.id = 0

    def _need(self, n):
        while len(self.buf) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise ConnectionError("closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, obj):
        p = json.dumps(obj).encode()
        h = bytearray([0x81])
        n = len(p)
        if n < 126:
            h.append(0x80 | n)
        elif n < 65536:
            h.append(0x80 | 126); h += struct.pack(">H", n)
        else:
            h.append(0x80 | 127); h += struct.pack(">Q", n)
        m = os.urandom(4)
        h += m
        self.s.sendall(bytes(h) + bytes(b ^ m[i % 4] for i, b in enumerate(p)))

    def recv(self, timeout=1.0):
        self.s.settimeout(timeout)
        b1, b2 = self._need(2)
        op = b1 & 0x0F
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", self._need(2))[0]
        elif n == 127:
            n = struct.unpack(">Q", self._need(8))[0]
        data = self._need(n)
        if op == 0x8:
            raise ConnectionError("closed")
        if op == 0x9:
            return None
        return json.loads(data)


def main():
    chrome = subprocess.Popen([
        "google-chrome", "--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
        f"--user-data-dir={PROFILE}", f"--remote-debugging-port={PORT}",
        "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
        "--hide-scrollbars", f"--window-size={WIDTH},{HEIGHT}", "--mute-audio",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ws_url = None
        for _ in range(90):
            try:
                tabs = json.load(urllib.request.urlopen(
                    f"http://127.0.0.1:{PORT}/json/list", timeout=2))
                pages = [t for t in tabs if t.get("type") == "page"]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                pass
            time.sleep(0.25)
        if not ws_url:
            print("FATAL: cannot attach")
            return 1

        ws = WS(ws_url)
        ev = {"console": [], "exc": [], "failed": [], "net": []}

        def handle(msg):
            m, p = msg.get("method"), msg.get("params") or {}
            if m == "Runtime.consoleAPICalled":
                txt = " ".join(str(a.get("value", a.get("description", "")))
                               for a in p.get("args", []))
                ev["console"].append(f"[{p.get('type')}] {txt}"[:1200])
            elif m == "Runtime.exceptionThrown":
                d = p.get("exceptionDetails", {})
                ev["exc"].append((str(d.get("text", "")) + " " + str(
                    (d.get("exception") or {}).get("description", "")))[:1200])
            elif m == "Network.loadingFailed":
                ev["failed"].append(f"{p.get('errorText')} type={p.get('type')}")
            elif m == "Network.responseReceived":
                r = p.get("response", {})
                ev["net"].append(f"{r.get('status')} {r.get('url','')[-64:]}")

        def call(method, params=None, timeout=25):
            ws.id += 1
            mid = ws.id
            ws.send({"id": mid, "method": method, "params": params or {}})
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    msg = ws.recv(1.0)
                except socket.timeout:
                    continue
                except ConnectionError:
                    return None
                if not msg:
                    continue
                if msg.get("id") == mid:
                    return msg
                handle(msg)
            return None

        for m in ("Page.enable", "Runtime.enable", "Network.enable"):
            call(m)
        call("Page.navigate", {"url": URL})

        deadline = time.time() + WAIT
        while time.time() < deadline:
            try:
                msg = ws.recv(0.4)
            except socket.timeout:
                continue
            except ConnectionError:
                break
            if msg:
                handle(msg)

        if ACTION:
            r = call("Runtime.evaluate", {
                "expression": ACTION, "returnByValue": True, "awaitPromise": True})
            val = ((r or {}).get("result", {}).get("result", {}) or {}).get("value")
            print("=== ACTION ===")
            print(val if isinstance(val, str) else json.dumps(val, indent=1)[:4000])
            end = time.time() + 5
            while time.time() < end:
                try:
                    msg = ws.recv(0.4)
                except socket.timeout:
                    continue
                if msg:
                    handle(msg)

        shot = call("Page.captureScreenshot", {"format": "png"})
        data = ((shot or {}).get("result") or {}).get("data")
        if data:
            open(OUT, "wb").write(base64.b64decode(data))
            print(f"screenshot -> {OUT} ({os.path.getsize(OUT)} bytes)")

        for label, key in (("CONSOLE", "console"), ("EXCEPTIONS", "exc"),
                           ("FAILED", "failed")):
            print(f"\n=== {label} ({len(ev[key])}) ===")
            for line in ev[key][:20]:
                print(" ", line)
        bad = [l for l in ev["net"] if not l.startswith("200")]
        print(f"\n=== NON-200 ({len(bad)}) ===")
        for line in bad[:10]:
            print(" ", line)
        return 0
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=10)
        except Exception:
            chrome.kill()


sys.exit(main())
