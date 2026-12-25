"""Four-room lighting simulation. Run: python light_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int, split_params


class SmartLighting(DeviceApp):
    DEVICE_ID = "LIGHT"
    TITLE = "Smart Lighting"
    ROOMS = ("LIVING", "KITCHEN", "BEDROOM", "HALL")
    COLORS = {"WARM": "#ffc878", "COOL": "#c9e8ff",
              "RED": "#ff5050", "BLUE": "#508cff"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rooms = {room: {"on": False, "brightness": 100, "color": "WARM"}
                      for room in self.ROOMS}

    def state(self):
        result = {}
        for room, values in self.rooms.items():
            key = room.lower()
            result[key] = "ON" if values["on"] else "OFF"
            result[key + "_brightness"] = values["brightness"]
            result[key + "_color"] = values["color"]
        return result

    def handle(self, cmd, params):
        parts = split_params(params)
        if cmd in ("ON_ALL", "OFF_ALL", "STATUS"):
            if parts:
                raise DeviceError("E_BAD_PARAM", "command takes no parameters")
            if cmd != "STATUS":
                for room in self.rooms.values():
                    room["on"] = cmd == "ON_ALL"
            return
        if cmd not in ("ON", "OFF", "SET_BRIGHTNESS", "SET_COLOR"):
            raise DeviceError("E_UNKNOWN_CMD", f"LIGHT has no command {cmd}")
        expected = 1 if cmd in ("ON", "OFF") else 2
        if len(parts) != expected:
            raise DeviceError("E_BAD_PARAM", f"{cmd} takes {expected} parameter(s)")
        room = need_choice(parts[0], self.ROOMS, "room")
        values = self.rooms[room]
        if cmd in ("ON", "OFF"):
            values["on"] = cmd == "ON"
        elif cmd == "SET_BRIGHTNESS":
            values["brightness"] = need_int(parts[1], 0, 100, "brightness")
            values["on"] = values["brightness"] > 0      # 1-100 switches on, 0 switches off
        else:
            values["color"] = need_choice(parts[1], tuple(self.COLORS), "color")

    # ------------------------------------------------------------ window --
    WINDOW = (586, 610)

    def build_ui(self, frame):
        import tkinter as tk
        from smart_ui import theme as T, widgets as W
        top = W.row(frame, 2)
        self.summary = W.label(top, "", 11, T.MUTED)
        self.summary.pack(side="left")
        W.Button(top, "ALL OFF", lambda: self.local_action("OFF_ALL")).pack(side="right")
        W.Button(top, "ALL ON", lambda: self.local_action("ON_ALL"), kind="primary").pack(side="right", padx=6)
        grid = tk.Frame(frame, bg=T.BG)
        grid.pack()
        self.cards, self.crowds = {}, {}
        for i, room in enumerate(self.ROOMS):
            card = tk.Frame(grid, bg=T.RAISED, highlightthickness=1, highlightbackground=T.LINE)
            card.grid(row=i // 2, column=i % 2, padx=(0 if i % 2 == 0 else 10, 0), pady=4)
            self.cards[room] = self._room_card(card, room)

    def _room_card(self, card, room):
        """The picture of one room, with its power, brightness and color."""
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.people_view import Crowd
        s = Stage(card, "room_" + room.lower(), 262, 116)
        s.configure(highlightthickness=0)
        s.pack()
        title = s.words(10, 14, room, T.display(14), T.TEXT, "w")
        chip = s.chip(254, 6, "ne")
        self.crowds[room] = Crowd(s, "people_small", below=title)
        row = W.row(card, 4, 8)
        power = W.Button(row, "", lambda: self.local_action("OFF" if self.rooms[room]["on"] else "ON", room),
                         icon="power", width=62, height=26)
        power.pack(side="left")
        slider = W.Slider(row, 0, 100, lambda v: self.local_action("SET_BRIGHTNESS", f"{room},{v}"), "%", width=140)
        slider.pack(side="left", fill="x", expand=True, padx=(8, 0))
        colors = W.Choice(card, tuple(self.COLORS), lambda c: self.local_action("SET_COLOR", f"{room},{c}"),
                          dots=T.LAMP, height=24, size=10)
        colors.pack(fill="x", padx=8, pady=(0, 8))
        return s, chip, power, slider, colors

    def refresh_ui(self):
        from smart_ui import theme as T
        for room, (s, chip, power, slider, colors) in self.cards.items():
            v = self.rooms[room]
            lamp = T.LAMP[v["color"]]
            strength = 0.25 + 0.75 * v["brightness"] / 100 if v["on"] else 0
            s.scene.fade("lamp", strength, lamp)
            s.show_chip(chip, f"ON {v['brightness']}%" if v["on"] else "OFF", lamp if v["on"] else T.FAINT)
            power.config_state(selected=v["on"], text="ON" if v["on"] else "OFF")
            slider.show(v["brightness"], lamp if v["on"] else T.FAINT)
            colors.show(v["color"])
        lit = sum(v["on"] for v in self.rooms.values())
        self.summary.config(text=f"{lit} of {len(self.rooms)} rooms lit")
        self.win.clock.play("lamps", self._animate)

    def draw_people(self, looks):
        """Everybody stands in the picture of their room, in the light of its lamp."""
        from smart_ui import theme as T
        from smart_ui.house_map import ROOMS
        from smart_ui.people import room_of
        from smart_ui.people_view import NIGHT, lamp_light, pose_front
        for room, crowd in self.crowds.items():
            v, (x1, y1, x2, y2) = self.rooms[room], ROOMS[room]
            light = lamp_light(0.25 + 0.75 * v["brightness"] / 100, T.LAMP[v["color"]]) if v["on"] else NIGHT
            here = sorted((n for n, k in looks.items() if room_of(k.x, k.y) == room), key=lambda n: looks[n].y)
            for name in here:
                look = looks[name]
                x, y = 20 + (look.x - x1) / (x2 - x1) * 222, 103 + (look.y - y1) / (y2 - y1) * 9
                if look.action == "sleep":
                    x, y = 104, 100                             # the head on the pillow
                crowd.show(name, pose_front(name, look), T.px(x), T.px(y), light)
            crowd.keep(here)
            crowd.order(here)

    def _animate(self, dt):
        """Lamps brighten and dim softly. Stops when all have arrived."""
        moving = [card[0].scene.step() for card in self.cards.values()]
        return any(moving)


if __name__ == "__main__":
    run_device(SmartLighting)
