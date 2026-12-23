"""Air purifier simulation. Run: python purifier_device.py"""
import math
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
        self.angle = 0.0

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

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = tk.Canvas(frame, width=400, height=245, bg="#172333",
                                highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        row = tk.Frame(frame)
        row.pack()
        for cmd in ("ON", "OFF"):
            tk.Button(row, text=cmd, command=lambda c=cmd: self.local_action(c)).pack(side="left")
        for speed in ("1", "2", "3", "AUTO"):
            tk.Button(row, text=speed, command=lambda s=speed:
                      self.local_action("SET_SPEED", s)).pack(side="left")
        tk.Button(row, text="Smoke!", command=self._smoke).pack(side="left")
        self.canvas.after(80, self._animate)

    def _animate(self):
        self.angle = (self.angle + self.level * 0.16) % (2 * math.pi)
        self.refresh_ui()
        self.canvas.after(80, self._animate)

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_oval(135, 10, 265, 140, fill="#334155", outline="#94a3b8", width=3)
        for i in range(3):
            a = self.angle + i * 2 * math.pi / 3
            x, y = 200 + 43*math.cos(a), 75 + 43*math.sin(a)
            c.create_line(200, 75, x, y, fill="#7dd3fc", width=13, capstyle="round")
        c.create_oval(190, 65, 210, 85, fill="#cbd5e1", outline="")
        c.create_text(200, 157, text=f"{self.power}  |  {self.speed}  |  Level {self.level}",
                      fill="#e2e8f0", font=("Segoe UI", 12, "bold"))
        color = "#22c55e" if self.pm25 < 35 else "#f59e0b" if self.pm25 < 75 else "#ef4444"
        c.create_text(200, 185, text=f"PM2.5: {self.pm25}", fill=color,
                      font=("Segoe UI", 13, "bold"))
        c.create_rectangle(20, 207, 380, 224, fill="#334155", outline="")
        c.create_rectangle(20, 207, 20 + 360 * min(self.pm25, 180) / 180, 224,
                           fill=color, outline="")


if __name__ == "__main__":
    run_device(AirPurifier)
