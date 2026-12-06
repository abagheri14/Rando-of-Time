"""Longshot 4.0's control bridge, from Python: the running game's status, its log as it comes, and screenshots.

The bridge is a named pipe (Windows) or a socket (Linux) the builder serves when the game starts with HOS_CONTROL
set. Each request is one JSON object on a line, {"id", "cmd", ...}, and each reply one line with the same id, "ok"
and the game's frame; lines with "event" and no "ok" are a subscription's. Keep a subscription on its own
connection: on Windows one pipe handle does one thing at a time, so a waiting read would hold up a request.
Longshot's docs: docs/dev/reference/control-bridge.md.
"""
import json
import os
import shutil
import socket
import time
import uuid


class BridgeError(Exception):
    pass


def pipe_name(tag):
    """A fresh bridge address for one run."""
    name = f"longshot-control-rot-{tag}-{uuid.uuid4().hex[:8]}"
    return name if os.name == "nt" else os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", name + ".sock")


class Bridge:
    def __init__(self, address, wait=60.0):
        self.address = address
        self.next_id = 0
        self._buf = b""
        end = time.time() + wait
        while True:
            try:
                if os.name == "nt":
                    path = address if address.startswith("\\\\") else "\\\\.\\pipe\\" + address
                    self._f = open(path, "r+b", buffering=0)
                    self._sock = None
                else:
                    self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    self._sock.connect(address)
                    self._f = None
                return
            except OSError as e:
                if time.time() > end:
                    raise BridgeError(f"no game answers at {address}: {e}")
                time.sleep(0.5)

    def _send(self, obj):
        data = (json.dumps(obj) + "\n").encode("utf-8")
        if self._f:
            self._f.write(data)
        else:
            self._sock.sendall(data)

    def _recv(self):
        return self._f.read(65536) if self._f else self._sock.recv(65536)

    def line(self):
        """The next line from the game, parsed; None once it closed."""
        while b"\n" not in self._buf:
            chunk = self._recv()
            if not chunk:
                return None
            self._buf += chunk
        raw, self._buf = self._buf.split(b"\n", 1)
        return json.loads(raw.decode("utf-8", "replace"))

    def request(self, cmd, **args):
        """One request; its reply (events in between are dropped: subscribe on another connection)."""
        self.next_id += 1
        rid = self.next_id
        self._send({"id": rid, "cmd": cmd, **{k: v for k, v in args.items() if v is not None}})
        while True:
            msg = self.line()
            if msg is None:
                raise BridgeError(f"the game closed the bridge during {cmd}")
            if msg.get("id") == rid and "ok" in msg:
                if not msg["ok"]:
                    raise BridgeError(f"{cmd}: {msg.get('error')}: {msg.get('message')}")
                return msg

    def subscribe(self, **args):
        self.next_id += 1
        self._send({"id": self.next_id, "cmd": "subscribe", **args})

    def shot(self, dest, timeout=30):
        """A PNG of the game's next frame, moved to dest. The game writes it into its own temp folder under a name we
        give it (as Longshot's own client does), and only a file of that name there is taken."""
        stage = f"shot-{uuid.uuid4().hex}.png"
        r = self.request("shot", stage=stage, timeout=timeout)
        src = r.get("game_path") or r.get("path") or ""
        if os.path.basename(src) != stage or os.path.basename(os.path.dirname(src)).lower() != "temp" \
                or not os.path.isfile(src) or os.path.islink(src):
            raise BridgeError(f"the shot came back as {src!r}, not the {stage} asked for")
        os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
        shutil.move(src, dest)
        return dest

    def close(self):
        try:
            (self._f or self._sock).close()
        except OSError:
            pass
