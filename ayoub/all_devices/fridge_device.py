"""Smart fridge simulation. Run with: python fridge_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int
from appliance_ui import canvas_for, caption, no_params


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
        import tkinter as tk
        self.canvas = canvas_for(frame)
        row = tk.Frame(frame)
        row.pack()
        tk.Button(row, text="Open / close door", command=lambda: self.local_action(
            "CLOSE_DOOR" if self.door == "OPEN" else "OPEN_DOOR")).pack(side="left")
        tk.Button(row, text="Temp -", command=lambda: self.local_action(
            "SET_TEMP", max(1, self.temp - 1))).pack(side="left")
        tk.Button(row, text="Temp +", command=lambda: self.local_action(
            "SET_TEMP", min(8, self.temp + 1))).pack(side="left")
        for mode in self.MODES:
            tk.Button(row, text=mode, command=lambda m=mode:
                      self.local_action("SET_MODE", m)).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(130, 10, 250, 175, fill="#cbd5e1", outline="#64748b", width=3)
        if self.door == "OPEN":
            c.create_rectangle(138, 18, 242, 167, fill="#fef9c3", outline="")
            for y in (65, 115):
                c.create_line(138, y, 242, y, fill="#94a3b8", width=3)
            c.create_oval(150, 45, 168, 63, fill="#ef4444", outline="")        # apple
            c.create_rectangle(190, 33, 205, 63, fill="white", outline="#94a3b8")   # milk
            c.create_rectangle(150, 95, 190, 113, fill="#fbbf24", outline="")  # cheese
            c.create_oval(165, 140, 200, 165, fill="#22c55e", outline="")      # salad
            c.create_polygon(250, 10, 310, 28, 310, 193, 250, 175,             # the door
                             fill="#94a3b8", outline="#64748b", width=3)
        else:
            c.create_line(130, 65, 250, 65, fill="#64748b", width=3)
            c.create_line(142, 30, 142, 55, fill="#475569", width=5)
            c.create_line(142, 80, 142, 125, fill="#475569", width=5)
            c.create_rectangle(170, 85, 236, 113, fill="#0f172a", outline="")
            c.create_text(203, 99, text=f"{self.inside:.1f}°C", fill="#4dd0e1",
                          font=("Segoe UI", 12, "bold"))
        caption(c, f"Inside {self.inside:.1f}°C  |  Set {self.temp}°C  |  {self.mode}", 205)
        if self.door == "OPEN" and self.open_for >= self.ALARM_AFTER:
            caption(c, "ALARM: close the door!", 226, "#ef4444")
        else:
            caption(c, f"Door {self.door}", 226, size=10)


if __name__ == "__main__":
    run_device(SmartFridge)
