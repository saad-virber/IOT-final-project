"""house.py - the live house of the central app.

HouseView is a canvas with the floor plan. It does not know the network: the
central app calls these methods and the picture follows.

    update_state(online, states) the devices changed: new light, new goals
    message(device, params, way) a protocol line runs between hub and device
    mark(device, params, code)   the REAL result of a command: tick or cross
    event(device, name)          something happened (the bell rings)
    follow_people(values)        a new scene: the people walk to their new places
    caption(text, color)         one line about the running scenario

Only what a device REPORTED is drawn. An offline device is grey and still.
(One exception: somebody who goes through the entrance opens the door by hand.)
"""

import math
import time
import tkinter as tk

from . import house_map as H
from . import images as I
from . import motion as M
from . import theme as T
from .animate import approach
from .people import People, room_of
from .people_view import NIGHT, STREET, Crowd, lamp_light, pose_top
from .theme import px

HOUSE_SCALES = (0.8, 0.9, 1, 1.15, 1.3, 1.5, 1.75)
SIZE = {"AC": (112, 24), "TV": (112, 26), "CURTAIN": (24, 178), "PURIFIER": (46, 46), "VACUUM": (40, 40),
        "FRIDGE": (56, 56), "WASHER": (54, 54), "LOCK": (68, 22), "DOORBELL": (26, 28), "SPRINKLER": (44, 44)}
SCREEN = {"1": "#4d8fe0", "2": "#4fbf7d", "3": "#a56bd6", "4": "#ffa455", "5": "#e65aa8", "6": "#4fb8a4",
          "7": "#5f86f0", "8": "#ea8a4e", "9": "#f0a87c"}         # TV light, per channel
PLEATS = 9


def number(state, key, default=0.0):
    try:
        return float(state.get(key, default))
    except (TypeError, ValueError):
        return default


def ac_mode(s):
    """(word, color) - what the air conditioner is doing, from its state."""
    if s.get("power") != "ON":
        return "OFF", T.FAINT
    room, goal, mode = number(s, "room"), number(s, "temp"), s.get("mode")
    if mode == "FAN":
        return "FAN ONLY", T.CYAN
    if mode != "COOL" and room < goal:
        return "HEATING", T.AMBER
    if mode != "HEAT" and room > goal:
        return "COOLING", T.CYAN
    return "AT TARGET", T.AMBER if mode == "HEAT" else T.CYAN


def summary(device, s):
    """(short text, color) for the name plate of a device."""
    g = s.get
    if device == "AC":
        word, color = ac_mode(s)
        return ("off" if word == "OFF" else f"{g('temp', '?')}°C {word.lower()}"), color
    if device == "LOCK":
        if g("keypad") == "BLOCKED":
            return f"{g('state', '?').lower()}, keypad blocked", T.RED
        return g("state", "?").lower(), T.CYAN if g("state") == "LOCKED" else T.AMBER
    if device == "PURIFIER":
        pm = number(s, "pm25")
        return f"PM2.5 {pm:.0f} {T.air_word(pm).lower()}" + (", off" if g("power") != "ON" else ""), T.air_color(pm)
    if device == "VACUUM":
        busy = g("status") in ("CLEANING", "DOCKING")
        extra = f" {g('progress', '?')}%" if g("status") == "CLEANING" else f", {g('battery', '?')}%"
        return g("status", "?").lower() + extra, T.CYAN if busy else T.AMBER if g("status") == "PAUSED" else T.FAINT
    if device == "WASHER":
        if g("status") in ("RUNNING", "PAUSED"):
            paused = g("status") == "PAUSED"
            return f"{g('phase', '').lower()} {g('remaining', '')} s" + (", paused" if paused else ""), T.AMBER if paused else T.CYAN
        return g("status", "?").lower(), T.GREEN if g("status") == "DONE" else T.FAINT
    if device == "TV":
        if g("power") != "ON":
            return "off", T.FAINT
        return ("door camera" if g("input") == "CAMERA" else f"channel {g('channel', '?')}"), T.CYAN
    if device == "CURTAIN":
        p = number(s, "position")
        return ("open" if p == 0 else "closed" if p == 100 else f"{p:.0f}% closed"), T.CYAN if p < 100 else T.FAINT
    if device == "FRIDGE":
        return f"{g('inside', '?')}°C" + (", door open" if g("door") == "OPEN" else ""), T.AMBER if g("door") == "OPEN" else T.CYAN
    if device == "DOORBELL":
        return ("no ring yet" if g("last_ring", "-") == "-" else f"rang {g('last_ring')}"), T.FAINT
    if device == "SPRINKLER":
        on = g("status") == "WATERING"
        return (f"watering {g('remaining', '')} s" if on else "idle"), T.CYAN if on else T.FAINT
    if device == "LIGHT":
        n = sum(g(r.lower()) == "ON" for r in H.LAMPS)
        return f"{n} of 4 rooms lit", T.AMBER if n else T.FAINT
    return ", ".join(f"{k}={v}" for k, v in list(s.items())[:2]), T.CYAN


class HouseView(tk.Canvas):
    def __init__(self, parent, clock, catalog, on_select):
        super().__init__(parent, bg=T.SHEET_BG, highlightthickness=0, bd=0, width=px(720), height=px(448))
        self.clock, self.catalog, self.on_select = clock, catalog, on_select
        self.online, self.states = set(), {}
        self.selected = None                 # (device, room or None)
        self.ready = False                   # True once the pictures are on the canvas
        self.scale_now = None
        self.waiting = None                  # id of the delayed resize
        self.flying, self.marks = [], []     # message lights and result signs
        self.ringing = 0.0                   # seconds the doorbell still rings
        self.words = ("", T.CYAN)
        # positions in the drawing; they follow the real state smoothly
        self.vacuum = M.VacuumMotion()
        self.people = People(time.monotonic())
        self.curtain, self.door, self.turn = 0.0, 0.0, {"fan": 0.0, "drum": 0.0, "jet": 0.0, "air": 0.0}
        self.bind("<Configure>", self._resized)
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._hover)

    # --------------------------------------------------------- placing ----
    def at(self, x, y):
        """Units of the drawing -> pixels on this canvas."""
        return self.ox + x * self.scale_now, self.oy + y * self.scale_now

    def _resized(self, _event):
        if self.waiting:
            self.after_cancel(self.waiting)
        self.waiting = self.after(120 if self.ready else 1, self._build)      # wait until the resize stops

    def _build(self):
        """Put every picture on the canvas, in the biggest size that fits."""
        self.waiting = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 50 or h < 50:
            return
        fits = [s for s in HOUSE_SCALES if H.SHEET[0] * s <= w and H.SHEET[1] * s <= h]
        self.scale_now = fits[-1] if fits else HOUSE_SCALES[0]
        self.ox, self.oy = (w - H.SHEET[0] * self.scale_now) // 2, (h - H.SHEET[1] * self.scale_now) // 2
        self.delete("all")
        self.shown, self.flying, self.marks = {}, [], []

        self.scene = I.Scene(self, "house", self.ox, self.oy, "house", self.scale_now)
        self.trail = I.Reveal(self, "trail", self.ox, self.oy, "nw", "house", self.scale_now)
        put = self._sprite
        self.lamps = {room: put("lamp_off", *H.LAMPS[room]) for room in H.LAMPS}
        self.fridge_glow = put("fridge_glow", 8, 80, "nw", state="hidden")
        self.fridge_leaf = put("fridge_open", 72, 75, "nw", state="hidden")
        self.drum = put("drum_0", 59, 203)
        self.purifier = put("purifier_0", *H.PLACES["PURIFIER"])
        put("tv", *H.PLACES["TV"])
        self.air = [put("dot_cyan", 0, 0, state="hidden") for _ in range(16)]
        put("ac", *H.PLACES["AC"])
        self.robot = put("robot_0", *self.vacuum.spot)
        self.pleats = [put("pleat", 0, 0) for _ in range(2 * PLEATS)]
        self.leaf = put("door_0", H.DOOR[0] - 8, 433, "nw")
        put("doorbell", *H.PLACES["DOORBELL"])
        self.drops = [put("drop", 0, 0, state="hidden") for _ in range(24)]
        put("sprinkler", *H.PLACES["SPRINKLER"])
        put("hub", *H.HUB)
        self.waves = [self.create_oval(0, 0, 1, 1, outline=T.AMBER, width=px(2), state="hidden") for _ in range(3)]

        self.room_text = {}
        for room, (x, y) in H.ROOM_LABELS.items():
            back = self.create_image(*self.at(x, y), anchor="w")
            name = self.create_text(*self.at(x, y), text=H.ROOM_NAMES[room], anchor="w", font=T.display(12), fill="#c4d5ec")
            self.move(name, px(7), 0)
            light = self.create_text(self.bbox(name)[2] + px(6), self.at(x, y)[1], anchor="w", font=T.text(10), fill=T.MUTED)
            self.room_text[room] = (back, name, light)
            self._room_plate(room, "", T.MUTED)
        self.plates = {}
        for device in self.catalog:
            if device != "LIGHT":
                x, y = H.TAGS.get(device) or self._free_place(device)
                self.plates[device] = (self.create_image(*self.at(x, y)), self.create_text(*self.at(x, y), font=T.text(10, True)))
        self.tag_raise(self.robot)           # it drives over the name plates, never hidden
        self.crowd = Crowd(self, "people", "house", self.scale_now, below=self.create_line(0, 0, 0, 0, state="hidden"))
        self.brackets = [self.create_line(0, 0, 0, 0, fill=T.CYAN, width=px(2), state="hidden") for _ in range(4)]
        self.hover_brackets = [self.create_line(0, 0, 0, 0, fill="#8fb6d8", width=1, state="hidden") for _ in range(4)]
        self.banner = (self.create_image(*self.at(450, 534)), self.create_text(*self.at(450, 534), font=T.text(11, True)))
        self.ready = True
        self.update_state(self.online, self.states)
        self.select(*(self.selected or (None, None)))
        self.caption(*self.words)

    def _sprite(self, name, x, y, anchor="center", **more):
        return self.create_image(*self.at(x, y), image=I.picture(name, "house", self.scale_now), anchor=anchor, **more)

    def _swap(self, item, name):
        if self.shown.get(item) != name:
            self.shown[item] = name
            self.itemconfigure(item, image=I.picture(name, "house", self.scale_now))

    def _visible(self, item, yes):
        if self.shown.get((item, "state")) != yes:
            self.shown[(item, "state")] = yes
            self.itemconfigure(item, state="normal" if yes else "hidden")

    def _free_place(self, device):
        """A new device of the catalog that has no drawing: in its room."""
        x1, y1, x2, y2 = H.ROOMS.get(self.catalog[device].get("room"), H.ROOMS["BEDROOM"])
        new = [d for d in self.catalog if d != "LIGHT" and d not in H.PLACES]
        return (x1 + x2) / 2, y1 + 30 + 24 * new.index(device) % max(30, y2 - y1 - 40)

    def place(self, device, room=None):
        """Where a device is, in units."""
        if device == "LIGHT":
            return H.LAMPS.get(room or "LIVING", H.LAMPS["LIVING"])
        return H.PLACES.get(device) or self._free_place(device)

    # ----------------------------------------------------------- state ----
    def update_state(self, online, states):
        """The central app calls this when anything changed."""
        self.online, self.states = set(online), states
        if not self.ready:
            return
        get = {d: states.get(d, {}) if d in online else {} for d in self.catalog}
        light = get.get("LIGHT", {})
        for room, item in self.lamps.items():
            k = room.lower()
            on = light.get(k) == "ON"
            bright = number(light, k + "_brightness", 100)
            color = T.LAMP.get(light.get(k + "_color"), T.LAMP["WARM"])
            self.scene.fade(room, 0.2 + 0.85 * bright / 100 if on else 0, color)
            self._swap(item, "lamp_on" if on else "lamp_off")
            text = f"{bright:.0f}% {light.get(k + '_color', 'WARM').lower()}" if on else "light off" if light else "light offline"
            self._room_plate(room, text, T.blend(color, "#ffffff", 0.3) if on else "#8094b3")
        # daylight, and the lamp light that leaves through the glass wall
        open_share = 1 - number(get["CURTAIN"], "position", 100) / 100 if get.get("CURTAIN") else 0
        self.scene.fade("DAY", 0.9 * open_share, "#c9e2ff")
        living = light.get("living") == "ON"
        self.scene.fade("SPILL", open_share * number(light, "living_brightness", 100) / 100 if living else 0,
                        T.LAMP.get(light.get("living_color"), T.LAMP["WARM"]))
        tv = get.get("TV", {})
        self.scene.fade("TV", 1.0 if tv.get("power") == "ON" else 0,
                        "#a9cbe0" if tv.get("input") == "CAMERA" else SCREEN.get(tv.get("channel"), "#7fa6ff"))
        is_open = get.get("FRIDGE", {}).get("door") == "OPEN"
        self._visible(self.fridge_glow, is_open)
        self._visible(self.fridge_leaf, is_open)
        for device, plate in self.plates.items():
            if device in online:
                text, color = summary(device, get[device])
                self._plate(plate, f"{device}  {text}", color)
            else:
                self._plate(plate, f"{device}  offline", None)
        self.clock.play("house", self._animate)

    def _room_plate(self, room, text, color):
        """Name of a room and what its lamp reports."""
        back, name, light = self.room_text[room]
        if self.shown.get(back) != (text, color):
            self.shown[back] = (text, color)
            self.itemconfigure(light, text=text, fill=color)
            w = (self.bbox(light if text else name)[2] - self.bbox(name)[0] + px(14)) // 4 * 4 + 4
            self.itemconfigure(back, image=I.panel(w, px(18), px(4), "#0b1428"))

    def _plate(self, plate, text, color):
        """A name plate: dark sign with a border in the color of the state."""
        back, words = plate
        if self.shown.get(back) == (text, color):
            return
        self.shown[back] = (text, color)
        self.itemconfigure(words, text=text, fill=T.blend(color, "#ffffff", 0.45) if color else "#8094b3")
        x1, _, x2, _ = self.bbox(words)
        w, h = (x2 - x1 + px(14)) // 4 * 4 + 4, px(19)
        self.itemconfigure(back, image=I.panel(w, h, h // 2, "#0d1830", None, T.blend("#0d1830", color, 0.6) if color else "#2c3b57"))

    def select(self, device, room=None):
        self.selected = (device, room) if device else None
        if self.ready:
            self._frame(self.brackets, device, room)

    def _frame(self, lines, device, room):
        """Four corner marks around a device, like on a technical drawing."""
        if not device:
            for line in lines:
                self.itemconfigure(line, state="hidden")
            return
        x, y = self.place(device, room)
        w, h = SIZE.get(device, (34, 34))
        w, h, c = w / 2 + 3, h / 2 + 3, 8
        for line, (sx, sy) in zip(lines, ((-1, -1), (1, -1), (1, 1), (-1, 1))):
            cx, cy = x + sx * w, y + sy * h
            self.coords(line, *self.at(cx - sx * c, cy), *self.at(cx, cy), *self.at(cx, cy - sy * c))
            self.itemconfigure(line, state="normal")
            self.tag_raise(line)

    def caption(self, text, color=T.VIOLET):
        """One line under the house: the scenario that is running."""
        self.words = (text, color)
        if self.ready:
            back, words = self.banner
            self.itemconfigure(words, text=text, fill=T.TEXT, state="normal")
            if text:
                x1, _, x2, _ = self.bbox(words)
                w, h = (x2 - x1 + px(28)) // 4 * 4 + 4, px(26)
                self.itemconfigure(back, image=I.panel(w, h, h // 2, T.blend("#0d1830", color, 0.3), None, color))
            for item in self.banner:
                self.itemconfigure(item, state="normal" if text else "hidden")
                self.tag_raise(item)

    # ----------------------------------------------------------- mouse ----
    def _device_at(self, event):
        if not self.ready:
            return None
        x, y = (event.x - self.ox) / self.scale_now, (event.y - self.oy) / self.scale_now
        found = []
        for room, (lx, ly) in H.LAMPS.items():
            found.append((math.dist((x, y), (lx, ly)) - 16, "LIGHT", room))
        for device, (back, _) in self.plates.items():
            cx, cy = self.place(device)
            w, h = SIZE.get(device, (34, 34))
            found.append((max(abs(x - cx) - w / 2, abs(y - cy) - h / 2) - 4, device, None))
            x1, y1, x2, y2 = self.bbox(back) or (0, 0, 0, 0)
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                found.append((-99, device, None))                     # the name plate works too
        d, device, room = min(found, key=lambda f: f[0])
        return (device, room) if d <= 0 else None

    def _click(self, event):
        hit = self._device_at(event)
        if hit:
            self.on_select(*hit)

    def _hover(self, event):
        hit = self._device_at(event)
        if self.ready and hit != self.shown.get("hover"):
            self.shown["hover"] = hit
            self.configure(cursor="hand2" if hit else "")
            self._frame(self.hover_brackets, *(hit if hit and hit != self.selected else (None, None)))

    # ---------------------------------------------- messages and results ----
    def _targets(self, device, params):
        """Points of the house a command is about (LIGHT: one or all lamps)."""
        if device == "LIGHT":
            room = params.split(",")[0].strip().upper()
            return [H.LAMPS[room]] if room in H.LAMPS else list(H.LAMPS.values())
        return [self.place(device)]

    def message(self, device, params, way):
        """way: 'cmd' hub -> device; 'ok', 'bad' or 'event' device -> hub."""
        if not self.ready or len(self.flying) > 40:
            return
        for x, y in self._targets(device, params):
            path = [H.HUB, (x, H.HUB[1]), (x, y)]
            if way != "cmd":
                path.reverse()
            color = {"cmd": T.CYAN, "ok": T.GREEN, "bad": T.RED, "event": T.AMBER}[way]
            wire = self.create_line(*[v for p in path for v in self.at(*p)], fill=T.blend(T.SHEET_BG, color, 0.65), width=px(1))
            self.flying.append([0.0, path, self._sprite(f"msg_{way}", *path[0]), wire])
        self.clock.play("messages", self._fly)

    def mark(self, device, params, code):
        """Show the result of a command at the device: tick, or cross and code."""
        if not self.ready or device not in self.catalog or len(self.marks) > 30:
            return
        ok = code == "OK"
        color = T.GREEN if ok else T.RED
        for x, y in self._targets(device, params):
            sx, sy = self.at(x, y)
            sy -= px(22)
            text = self.create_text(sx + px(8), sy, text="OK" if ok else code, font=T.text(10, True), fill=color)
            x1, _, x2, _ = self.bbox(text)
            back = self.create_image(sx, sy, image=I.panel(x2 - x1 + px(28), px(20), px(10), "#0b1a2a", None, color))
            icon = self.create_image(sx - (x2 - x1) // 2 - px(2), sy, image=I.icon("ok" if ok else "bad", 14, "good" if ok else "bad"))
            self.tag_raise(text)
            self.marks.append([1.4 if ok else 3.0, (back, icon, text)])
        self.clock.play("messages", self._fly)

    def event(self, device, name):
        if device == "DOORBELL" and name == "RING":
            self.ringing = M.RING_SECONDS
            self.clock.play("house", self._animate)

    def _fly(self, dt):
        """Move the message lights (0.45 s per way) and age the result signs."""
        for f in self.flying[:]:
            f[0] += dt / 0.45
            if f[0] >= 1:
                self.delete(f[2], f[3])
                self.flying.remove(f)
            else:
                x, y, _ = H.route_point(f[1], f[0])
                self.coords(f[2], *self.at(x, y))
        for m in self.marks[:]:
            m[0] -= dt
            for item in m[1]:
                self.move(item, 0, -6 * dt)
            if m[0] <= 0:
                self.delete(*m[1])
                self.marks.remove(m)
        return bool(self.flying or self.marks)

    # ------------------------------------------------------- animation ----
    def _state(self, device):
        """State of a device, or {} when it is offline (then nothing moves)."""
        return self.states.get(device, {}) if device in self.online else {}

    def _animate(self, dt):
        """One frame of everything that lives in the house."""
        busy = self.scene.step()
        for part in (self._air, self._robot, self._drum, self._fan, self._curtain, self._door, self._spray, self._bell,
                     self._walk):
            busy = part(dt) or busy
        return bool(busy)

    def _air(self, dt):
        s = self._state("AC")
        on = s.get("power") == "ON"
        if on:
            self.turn["air"] += dt * M.AIR.get(s.get("fan"), 0.6)
            name = "dot_amber" if ac_mode(s)[1] == T.AMBER else "dot_cyan"
        for i, dot in enumerate(self.air):
            self._visible(dot, on)
            if on:
                t = (self.turn["air"] + i * 0.377) % 1
                lane = (i * i * 0.618) % 1 - 0.5
                self._swap(dot, name)
                self.coords(dot, *self.at(450 + lane * (88 + 34 * t), 46 + 50 * t))
        return on

    def _robot(self, dt):
        s, robot = self._state("VACUUM"), self.vacuum
        moving = robot.step(dt, s["status"], number(s, "progress"), s.get("mode")) if s.get("status") else False
        self.coords(self.robot, *self.at(*robot.spot))
        self._swap(self.robot, robot.picture)
        self.trail.show(robot.share, "#9fe9f2", strength=0.2)
        return moving

    # ---------------------------------------------------------- people ----
    def follow_people(self, values):
        """values = scene, before, lasted, since (see people.py). `since` is the
        real start: this window may read the message late, the people are not."""
        self.people.follow(values["scene"], values["before"], float(values["lasted"]), 0.0, values["since"])
        self.clock.play("house", self._animate)

    def _light_at(self, x, y):
        """The light that falls on a person: the lamp of the room, or the street."""
        room, light = room_of(x, y), self._state("LIGHT")
        if room == "OUTSIDE":
            return STREET
        k = room.lower()
        if light.get(k) != "ON" or number(light, k + "_brightness", 100) < 40:
            tv = self._state("TV") if room == "LIVING" else {}
            return lamp_light(0.4, SCREEN.get(tv.get("channel"), "#7fa6ff")) if tv.get("power") == "ON" else NIGHT
        return lamp_light(0.2 + 0.8 * number(light, k + "_brightness", 100) / 100,
                          T.LAMP.get(light.get(k + "_color"), T.LAMP["WARM"]))

    def _walk(self, dt):
        now = time.monotonic()
        here = self.people.everybody(now)
        for name, look in here.items():
            self.crowd.show(name, pose_top(name, look), *self.at(look.x, look.y), self._light_at(look.x, look.y))
        self.crowd.keep(here)
        return bool(here) or now - self.people.since < 20       # the first guest is still in the street

    def _drum(self, dt):
        s = self._state("WASHER")
        on = s.get("status") == "RUNNING"
        if on:
            self.turn["drum"] += dt * M.DRUM.get(s.get("phase"), 60)
            self._swap(self.drum, f"drum_{int(self.turn['drum'] / 15) % 24}")
        return on

    def _fan(self, dt):
        s = self._state("PURIFIER")
        level = number(s, "level") if s.get("power") == "ON" else 0
        if level:
            self.turn["fan"] += dt * level * M.FAN
            self._swap(self.purifier, f"purifier_{int(self.turn['fan'] * 42) % 6}")
        return level > 0

    def _curtain(self, dt):
        goal = number(self._state("CURTAIN"), "position", self.curtain)
        self.curtain = approach(self.curtain, goal, M.CURTAIN * dt)
        y1, y2 = H.GLASS
        gap = 2.4 + ((y2 - y1) / 2 / PLEATS - 2.4) * self.curtain / 100
        for i in range(PLEATS):
            self.coords(self.pleats[i], *self.at(629, y1 + 5 + i * gap))
            self.coords(self.pleats[PLEATS + i], *self.at(629, y2 - 5 - i * gap))
        return self.curtain != goal

    def _door(self, dt):
        by_hand = self.people.at_door(time.monotonic())
        s = self._state("LOCK")
        if s and "LOCK" in self.plates:                  # locked, but opened from the inside or with a key
            text, color = summary("LOCK", s)
            if by_hand and s.get("state") == "LOCKED":
                text, color = "by hand", T.AMBER
            self._plate(self.plates["LOCK"], f"LOCK  {text}", color)
        goal = 7 if by_hand or self._state("LOCK").get("state") == "UNLOCKED" else 0
        self.door = approach(self.door, goal, M.BOLT * dt)
        self._swap(self.leaf, f"door_{round(self.door)}")
        return self.door != goal

    def _spray(self, dt):
        on = self._state("SPRINKLER").get("status") == "WATERING"
        if on:
            self.turn["jet"] += dt
        cx, cy = H.PLACES["SPRINKLER"]
        for i, drop in enumerate(self.drops):
            self._visible(drop, on)
            if on:
                t = (self.turn["jet"] * M.JET_FLOW + (i // 2) / 12) % 1              # 2 turning jets of 12 drops
                a = self.turn["jet"] * M.JET_TURN + i % 2 * math.pi - t * 0.55
                self.coords(drop, *self.at(cx + H.SPRAY * t * math.cos(a), cy + H.SPRAY * t * math.sin(a)))
        return on

    def _bell(self, dt):
        self.ringing = max(0.0, self.ringing - dt)
        cx, cy = H.PLACES["DOORBELL"]
        for i, wave in enumerate(self.waves):
            self._visible(wave, self.ringing > 0)
            if self.ringing > 0:
                t = (self.ringing * -M.RING_WAVES + i / 3) % 1
                r = 8 + 26 * t
                self.coords(wave, *self.at(cx - r, cy - r), *self.at(cx + r, cy + r))
                self.itemconfigure(wave, outline=T.blend(T.AMBER, "#1a2540", t))
        return self.ringing > 0
