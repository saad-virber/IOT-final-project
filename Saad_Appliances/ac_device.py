"""Air conditioner simulation. Run with: python ac_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_int, need_choice
from appliance_ui import canvas_for, caption, no_params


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
            self.emit("TEMP", f"room={self.room:.1f}")

    def build_ui(self, frame):
        self.canvas = canvas_for(frame)
        import tkinter as tk
        row = tk.Frame(frame)
        row.pack()
        for label, cmd in (("On", "ON"), ("Off", "OFF")):
            tk.Button(row, text=label, command=lambda c=cmd: self.local_action(c)).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(55, 32, 325, 105, fill="#cbd5e1", outline="")
        c.create_rectangle(72, 85, 308, 97, fill="#475569", outline="")
        c.create_text(190, 58, text=f"{self.temp}°C  ·  {self.power}", fill="#0f172a",
                      font=("Segoe UI", 15, "bold"))
        if self.power == "ON":
            color = "#fb923c" if self.mode == "HEAT" or (self.mode == "AUTO" and self.room < self.temp) else "#38bdf8"
            for x in range(90, 301, 35):
                y = 110 + (self.seconds * 13 % 16)
                c.create_line(x, y, x - 9, y + 28, fill=color, width=3, arrow="last")
        caption(c, f"Room {self.room:.1f}°C   |   {self.mode}   |   {self.fan}", 207)


if __name__ == "__main__":
    run_device(AirConditioner)
