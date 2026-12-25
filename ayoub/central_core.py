"""central_core.py - the brain of the central app (NO user interface here).

The window (central_app.py) and the tests both use this class, so the
logic can be tested without opening a window.

What the central app does, in one picture:

    devices (AC, LOCK ...)          viewers (Godot VIEW3D, REMOTE, the window)
          \\                                  /
           \\ TCP 5000, one thread per client /
            ---------->  CentralCore  <-------
                          |  routes CMD -> device, ACK/ERR -> back to the sender
                          |  keeps the last state of every device (cache)
                          |  forwards events, runs rules and scenarios
                          |  logs every line (export XML / CSV)
                          |  UDP 5001: answers "where is the central app?"

Threads (all of them only put things in queues or take self.lock):
    accept thread       waits for new TCP clients
    client threads      one per client: recv -> LineBuffer -> handle_line()
    discovery thread    UDP answers
    housekeeping thread every 0.5 s: command timeouts, PING, dead clients
    scenario threads    one per running scenario
"""

import csv
import itertools
import json
import os
import socket
import sys
import threading
import time
import xml.etree.ElementTree as ET

import protocol as P
from protocol import DeviceError
from smart_ui.people import People

HERE = os.path.dirname(os.path.abspath(__file__))
# Logs are saved beside the program: this folder, or the folder of DAR.exe
LOG_DIR = os.path.join(os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else HERE, "logs")


# ======================================================================
#  Small helper classes
# ======================================================================

class Client:
    """One connected TCP client (a device or a viewer)."""

    def __init__(self, sock, addr):
        self.sock = sock
        self.addr = f"{addr[0]}:{addr[1]}"
        self.name = "?"          # set by HELLO (LOCK, VIEW3D ...)
        self.role = "?"          # "device" or "viewer" after HELLO
        self.last_heard = time.time()
        self.send_lock = threading.Lock()
        self.alive = True

    def send(self, line):
        """Send one line to this client. Returns False if the socket is dead."""
        try:
            with self.send_lock:
                self.sock.sendall(P.encode(line))
            return True
        except OSError:
            self.alive = False
            return False


class Pending:
    """A command sent to a device that has not been answered yet.

    The ID REMAP (why it is needed):
    Godot sends CMD|7, the remote sends CMD|7 too, the window sends its own
    commands... IDs from different senders can be equal. So the central
    app gives every forwarded command ITS OWN new id (app_id) and remembers
    who asked:   app_id 31 -> (Godot socket, Godot's id 7)
    When the device answers ACK|31, we send ACK|7 back to Godot.
    """

    def __init__(self, origin, origin_id, device, body, callback):
        self.origin = origin          # Client, or None (window/scenario/rule)
        self.origin_id = origin_id    # the id the sender used
        self.device = device
        self.body = body
        self.callback = callback      # function(result) or None
        self.sent_at = time.time()


class Result:
    """The answer to one command, given to callbacks (scenarios, window)."""

    def __init__(self, ok, device, code, detail):
        self.ok = ok              # True = ACK, False = ERR
        self.device = device
        self.code = code          # "OK" or "E_RANGE" ...
        self.detail = detail      # the state text, or the error reason

    def __repr__(self):
        return f"{'ACK' if self.ok else 'ERR'} {self.device} {self.code} {self.detail}"


# ======================================================================
#  Event log (every protocol line, export to XML and CSV)
# ======================================================================

class EventLog:
    FIELDS = ["time", "direction", "peer", "kind", "id", "device", "command", "params"]

    def __init__(self, limit=5000):
        self.entries = []
        self.limit = limit
        self.lock = threading.Lock()

    def add(self, direction, peer, line):
        """direction: IN (received), OUT (sent), INFO (internal note)."""
        try:
            m = P.parse(line)
            kind, mid, dev, cmd, params = m
        except P.ProtocolError:
            kind, mid, dev, cmd, params = ("TEXT", "", "", "", line)
        entry = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "direction": direction,
                 "peer": peer, "kind": kind, "id": mid, "device": dev,
                 "command": cmd, "params": params, "line": line}
        with self.lock:
            self.entries.append(entry)
            if len(self.entries) > self.limit:
                del self.entries[: len(self.entries) - self.limit]
        return entry

    def snapshot(self):
        with self.lock:
            return list(self.entries)

    def export_csv(self, path):
        """Same idea as the XML homework: one row per message."""
        rows = self.snapshot()
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        return len(rows)

    def export_xml(self, path):
        """<log><message time=".." direction=".." ...>params</message></log>"""
        rows = self.snapshot()
        root = ET.Element("log", {"protocol": P.VERSION, "count": str(len(rows))})
        for r in rows:
            el = ET.SubElement(root, "message",
                               {k: str(r[k]) for k in self.FIELDS if k != "params"})
            el.text = r["params"]
        tree = ET.ElementTree(root)
        ET.indent(tree)                      # pretty print (Python 3.9+)
        tree.write(path, encoding="utf-8", xml_declaration=True)
        return len(rows)


# ======================================================================
#  Rules ("if this then that" automation)
# ======================================================================

def rule_matches(rule, device, event, params):
    """True if an incoming EVT should fire this rule.

    rule example:
      {"when": "PURIFIER:AQI", "if": {"key": "value", "op": ">", "value": 150},
       "then": ["PURIFIER:SET_SPEED:3"]}
    "key": "value" means the raw params (AQI:180 -> 180); any other key is
    read from key=value params (UNLOCKED:source=KEYPAD -> source).
    """
    if not rule.get("enabled", True):
        return False
    if rule["when"].upper() != f"{device}:{event}":
        return False
    cond = rule.get("if")
    if not cond:
        return True
    values = P.kv_decode(params)
    actual = values.get(cond["key"], params if cond["key"] == "value" else None)
    if actual is None:
        return False
    expected = cond["value"]
    try:                                     # compare as numbers if possible
        actual, expected = float(actual), float(expected)
    except (TypeError, ValueError):
        actual, expected = str(actual).upper(), str(expected).upper()
    op = cond.get("op", "==")
    return {"==": actual == expected, "!=": actual != expected,
            ">": actual > expected, "<": actual < expected,
            ">=": actual >= expected, "<=": actual <= expected}.get(op, False)


# ======================================================================
#  The core
# ======================================================================

class CentralCore:
    def __init__(self, port=P.TCP_PORT, discovery_port=P.DISCOVERY_PORT,
                 catalog=None, scenarios=None, rules=None, notify=None):
        self.port = port
        self.discovery_port = discovery_port
        self.catalog = catalog if catalog is not None else P.load_catalog()
        self.scenarios = scenarios if scenarios is not None else load_json("scenarios.json")
        self.rules = rules if rules is not None else load_json("rules.json")
        self.notify = notify or (lambda *a: None)   # the window listens here

        self.lock = threading.RLock()
        self.clients = []           # every connected Client
        self.devices = {}           # "LOCK" -> Client (only registered devices)
        self.states = {}            # "LOCK" -> {"state": "LOCKED", ...} (cache)
        self.pending = {}           # app_id -> Pending
        self._ids = itertools.count(1)
        self.active_scenario = None  # name of the running scenario (only one at a time)
        self.people = People(time.monotonic())       # who is at home, and where they walk
        self.log = EventLog()
        self.running = False
        self.server = None

    # ------------------------------------------------------------ start --
    def start(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            # Windows: SO_REUSEADDR would let TWO servers share port 5000
            # silently (e.g. the mock + this app). Exclusive = clear error.
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            # Linux/Mac: restart at once without "address already in use"
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("0.0.0.0", self.port))
        self.server.listen(20)
        self.port = self.server.getsockname()[1]   # real port if 0 was given
        self.running = True
        self._thread(self._accept_loop, "accept")
        self._thread(self._housekeeping_loop, "housekeeping")
        if self.discovery_port is not None:
            self._thread(self._discovery_loop, "discovery")
        self.info(f"listening on TCP {self.port}"
                  + (f", discovery on UDP {self.discovery_port}" if self.discovery_port else ""))

    def stop(self):
        self.running = False
        try:
            self.server.close()
        except OSError:
            pass
        for c in list(self.clients):
            self._drop(c, "server stopping")

    def _thread(self, target, name, *args):
        t = threading.Thread(target=target, args=args, daemon=True, name=name)
        t.start()
        return t

    # -------------------------------------------------------- logging --
    def info(self, text):
        entry = self.log.add("INFO", "central", text)
        self.notify("log", entry)

    def _logged(self, direction, client_name, line):
        if line.startswith(("PING", "PONG")):
            return                     # heartbeats would flood the log
        self.notify("log", self.log.add(direction, client_name, line))

    def _send(self, client, line):
        if client.send(line):
            self._logged("OUT", client.name, line)
        else:
            self._drop(client, "send failed")

    def broadcast_viewers(self, line):
        with self.lock:
            targets = [c for c in self.clients if c.role == "viewer"]
        for c in targets:
            self._send(c, line)

    # --------------------------------------------------- network loops --
    def _accept_loop(self):
        while self.running:
            try:
                sock, addr = self.server.accept()
            except OSError:
                break                       # server socket closed
            client = Client(sock, addr)
            with self.lock:
                self.clients.append(client)
            self.info(f"connection from {client.addr}")
            self._thread(self._client_loop, f"client-{client.addr}", client)

    def _client_loop(self, client):
        buf = P.LineBuffer()
        reason = "closed by client"
        try:
            while self.running and client.alive:
                chunk = client.sock.recv(4096)
                if not chunk:
                    break
                client.last_heard = time.time()
                for line in buf.feed(chunk):
                    self.handle_line(client, line)
        except OSError as e:
            reason = f"connection error ({e})"
        self._drop(client, reason)

    def _discovery_loop(self):
        """Answer UDP 'HELLO|0|X:DISCOVER:v1' with 'ACK|0|SYS:CENTRAL:port=5000'."""
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            udp.bind(("0.0.0.0", self.discovery_port))
        except OSError as e:
            self.info(f"UDP discovery disabled ({e})")
            return
        udp.settimeout(1.0)
        while self.running:
            try:
                data, addr = udp.recvfrom(1024)
                msg = P.parse(data.decode(P.ENCODING, "replace"))
            except socket.timeout:
                continue
            except (OSError, ValueError):
                continue
            if msg.kind == "HELLO" and msg.command == "DISCOVER":
                answer = P.build("ACK", 0, "SYS", "CENTRAL", f"port={self.port}")
                udp.sendto(P.encode(answer), addr)
                self.info(f"discovery: {msg.device} at {addr[0]} found us")
        udp.close()

    def _housekeeping_loop(self):
        last_ping = time.time()
        while self.running:
            time.sleep(0.5)
            now = time.time()
            # 1. commands with no answer after 3 s -> E_TIMEOUT
            with self.lock:
                late = [i for i, p in self.pending.items() if now - p.sent_at > P.CMD_TIMEOUT]
                late = [(i, self.pending.pop(i)) for i in late]
            for app_id, p in late:
                self._finish(p, Result(False, p.device, "E_TIMEOUT",
                                       f"{p.device} did not answer in {P.CMD_TIMEOUT:.0f} s"))
            # 2. heartbeat every 5 s, drop clients silent for 15 s
            if now - last_ping >= P.PING_EVERY:
                last_ping = now
                for c in list(self.clients):
                    if now - c.last_heard > P.SILENCE_LIMIT:
                        self._drop(c, "silent for 15 s")
                    else:
                        c.send(P.build("PING", 0, "SYS", "PING"))

    def _drop(self, client, reason):
        with self.lock:
            if client not in self.clients:
                return
            self.clients.remove(client)
            was_device = client.role == "device" and self.devices.get(client.name) is client
            if was_device:
                del self.devices[client.name]
                failed = [(i, p) for i, p in self.pending.items() if p.device == client.name]
                for i, _ in failed:
                    del self.pending[i]
        client.alive = False
        try:
            client.sock.close()
        except OSError:
            pass
        self.info(f"{client.name} ({client.addr}) disconnected: {reason}")
        if was_device:
            # commands still waiting for this device fail at once
            for _, p in failed:
                self._finish(p, Result(False, p.device, "E_OFFLINE", f"{p.device} disconnected"))
            self.broadcast_viewers(P.build("EVT", 0, client.name, "OFFLINE"))
            self.notify("device", client.name)
        self.notify("clients", None)

    # ------------------------------------------------- incoming lines --
    def handle_line(self, client, line):
        """Every received line comes here. The heart of the protocol."""
        self._logged("IN", client.name if client.name != "?" else client.addr, line)
        try:
            msg = P.parse(line)
        except P.ProtocolError as e:
            self._send(client, P.build("ERR", 0, "SYS", "E_FORMAT", str(e)))
            return

        if msg.kind == "PING":
            client.send(P.build("PONG", 0, "SYS", "PONG"))
        elif msg.kind == "PONG":
            pass                                   # last_heard already updated
        elif msg.kind == "HELLO":
            self._on_hello(client, msg)
        elif client.role == "?":
            self._send(client, P.build("ERR", msg.id, msg.device, "E_STATE", "send HELLO first"))
        elif msg.kind == "CMD":
            self._on_cmd(client, msg)
        elif msg.kind in ("ACK", "ERR") and client.role == "device":
            self._on_reply(client, msg)
        elif msg.kind == "EVT" and client.role == "device":
            self._on_event(client, msg)
        else:
            self._send(client, P.build("ERR", msg.id, msg.device, "E_FORMAT",
                                       f"{msg.kind} not expected from a {client.role}"))

    def _on_hello(self, client, msg):
        name = msg.device
        if msg.command != "REGISTER":
            self._send(client, P.build("ERR", 0, name, "E_UNKNOWN_CMD", "use HELLO|0|NAME:REGISTER:v1"))
            return
        if name in self.catalog:
            # a DEVICE. If an old connection of the same device is still
            # there (it crashed and came back), the new one replaces it.
            with self.lock:
                old = self.devices.get(name)
                client.name, client.role = name, "device"
                self.devices[name] = client
            if old is not None and old is not client:
                self._drop(old, "replaced by a new connection")
            self._send(client, P.build("ACK", 0, name, "OK", "registered"))
            self._send(client, self._people_line())
            self.info(f"device {name} online ({client.addr})")
            self.broadcast_viewers(P.build("EVT", 0, name, "ONLINE"))
            self.notify("device", name)
        else:
            # a VIEWER (Godot VIEW3D, Tkinter REMOTE ...): send it the full picture
            with self.lock:
                client.name, client.role = name, "viewer"
                picture = []
                for dev in self.catalog:
                    if dev in self.devices and dev in self.states:
                        picture.append(P.build("EVT", 0, dev, "STATE", P.kv_encode(self.states[dev])))
                    elif dev in self.devices:
                        picture.append(P.build("EVT", 0, dev, "ONLINE"))
                    else:
                        picture.append(P.build("EVT", 0, dev, "OFFLINE"))
            self._send(client, P.build("ACK", 0, name, "OK", "registered"))
            for line in picture + [self._people_line()]:
                self._send(client, line)
            self.info(f"viewer {name} connected ({client.addr})")
        self.notify("clients", None)

    def _on_cmd(self, client, msg):
        """A client (viewer) asks for a command: answer SYS ourselves, route the rest."""
        if msg.device == "SYS":
            ok, code, detail = self.sys_command(msg.command, msg.params)
            self._send(client, P.build("ACK" if ok else "ERR", msg.id, "SYS", code, detail))
            return
        self.send_command(msg.device, msg.command, msg.params, origin=client, origin_id=msg.id)

    def _on_reply(self, client, msg):
        """ACK/ERR from a device: find who asked (by app_id) and answer them."""
        with self.lock:
            p = self.pending.pop(msg.id, None)
        if msg.kind == "ACK" and "=" in msg.params:
            self._update_state(client.name, P.kv_decode(msg.params))
        if p is None:
            self.info(f"late or unknown reply id {msg.id} from {client.name} (ignored)")
            return
        if msg.kind == "ACK":
            self._finish(p, Result(True, client.name, msg.command, msg.params))
        else:
            self._finish(p, Result(False, client.name, msg.command, msg.params))

    def _on_event(self, client, msg):
        if msg.command == "STATE":
            self._update_state(client.name, P.kv_decode(msg.params))
            return
        # any other event: tell the viewers, the window, then check the rules
        self.broadcast_viewers(P.build("EVT", 0, client.name, msg.command, msg.params))
        self.notify("event", (client.name, msg.command, msg.params))
        self.check_rules(client.name, msg.command, msg.params)

    def _update_state(self, device, values):
        with self.lock:
            self.states.setdefault(device, {}).update(values)
            text = P.kv_encode(self.states[device])
        self.broadcast_viewers(P.build("EVT", 0, device, "STATE", text))
        self.notify("device", device)

    # ------------------------------------------------- sending commands --
    def send_command(self, device, command, params="", origin=None, origin_id=0, callback=None):
        """Send one command to a device. Used by viewers, the window,
        scenarios and rules. The answer arrives later through _finish().
        Returns the app_id, or None if it failed at once.
        """
        device, command = device.upper(), command.upper()
        body = P.build("CMD", 0, device, command, params).split("|", 2)[2]
        pending = Pending(origin, origin_id, device, body, callback)
        try:
            # 1. check with the catalog first (fast error, device not bothered)
            P.check_against_catalog(self.catalog, device, command, params)
            with self.lock:
                target = self.devices.get(device)
                if target is None:
                    raise DeviceError("E_OFFLINE", f"{device} is not connected")
                app_id = next(self._ids)          # 2. our own id (ID remap)
                self.pending[app_id] = pending
        except DeviceError as e:
            self._finish(pending, Result(False, device, e.code, e.detail))
            return None
        self._send(target, P.build("CMD", app_id, device, command, params))   # 3. forward
        return app_id

    def send_body(self, body, callback=None):
        """Same, from text 'LIGHT:SET_BRIGHTNESS:LIVING,70' (scenarios, rules, typing)."""
        try:
            m = P.parse_body(body)
        except P.ProtocolError as e:
            res = Result(False, "?", "E_FORMAT", str(e))
            if callback:
                callback(res)
            return None
        if m.device == "SYS":
            ok, code, detail = self.sys_command(m.command, m.params)
            if callback:
                callback(Result(ok, "SYS", code, detail))
            return None
        return self.send_command(m.device, m.command, m.params, callback=callback)

    def send_command_wait(self, body, timeout=P.CMD_TIMEOUT + 1):
        """Send and WAIT for the answer (used by scenarios). Returns a Result."""
        done = threading.Event()
        box = {}

        def got(result):
            box["r"] = result
            done.set()

        self.send_body(body, callback=got)
        if not done.wait(timeout):
            return Result(False, body.split(":")[0], "E_TIMEOUT", "no answer")
        return box["r"]

    def _finish(self, p, result):
        """An answer is known: send it to whoever asked."""
        if p.origin is not None:              # a TCP client asked -> its own id back
            kind = "ACK" if result.ok else "ERR"
            self._send(p.origin, P.build(kind, p.origin_id, result.device, result.code, result.detail))
        if p.callback is not None:
            p.callback(result)
        if not result.ok and p.origin is None:
            self.info(f"{p.body} failed: {result.code} {result.detail}")
        self.notify("result", (p.body, result))

    # --------------------------------------------------- SYS commands --
    def sys_command(self, command, params):
        """Commands for the central app itself: SYS:LIST, SYS:RUN_SCENARIO:HOME ..."""
        if command == "LIST":
            with self.lock:
                return True, "OK", ",".join(
                    f"{d}={'ONLINE' if d in self.devices else 'OFFLINE'}" for d in self.catalog)
        if command == "SCENARIOS":
            return True, "OK", ",".join(self.scenarios)
        if command == "RUN_SCENARIO":
            name = params.strip().upper()
            if name not in self.scenarios:
                return False, "E_BAD_PARAM", f"no scenario {name}"
            if not self.run_scenario(name):
                return False, "E_STATE", f"scenario {self.active_scenario} is still running"
            return True, "OK", f"scenario={name},status=STARTED"
        if command == "STATUS":
            dev = params.strip().upper()
            with self.lock:
                if dev not in self.states:
                    return False, "E_UNKNOWN_DEVICE", f"no state for {dev}"
                return True, "OK", P.kv_encode(self.states[dev])
        return False, "E_UNKNOWN_CMD", f"SYS has no command {command}"

    # ------------------------------------------------------- scenarios --
    def run_scenario(self, name):
        """Start a scenario in its own thread (the window must not freeze).

        Only one scenario runs at a time: HOME and GOOD_NIGHT together would
        send opposite commands. Returns False if one is already running.
        """
        with self.lock:
            if self.active_scenario:
                self.info(f"scenario {name} not started: {self.active_scenario} is still running")
                return False
            self.active_scenario = name

        def work():
            try:
                self._scenario_worker(name)
            finally:
                self.active_scenario = None

        self._thread(work, f"scenario-{name}")
        return True

    # ------------------------------------------------ people at home --
    def _people_line(self):
        """The scene of the people, for the windows that draw them (see people.py)."""
        p, now = self.people, time.monotonic()
        return P.build("EVT", 0, "SYS", "PEOPLE", f"scene={p.scene},before={p.before},"
                                                  f"lasted={p.lasted:.1f},age={now - p.since:.1f}")

    def _people_follow(self, scenario):
        """A scenario starts: the people in the house react to it."""
        with self.lock:
            before = self.people.scene
            if scenario != before:
                self.people.play(scenario, time.monotonic())
            if self.people.scene == before:              # same scene, or a scenario without people
                return
            since, line, targets = self.people.since, self._people_line(), [c for c in self.clients if c.role != "?"]
        for c in targets:
            self._send(c, line)
        self.notify("people", {**P.kv_decode(P.parse(line).params), "since": since})

    def _last_one_out(self, name, step, total, body):
        """The door must not lock while people are still leaving: wait for them."""
        with self.lock:
            wait = min(15.0, self.people.leaving(time.monotonic()))
            door = "LOCK" in self.devices
        if body == "LOCK:LOCK" and door and wait > 0:
            self.info(f"scenario {name}: {body} waits {wait:.0f} s, people are leaving")
            self.notify("scenario", (name, step, total, body, "WAITING"))
            end = time.monotonic() + wait
            while self.running and time.monotonic() < end:
                time.sleep(0.1)

    def _scenario_worker(self, name):
        """Run all the steps of one scenario. Returns the list of Results.

        A failed or offline device never blocks the others, except:
          "required": ["LOCK:LOCK"]   if THIS step fails, skip the rest
          "on_error": "stop"          if ANY step fails, skip the rest
        (both for sequential mode; parallel sends everything at once)
        """
        sc = self.scenarios[name]
        steps, mode = sc["steps"], sc.get("mode", "sequential")
        on_error, required = sc.get("on_error", "continue"), sc.get("required", [])
        total = len(steps)
        self.info(f"scenario {name} started ({mode}, {total} steps, on_error={on_error}, "
                  f"required={','.join(required) or '-'})")
        self.notify("scenario", (name, 0, total, "", "STARTED"))
        self._people_follow(name)
        results = [None] * total
        stopped_by = None

        def report(i, result):
            results[i] = result
            word = "OK" if result.ok else result.code
            self.notify("scenario", (name, i + 1, total, steps[i], word))
            safe = steps[i].replace(":", " ").replace(",", " ")
            self.broadcast_viewers(P.build("EVT", 0, "SYS", "SCENARIO_STEP",
                                           f"scenario={name},step={i + 1}/{total},cmd={safe},result={word}"))

        if mode == "parallel":
            # send ALL commands at once, then wait for all answers
            events = []
            for i, body in enumerate(steps):
                ev = threading.Event()
                events.append(ev)

                def got(result, i=i, ev=ev):
                    report(i, result)
                    ev.set()

                self.send_body(body, callback=got)
            for ev in events:
                ev.wait(P.CMD_TIMEOUT + 1)
        else:
            # one after the other: wait for each answer before the next
            for i, body in enumerate(steps):
                self._last_one_out(name, i, total, body)
                result = self.send_command_wait(body)
                report(i, result)
                if not result.ok and (on_error == "stop" or body in required):
                    stopped_by = f"{body} {result.code}"
                    for j in range(i + 1, total):
                        results[j] = Result(False, "-", "SKIPPED", "a required step failed")
                        self.notify("scenario", (name, j + 1, total, steps[j], "SKIPPED"))
                    break
                if result.code != "E_OFFLINE":           # nothing moved: no need to wait
                    time.sleep(sc.get("delay", 0.4))     # so people can see each step

        ok = sum(1 for r in results if r is not None and r.ok)
        self.broadcast_viewers(P.build("EVT", 0, "SYS", "SCENARIO_DONE",
                                       f"scenario={name},ok={ok},failed={total - ok}"))
        summary = scenario_summary(results, stopped_by)
        self.info(f"scenario {name} finished: {summary}")
        self.notify("scenario", (name, total, total, "", summary))
        return results

    # ----------------------------------------------------------- rules --
    def check_rules(self, device, event, params):
        for rule in self.rules:
            if rule_matches(rule, device, event, params):
                rule["fired"] = rule.get("fired", 0) + 1
                self.info(f"rule '{rule['name']}' fired by {device}:{event}:{params}")
                # "last" is only for the Rules tab: when, why, and the real answers
                last = rule["last"] = {"time": time.strftime("%H:%M:%S"),
                                       "cause": f"{device}:{event}" + (f":{params}" if params else ""),
                                       "results": [None] * len(rule["then"])}
                for i, body in enumerate(rule["then"]):
                    self.send_body(body, callback=lambda r, i=i, last=last: self._rule_answer(last, i, r))
                self.notify("rules", rule)

    def _rule_answer(self, last, i, result):
        """A command sent by a rule was answered (or refused)."""
        last["results"][i] = result.code
        self.notify("rules", None)

    # ------------------------------------------------------------ info --
    def snapshot(self):
        """(online devices, viewers, states) for the window."""
        with self.lock:
            return (set(self.devices),
                    [c.name for c in self.clients if c.role == "viewer"],
                    {k: dict(v) for k, v in self.states.items()})


def scenario_summary(results, stopped_by=None):
    """'DONE 4/6 OK, 2 offline' or 'STOPPED 0/6 OK (LOCK:LOCK E_OFFLINE)'."""
    codes = [r.code if r is not None else "E_TIMEOUT" for r in results]
    ok = sum(1 for r in results if r is not None and r.ok)
    if stopped_by:
        return f"STOPPED {ok}/{len(results)} OK ({stopped_by})"
    offline = codes.count("E_OFFLINE")
    failed = len(results) - ok - offline
    text = f"DONE {ok}/{len(results)} OK"
    if failed:
        text += f", {failed} failed"
    if offline:
        text += f", {offline} offline"
    return text


def load_json(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def lan_ip():
    """The laptop's IP on the Wi-Fi (to tell the other laptops)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))      # no packet is sent, just picks a route
        routed = s.getsockname()[0]
    except OSError:
        routed = "127.0.0.1"
    finally:
        s.close()
    try:
        others = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        others = []
    return best_ip(routed, others)


def best_ip(routed, others):
    """Normally the routed address. But a VPN or proxy takes the route with its
    own address (172.16-31.x or 198.18-19.x), which the other laptops cannot
    reach: then prefer a 192.168.x or 10.x address of this laptop."""
    a, b = (int(n) for n in routed.split(".")[:2])
    if (a == 172 and 16 <= b <= 31) or (a == 198 and b in (18, 19)) or a == 127:
        for start in ("192.168.", "10."):
            for ip in others:
                if ip.startswith(start) and not ip.startswith("192.168.56."):   # VirtualBox
                    return ip
    return routed
