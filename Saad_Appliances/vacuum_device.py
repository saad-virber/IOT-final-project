"""Robot vacuum simulation. Run with: python vacuum_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice
from appliance_ui import canvas_for, caption, no_params


class RobotVacuum(DeviceApp):
    DEVICE_ID = "VACUUM"
    TITLE = "Robot Vacuum"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.status = "DOCKED"
        self.battery = 100
        self.progress = 0
        self.mode = "NORMAL"
        self.position = 0
        self.dock_seconds = 0
        self.dock_reason = ""

    def state(self):
        return dict(status=self.status, battery=self.battery,
                    progress=self.progress, mode=self.mode)

    def handle(self, cmd, params):
        if cmd == "SET_MODE":
            self.mode = need_choice(params, ("QUIET", "NORMAL", "TURBO"), "mode")
            return
        if cmd not in ("START", "PAUSE", "STOP", "DOCK", "STATUS"):
            raise DeviceError("E_UNKNOWN_CMD", f"VACUUM has no command {cmd}")
        no_params(params)
        if cmd == "START":
            if self.status == "CLEANING":
                return
            if self.battery < 15:      # START is allowed on the way to the dock
                raise DeviceError("E_STATE", "battery too low, vacuum needs to charge")
            if self.status != "PAUSED":
                self.progress = 0
                self.position = 0
            self.status = "CLEANING"
        elif cmd == "PAUSE":
            if self.status != "CLEANING":
                raise DeviceError("E_STATE", "vacuum is not cleaning")
            self.status = "PAUSED"
        elif cmd == "STOP":
            self.status = "IDLE"
        elif cmd == "DOCK":
            if self.status != "DOCKED":
                self._dock("manual")

    def _dock(self, reason):
        self.status = "DOCKING"
        self.dock_seconds = 6
        self.dock_reason = reason

    def tick(self):
        if self.status == "CLEANING":
            speed = {"QUIET": 1, "NORMAL": 2, "TURBO": 4}[self.mode]
            self.position += speed * 2       # same pace as progress: 100 % = whole room
            self.progress = min(100, self.progress + speed * 2)
            self.battery = max(0, self.battery - speed)
            if self.progress >= 100:
                self.emit("DONE", "progress=100")
                self._dock("done")
            elif self.battery < 15:
                self.emit("BATTERY_LOW", f"battery={self.battery}")
                self._dock("low")
        elif self.status == "DOCKING":
            self.dock_seconds -= 1
            if self.dock_seconds <= 0:
                self.status = "DOCKED"
                self.position = 0
                self.emit("DOCKED")
        elif self.status == "DOCKED":
            self.battery = min(100, self.battery + 2)

    def build_ui(self, frame):
        self.canvas = canvas_for(frame)
        import tkinter as tk
        row = tk.Frame(frame)
        row.pack()
        for cmd in ("START", "PAUSE", "STOP", "DOCK"):
            tk.Button(row, text=cmd, command=lambda c=cmd: self.local_action(c)).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(18, 12, 362, 163, fill="#344256", outline="#94a3b8")
        for i in range(8):
            x = 45 + i * 40
            c.create_line(x, 12, x, 163, fill="#415168")
        c.create_rectangle(22, 18, 52, 40, fill="#f59e0b", outline="")
        c.create_text(37, 29, text="D", fill="#172333")
        if self.status != "DOCKED" and self.position > 0:
            # lighter trail over the part already cleaned
            trail = [self._position(n) for n in range(self.position + 1)]
            c.create_line(*[v for point in trail for v in point], fill="#64809c", width=20,
                          capstyle="round", joinstyle="round")
        x, y = (37, 29) if self.status == "DOCKED" else self._position(self.position)
        if self.status == "DOCKING":
            # drive back to the dock in 6 steps
            done = (6 - self.dock_seconds) / 6
            x, y = x + (37 - x) * done, y + (29 - y) * done
        c.create_oval(x-12, y-12, x+12, y+12, fill="#38bdf8", outline="#e2e8f0", width=2)
        caption(c, f"{self.status}  |  {self.mode}", 178)
        low = self.battery < 15
        self._bar(202, f"Battery {self.battery}%", self.battery, "#ef4444" if low else "#22c55e")
        self._bar(224, f"Cleaned {self.progress}%", self.progress, "#38bdf8")

    def _bar(self, y, text, percent, color):
        """A label and a horizontal bar filled to percent (0-100)."""
        c = self.canvas
        c.create_text(30, y, text=text, anchor="w", fill="#e2e8f0", font=("Segoe UI", 10, "bold"))
        c.create_rectangle(140, y-6, 350, y+6, fill="#334155", outline="")
        c.create_rectangle(140, y-6, 140 + 210 * percent / 100, y+6, fill=color, outline="")

    def _position(self, n):
        # Zig-zag route across five rows in the room (cells 0 to 99).
        n = min(n, 99)
        row, col = divmod(n, 20)
        return 35 + (col if row % 2 == 0 else 19-col) * 16, 43 + row * 24


if __name__ == "__main__":
    run_device(RobotVacuum)
