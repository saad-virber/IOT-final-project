"""Smart TV simulation. Run with: python tv_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int
from appliance_ui import no_params


class SmartTV(DeviceApp):
    DEVICE_ID = "TV"
    TITLE = "Smart TV"
    # channel number: (name, screen color)
    CHANNELS = {1: ("NEWS", "#1d4ed8"), 2: ("SPORT", "#15803d"), 3: ("MOVIES", "#7e22ce"),
                4: ("KIDS", "#ea580c"), 5: ("MUSIC", "#be185d"), 6: ("NATURE", "#0f766e"),
                7: ("SCIENCE", "#0369a1"), 8: ("COOKING", "#b45309"), 9: ("TRAVEL", "#4d7c0f")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.power = "OFF"
        self.channel = 1
        self.volume = 20
        self.input = "TV"

    def state(self):
        return dict(power=self.power, channel=self.channel,
                    volume=self.volume, input=self.input)

    def handle(self, cmd, params):
        if cmd in ("ON", "OFF", "STATUS"):
            no_params(params)
            if cmd != "STATUS":
                self.power = cmd
        elif cmd == "SET_CHANNEL":
            self.channel = need_int(params, 1, 9, "channel")
            self.power, self.input = "ON", "TV"     # choosing a channel switches the TV on
        elif cmd == "SET_VOLUME":
            self.volume = need_int(params, 0, 100, "volume")
        elif cmd == "SET_INPUT":
            self.input = need_choice(params, ("TV", "CAMERA"), "input")
            self.power = "ON"                       # the doorbell rule uses this
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"TV has no command {cmd}")

    # ---- buttons of the window ----
    def _zap(self, step):
        self.local_action("SET_CHANNEL", (self.channel - 1 + step) % 9 + 1)

    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.people_view import Crowd
        s = self.stage = Stage(frame, "tv")
        s.pack()
        self.picture = s.sprite("screen_1", 82, 18, "nw", state="hidden")
        self.number = s.words(346, 34, "", T.display(24), "#ffffff", "e")
        self.off_text = s.words(220, 99, "STANDBY", T.display(16), T.OFF)
        self.led = s.create_oval(T.px(217), T.px(184), T.px(223), T.px(190), outline="")
        self.sofa = s.sprite("sofa_back", 220, 262, "s")
        self.guests = Crowd(s, "people_big", below=self.sofa)
        self.chip = s.chip(220, 235, "n")

        row = W.line(frame, "Channel")
        self.power_btn = W.Button(row, "", lambda: self.local_action("OFF" if self.power == "ON" else "ON"),
                                  icon="power", width=64)
        self.power_btn.pack(side="right", padx=(8, 0))
        W.Button(row, "CH -", lambda: self._zap(-1), width=52).pack(side="left")
        W.Button(row, "CH +", lambda: self._zap(1), width=52).pack(side="left", padx=6)
        self.input_row = W.Choice(row, ("TV", "CAMERA"), lambda v: self.local_action("SET_INPUT", v), height=30)
        self.input_row.pack(side="left", fill="x", expand=True)
        row = W.line(frame, "")
        self.channel_row = W.Choice(row, tuple(self.CHANNELS), lambda n: self.local_action("SET_CHANNEL", n))
        self.channel_row.pack(fill="x")
        row = W.line(frame, "Volume")
        self.volume_bar = W.Slider(row, 0, 100, lambda v: self.local_action("SET_VOLUME", v), "%", T.VIOLET)
        self.volume_bar.pack(fill="x")

    def draw_people(self, looks):
        """The living room seen from behind the sofa: who sits there watches TV."""
        from smart_ui import theme as T
        from smart_ui.people import room_of
        from smart_ui.people_view import NIGHT, lamp_light, pose_front
        glow = lamp_light(0.6, self.CHANNELS[self.channel][1]) if self.power == "ON" else NIGHT
        here = {n: k for n, k in looks.items() if room_of(k.x, k.y) == "LIVING"}
        for name, look in here.items():
            seated = look.y < 125 and look.action in ("sit", "read")
            if seated:
                x, y = 220 + (look.x - 450) * 2.1, 304
            else:                                       # the others stay beside the TV, not in front of it
                corners = ((264, -30), (430, 52), (470, 388), (634, 470))
                x, y = next(x1 + (look.x - a) / (b - a) * (x2 - x1) for (a, x1), (b, x2) in zip(corners, corners[1:])
                            if look.x <= b), 256
            self.guests.show(name, pose_front(name, look, seated), T.px(x), T.px(y), glow)
        self.guests.keep(here)

    def refresh_ui(self):
        from smart_ui import theme as T
        s, on, camera = self.stage, self.power == "ON", self.input == "CAMERA"
        name, color = self.CHANNELS[self.channel]
        s.scene.fade("glow", 0.9 if on else 0, "#9fc4dd" if camera else T.blend(color, "#ffffff", 0.25))
        s.change(self.picture, "screen_camera" if camera else f"screen_{self.channel}")
        s.itemconfigure(self.picture, state="normal" if on else "hidden")
        s.itemconfigure(self.off_text, state="hidden" if on else "normal")
        s.itemconfigure(self.led, fill=T.CYAN if on else T.RED)
        s.write(self.number, "" if not on or camera else str(self.channel))
        s.show_chip(self.chip, "OFF" if not on else "FRONT DOOR CAMERA" if camera else f"CHANNEL {self.channel}, {name}",
                    T.CYAN if on else T.FAINT)
        self.power_btn.config_state(selected=on, text=self.power)
        self.input_row.show(self.input)
        self.channel_row.show(self.channel)
        self.volume_bar.show(self.volume, T.VIOLET if on else T.FAINT)
        self.win.clock.play("glow", lambda dt: s.scene.step())


if __name__ == "__main__":
    run_device(SmartTV)
