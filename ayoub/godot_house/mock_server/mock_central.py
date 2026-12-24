"""Mock central app for testing the Godot 3D house (stdlib only).

It pretends to be our central app AND the six devices at once, so the
3D walkthrough can be tested before the real central_app.py exists.

    python mock_central.py              # listens on 0.0.0.0:5000
    python mock_central.py --port 5050

Protocol v1: one UTF-8 line per message, KIND|ID|DEVICE:COMMAND:PARAMS

What it does for a viewer client (Godot registers as VIEW3D):
    HELLO|0|VIEW3D:REGISTER:v1    ->  ACK|0|VIEW3D:OK:registered
                                      EVT|0|AC:STATE:power=OFF,...  (one per device)
    CMD|5|LOCK:UNLOCK             ->  ACK|5|LOCK:OK:state=UNLOCKED,...
                                      EVT|0|LOCK:UNLOCKED:source=APP
                                      EVT|0|LOCK:STATE:state=UNLOCKED,...
    rule: LOCK:UNLOCKED           ->  LIGHT:ON:HALL  (automation)

Type commands in this window to drive the house from the server side:
    LOCK:UNLOCK        any DEVICE:COMMAND:PARAMS line
    scenario HOME      run a scenario (HOME, LEAVE_HOME)
    offline VACUUM     pretend a device disconnected (E_OFFLINE)
    online VACUUM      bring it back
    smoke              PM2.5 jumps to 180 (the purifier rule reacts)
    list | help | quit
"""

import argparse
import socket
import sys
import threading
import time

MAX_LEN = 1024
KINDS = {"HELLO", "CMD", "ACK", "ERR", "EVT", "PING", "PONG"}


# ----------------------------------------------------------------- protocol --

def build(kind, msg_id, device, command, params=""):
    body = f"{device}:{command}" + (f":{params}" if params != "" else "")
    return f"{kind}|{msg_id}|{body}"


def parse(line):
    """Return (kind, id, device, command, params) or raise ValueError."""
    line = line.strip()
    if not line or len(line) > MAX_LEN:
        raise ValueError("empty or too long")
    parts = line.split("|")
    if len(parts) != 3:
        raise ValueError("need KIND|ID|BODY")
    kind = parts[0].strip().upper()
    if kind not in KINDS:
        raise ValueError("unknown kind")
    msg_id = int(parts[1])  # ValueError if not an int
    body = parts[2].split(":", 2)
    if len(body) < 2:
        raise ValueError("body must be DEVICE:COMMAND[:PARAMS]")
    params = body[2].strip() if len(body) == 3 else ""
    return kind, msg_id, body[0].strip().upper(), body[1].strip().upper(), params


def kv(state):
    return ",".join(f"{k}={v}" for k, v in state.items())


class DeviceError(Exception):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code, self.detail = code, detail


def need_int(params, lo, hi, name):
    if params == "":
        raise DeviceError("E_BAD_PARAM", f"{name} missing")
    try:
        value = int(params)
    except ValueError:
        raise DeviceError("E_BAD_PARAM", f"{name} must be a number")
    if not lo <= value <= hi:
        raise DeviceError("E_RANGE", f"{name} must be {lo}-{hi}")
    return value


def need_choice(params, choices, name):
    value = params.strip().upper()
    if value not in choices:
        raise DeviceError("E_BAD_PARAM", f"{name} must be one of {'/'.join(choices)}")
    return value


# ------------------------------------------------------------ fake devices --
# Each device: handle(cmd, params) -> state dict, tick() -> list of events,
# state() -> dict. Events are (EVENT_NAME, params) tuples.

class AC:
    name = "AC"

    def __init__(self):
        self.power, self.temp, self.room, self.mode, self.fan = "OFF", 24, 29.0, "COOL", "MID"
        self.t = 0

    def state(self):
        return {"power": self.power, "temp": self.temp, "room": f"{self.room:.1f}",
                "mode": self.mode, "fan": self.fan}

    def handle(self, cmd, p):
        if cmd == "ON":
            self.power = "ON"
        elif cmd == "OFF":
            self.power = "OFF"
        elif cmd == "SET_TEMP":
            self.temp = need_int(p, 16, 30, "temp")
            self.power = "ON"  # setting a temperature switches the AC on
        elif cmd == "SET_MODE":
            self.mode = need_choice(p, ["COOL", "HEAT", "FAN", "AUTO"], "mode")
        elif cmd == "SET_FAN":
            self.fan = need_choice(p, ["LOW", "MID", "HIGH"], "fan")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"AC has no command {cmd}")
        return self.state()

    def tick(self):
        self.t += 1
        speed = {"LOW": 0.05, "MID": 0.1, "HIGH": 0.2}[self.fan]
        target = self.temp if self.power == "ON" and self.mode != "FAN" else 29.0
        if self.power != "ON":
            speed = 0.03
        self.room += max(-speed, min(speed, target - self.room))
        return [("TEMP", f"{self.room:.1f}")] if self.t % 5 == 0 else []


class Light:
    name = "LIGHT"
    ROOMS = ["LIVING", "KITCHEN", "BEDROOM", "HALL"]

    def __init__(self):
        self.rooms = {r: {"on": "OFF", "b": 100, "c": "WARM"} for r in self.ROOMS}

    def state(self):
        out = {}
        for r, v in self.rooms.items():
            k = r.lower()
            out[k], out[k + "_brightness"], out[k + "_color"] = v["on"], v["b"], v["c"]
        return out

    def _room(self, p):
        return need_choice(p, self.ROOMS, "room")

    def handle(self, cmd, p):
        args = [a.strip() for a in p.split(",")] if p else []
        if cmd in ("ON", "OFF"):
            self.rooms[self._room(p)]["on"] = cmd
        elif cmd in ("ON_ALL", "OFF_ALL"):
            for v in self.rooms.values():
                v["on"] = cmd[:-4] if cmd == "OFF_ALL" else "ON"
        elif cmd == "SET_BRIGHTNESS":
            if len(args) != 2:
                raise DeviceError("E_BAD_PARAM", "use SET_BRIGHTNESS:<room>,<0-100>")
            room = self._room(args[0])
            self.rooms[room]["b"] = need_int(args[1], 0, 100, "brightness")
            self.rooms[room]["on"] = "ON" if self.rooms[room]["b"] > 0 else "OFF"
        elif cmd == "SET_COLOR":
            if len(args) != 2:
                raise DeviceError("E_BAD_PARAM", "use SET_COLOR:<room>,<color>")
            room = self._room(args[0])
            self.rooms[room]["c"] = need_choice(args[1], ["WARM", "COOL", "RED", "BLUE"], "color")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"LIGHT has no command {cmd}")
        return self.state()

    def tick(self):
        return []


class Purifier:
    name = "PURIFIER"

    def __init__(self):
        self.power, self.speed, self.pm = "OFF", "AUTO", 85.0
        self.t = 0

    def level(self):
        if self.speed != "AUTO":
            return int(self.speed)
        return 3 if self.pm > 75 else 2 if self.pm > 35 else 1

    def state(self):
        return {"power": self.power, "speed": self.speed, "level": self.level(), "pm25": int(self.pm)}

    def handle(self, cmd, p):
        if cmd in ("ON", "OFF"):
            self.power = cmd
        elif cmd == "SET_SPEED":
            self.speed = need_choice(p, ["1", "2", "3", "AUTO"], "speed")
            self.power = "ON"
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"PURIFIER has no command {cmd}")
        return self.state()

    def tick(self):
        self.t += 1
        self.pm += 0.6
        if self.power == "ON":
            self.pm -= self.level() * 1.4
        self.pm = max(5.0, min(400.0, self.pm))
        return [("AQI", int(self.pm))] if self.t % 5 == 0 else []


class Vacuum:
    name = "VACUUM"

    def __init__(self):
        self.status, self.battery, self.progress, self.mode = "DOCKED", 100.0, 0.0, "NORMAL"
        self.docking_left = 0

    def state(self):
        return {"status": self.status, "battery": int(self.battery),
                "progress": int(self.progress), "mode": self.mode}

    def handle(self, cmd, p):
        if cmd == "START":
            if self.battery < 15:
                raise DeviceError("E_STATE", "battery too low")
            if self.progress >= 100:
                self.progress = 0
            self.status = "CLEANING"
        elif cmd == "PAUSE":
            if self.status != "CLEANING":
                raise DeviceError("E_STATE", "not cleaning")
            self.status = "PAUSED"
        elif cmd == "STOP":
            self.status = "IDLE"
        elif cmd == "DOCK":
            if self.status != "DOCKED":
                self.status, self.docking_left = "DOCKING", 6
        elif cmd == "SET_MODE":
            self.mode = need_choice(p, ["QUIET", "NORMAL", "TURBO"], "mode")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"VACUUM has no command {cmd}")
        return self.state()

    def tick(self):
        ev = []
        if self.status == "CLEANING":
            f = {"QUIET": 0.7, "NORMAL": 1.0, "TURBO": 1.5}[self.mode]
            self.progress = min(100.0, self.progress + 1.5 * f)
            self.battery -= 1.2 * f
            if self.progress >= 100:
                ev.append(("DONE", "progress=100"))
                self.status, self.docking_left = "DOCKING", 6
            elif self.battery < 15:
                ev.append(("BATTERY_LOW", f"battery={int(self.battery)}"))
                self.status, self.docking_left = "DOCKING", 6
        elif self.status == "DOCKING":
            self.docking_left -= 1
            if self.docking_left <= 0:
                self.status = "DOCKED"
                ev.append(("DOCKED", ""))
        elif self.status == "DOCKED":
            self.battery = min(100.0, self.battery + 3)
        return ev


class Washer:
    name = "WASHER"
    PROGRAMS = {"COTTON": [("FILL", 6), ("WASH", 20), ("RINSE", 10), ("SPIN", 10)],
                "QUICK": [("FILL", 3), ("WASH", 8), ("RINSE", 5), ("SPIN", 6)],
                "WOOL": [("FILL", 6), ("WASH", 14), ("RINSE", 10), ("SPIN", 4)]}

    def __init__(self):
        self.status, self.program, self.phases, self.left = "IDLE", "-", [], 0

    def remaining(self):
        return self.left + sum(d for _, d in self.phases[1:])

    def state(self):
        phase = self.phases[0][0] if self.phases and self.status in ("RUNNING", "PAUSED") else "-"
        return {"status": self.status, "program": self.program, "phase": phase,
                "remaining": self.remaining() if phase != "-" else 0}

    def handle(self, cmd, p):
        if cmd == "START":
            if self.status in ("RUNNING", "PAUSED"):
                raise DeviceError("E_STATE", "already running")
            self.program = need_choice(p or "COTTON", list(self.PROGRAMS), "program")
            self.phases = list(self.PROGRAMS[self.program])
            self.left, self.status = self.phases[0][1], "RUNNING"
        elif cmd == "PAUSE":
            if self.status != "RUNNING":
                raise DeviceError("E_STATE", "not running")
            self.status = "PAUSED"
        elif cmd == "RESUME":
            if self.status != "PAUSED":
                raise DeviceError("E_STATE", "not paused")
            self.status = "RUNNING"
        elif cmd == "STOP":
            self.status, self.phases = "IDLE", []
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"WASHER has no command {cmd}")
        return self.state()

    def tick(self):
        if self.status != "RUNNING":
            return []
        self.left -= 1
        if self.left > 0:
            return []
        self.phases.pop(0)
        if not self.phases:
            self.status = "DONE"
            return [("DONE", f"program={self.program}")]
        self.left = self.phases[0][1]
        return [("PHASE", self.phases[0][0])]


class Lock:
    name = "LOCK"
    PIN = "1234"

    def __init__(self):
        self.locked, self.auto_lock, self.timer = True, 30, 0
        self.wrong, self.lockout = 0, 0

    def state(self):
        return {"state": "LOCKED" if self.locked else "UNLOCKED", "auto_lock": self.auto_lock,
                "keypad": "BLOCKED" if self.lockout else "OK", "wrong": self.wrong}

    def handle(self, cmd, p):
        self.events = []
        if cmd == "UNLOCK":
            self._unlock("APP")
        elif cmd == "LOCK":
            if not self.locked:
                self.locked = True
                self.events.append(("LOCKED", "source=APP"))
        elif cmd == "SET_AUTO_LOCK":
            self.auto_lock = need_int(p, 5, 300, "seconds")
        elif cmd == "KEYPAD":  # proposed extension: a PIN typed at the door
            if self.lockout:
                raise DeviceError("E_STATE", f"keypad blocked for {self.lockout} s")
            if p == self.PIN:
                self.wrong = 0
                self._unlock("KEYPAD")
            else:
                self.wrong += 1
                if self.wrong >= 3:
                    self.wrong, self.lockout = 0, 60
                    self.events.append(("ALARM", "reason=3 wrong PINs"))
                raise DeviceError("E_BAD_PARAM", "wrong PIN")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"LOCK has no command {cmd}")
        return self.state()

    def _unlock(self, source):
        self.locked, self.timer = False, self.auto_lock
        self.events.append(("UNLOCKED", f"source={source}"))

    def tick(self):
        ev = []
        if self.lockout:
            self.lockout -= 1
        if not self.locked:
            self.timer -= 1
            if self.timer <= 0:
                self.locked = True
                ev.append(("LOCKED", "source=AUTO"))
        return ev


# ---- v1.1 devices (proposed additions, see device_catalog.json) ----------

class TV:
    name = "TV"

    def __init__(self):
        self.power, self.channel, self.volume, self.input = "OFF", 1, 20, "TV"

    def state(self):
        return {"power": self.power, "channel": self.channel, "volume": self.volume, "input": self.input}

    def handle(self, cmd, p):
        if cmd in ("ON", "OFF"):
            self.power = cmd
        elif cmd == "SET_CHANNEL":
            self.channel, self.power, self.input = need_int(p, 1, 9, "channel"), "ON", "TV"
        elif cmd == "SET_VOLUME":
            self.volume = need_int(p, 0, 100, "volume")
        elif cmd == "SET_INPUT":
            self.input = need_choice(p, ["TV", "CAMERA"], "input")
            self.power = "ON"
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"TV has no command {cmd}")
        return self.state()

    def tick(self):
        return []


class Curtain:
    name = "CURTAIN"

    def __init__(self):
        self.position, self.target = 0, 0  # 0 = open, 100 = closed

    def state(self):
        return {"position": self.position, "moving": "YES" if self.position != self.target else "NO"}

    def handle(self, cmd, p):
        if cmd == "OPEN":
            self.target = 0
        elif cmd == "CLOSE":
            self.target = 100
        elif cmd == "SET_POSITION":
            self.target = need_int(p, 0, 100, "position")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"CURTAIN has no command {cmd}")
        return self.state()

    def tick(self):  # the motor moves 25 % per second
        if self.position == self.target:
            return []
        step = 25 if self.target > self.position else -25
        new = self.position + step
        if (step > 0 and new > self.target) or (step < 0 and new < self.target):
            new = self.target
        self.position = new
        return [("MOVED", f"position={self.position}")] if self.position == self.target else []


class Fridge:
    name = "FRIDGE"

    def __init__(self):
        self.temp, self.inside, self.mode, self.door, self.open_for = 4, 4.0, "NORMAL", "CLOSED", 0

    def state(self):
        return {"temp": self.temp, "inside": f"{self.inside:.1f}", "mode": self.mode, "door": self.door}

    def handle(self, cmd, p):
        if cmd == "SET_TEMP":
            self.temp = need_int(p, 1, 8, "temp")
        elif cmd == "SET_MODE":
            self.mode = need_choice(p, ["NORMAL", "ECO", "FAST_COOL"], "mode")
        elif cmd == "OPEN_DOOR":
            self.door, self.open_for = "OPEN", 0
        elif cmd == "CLOSE_DOOR":
            self.door = "CLOSED"
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"FRIDGE has no command {cmd}")
        return self.state()

    def tick(self):
        target = self.temp - (2 if self.mode == "FAST_COOL" else 0)
        if self.door == "OPEN":
            self.open_for += 1
            self.inside += 0.3
        else:
            self.inside += max(-0.2, min(0.2, target - self.inside))
        if self.door == "OPEN" and self.open_for == 10:
            return [("DOOR_ALARM", "open_for=10")]
        return []


class Doorbell:
    name = "DOORBELL"

    def __init__(self):
        self.night, self.snaps, self.last = "AUTO", 0, "-"

    def state(self):
        return {"night_vision": self.night, "snapshots": self.snaps, "last_ring": self.last}

    def handle(self, cmd, p):
        self.events = []
        if cmd == "RING":
            self.last = time.strftime("%H:%M:%S")
            self.snaps += 1
            self.events.append(("RING", f"time={self.last}"))
        elif cmd == "SNAPSHOT":
            self.snaps += 1
            self.events.append(("SNAPSHOT", f"count={self.snaps}"))
        elif cmd == "SET_NIGHT_VISION":
            self.night = need_choice(p, ["ON", "OFF", "AUTO"], "mode")
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"DOORBELL has no command {cmd}")
        return self.state()

    def tick(self):
        return []


class Sprinkler:
    name = "SPRINKLER"

    def __init__(self):
        self.left, self.water = 0, 0.0

    def state(self):
        return {"status": "WATERING" if self.left > 0 else "IDLE", "remaining": self.left,
                "water_l": f"{self.water:.0f}"}

    def handle(self, cmd, p):
        if cmd == "START":
            self.left = need_int(p or "2", 1, 30, "minutes") * 10  # demo: 1 min = 10 s
        elif cmd == "STOP":
            self.left = 0
        elif cmd != "STATUS":
            raise DeviceError("E_UNKNOWN_CMD", f"SPRINKLER has no command {cmd}")
        return self.state()

    def tick(self):
        if self.left <= 0:
            return []
        self.left -= 1
        self.water += 1.5
        return [("DONE", f"water_l={self.water:.0f}")] if self.left == 0 else []


SCENARIOS = {
    # name: (mode, steps)  -- same examples as the project brief
    "HOME": ("parallel", ["LOCK:UNLOCK", "LIGHT:ON_ALL", "AC:SET_TEMP:24",
                          "PURIFIER:SET_SPEED:AUTO", "VACUUM:DOCK"]),
    "LEAVE_HOME": ("sequential", ["LIGHT:OFF_ALL", "AC:OFF", "TV:OFF", "CURTAIN:CLOSE", "LOCK:LOCK", "VACUUM:START"]),
    "MOVIE": ("parallel", ["CURTAIN:CLOSE", "LIGHT:SET_BRIGHTNESS:LIVING,20", "LIGHT:SET_COLOR:LIVING,BLUE", "TV:SET_CHANNEL:3", "AC:SET_TEMP:23"]),
    "GOOD_NIGHT": ("sequential", ["TV:OFF", "LIGHT:OFF_ALL", "CURTAIN:CLOSE", "LOCK:LOCK", "DOORBELL:SET_NIGHT_VISION:ON", "AC:SET_TEMP:25"]),
}

RULES = [
    # when EVT matches, run these commands (automation, "if this then that")
    ("LOCK", "UNLOCKED", lambda p: True, ["LIGHT:ON:HALL"]),
    ("PURIFIER", "AQI", lambda p: p.isdigit() and int(p) > 150, ["PURIFIER:SET_SPEED:3"]),
    ("WASHER", "DONE", lambda p: True, ["LIGHT:SET_COLOR:LIVING,BLUE"]),
    ("DOORBELL", "RING", lambda p: True, ["LIGHT:ON:HALL", "TV:SET_INPUT:CAMERA"]),
    ("FRIDGE", "DOOR_ALARM", lambda p: True, ["LIGHT:SET_COLOR:KITCHEN,RED"]),
]


# ------------------------------------------------------------------ server --

class MockCentral:
    def __init__(self, host, port):
        self.addr = (host, port)
        self.devices = {d.name: d for d in (AC(), Light(), Purifier(), Vacuum(), Washer(), Lock(),
                                            TV(), Curtain(), Fridge(), Doorbell(), Sprinkler())}
        self.offline = set()
        self.clients = {}  # socket -> {"name": str, "addr": ..., "last": time}
        self.lock = threading.RLock()
        self.send_lock = threading.Lock()  # one writer at a time per line
        self.running = True

    # -- low level --------------------------------------------------------
    def log(self, direction, who, line):
        print(f"{time.strftime('%H:%M:%S')} {direction:<3} {who:<16} {line}", flush=True)

    def send(self, sock, line):
        try:
            with self.send_lock:
                sock.sendall((line + "\n").encode("utf-8"))
            if not line.startswith(("PING", "PONG")):
                self.log("OUT", self.clients.get(sock, {}).get("name", "?"), line)
        except OSError:
            self.drop(sock)

    def broadcast(self, line):
        with self.lock:
            targets = [s for s, c in self.clients.items() if c["name"] != "?"]
        for s in targets:
            self.send(s, line)

    def drop(self, sock):
        with self.lock:
            info = self.clients.pop(sock, None)
        if info:
            print(f"--- {info['name']} {info['addr']} disconnected", flush=True)
            try:
                sock.close()
            except OSError:
                pass

    # -- device logic ------------------------------------------------------
    def publish_state(self, name):
        dev = self.devices[name]
        self.broadcast(build("EVT", 0, name, "STATE", kv(dev.state())))

    def publish_event(self, name, event, params):
        self.broadcast(build("EVT", 0, name, event, str(params)))
        for dev, ev, cond, cmds in RULES:
            if dev == name and ev == event and cond(str(params)):
                print(f"*** rule {name}:{event} -> {', '.join(cmds)}", flush=True)
                for c in cmds:
                    self.execute_body(c)
                if name == "WASHER":  # the blue light is only a 6 s notification
                    threading.Timer(6.0, self.execute_body, args=("LIGHT:SET_COLOR:LIVING,WARM",)).start()

    def execute(self, device, cmd, params):
        """Run one command. Returns ('ACK', state_kv) or ('ERR', code, detail)."""
        with self.lock:
            if device == "SYS":
                return self.sys_command(cmd, params)
            if device not in self.devices:
                return ("ERR", "E_UNKNOWN_DEVICE", f"no device {device}")
            if device in self.offline:
                return ("ERR", "E_OFFLINE", f"{device} is not connected")
            dev = self.devices[device]
            dev.events = []
            try:
                state = dev.handle(cmd, params)
            except DeviceError as e:
                events = list(getattr(dev, "events", []))
                result = ("ERR", e.code, e.detail)
            else:
                events = list(getattr(dev, "events", []))
                result = ("ACK", kv(state))
        if result[0] == "ACK" or events:
            self.publish_state(device)
        for ev, p in events:
            self.publish_event(device, ev, p)
        return result

    def execute_body(self, body):
        try:
            _, _, device, cmd, params = parse("CMD|0|" + body)
        except ValueError as e:
            print(f"bad command: {e}")
            return ("ERR", "E_FORMAT", str(e))
        return self.execute(device, cmd, params)

    def sys_command(self, cmd, params):
        if cmd == "LIST":
            names = [f"{n}={'OFFLINE' if n in self.offline else 'ONLINE'}" for n in self.devices]
            return ("ACK", ",".join(names))
        if cmd == "RUN_SCENARIO":
            name = params.upper()
            if name not in SCENARIOS:
                return ("ERR", "E_BAD_PARAM", f"no scenario {name}")
            threading.Thread(target=self.run_scenario, args=(name,), daemon=True).start()
            return ("ACK", f"scenario={name},status=STARTED")
        return ("ERR", "E_UNKNOWN_CMD", f"SYS has no command {cmd}")

    def run_scenario(self, name):
        mode, steps = SCENARIOS[name]
        ok = 0
        print(f"=== scenario {name} ({mode}, {len(steps)} steps)", flush=True)
        for i, body in enumerate(steps, 1):
            time.sleep(0.15 if mode == "parallel" else 0.6)  # small gap so the 3D view animates
            res = self.execute_body(body)
            good = res[0] == "ACK"
            ok += good
            detail = "OK" if good else res[1]
            self.broadcast(build("EVT", 0, "SYS", "SCENARIO_STEP",
                                 f"scenario={name},step={i}/{len(steps)},cmd={body.replace(':', ' ').replace(',', ' ')},result={detail}"))
        self.broadcast(build("EVT", 0, "SYS", "SCENARIO_DONE",
                             f"scenario={name},ok={ok},failed={len(steps) - ok}"))
        print(f"=== scenario {name}: {ok}/{len(steps)} OK", flush=True)

    # -- per client --------------------------------------------------------
    def client_thread(self, sock, addr):
        buf = b""
        with self.lock:
            self.clients[sock] = {"name": "?", "addr": addr, "last": time.time()}
        print(f"--- connection from {addr}", flush=True)
        try:
            while self.running:
                data = sock.recv(4096)
                if not data:
                    break
                buf += data
                while b"\n" in buf:  # cut the stream at every newline
                    raw, buf = buf.split(b"\n", 1)
                    line = raw.decode("utf-8", "replace").strip()
                    if line:
                        self.handle_line(sock, line)
                if len(buf) > 8192:
                    buf = b""
        except OSError:
            pass
        self.drop(sock)

    def handle_line(self, sock, line):
        with self.lock:
            info = self.clients.get(sock)
            if not info:
                return
            info["last"] = time.time()
            who = info["name"]
        if not line.startswith(("PING", "PONG")):
            self.log("IN", who, line)
        try:
            kind, msg_id, device, cmd, params = parse(line)
        except ValueError as e:
            self.send(sock, build("ERR", 0, "SYS", "E_FORMAT", str(e)))
            return
        if kind == "PING":
            self.send(sock, build("PONG", 0, "SYS", "PONG"))
        elif kind == "PONG":
            pass
        elif kind == "HELLO":
            with self.lock:
                info["name"] = device
            self.send(sock, build("ACK", 0, device, "OK", "registered"))
            # send the full picture to the new viewer
            for name in self.devices:
                if name in self.offline:
                    self.send(sock, build("EVT", 0, name, "OFFLINE"))
                else:
                    self.send(sock, build("EVT", 0, name, "STATE", kv(self.devices[name].state())))
        elif kind == "CMD":
            if who == "?":
                self.send(sock, build("ERR", msg_id, device, "E_STATE", "send HELLO first"))
                return
            res = self.execute(device, cmd, params)
            if res[0] == "ACK":
                self.send(sock, build("ACK", msg_id, device, "OK", res[1]))
            else:
                self.send(sock, build("ERR", msg_id, device, res[1], res[2]))
        else:
            self.send(sock, build("ERR", msg_id, device, "E_FORMAT", f"{kind} not expected here"))

    # -- background loops --------------------------------------------------
    def tick_loop(self):
        n = 0
        while self.running:
            time.sleep(1.0)
            n += 1
            with self.lock:
                snapshot = {k: kv(d.state()) for k, d in self.devices.items()}
                all_events = {}
                for name, dev in self.devices.items():
                    if name not in self.offline:
                        all_events[name] = dev.tick()
                changed = [k for k, d in self.devices.items()
                           if k not in self.offline and kv(d.state()) != snapshot[k]]
            for name in changed:
                self.publish_state(name)
            for name, events in all_events.items():
                for ev, p in events:
                    self.publish_event(name, ev, p)
            if n % 5 == 0:  # heartbeat + drop silent clients
                now = time.time()
                with self.lock:
                    socks = list(self.clients.items())
                for s, info in socks:
                    if now - info["last"] > 15:
                        print(f"--- {info['name']} silent for 15 s, dropping", flush=True)
                        self.drop(s)
                    else:
                        self.send(s, build("PING", 0, "SYS", "PING"))

    def console_loop(self):
        print(__doc__.split("Type commands")[1].strip().split("\n", 1)[1], flush=True)
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            word = line.split()
            cmd = word[0].lower()
            if cmd == "quit":
                self.running = False
                break
            elif cmd == "help":
                print(__doc__)
            elif cmd == "list":
                for n, d in self.devices.items():
                    print(f"  {n:<9} {'OFFLINE' if n in self.offline else 'ONLINE ':<8} {kv(d.state())}")
                with self.lock:
                    print("  clients:", [c["name"] for c in self.clients.values()])
            elif cmd == "scenario" and len(word) > 1:
                print(self.sys_command("RUN_SCENARIO", word[1]))
            elif cmd in ("offline", "online") and len(word) > 1:
                name = word[1].upper()
                if name in self.devices:
                    if cmd == "offline":
                        self.offline.add(name)
                        self.broadcast(build("EVT", 0, name, "OFFLINE"))
                    else:
                        self.offline.discard(name)
                        self.broadcast(build("EVT", 0, name, "ONLINE"))
                        self.publish_state(name)
            elif cmd == "smoke":
                self.devices["PURIFIER"].pm = 180.0
                self.publish_state("PURIFIER")
                self.publish_event("PURIFIER", "AQI", 180)
            else:
                print("  ->", self.execute_body(line))

    def serve(self, console=True):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(self.addr)
        srv.listen()
        srv.settimeout(0.5)
        print(f"Mock central app listening on {self.addr[0]}:{self.addr[1]}  (Ctrl+C to stop)", flush=True)
        threading.Thread(target=self.tick_loop, daemon=True).start()
        if console:
            threading.Thread(target=self.console_loop, daemon=True).start()
        try:
            while self.running:
                try:
                    sock, addr = srv.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=self.client_thread, args=(sock, addr), daemon=True).start()
        except KeyboardInterrupt:
            pass
        finally:
            self.running = False
            srv.close()
            print("bye")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Mock central app for the Godot 3D house")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--no-console", action="store_true", help="do not read commands from stdin")
    a = ap.parse_args()
    MockCentral(a.host, a.port).serve(console=not a.no_console)
