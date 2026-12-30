"""User-launched S10 MCP stdio transport. No account, config or process discovery."""
import http.client
import json
import os
import re
import sys
import queue
import threading
import ssl
import io
from contextlib import closing
from time import monotonic

MAX_FRAME = 131072
MAX_REPLY = 4 * 1024 * 1024


def connect(port, task, token):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # PSK-only suite. Never negotiate a certificate fallback with CERT_NONE.
    context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers("ECDHE-PSK-CHACHA20-POLY1305")
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.set_psk_client_callback(lambda hint: (task, token.encode()))
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.connect()
    conn.auto_open = False
    conn.sock = context.wrap_socket(conn.sock)
    return conn


def post(conn, frame, version):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if version:
        headers["MCP-Protocol-Version"] = version
    conn.request("POST", "/mcp", frame, headers)
    response = conn.getresponse()
    body = response.read(MAX_REPLY + 1)
    if response.status == 202:
        return None
    if response.status == 400:
        raise ValueError()
    if response.status != 200 or response.getheader("Content-Type") != "application/json" or len(body) > MAX_REPLY:
        raise ConnectionError()
    return json.loads(body.decode("utf-8"))


def read_frames(frames):
    # A private buffer avoids holding stdin's interpreter shutdown lock.
    with io.BufferedReader(io.FileIO(sys.stdin.fileno(), "rb", closefd=False)) as source:
        while True:
            line = source.readline(MAX_FRAME + 1)
            frames.put(line)
            if not line or len(line) > MAX_FRAME:
                return


def write_line(line):
    # A stalled client may never drain its pipe. Even normal interpreter shutdown
    # would try to flush the same pipe, so bound this write from another thread.
    watchdog = threading.Timer(2, os._exit, args=(2,))
    watchdog.daemon = True
    watchdog.start()
    try:
        print(line, flush=True)
    finally:
        watchdog.cancel()


def serve(conn):
    frames = queue.Queue(maxsize=1)
    threading.Thread(target=read_frames, args=(frames,), daemon=True).start()
    check_at = monotonic() + .3
    version = None
    ready = False
    while True:
        try:
            remaining = check_at - monotonic()
            if remaining <= 0:
                raise queue.Empty
            frame = frames.get(timeout=remaining)
        except queue.Empty:
            # Recheck the live grant even when the client leaves stdin open.
            post(conn, b'{"jsonrpc":"2.0","method":"ping","id":"lease"}', version)
            check_at = monotonic() + .3
            continue
        if not frame:
            return 0
        if len(frame) > MAX_FRAME or not frame.endswith(b"\n"):
            return 2
        finished = False
        uid = None
        req = None
        try:
            req = json.loads(frame.decode("utf-8"))
            if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
                raise ValueError()
            method = req["method"]
            if "id" not in req:
                if method == "notifications/initialized" and version and not ready:
                    if not isinstance(req.get("params", {}), dict) or post(conn, frame, version) is not None:
                        return 2
                    ready = True
                continue
            if type(req["id"]) not in (str, int) or len(str(req["id"])) > 128:
                raise ValueError()
            uid = req["id"]
            if method == "notifications/initialized" or (method == "initialize" and version):
                raise ValueError()
            if not ready and method not in ("initialize", "ping"):
                raise ValueError()
            reply = post(conn, frame, version)
            if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0" or reply.get("id") != uid:
                raise ValueError()
            if method == "initialize":
                negotiated = reply["result"]["protocolVersion"]
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", negotiated):
                    raise ValueError()
                version = negotiated
            line = json.dumps(reply, allow_nan=False)
            finished = (method == "tools/call" and
                        reply.get("result", {}).get("structuredContent") == {"complete": True})
        except (OSError, http.client.HTTPException):
            if uid is not None:
                write_line(json.dumps(dict(jsonrpc="2.0", id=uid,
                                      error=dict(code=-32001, message="S10 session unavailable"))))
            return 2
        except (ValueError, KeyError, TypeError, RecursionError):
            if isinstance(req, dict) and "id" not in req and uid is None:
                return 2
            line = json.dumps(dict(jsonrpc="2.0", id=uid,
                                   error=dict(code=-32000, message="S10 request failed")))
        write_line(line)
        if finished:
            return 0


def main():
    token = os.environ.pop("SKY_MCP_TOKEN", "")
    if (len(sys.argv) != 3
            or not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", sys.argv[2])
            or not re.fullmatch(r"[1-9][0-9]{0,4}", sys.argv[1])
            or int(sys.argv[1]) > 65535 or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token)):
        return 2
    try:
        with closing(connect(int(sys.argv[1]), sys.argv[2], token)) as conn:
            return serve(conn)
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        return 2


if __name__ == "__main__":
    sys.exit(main())
