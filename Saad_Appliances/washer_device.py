"""Washing machine simulation. Run with: python washer_device.py"""
from device_base import DeviceApp, run_device
from protocol import DeviceError, need_choice
from appliance_ui import canvas_for, caption, no_params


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
        self.emit("PHASE", f"phase={self.phase}")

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

    def build_ui(self, frame):
        self.canvas = canvas_for(frame)
        import tkinter as tk
        row = tk.Frame(frame)
        row.pack()
        tk.Button(row, text="Quick start",
                  command=lambda: self.local_action("START", "QUICK")).pack(side="left")
        for cmd in ("PAUSE", "RESUME", "STOP"):
            tk.Button(row, text=cmd, command=lambda c=cmd: self.local_action(c)).pack(side="left")

    def refresh_ui(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(105, 12, 275, 175, fill="#cbd5e1", outline="#64748b", width=3)
        c.create_rectangle(115, 22, 265, 47, fill="#94a3b8", outline="")
        c.create_text(190, 34, text=self.program, fill="#0f172a", font=("Segoe UI", 10, "bold"))
        c.create_oval(132, 53, 248, 169, fill="#475569", outline="#64748b", width=4)
        c.create_oval(144, 65, 236, 157, fill="#1e3a5f", outline="")
        if self.status == "RUNNING":
            import math
            angle = self.frame * (1.8 if self.phase == "SPIN" else 0.5)
            for i in range(3):
                a = angle + i * 2 * math.pi / 3
                c.create_oval(184 + 25*math.cos(a), 105 + 25*math.sin(a),
                              196 + 25*math.cos(a), 117 + 25*math.sin(a),
                              fill="#7dd3fc", outline="")
            if self.phase == "FILL":
                c.create_arc(146, 67, 234, 155, start=180, extent=180,
                             fill="#38bdf8", outline="", style="pieslice")
        minutes, seconds = divmod(self.remaining, 60)
        caption(c, f"{self.status}  |  {self.phase}", 193)
        caption(c, f"Phase time {minutes:02}:{seconds:02}", 220)


if __name__ == "__main__":
    run_device(WashingMachine)
