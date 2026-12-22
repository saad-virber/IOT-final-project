"""sim_devices.py - SIMULATED devices, for testing until each teammate's
real device (with its own window) is ready.

    python sim_devices.py                  all simulated devices, no window
    python sim_devices.py AC VACUUM        only these
    python sim_devices.py AC --gui         one device with a simple window
    python sim_devices.py --skip LIGHT     all except LIGHT (Ghita runs hers)

Each class below is ONLY the logic (state / handle / tick), the same code
as the mock server. SimDevice wraps it in DeviceApp, so it connects to
the central app exactly like a real device: HELLO, CMD -> ACK/ERR, EVT.

When a teammate finishes e.g. ac_device.py, start sim_devices.py with
--skip AC and run the real one instead. Nothing else changes: that is the
point of a standard protocol.

The LOCK is not here: it is lock_device.py (Ayoub).
"""

import argparse
import time

import protocol as P
from device_base import DeviceApp
from protocol import DeviceError, need_choice, need_int


# ------------------------------------------------------------ logic only --
# handle(cmd, params) -> state, tick() -> [(EVENT, params)], state() -> dict
# A class may also fill self.events during handle() (instant events).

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

LOGIC = {cls.name: cls for cls in (AC, Light, Purifier, Vacuum, Washer,
                                   TV, Curtain, Fridge, Doorbell, Sprinkler)}


# ------------------------------------------------- wrap logic in a device --

class SimDevice(DeviceApp):
    """A DeviceApp whose logic is one of the classes above."""

    def __init__(self, logic, *args, **kwargs):
        self.logic = logic
        self.DEVICE_ID = logic.name        # instance attribute, read by DeviceApp
        self.TITLE = f"Simulated {logic.name}"
        super().__init__(*args, **kwargs)

    def state(self):
        return self.logic.state()

    def handle(self, cmd, params):
        self.logic.events = []
        try:
            self.logic.handle(cmd, params)
        finally:                           # events count even if it failed
            for ev, p in getattr(self.logic, "events", []):
                self.emit(ev, p)

    def tick(self):
        for ev, p in self.logic.tick():
            self.emit(ev, p)


def main():
    ap = argparse.ArgumentParser(description="simulated smart devices")
    ap.add_argument("names", nargs="*", help=f"devices to run (default all): {' '.join(LOGIC)}")
    ap.add_argument("--skip", nargs="*", default=[], help="devices NOT to run")
    ap.add_argument("--host", help="central app IP (default: UDP discovery)")
    ap.add_argument("--port", type=int, default=P.TCP_PORT)
    ap.add_argument("--gui", action="store_true", help="simple window (one device only)")
    args = ap.parse_args()

    names = [n.upper() for n in args.names] or list(LOGIC)
    names = [n for n in names if n not in {s.upper() for s in args.skip}]
    unknown = [n for n in names if n not in LOGIC]
    if unknown:
        ap.error(f"unknown device(s): {unknown}")

    if args.gui:
        if len(names) != 1:
            ap.error("--gui works with exactly one device")
        SimDevice(LOGIC[names[0]](), args.host, args.port).run()
        return

    # headless: all devices in ONE process, one network thread each,
    # and this main loop pumps them all (like many after() loops).
    devices = [SimDevice(LOGIC[n](), args.host, args.port, headless=True) for n in names]
    for d in devices:
        d.conn.start()
    print(f"running {', '.join(names)} - Ctrl+C to stop", flush=True)
    try:
        while True:
            for d in devices:
                d.pump()
            time.sleep(0.1)
    except KeyboardInterrupt:
        for d in devices:
            d.conn.stop()


if __name__ == "__main__":
    main()
