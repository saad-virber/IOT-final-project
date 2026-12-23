"""Four-room lighting simulation. Run: python light_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice, need_int, split_params


class SmartLighting(DeviceApp):
    DEVICE_ID = "LIGHT"
    TITLE = "Smart Lighting"
    ROOMS = ("LIVING", "KITCHEN", "BEDROOM", "HALL")
    COLORS = {"WARM": "#ffc878", "COOL": "#c9e8ff",
              "RED": "#ff5050", "BLUE": "#508cff"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rooms = {room: {"on": False, "brightness": 100, "color": "WARM"}
                      for room in self.ROOMS}

    def state(self):
        result = {}
        for room, values in self.rooms.items():
            key = room.lower()
            result[key] = "ON" if values["on"] else "OFF"
            result[key + "_brightness"] = values["brightness"]
            result[key + "_color"] = values["color"]
        return result

    def handle(self, cmd, params):
        parts = split_params(params)
        if cmd in ("ON_ALL", "OFF_ALL", "STATUS"):
            if parts:
                raise DeviceError("E_BAD_PARAM", "command takes no parameters")
            if cmd != "STATUS":
                for room in self.rooms.values():
                    room["on"] = cmd == "ON_ALL"
            return
        if cmd not in ("ON", "OFF", "SET_BRIGHTNESS", "SET_COLOR"):
            raise DeviceError("E_UNKNOWN_CMD", f"LIGHT has no command {cmd}")
        expected = 1 if cmd in ("ON", "OFF") else 2
        if len(parts) != expected:
            raise DeviceError("E_BAD_PARAM", f"{cmd} takes {expected} parameter(s)")
        room = need_choice(parts[0], self.ROOMS, "room")
        values = self.rooms[room]
        if cmd in ("ON", "OFF"):
            values["on"] = cmd == "ON"
        elif cmd == "SET_BRIGHTNESS":
            values["brightness"] = need_int(parts[1], 0, 100, "brightness")
            values["on"] = values["brightness"] > 0      # 1-100 switches on, 0 switches off
        else:
            values["color"] = need_choice(parts[1], tuple(self.COLORS), "color")

    def build_ui(self, frame):
        import tkinter as tk
        self.canvas = tk.Canvas(frame, width=420, height=260, bg="#172333",
                                highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        buttons = tk.Frame(frame)
        buttons.pack()
        for room in self.ROOMS:
            tk.Button(buttons, text=room.title() + " on/off",
                      command=lambda r=room: self.local_action(
                          "OFF" if self.rooms[r]["on"] else "ON", r)
                      ).pack(side="left", padx=2)

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        for i, room in enumerate(self.ROOMS):
            x, y = 10 + (i % 2) * 205, 10 + (i // 2) * 125
            v = self.rooms[room]
            color = "#394452"
            if v["on"]:
                base = self.COLORS[v["color"]]
                scale = 0.25 + 0.75 * v["brightness"] / 100
                rgb = [int(int(base[j:j+2], 16) * scale) for j in (1, 3, 5)]
                color = "#%02x%02x%02x" % tuple(rgb)
            c.create_rectangle(x, y, x+195, y+115, fill="#26364a", outline="#52657a")
            c.create_text(x+97, y+15, text=room.title(), fill="#e2e8f0",
                          font=("Segoe UI", 11, "bold"))
            c.create_oval(x+74, y+30, x+120, y+76, fill=color, outline="#94a3b8", width=2)
            c.create_rectangle(x+86, y+76, x+108, y+84, fill="#94a3b8", outline="")
            label = f'{v["brightness"]}% · {v["color"]}' if v["on"] else "OFF"
            c.create_text(x+97, y+99, text=label, fill="#e2e8f0")


if __name__ == "__main__":
    run_device(SmartLighting)
