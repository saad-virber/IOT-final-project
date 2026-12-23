"""Smart TV simulation. Run with: python tv_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int
from appliance_ui import canvas_for, caption, no_params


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

    def _louder(self, step):
        self.local_action("SET_VOLUME", max(0, min(100, self.volume + step)))

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = canvas_for(frame)
        row = tk.Frame(frame)
        row.pack()
        for text, action in (
                ("ON", lambda: self.local_action("ON")),
                ("OFF", lambda: self.local_action("OFF")),
                ("CH -", lambda: self._zap(-1)),
                ("CH +", lambda: self._zap(1)),
                ("VOL -", lambda: self._louder(-5)),
                ("VOL +", lambda: self._louder(5)),
                ("TV", lambda: self.local_action("SET_INPUT", "TV")),
                ("CAMERA", lambda: self.local_action("SET_INPUT", "CAMERA"))):
            tk.Button(row, text=text, command=action).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(50, 12, 330, 168, fill="#0f172a", outline="#64748b", width=5)
        c.create_rectangle(150, 172, 230, 180, fill="#64748b", outline="")
        if self.power == "OFF":
            c.create_text(190, 90, text="OFF", fill="#334155", font=("Segoe UI", 20, "bold"))
        elif self.input == "CAMERA":
            self._draw_camera(c)
        else:
            name, color = self.CHANNELS[self.channel]
            c.create_rectangle(56, 18, 324, 162, fill=color, outline="")
            c.create_text(190, 82, text=name, fill="white", font=("Segoe UI", 26, "bold"))
            c.create_text(310, 34, text=str(self.channel), fill="white",
                          font=("Segoe UI", 16, "bold"))
        caption(c, f"{self.power}  |  Channel {self.channel}  |  {self.input}", 197)
        c.create_text(62, 222, text=f"Volume {self.volume}", fill="#e2e8f0")
        c.create_rectangle(110, 216, 330, 228, fill="#334155", outline="")
        c.create_rectangle(110, 216, 110 + 2.2 * self.volume, 228, fill="#ba68c8", outline="")

    @staticmethod
    def _draw_camera(c):
        """The picture of the doorbell camera: a visitor at the front door."""
        c.create_rectangle(56, 18, 324, 162, fill="#475569", outline="")
        c.create_rectangle(56, 135, 324, 162, fill="#334155", outline="")
        c.create_oval(170, 50, 210, 90, fill="#fcd9b6", outline="")
        c.create_arc(145, 92, 235, 210, start=0, extent=180, fill="#38bdf8", outline="")
        c.create_rectangle(56, 150, 324, 162, fill="#334155", outline="")
        c.create_oval(66, 28, 76, 38, fill="#ef4444", outline="")
        c.create_text(84, 33, text="FRONT DOOR", fill="white", anchor="w",
                      font=("Segoe UI", 9, "bold"))


if __name__ == "__main__":
    run_device(SmartTV)
