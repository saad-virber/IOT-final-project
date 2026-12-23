"""Garden sprinkler simulation. Run with: python sprinkler_device.py"""
import math

from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int
from appliance_ui import canvas_for, caption, no_params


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

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = canvas_for(frame)
        row = tk.Frame(frame)
        row.pack()
        for minutes in (1, 2, 5):
            tk.Button(row, text=f"Water {minutes} min", command=lambda m=minutes:
                      self.local_action("START", m)).pack(side="left")
        tk.Button(row, text="STOP", command=lambda: self.local_action("STOP")).pack(side="left")
        self.canvas.after(80, self._animate)

    def _animate(self):
        if self.remaining > 0:
            self.angle += 0.12
            self.refresh_ui()
        self.canvas.after(80, self._animate)

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, 150, 380, 185, fill="#2e7d32", outline="")
        for x in range(8, 380, 16):                     # grass
            c.create_line(x, 152, x + 3, 143, fill="#66bb6a", width=2)
        for x, color in ((45, "#f472b6"), (90, "#facc15"), (290, "#f87171"), (335, "#c084fc")):
            c.create_line(x, 150, x, 128, fill="#66bb6a", width=3)
            c.create_oval(x - 7, 115, x + 7, 129, fill=color, outline="")
        if self.remaining > 0:                          # the head turns, drops fly
            reach = 150 * math.cos(self.angle)
            for jet in (reach, -reach):
                for i in range(1, 13):
                    t = i / 12
                    x, y = 190 + jet * t, 118 - 320 * t * (1 - t) + 30 * t
                    c.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#7dd3fc", outline="")
        c.create_rectangle(185, 122, 195, 160, fill="#94a3b8", outline="")
        c.create_rectangle(175, 114, 205, 124, fill="#4db6ac", outline="")
        status = "WATERING" if self.remaining > 0 else "IDLE"
        caption(c, f"{status}  |  {self.remaining} s left", 203)
        caption(c, f"Water used: {self.water:.0f} L", 226, size=10)


if __name__ == "__main__":
    run_device(GardenSprinkler)
