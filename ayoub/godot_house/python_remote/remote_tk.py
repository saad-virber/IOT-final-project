"""Smart-home remote in Tkinter, generated from shared/device_catalog.json.

This is the Python twin of the phone in the 3D house: same catalog, same
protocol, same buttons. Copy this pattern into the central app's UI.

    python python_remote/remote_tk.py [--host 127.0.0.1] [--port 5000]

How it works (the 3 rules from the socket lesson):
  1. One background thread reads the socket and cuts the stream at "\\n".
  2. That thread never touches Tkinter: it puts each line in a queue.Queue.
  3. The Tkinter loop empties the queue every 100 ms with root.after().
"""
import argparse
import json
import os
import queue
import socket
import threading
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(HERE, "..", "shared", "device_catalog.json")


def build(kind, msg_id, device, command, params=""):
    return f"{kind}|{msg_id}|{device}:{command}" + (f":{params}" if params else "")


def parse(line):
    kind, msg_id, body = line.strip().split("|", 2)
    parts = body.split(":", 2)
    return kind, int(msg_id), parts[0], parts[1], parts[2] if len(parts) == 3 else ""


def parse_kv(params):
    out = {}
    for pair in params.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out


class Connection:
    """TCP client: reader thread + queue, reconnects every 2 s."""

    def __init__(self, host, port, inbox):
        self.addr = (host, port)
        self.inbox = inbox
        self.sock = None
        self.next_id = 1
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                self.sock = socket.create_connection(self.addr, timeout=3)
                self.sock.settimeout(None)
                self.inbox.put(("INFO", "connected"))
                self._send_raw(build("HELLO", 0, "REMOTE", "REGISTER", "v1"))
                buf = b""
                while True:
                    data = self.sock.recv(4096)
                    if not data:
                        break
                    buf += data
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        line = raw.decode("utf-8", "replace").strip()
                        if line.startswith("PING"):
                            self._send_raw(build("PONG", 0, "SYS", "PONG"))
                        elif line:
                            self.inbox.put(("IN", line))
            except OSError:
                pass
            self.sock = None
            self.inbox.put(("INFO", "disconnected, retrying in 2 s"))
            threading.Event().wait(2.0)

    def _send_raw(self, line):
        with self.lock:
            if self.sock:
                self.sock.sendall((line + "\n").encode("utf-8"))

    def command(self, device, cmd, params=""):
        msg_id = self.next_id
        self.next_id += 1
        line = build("CMD", msg_id, device, cmd, params)
        try:
            self._send_raw(line)
            self.inbox.put(("OUT", line))
        except OSError:
            self.inbox.put(("INFO", "send failed"))
        return msg_id


class RemoteApp:
    def __init__(self, root, conn, inbox, catalog):
        self.root, self.conn, self.inbox = root, conn, inbox
        self.devices = {d["id"]: d for d in catalog["devices"]}
        self.scenarios = catalog.get("scenarios", [])
        self.states = {}
        self.current = None
        root.title("Smart Home Remote")
        root.geometry("900x700")
        root.configure(bg="#11151c")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", background="#11151c", foreground="#e8eef5")
        style.configure("TButton", padding=6)
        style.configure("Status.TLabel", foreground="#9fd3ff", font=("Consolas", 10))
        for w in ("TSpinbox", "TCombobox"):
            style.configure(w, fieldbackground="#1c2330", foreground="#e8eef5", arrowcolor="#e8eef5")
        style.map("TCombobox", fieldbackground=[("readonly", "#1c2330")], foreground=[("readonly", "#e8eef5")])

        left = tk.Frame(root, bg="#0b0e13", width=220)
        left.pack(side="left", fill="y")
        self.status = tk.Label(left, text="● offline", fg="#ff7070", bg="#0b0e13", font=("Segoe UI", 11, "bold"))
        self.status.pack(pady=(12, 6))
        for d in catalog["devices"]:
            b = tk.Button(left, text=d["name"], bg=d.get("color", "#607d8b"), fg="black", relief="flat",
                          font=("Segoe UI", 10, "bold"), command=lambda i=d["id"]: self.show(i))
            b.pack(fill="x", padx=10, pady=3)
        tk.Label(left, text="Scenarios", fg="#e8eef5", bg="#0b0e13", font=("Segoe UI", 10, "bold")).pack(pady=(12, 2))
        for name in self.scenarios:
            tk.Button(left, text=name.replace("_", " ").title(), relief="flat",
                      command=lambda n=name: self.conn.command("SYS", "RUN_SCENARIO", n)).pack(fill="x", padx=10, pady=2)

        right = tk.Frame(root, bg="#11151c")
        right.pack(side="left", fill="both", expand=True, padx=14, pady=10)
        self.title = tk.Label(right, text="Pick a device", fg="#e8eef5", bg="#11151c", font=("Segoe UI", 18, "bold"))
        self.title.pack(anchor="w")
        self.state_label = ttk.Label(right, text="", style="Status.TLabel", justify="left")
        self.state_label.pack(anchor="w", pady=6)
        self.controls = tk.Frame(right, bg="#11151c")
        self.controls.pack(fill="x")
        self.result = tk.Label(right, text="", fg="#8ef0a0", bg="#11151c", font=("Consolas", 10), anchor="w")
        self.result.pack(fill="x", pady=6)
        self.log = tk.Text(right, height=10, bg="#0b0e13", fg="#cfd8dc", font=("Consolas", 9), relief="flat")
        self.log.pack(fill="both", expand=True)
        self.root.after(100, self.poll)

    def show(self, device_id):
        self.current = device_id
        d = self.devices[device_id]
        self.title.config(text=f"{d['name']}   [{device_id}]")
        for w in self.controls.winfo_children():
            w.destroy()
        for r, cmd in enumerate(d["commands"]):
            tk.Label(self.controls, text=cmd.get("label", cmd["cmd"]), fg="#e8eef5", bg="#11151c").grid(row=r, column=0, sticky="w", pady=2)
            widgets = []
            for c, p in enumerate(cmd.get("params", [])):
                if p["type"] == "int":
                    var = tk.StringVar(value=str(p["default"]))
                    ttk.Spinbox(self.controls, from_=p["min"], to=p["max"], textvariable=var, width=8).grid(row=r, column=1 + c, padx=3)
                else:
                    var = tk.StringVar(value=p.get("default", p["options"][0]))
                    ttk.Combobox(self.controls, values=p["options"], textvariable=var, width=10, state="readonly").grid(row=r, column=1 + c, padx=3)
                widgets.append(var)
            ttk.Button(self.controls, text="Send",
                       command=lambda cm=cmd["cmd"], ws=widgets: self.conn.command(
                           device_id, cm, ",".join(w.get() for w in ws))).grid(row=r, column=4, padx=6)
        self.refresh_state()

    def refresh_state(self):
        if self.current:
            st = self.states.get(self.current)
            text = "offline" if st is None else "   ".join(f"{k}={v}" for k, v in sorted(st.items()))
            self.state_label.config(text=text)

    def poll(self):
        while not self.inbox.empty():
            kind, line = self.inbox.get()
            if kind == "INFO":
                online = line == "connected"
                self.status.config(text="● online" if online else "● offline", fg="#8ef0a0" if online else "#ff7070")
            elif kind == "IN":
                self.handle(line)
            if not (kind == "IN" and ":STATE:" in line):
                self.log.insert("end", f"{'→' if kind == 'OUT' else '←' if kind == 'IN' else '•'} {line}\n")
                self.log.see("end")
        self.root.after(100, self.poll)

    def handle(self, line):
        try:
            kind, msg_id, device, cmd, params = parse(line)
        except ValueError:
            return
        if kind == "EVT" and cmd == "STATE":
            self.states.setdefault(device, {}).update(parse_kv(params))
            if device == self.current:
                self.refresh_state()
        elif kind == "EVT" and cmd == "OFFLINE":
            self.states.pop(device, None)
            self.refresh_state()
        elif kind in ("ACK", "ERR") and msg_id:
            self.result.config(text=line[:110], fg="#8ef0a0" if kind == "ACK" else "#ff8080")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--demo-seconds", type=float, default=0, help="auto-close (used for testing)")
    a = ap.parse_args()
    with open(CATALOG, encoding="utf-8") as f:
        catalog = json.load(f)
    inbox = queue.Queue()
    root = tk.Tk()
    conn = Connection(a.host, a.port, inbox)
    app = RemoteApp(root, conn, inbox, catalog)
    if a.demo_seconds:
        root.after(1500, lambda: (app.show("TV"), conn.command("TV", "SET_CHANNEL", "2")))
        root.after(int(a.demo_seconds * 1000), root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
