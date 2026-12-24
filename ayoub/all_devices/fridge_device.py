"""Smart fridge simulation. Run with: python fridge_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int
from appliance_ui import no_params


class SmartFridge(DeviceApp):
    DEVICE_ID = "FRIDGE"
    TITLE = "Smart Fridge"
    MODES = ("NORMAL", "ECO", "FAST_COOL")
    ALARM_AFTER = 10        # seconds with the door open before the alarm
    ROOM_TEMP = 20.0        # an open fridge never gets warmer than the kitchen

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.temp = 4               # wanted temperature
        self.inside = 4.0           # real temperature
        self.mode = "NORMAL"
        self.door = "CLOSED"
        self.open_for = 0           # seconds since the door was opened

    def state(self):
        return dict(temp=self.temp, inside=f"{self.inside:.1f}",
                    mode=self.mode, door=self.door)

    def handle(self, cmd, params):
        if cmd == "SET_TEMP":
            self.temp = need_int(params, 1, 8, "temp")
        elif cmd == "SET_MODE":
            self.mode = need_choice(params, self.MODES, "mode")
        elif cmd in ("OPEN_DOOR", "CLOSE_DOOR", "STATUS"):
            no_params(params)
            if cmd == "OPEN_DOOR" and self.door == "CLOSED":
                self.door, self.open_for = "OPEN", 0
            elif cmd == "CLOSE_DOOR":
                self.door, self.open_for = "CLOSED", 0
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"FRIDGE has no command {cmd}")

    @property
    def target(self):
        """FAST_COOL aims 2 degrees lower than the wanted temperature."""
        return self.temp - 2 if self.mode == "FAST_COOL" else self.temp

    def tick(self):
        if self.door == "OPEN":
            self.open_for += 1
            self.inside = min(self.ROOM_TEMP, self.inside + 0.3)
            if self.open_for == self.ALARM_AFTER:       # once per opening
                self.emit("DOOR_ALARM", f"open_for={self.open_for}")
        else:
            speed = {"NORMAL": 0.2, "ECO": 0.1, "FAST_COOL": 0.4}[self.mode]
            self.inside += max(-speed, min(speed, self.target - self.inside))

    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        s = self.stage = Stage(frame, "fridge")
        s.pack()
        self.leaf = s.sprite("fridgedoor_0", 0, 0, "nw")
        self.opened = 0.0                                       # drawing: 0 closed ... 5 open
        self.door_text = s.words(116, 66, "", T.display(24), T.CYAN)
        self.chip = s.chip(262, 18)
        self.inside_text = s.reading(262, 54, "Inside", 44)
        self.set_text = s.reading(262, 130, "Wanted", 24)
        self.mode_text = s.reading(340, 130, "Mode", 18)
        self.alarm_chip = s.chip(262, 188)

        row = W.line(frame, "Wanted")
        self.slider = W.Slider(row, 1, 8, lambda v: self.local_action("SET_TEMP", v), "°C")
        self.slider.pack(side="left", fill="x", expand=True)
        self.door_btn = W.Button(row, "", lambda: self.local_action(
            "CLOSE_DOOR" if self.door == "OPEN" else "OPEN_DOOR"), kind="primary", width=110)
        self.door_btn.pack(side="right", padx=(8, 0))
        row = W.line(frame, "Mode")
        self.mode_row = W.Choice(row, self.MODES, lambda m: self.local_action("SET_MODE", m),
                                 labels={"FAST_COOL": "FAST COOL"})
        self.mode_row.pack(fill="x")

    def refresh_ui(self):
        from smart_ui import theme as T
        s, is_open = self.stage, self.door == "OPEN"
        alarm = is_open and self.open_for >= self.ALARM_AFTER
        warm = self.inside > 8
        s.scene.fade("inside", 1.0 if is_open else 0, "#fff6e2")
        s.show_chip(self.chip, f"DOOR {self.door}", T.AMBER if is_open else T.CYAN)
        s.write(self.inside_text, f"{self.inside:.1f}°C", T.AMBER if warm else T.TEXT)
        s.write(self.set_text, f"{self.temp}°C")
        s.write(self.mode_text, self.mode.replace("_", " "))
        s.show_chip(self.alarm_chip, "ALARM: CLOSE THE DOOR" if alarm else f"OPEN FOR {self.open_for} s" if is_open else "",
                    T.RED if alarm else T.AMBER)
        self.door_btn.config_state(text="CLOSE DOOR" if is_open else "OPEN DOOR")
        self.slider.show(self.temp)
        self.mode_row.show(self.mode)
        self.win.clock.play("door", self._animate)

    def _animate(self, dt):
        """The door turns to where the real door is."""
        from smart_ui.animate import approach
        s, goal = self.stage, 5 if self.door == "OPEN" else 0
        self.opened = approach(self.opened, goal, 11 * dt)
        s.change(self.leaf, f"fridgedoor_{round(self.opened)}")
        s.write(self.door_text, f"{self.inside:.1f}°" if self.opened == 0 else "")
        return s.scene.step() or self.opened != goal


if __name__ == "__main__":
    run_device(SmartFridge)
