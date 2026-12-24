"""Washing machine simulation. Run with: python washer_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice
from appliance_ui import no_params


class WashingMachine(DeviceApp):
    DEVICE_ID = "WASHER"
    TITLE = "Smart Washing Machine"
    PHASES = ("FILL", "WASH", "RINSE", "SPIN")
    DURATIONS = {
        "COTTON": (6, 20, 8, 8),
        "QUICK": (3, 8, 4, 5),
        "WOOL": (5, 12, 6, 4),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.status = "IDLE"
        self.program = "COTTON"
        self.phase = "IDLE"
        self.remaining = 0
        self.phase_index = 0
        self.frame = 0

    def state(self):
        return dict(status=self.status, program=self.program,
                    phase=self.phase, remaining=self.remaining)

    def handle(self, cmd, params):
        if cmd == "START":
            program = need_choice(params or "COTTON", tuple(self.DURATIONS), "program")
            if self.status in ("RUNNING", "PAUSED"):
                raise DeviceError("E_STATE", "stop or resume the current cycle first")
            self.program = program
            self.status = "RUNNING"
            self._phase(0)
        elif cmd in ("PAUSE", "RESUME", "STOP", "STATUS"):
            no_params(params)
            if cmd == "PAUSE":
                if self.status != "RUNNING":
                    raise DeviceError("E_STATE", "washer is not running")
                self.status = "PAUSED"
            elif cmd == "RESUME":
                if self.status != "PAUSED":
                    raise DeviceError("E_STATE", "washer is not paused")
                self.status = "RUNNING"
            elif cmd == "STOP":
                self.status, self.phase, self.remaining = "IDLE", "IDLE", 0
        else:
            raise DeviceError("E_UNKNOWN_CMD", f"WASHER has no command {cmd}")

    def _phase(self, index):
        self.phase_index = index
        self.phase = self.PHASES[index]
        self.remaining = self.DURATIONS[self.program][index]
        self.emit("PHASE", self.phase)

    def tick(self):
        self.frame += 1
        if self.status != "RUNNING":
            return
        self.remaining -= 1
        if self.remaining <= 0:
            if self.phase_index + 1 < len(self.PHASES):
                self._phase(self.phase_index + 1)
            else:
                self.status, self.phase, self.remaining = "DONE", "DONE", 0
                self.emit("DONE", f"program={self.program}")

    # ------------------------------------------------------------ window --
    def build_ui(self, frame):
        from smart_ui import theme as T, widgets as W
        from smart_ui.device_window import Stage
        from smart_ui.images import Reveal
        s = self.stage = Stage(frame, "washer")
        s.pack()
        self.drum = s.sprite("drum_0", 124, 144)
        self.water = Reveal(s, "water", T.px(124), T.px(144))
        s.sprite("glass", 124, 144)
        self.angle, self.level = 0.0, 0.0
        self.screen_text = s.words(46, 40, "", T.display(16), T.CYAN, "w")
        self.chip = s.chip(252, 18)
        self.phase_text = s.reading(252, 54, "Phase", 30)
        self.time_text = s.reading(252, 108, "Phase time left", 38)
        self.steps = []                                         # the four phases as a line
        for i, phase in enumerate(self.PHASES):
            x = 262 + i * 50
            if i:
                s.create_line(T.px(x - 41), T.px(196), T.px(x - 9), T.px(196), fill=T.LINE, width=T.px(2))
            ring = s.create_oval(T.px(x - 6), T.px(190), T.px(x + 6), T.px(202), outline=T.OFF, width=T.px(2))
            self.steps.append((ring, s.words(x, 214, phase, T.display(11), T.FAINT)))

        self.choice = "COTTON"                                  # program for the next START
        row = W.line(frame, "Program")
        self.program_row = W.Choice(row, tuple(self.DURATIONS), self._choose)
        self.program_row.pack(fill="x")
        row = W.row(frame, 4)
        self.buttons = {}
        for i, (cmd, action) in enumerate((("START", lambda: self.local_action("START", self.choice)),
                                           ("PAUSE", lambda: self.local_action("PAUSE")),
                                           ("RESUME", lambda: self.local_action("RESUME")),
                                           ("STOP", lambda: self.local_action("STOP")))):
            b = W.Button(row, cmd, action, kind={"START": "primary", "STOP": "danger"}.get(cmd, "normal"), width=40)
            b.grid(row=0, column=i, sticky="ew", padx=(6 if i else 0, 0))
            row.columnconfigure(i, weight=1, uniform="b")
            self.buttons[cmd] = b

    def _choose(self, program):
        self.choice = program
        self.refresh_ui()

    def refresh_ui(self):
        from smart_ui import theme as T
        s, busy = self.stage, self.status in ("RUNNING", "PAUSED")
        color = {"RUNNING": T.CYAN, "PAUSED": T.AMBER, "DONE": T.GREEN}.get(self.status, T.FAINT)
        minutes, seconds = divmod(self.remaining, 60)
        s.scene.fade("drum", 1.0 if busy else 0.55 if self.status == "DONE" else 0, color)
        s.show_chip(self.chip, self.status, color)
        s.write(self.phase_text, "READY" if self.phase == "IDLE" else self.phase, T.TEXT if self.phase != "IDLE" else T.MUTED)
        s.write(self.time_text, f"{minutes:02}:{seconds:02}", T.TEXT if busy else T.OFF)
        s.write(self.screen_text, self.program if busy or self.status == "DONE" else self.choice, color if busy else T.MUTED)
        for i, (ring, word) in enumerate(self.steps):
            done = self.status == "DONE" or (busy and i < self.phase_index)
            here = busy and i == self.phase_index
            c = T.GREEN if done else color if here else T.OFF
            s.itemconfigure(ring, outline=c, fill=c if done or here else "")
            s.itemconfigure(word, fill=T.TEXT if here else T.MUTED if done else T.FAINT)
        self.program_row.show(self.program if busy else self.choice, enabled=not busy)
        self.buttons["START"].config_state(enabled=not busy)
        self.buttons["PAUSE"].config_state(enabled=self.status == "RUNNING")
        self.buttons["RESUME"].config_state(enabled=self.status == "PAUSED")
        self.buttons["STOP"].config_state(enabled=busy)
        self.win.clock.play("drum", self._animate)

    def _water_goal(self):
        """How full the drum is (0..1) in the current phase."""
        if self.status not in ("RUNNING", "PAUSED"):
            return 0.0
        if self.phase == "FILL":
            total = self.DURATIONS[self.program][0]
            return 0.42 * (total - self.remaining + 1) / total
        return {"WASH": 0.42, "RINSE": 0.36}.get(self.phase, 0.0)      # SPIN: pumped out

    def _animate(self, dt):
        from smart_ui import theme as T
        from smart_ui.animate import approach
        s, running = self.stage, self.status == "RUNNING"
        changing = s.scene.step()
        if running:
            self.angle += dt * {"FILL": 25, "WASH": 110, "RINSE": 80, "SPIN": 700}[self.phase]
        if running and self.phase == "SPIN":
            s.change(self.drum, f"spin_{int(self.angle / 30) % 12}")
        else:
            s.change(self.drum, f"drum_{int(self.angle / 15) % 24}")
        goal = self._water_goal()
        self.level = approach(self.level, goal, 0.2 * dt)
        self.water.show(self.level, T.blend("#2a8fd0", T.CYAN, 0.35), strength=0.55)
        return running or changing or self.level != goal


if __name__ == "__main__":
    run_device(WashingMachine)
