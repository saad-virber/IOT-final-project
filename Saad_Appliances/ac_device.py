"""Air conditioner simulation. Run with: python ac_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int, need_choice
from appliance_ui import no_params


class AirConditioner(DeviceApp):
    DEVICE_ID = "AC"
    TITLE = "Smart Air Conditioner"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.power = "OFF"
        self.temp = 24
        self.room = 27.0
        self.mode = "AUTO"
        self.fan = "MID"
        self.seconds = 0

    def state(self):
        return dict(power=self.power, temp=self.temp, room=round(self.room, 1),
                    mode=self.mode, fan=self.fan)

    def handle(self, cmd, params):
        if cmd in ("ON", "OFF", "STATUS"):
            no_params(params)
            if cmd != "STATUS":
                self.power = cmd
        elif cmd == "SET_TEMP":
            self.temp = need_int(params, 16, 30, "temp")
            self.power = "ON"
        elif cmd == "SET_MODE":
            self.mode = need_choice(params, ("COOL", "HEAT", "FAN", "AUTO"), "mode")
        elif cmd == "SET_FAN":
            self.fan = need_choice(params, ("LOW", "MID", "HIGH"), "fan")
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"AC has no command {cmd}")

    def tick(self):
        self.seconds += 1
        if self.power == "ON" and self.mode != "FAN":
            target = self.temp
            if self.mode == "COOL":
                target = min(self.room, self.temp)
            elif self.mode == "HEAT":
                target = max(self.room, self.temp)
            step = {"LOW": 0.1, "MID": 0.2, "HIGH": 0.3}[self.fan]
            self.room = round(self.room + max(-step, min(step, target - self.room)), 1)
        if self.seconds % 5 == 0:
            self.emit("TEMP", f"{self.room:.1f}")

    # ------------------------------------------------------------ window --
    # smart_ui is imported here, not at the top: --headless works without Tk
    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        s = self.stage = Stage(frame, "ac")
        s.pack()
        self.air = [s.sprite("dot_cyan", 0, 0, state="hidden") for _ in range(24)]
        self.air_time = 0.0
        self.panel_text = s.words(322, 47, "", T.display(17), T.CYAN)
        self.chip = s.chip(220, 224, "n")
        self.target_text = s.words(220, 164, "", T.display(66), T.TEXT)
        self.room_text = s.reading(26, 128, "Room now", 26)
        self.mode_text = s.reading(414, 128, "Mode", 22, anchor="e")
        self.fan_text = s.reading(414, 184, "Fan", 22, anchor="e")
        self.gap_text = s.reading(26, 184, "To target", 22)

        row = W.line(frame, "Target")
        self.power_btn = W.Button(row, "", lambda: self.local_action(
            "OFF" if self.power == "ON" else "ON"), icon="power", width=64)
        self.power_btn.pack(side="right", padx=(8, 0))
        self.slider = W.Slider(row, 16, 30, lambda v: self.local_action("SET_TEMP", v), "°C")
        self.slider.pack(side="left", fill="x", expand=True)
        row = W.line(frame, "Mode")
        self.mode_row = W.Choice(row, ("COOL", "HEAT", "FAN", "AUTO"), lambda m: self.local_action("SET_MODE", m))
        self.mode_row.pack(fill="x")
        row = W.line(frame, "Fan")
        self.fan_row = W.Choice(row, ("LOW", "MID", "HIGH"), lambda f: self.local_action("SET_FAN", f))
        self.fan_row.pack(fill="x")

    def doing(self):
        """(word, warm) - what the machine does now, for the drawing."""
        if self.power == "OFF":
            return "OFF", False
        if self.mode == "FAN":
            return "FAN ONLY", False
        if self.mode != "COOL" and self.room < self.temp:
            return "HEATING", True
        if self.mode != "HEAT" and self.room > self.temp:
            return "COOLING", False
        return "AT TARGET", self.mode == "HEAT"

    def refresh_ui(self):
        from smart_ui import theme as T
        s, on = self.stage, self.power == "ON"
        word, warm = self.doing()
        color = T.AMBER if warm else T.CYAN
        s.scene.fade("air", 1.0 if on else 0, color)
        s.show_chip(self.chip, word, color if on else T.FAINT)
        s.write(self.target_text, f"{self.temp}°", T.TEXT if on else T.OFF)
        s.write(self.panel_text, f"{self.temp}°C" if on else "OFF", color if on else T.OFF)
        s.write(self.room_text, f"{self.room:.1f}°C")
        s.write(self.gap_text, f"{self.temp - self.room:+.1f}°")
        s.write(self.mode_text, self.mode, color if on else T.MUTED)
        s.write(self.fan_text, self.fan, T.TEXT if on else T.MUTED)
        for dot in self.air:
            s.change(dot, "dot_amber" if warm else "dot_cyan")
        self.power_btn.config_state(selected=on, text=self.power)
        self.slider.show(self.temp, color if on else T.FAINT)
        self.mode_row.show(self.mode)
        self.fan_row.show(self.fan)
        self.win.clock.play("air", self._animate)

    def _animate(self, dt):
        """Air leaves the slot and spreads. Faster fan = faster air."""
        from smart_ui.motion import AIR
        s, on = self.stage, self.power == "ON"
        changing = s.scene.step()
        self.air_time += dt * AIR[self.fan]
        for i, dot in enumerate(self.air):
            t = (self.air_time + i * 0.377) % 1.0
            lane = (i * i * 0.618) % 1.0 - 0.5                      # -0.5 left ... 0.5 right
            s.place_at(dot, 220 + lane * (210 + 30 * t), 94 + 150 * t)
            s.itemconfigure(dot, state="normal" if on else "hidden")
        return on or changing                                   # False = animation stops


if __name__ == "__main__":
    run_device(AirConditioner)
