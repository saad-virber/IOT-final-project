"""Air purifier simulation. Run: python purifier_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice


class AirPurifier(DeviceApp):
    DEVICE_ID = "PURIFIER"
    TITLE = "Smart Air Purifier"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.power = "OFF"
        self.speed = "AUTO"
        self.pm25 = 24
        self.seconds = 0
        self.angle = 0.0        # only for the drawing

    @property
    def level(self):
        if self.power == "OFF":
            return 0
        if self.speed != "AUTO":
            return int(self.speed)
        return 1 if self.pm25 < 35 else 2 if self.pm25 < 75 else 3

    def state(self):
        return dict(power=self.power, speed=self.speed, level=self.level, pm25=self.pm25)

    def handle(self, cmd, params):
        if cmd in ("ON", "OFF", "STATUS"):
            if params.strip():
                raise DeviceError("E_BAD_PARAM", "command takes no parameters")
            if cmd != "STATUS":
                self.power = cmd
        elif cmd == "SET_SPEED":
            self.speed = need_choice(params, ("1", "2", "3", "AUTO"), "speed")
            self.power = "ON"      # choosing a speed also switches the purifier on
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"PURIFIER has no command {cmd}")

    def tick(self):
        self.seconds += 1
        # A running fan gradually clears the simulated air.
        if self.level:
            self.pm25 = max(10, self.pm25 - self.level)
        elif self.seconds % 10 == 0:
            self.pm25 = min(180, self.pm25 + 1)
        if self.seconds % 5 == 0:
            self.emit("AQI", str(self.pm25))

    def _smoke(self):
        self.pm25 = 180
        self.emit("AQI", str(self.pm25))
        self._flush()

    # ------------------------------------------------------------ window --
    def build_ui(self, frame):
        import random
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.images import Reveal
        s = self.stage = Stage(frame, "purifier")
        s.pack()
        self.fan = s.sprite("fan_0", 122, 98)
        s.sprite("grille", 122, 98)
        self.gauge = Reveal(s, "gauge", T.px(326), T.px(98))
        self.pm_text = s.words(326, 90, "", T.display(46))
        s.words(326, 122, "PM2.5", T.display(12), T.FAINT)
        self.air_word = s.words(326, 154, "", T.display(17))
        s.words(262, 160, "0", T.text(10), T.FAINT)
        s.words(392, 160, "180", T.text(10), T.FAINT)
        self.chip = s.chip(326, 184, "n")
        s.words(252, 232, "FAN LEVEL", T.display(11), T.FAINT, "w")
        self.level_bars = [s.create_rectangle(T.px(330 + i * 22), T.px(238 - 6 * i - 6), T.px(346 + i * 22), T.px(238),
                                              fill=T.LINE, outline="") for i in range(3)]
        # dust in the air: more dots = worse PM2.5
        self.dust = [[s.sprite("dot_dust", 0, 0, state="hidden"), random.uniform(16, 424), random.uniform(16, 210),
                      random.uniform(-9, 9), random.uniform(-6, 6)] for _ in range(30)]
        for dot in self.dust:
            s.tag_lower(dot[0], self.gauge.item)                # behind the numbers

        row = W.line(frame, "Speed")
        self.power_btn = W.Button(row, "", lambda: self.local_action("OFF" if self.power == "ON" else "ON"),
                                  icon="power", width=64)
        self.power_btn.pack(side="right", padx=(8, 0))
        self.speed_row = W.Choice(row, ("1", "2", "3", "AUTO"), lambda v: self.local_action("SET_SPEED", v), height=30)
        self.speed_row.pack(side="left", fill="x", expand=True)
        row = W.line(frame, "Demo")
        W.Button(row, "Smoke!", self._smoke, kind="danger").pack(side="left")
        W.label(row, "fills the room with smoke: PM2.5 jumps to 180", 11, T.FAINT).pack(side="left", padx=10)

    def refresh_ui(self):
        from smart_ui import theme as T
        s, on = self.stage, self.power == "ON"
        color = T.air_color(self.pm25)
        s.scene.fade("ring", 1.0 if on else 0.0, color)
        self.gauge.show(self.pm25 / 180, lambda share: T.air_color(share * 180), T.LINE)
        s.write(self.pm_text, str(self.pm25), color)
        s.write(self.air_word, f"{T.air_word(self.pm25)} AIR", color)
        s.show_chip(self.chip, f"ON, SPEED {self.speed}" if on else "OFF", T.CYAN if on else T.FAINT)
        for i, bar in enumerate(self.level_bars):
            s.itemconfigure(bar, fill=T.CYAN if i < self.level else T.LINE)
        self.power_btn.config_state(selected=on, text=self.power)
        self.speed_row.show(self.speed)
        self.win.clock.play("fan", self._animate)

    def _animate(self, dt):
        """The fan turns with its real level and pulls the dust in."""
        import math
        from smart_ui.motion import FAN
        s = self.stage
        changing = s.scene.step()
        self.angle += dt * self.level * FAN                    # turns per second
        s.change(self.fan, f"fan_{int(self.angle * 42) % 6}")
        visible = round(max(0, self.pm25 - 10) / 170 * len(self.dust))
        for i, dot in enumerate(self.dust):
            item, x, y, vx, vy = dot
            pull = self.level * 14 / max(20, math.dist((x, y), (122, 98)))
            x += dt * (vx + (122 - x) * pull)
            y += dt * (vy + (98 - y) * pull)
            if math.dist((x, y), (122, 98)) < 48 or not 8 < x < 432 or not 8 < y < 222:
                x, y = (424, 30 + (i * 53) % 180) if self.level else (16 + (i * 97) % 408, 16 + (i * 53) % 190)
            dot[1], dot[2] = x, y
            s.place_at(item, x, y)
            s.itemconfigure(item, state="normal" if i < visible else "hidden")
        return self.level > 0 or visible > 0 or changing


if __name__ == "__main__":
    run_device(AirPurifier)
