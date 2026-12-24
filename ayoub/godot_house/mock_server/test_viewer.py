"""Tiny text viewer: connects like Godot does and prints what it gets.
Useful to check the mock (or the real central app) without Godot.

    python test_viewer.py                 # interactive: type LOCK:UNLOCK
    python test_viewer.py --demo          # sends a few commands and exits
"""
import argparse
import socket
import sys
import threading
import time


def reader(sock):
    buf = b""
    while True:
        data = sock.recv(4096)
        if not data:
            print("server closed the connection")
            return
        buf += data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            text = line.decode("utf-8")
            if text.startswith("PING"):
                sock.sendall(b"PONG|0|SYS:PONG\n")
            else:
                print("<-", text, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    sock = socket.create_connection((a.host, a.port))
    threading.Thread(target=reader, args=(sock,), daemon=True).start()
    n = 1

    def send(body, kind="CMD"):
        nonlocal n
        line = f"{kind}|{n if kind == 'CMD' else 0}|{body}"
        n += 1
        print("->", line, flush=True)
        sock.sendall((line + "\n").encode())

    send("VIEW3D:REGISTER:v1", "HELLO")
    if a.demo:
        for body in ["LOCK:UNLOCK", "AC:SET_TEMP:99", "AC:SET_TEMP:22", "ac:set_mode:heat",
                     "LIGHT:SET_COLOR:LIVING,BLUE", "WASHER:START:QUICK", "WASHER:START:QUICK",
                     "LOCK:KEYPAD:0000", "NOPE:X", "SYS:RUN_SCENARIO:LEAVE_HOME"]:
            time.sleep(0.3)
            send(body)
        time.sleep(4)
        return
    for line in sys.stdin:
        if line.strip():
            send(line.strip())


if __name__ == "__main__":
    main()
