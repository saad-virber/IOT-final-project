"""Garden sprinkler simulation. Run with: python sprinkler_device.py"""
import math

from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int
from appliance_ui import no_params


class GardenSprinkler(DeviceApp):
    DEVICE_ID = "SPRINKLER"
    TITLE = "Garden Sprinkler"
    SECONDS_PER_MINUTE = 10     # demo speed: one watering minute lasts 10 s
    LITERS_PER_SECOND = 1.5

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.remaining = 0          # seconds left
        self.water = 0.0            # total liters used
        self.angle = 0.0            # only for the drawing

    def state(self):
        return dict(status="WATERING" if self.remaining > 0 else "IDLE",
                    remaining=self.remaining, water_l=f"{self.water:.0f}")

    def handle(self, cmd, params):
        if cmd == "START":
            minutes = need_int(params or "2", 1, 30, "minutes")
            self.remaining = minutes * self.SECONDS_PER_MINUTE
        elif cmd in ("STOP", "STATUS"):
            no_params(params)
            if cmd == "STOP":
                self.remaining = 0
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"SPRINKLER has no command {cmd}")

    def tick(self):
        if self.remaining == 0:
            return
        self.remaining -= 1
        self.water += self.LITERS_PER_SECOND
        if self.remaining == 0:
            self.emit("DONE", f"water_l={self.water:.0f}")

    DROPS = 22              # drops in each of the two jets

    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        s = self.stage = Stage(frame, "sprinkler")
        s.pack()
        self.drops = [s.sprite("drop", 0, 0, state="hidden") for _ in range(2 * self.DROPS)]
        self.flow = 0.0
        self.chip = s.chip(18, 14)
        self.time_text = s.reading(18, 52, "Time left", 34)
        self.water_text = s.reading(422, 22, "Water used", 26, anchor="e")

        row = W.line(frame, "Water")
        for minutes in (1, 2, 5):
            W.Button(row, f"{minutes} MIN", lambda m=minutes: self.local_action("START", m),
                     kind="primary" if minutes == 2 else "normal", width=78).pack(side="left", padx=(0, 6))
        self.stop_btn = W.Button(row, "STOP", lambda: self.local_action("STOP"), kind="danger", width=78)
        self.stop_btn.pack(side="right")
        W.label(frame, f"Demo speed: one watering minute lasts {self.SECONDS_PER_MINUTE} seconds.", 11, T.FAINT).pack(anchor="w", pady=4)

    def refresh_ui(self):
        from smart_ui import theme as T
        s, on = self.stage, self.remaining > 0
        s.show_chip(self.chip, "WATERING" if on else "IDLE", T.CYAN if on else T.FAINT)
        s.write(self.time_text, f"{self.remaining} s", T.TEXT if on else T.OFF)
        s.write(self.water_text, f"{self.water:.0f} L")
        s.scene.fade("wet", 0.75 if on else 0, "#7fd4ff")
        self.stop_btn.config_state(enabled=on)
        self.win.clock.play("water", self._animate)

    def _animate(self, dt):
        """The head turns, so the two jets reach far, then near, then far."""
        from smart_ui.motion import JET_FLOW, JET_TURN
        s, on = self.stage, self.remaining > 0
        changing = s.scene.step(0.15)
        self.angle += JET_TURN * dt
        self.flow = (self.flow + JET_FLOW * dt) % 1
        reach = 175 * math.cos(self.angle)
        for i, drop in enumerate(self.drops):
            t = (i % self.DROPS + self.flow * self.DROPS) / self.DROPS % 1       # 0 = head, 1 = ground
            way = reach if i < self.DROPS else -reach
            s.place_at(drop, 220 + way * t, 187 - 400 * t * (1 - t) + 45 * t)
            s.itemconfigure(drop, state="normal" if on else "hidden")
        return on or changing


if __name__ == "__main__":
    run_device(GardenSprinkler)
