"""Robot vacuum simulation. Run with: python vacuum_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice
from appliance_ui import no_params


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

    # ------------------------------------------------------------ window --
    # The route on the drawing: from the dock, then six rows across the room.
    ROUTE = [(40, 34)] + [(x, y) for i, y in enumerate((58, 90, 122, 154, 186, 218))
                          for x in ((40, 400) if i % 2 == 0 else (400, 40))]
    DOCK = (40, 34)

    def build_ui(self, frame):
        from smart_ui import widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.images import Reveal
        s = self.stage = Stage(frame, "vacuum")
        s.pack()
        self.trail = Reveal(s, "vac_trail", 0, 0, "nw")
        self.robot = s.sprite("robot_0", *self.DOCK)
        self.spot, self.heading, self.shown = self.DOCK, 90.0, 0.0
        self.chip = s.chip(222, 8, "n")

        row = W.line(frame, "Battery")
        self.battery_text = W.label(row, "", 11, bold=True, width=5, anchor="e")
        self.battery_text.pack(side="right")
        self.battery_bar = W.Bar(row, 8)
        self.battery_bar.pack(side="left", fill="x", expand=True)
        row = W.line(frame, "Cleaned")
        self.clean_text = W.label(row, "", 11, bold=True, width=5, anchor="e")
        self.clean_text.pack(side="right")
        self.clean_bar = W.Bar(row, 8)
        self.clean_bar.pack(side="left", fill="x", expand=True)
        row = W.line(frame, "Mode")
        self.mode_row = W.Choice(row, ("QUIET", "NORMAL", "TURBO"), lambda m: self.local_action("SET_MODE", m))
        self.mode_row.pack(fill="x")
        row = W.row(frame, 4)
        self.buttons = {}
        for i, cmd in enumerate(("START", "PAUSE", "STOP", "DOCK")):
            b = W.Button(row, "GO TO DOCK" if cmd == "DOCK" else cmd, lambda c=cmd: self.local_action(c),
                         kind="primary" if cmd == "START" else "normal", width=40)
            b.grid(row=0, column=i, sticky="ew", padx=(6 if i else 0, 0))
            row.columnconfigure(i, weight=1, uniform="b")
            self.buttons[cmd] = b

    def refresh_ui(self):
        from smart_ui import theme as T
        s = self.stage
        colors = {"CLEANING": T.CYAN, "PAUSED": T.AMBER, "DOCKING": T.VIOLET, "DOCKED": T.GREEN, "IDLE": T.FAINT}
        word = "CHARGING" if self.status == "DOCKED" and self.battery < 100 else self.status
        s.show_chip(self.chip, word, colors[self.status])
        s.scene.fade("dock", 1.0 if self.status == "DOCKED" else 0.35, T.GREEN if self.status == "DOCKED" else T.CYAN)
        low = self.battery < 15
        self.battery_bar.show(self.battery / 100, T.RED if low else T.GREEN)
        self.battery_text.config(text=f"{self.battery}%", fg=T.RED if low else T.TEXT)
        self.clean_bar.show(self.progress / 100, T.CYAN)
        self.clean_text.config(text=f"{self.progress}%")
        self.mode_row.show(self.mode)
        self.buttons["START"].config_state(text="RESUME" if self.status == "PAUSED" else "START",
                                           enabled=self.status != "CLEANING")
        self.buttons["PAUSE"].config_state(enabled=self.status == "CLEANING")
        self.buttons["DOCK"].config_state(enabled=self.status not in ("DOCKED", "DOCKING"))
        self.win.clock.play("robot", self._animate)

    def _animate(self, dt):
        """The robot follows the real progress (it never runs ahead of it)."""
        import math
        from smart_ui import theme as T
        from smart_ui.animate import approach
        from smart_ui.house_map import route_point
        s = self.stage
        changing = s.scene.step()
        x, y = self.spot
        if self.status in ("DOCKING", "DOCKED"):                # drive straight home
            left = math.dist(self.spot, self.DOCK)
            speed = left / max(0.4, self.dock_seconds) if self.status == "DOCKING" else 400
            step = min(left, speed * dt)
            if left > 0.5:
                x += (self.DOCK[0] - x) * step / left
                y += (self.DOCK[1] - y) * step / left
                goal = math.degrees(math.atan2(self.DOCK[1] - y, self.DOCK[0] - x)) if left > 3 else self.heading
            else:
                (x, y), goal = self.DOCK, 90
        else:
            speed = {"QUIET": 0.024, "NORMAL": 0.048, "TURBO": 0.096}[self.mode]
            real = self.progress / 100
            self.shown = real if real < self.shown else approach(self.shown, real, speed * dt)
            px_, py_, goal = route_point(self.ROUTE, self.shown)
            x, y = approach(x, px_, 420 * dt), approach(y, py_, 420 * dt)
        turn = (goal - self.heading + 180) % 360 - 180
        self.heading += max(-270 * dt, min(270 * dt, turn))
        moved = math.dist(self.spot, (x, y)) > 0.05
        self.spot = (x, y)
        s.place_at(self.robot, x, y)
        s.change(self.robot, f"robot_{round(self.heading / 15) % 24}")
        if self.status == "DOCKED":
            self.shown = 0.0
        self.trail.show(self.shown, T.blend(T.CYAN, "#ffffff", 0.45), strength=0.27)
        return moved or changing or abs(turn) > 2 or self.status in ("CLEANING", "DOCKING")


if __name__ == "__main__":
    run_device(RobotVacuum)
