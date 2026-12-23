"""central_app.py - the Central Control App (Ayoub's part): the dashboard.

    python central_app.py            window (dashboard)
    python central_app.py --nogui    console only (type LOCK:UNLOCK, scenario HOME ...)
    python central_app.py --port 5050

The logic (server, routing, scenarios, rules, logs) is in central_core.py.
This file is only the user interface:

    +--------------------------------+---------------------------------+
    |  FLOOR PLAN (Canvas)           |  Tabs: Control | Scenarios |    |
    |  rooms light up with the LIGHT |        Rules | Log             |
    |  state, every device is a box  |                                 |
    |  (color = online, grey = off)  |                                 |
    +--------------------------------+---------------------------------+
    | status bar: port, LAN IP, devices online, viewers, last event   |

Threads and Tkinter: the core's threads NEVER touch widgets. They call
notify(), which only puts (kind, data) in a queue.Queue. The window reads
that queue every 100 ms with root.after() (same pattern as the course).
"""

import argparse
import os
import queue
import sys
import time

import protocol as P
from central_core import CentralCore, lan_ip

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(HERE, "logs")

# ---------------------------------------------------------------- floor plan
ROOMS = {   # name: (x1, y1, x2, y2) on the canvas
    "GARDEN": (10, 10, 610, 90),
    "HALL": (10, 100, 170, 450),
    "LIVING": (180, 100, 440, 300),
    "KITCHEN": (450, 100, 610, 300),
    "BEDROOM": (180, 310, 610, 450),
}
PLACES = {  # where each device box is drawn (centre)
    "AC": (225, 130), "TV": (310, 130), "CURTAIN": (395, 130),
    "VACUUM": (225, 245), "PURIFIER": (395, 245),
    "FRIDGE": (530, 130), "WASHER": (530, 245),
    "LOCK": (90, 410), "DOORBELL": (90, 360), "SPRINKLER": (310, 50),
}
BULBS = {"LIVING": (310, 200), "KITCHEN": (530, 195), "BEDROOM": (395, 385), "HALL": (90, 210)}
LIGHT_COLORS = {"WARM": "#ffe082", "COOL": "#e1f5fe", "RED": "#ef9a9a", "BLUE": "#90caf9"}
ROOM_OFF = "#cfd8dc"


def blend(c1, c2, t):
    """Mix two #rrggbb colors (t=0 -> c1, t=1 -> c2). Used for brightness."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def summary(device, s):
    """One short line under each device box."""
    g = s.get
    if device == "AC":
        return f"{g('power', '?')} {g('temp', '?')}°C (room {g('room', '?')})"
    if device == "LOCK":
        return g("state", "?") + (" BLOCKED" if g("keypad") == "BLOCKED" else "")
    if device == "PURIFIER":
        return f"{g('power', '?')} PM2.5 {g('pm25', '?')}"
    if device == "VACUUM":
        return f"{g('status', '?')} {g('battery', '?')}%"
    if device == "WASHER":
        return f"{g('status', '?')} {g('phase', '')} {g('remaining', '')}s"
    if device == "TV":
        return f"{g('power', '?')} ch{g('channel', '?')} {g('input', '')}"
    if device == "CURTAIN":
        return f"{g('position', '?')}% closed"
    if device == "FRIDGE":
        return f"{g('inside', '?')}°C {g('door', '?')}"
    if device == "DOORBELL":
        return f"ring {g('last_ring', '-')}"
    if device == "SPRINKLER":
        return f"{g('status', '?')} {g('remaining', '')}"
    return ", ".join(f"{k}={v}" for k, v in list(s.items())[:2])


# =======================================================================
#  The window
# =======================================================================

class CentralWindow:
    def __init__(self, core_args):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk

        self.q = queue.Queue()
        # notify() is called from the network threads: it only puts in the queue
        self.core = CentralCore(notify=lambda kind, data: self.q.put((kind, data)), **core_args)

        self.root = tk.Tk()
        self.root.title("Smart Home - Central Control App")
        self.root.geometry("1280x720")
        self.root.minsize(1100, 620)
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
        # one bar style per outcome: all OK / some devices offline / failed
        for word, color in (("Ok", "#43a047"), ("Offline", "#fb8c00"), ("Bad", "#e53935")):
            style.configure(f"{word}.Horizontal.TProgressbar", background=color, thickness=16)

        main = ttk.Frame(self.root, padding=6)
        main.pack(fill="both", expand=True)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(main, width=620, height=478, bg="#eceff1", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="n")
        self.canvas.bind("<Button-1>", self._on_plan_click)

        tabs = ttk.Notebook(main)
        tabs.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.tabs = tabs
        self._build_control(tabs)
        self._build_scenarios(tabs)
        self._build_rules(tabs)
        self._build_log(tabs)

        self.status = ttk.Label(self.root, text="", anchor="w", padding=(8, 3))
        self.status.pack(fill="x", side="bottom")
        self.last_event = ""
        self.ip = lan_ip()
        self.dirty = True

    # ------------------------------------------------------ Control tab --
    def _build_control(self, tabs):
        tk, ttk = self.tk, self.ttk
        f = ttk.Frame(tabs, padding=8)
        tabs.add(f, text="Control")

        box = ttk.LabelFrame(f, text="Send a command", padding=8)
        box.pack(fill="x")
        ttk.Label(box, text="Device").grid(row=0, column=0, sticky="w")
        ttk.Label(box, text="Command").grid(row=0, column=1, sticky="w")
        self.dev_var = tk.StringVar()
        self.cmd_var = tk.StringVar()
        self.dev_box = ttk.Combobox(box, textvariable=self.dev_var, state="readonly", width=14,
                                    values=list(self.core.catalog))
        self.dev_box.grid(row=1, column=0, padx=(0, 6))
        self.cmd_box = ttk.Combobox(box, textvariable=self.cmd_var, state="readonly", width=18)
        self.cmd_box.grid(row=1, column=1, padx=(0, 6))
        self.param_frame = ttk.Frame(box)
        self.param_frame.grid(row=1, column=2, sticky="w")
        ttk.Button(box, text="Send", command=self._send_from_form).grid(row=1, column=3, padx=6)
        self.dev_box.bind("<<ComboboxSelected>>", lambda e: self._fill_commands())
        self.cmd_box.bind("<<ComboboxSelected>>", lambda e: self._fill_params())
        self.param_vars = []

        ttk.Label(box, text="or type DEVICE:COMMAND:PARAMS").grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.raw_var = tk.StringVar(value="LIGHT:SET_BRIGHTNESS:LIVING,70")
        raw = ttk.Entry(box, textvariable=self.raw_var, width=48)
        raw.grid(row=3, column=0, columnspan=3, sticky="we")
        raw.bind("<Return>", lambda e: self._send_raw())
        ttk.Button(box, text="Send", command=self._send_raw).grid(row=3, column=3, padx=6)
        self.result_lbl = tk.Label(box, text="", anchor="w", font=("Consolas", 10))
        self.result_lbl.grid(row=4, column=0, columnspan=4, sticky="we", pady=(8, 0))

        ttk.Label(f, text="Devices (state cache, updated by ACK and EVT STATE)").pack(anchor="w", pady=(10, 2))
        cols = ("online", "state")
        self.dev_tree = ttk.Treeview(f, columns=cols, height=12)
        self.dev_tree.heading("#0", text="Device")
        self.dev_tree.heading("online", text="Online")
        self.dev_tree.heading("state", text="State")
        self.dev_tree.column("#0", width=95, stretch=False)
        self.dev_tree.column("online", width=70, stretch=False)
        self.dev_tree.column("state", width=420)
        self.dev_tree.tag_configure("off", foreground="#9e9e9e")
        self.dev_tree.pack(fill="both", expand=True)
        for d in self.core.catalog:
            self.dev_tree.insert("", "end", iid=d, text=d, values=("no", ""), tags=("off",))
        self.dev_tree.bind("<<TreeviewSelect>>", lambda e: self._select_device(self.dev_tree.focus()))

    def _select_device(self, name):
        if name in self.core.catalog:
            self.dev_var.set(name)
            self._fill_commands()

    def _fill_commands(self):
        cmds = [c["cmd"] for c in self.core.catalog[self.dev_var.get()]["commands"]]
        self.cmd_box.config(values=cmds)
        self.cmd_var.set(cmds[0])
        self._fill_params()

    def _fill_params(self):
        """Build one input per parameter, from the catalog (min/max/options)."""
        ttk = self.ttk
        for w in self.param_frame.winfo_children():
            w.destroy()
        self.param_vars = []
        spec = next(c for c in self.core.catalog[self.dev_var.get()]["commands"]
                    if c["cmd"] == self.cmd_var.get())
        for p in spec.get("params", []):
            var = self.tk.StringVar(value=str(p.get("default", "")))
            if p["type"] == "choice":
                w = ttk.Combobox(self.param_frame, textvariable=var, values=p["options"],
                                 width=9, state="readonly")
            else:
                w = ttk.Spinbox(self.param_frame, textvariable=var, from_=p["min"], to=p["max"], width=6)
            w.pack(side="left", padx=2)
            self.param_vars.append(var)

    def _send_from_form(self):
        if not self.dev_var.get():
            return
        params = ",".join(v.get().strip() for v in self.param_vars)
        self._send(self.dev_var.get(), self.cmd_var.get(), params)

    def _send_raw(self):
        text = self.raw_var.get().strip()
        try:
            m = P.parse_body(text)
        except P.ProtocolError as e:
            self.result_lbl.config(text=f"E_FORMAT {e}", fg="#c62828")
            return
        self._send(m.device, m.command, m.params)

    def _send(self, device, command, params):
        body = P.build("CMD", 0, device, command, params).split("|", 2)[2]
        self.result_lbl.config(text=f"... {body}", fg="#555")
        # the answer comes back on a network thread -> through the queue
        self.core.send_body(body, callback=lambda r: self.q.put(("my_result", (body, r))))

    # ---------------------------------------------------- Scenarios tab --
    def _build_scenarios(self, tabs):
        ttk = self.ttk
        f = ttk.Frame(tabs, padding=8)
        tabs.add(f, text="Scenarios")
        btns = ttk.Frame(f)
        btns.pack(fill="x")
        self.sc_buttons = []
        self.sc_info = ttk.Label(f, text="Point at a scenario to see what it does, click to run it.",
                                 wraplength=420)
        for i, (name, sc) in enumerate(self.core.scenarios.items()):    # 5 buttons per row
            btns.columnconfigure(i % 5, weight=1, uniform="scenario")
            b = ttk.Button(btns, text=name.replace("_", " ").title(), width=11,
                           command=lambda n=name: self._run_scenario(n))
            b.grid(row=i // 5, column=i % 5, sticky="ew", padx=2, pady=2)
            info = f"{b.cget('text')} ({sc.get('mode', 'sequential')}): {sc.get('description', '')}"
            b.bind("<Enter>", lambda e, t=info: self.sc_info.config(text=t))
            self.sc_buttons.append(b)
        self.sc_info.pack(anchor="w", pady=(6, 0))
        self.sc_title = ttk.Label(f, text="No scenario running", font=("Segoe UI", 11, "bold"))
        self.sc_title.pack(anchor="w", pady=(12, 2))
        self.sc_bar = ttk.Progressbar(f, maximum=1, value=0, style="Ok.Horizontal.TProgressbar")
        self.sc_bar.pack(fill="x")
        self.sc_tree = ttk.Treeview(f, columns=("cmd", "result"), height=10)
        self.sc_tree.heading("#0", text="Step")
        self.sc_tree.heading("cmd", text="Command")
        self.sc_tree.heading("result", text="Result")
        self.sc_tree.column("#0", width=60, stretch=False)
        self.sc_tree.column("result", width=110, stretch=False)
        self.sc_tree.tag_configure("ok", foreground="#2e7d32")
        self.sc_tree.tag_configure("bad", foreground="#c62828")
        self.sc_tree.tag_configure("offline", foreground="#ef6c00")
        self.sc_tree.tag_configure("wait", foreground="#757575")
        self.sc_tree.pack(fill="both", expand=True, pady=6)
        self.sc_name = None

    def _run_scenario(self, name):
        self.core.run_scenario(name)

    def _on_scenario(self, data):
        name, step, total, body, word = data
        if word == "STARTED":
            sc = self.core.scenarios[name]
            self.sc_name = name
            self.sc_tree.delete(*self.sc_tree.get_children())
            for i, s in enumerate(sc["steps"], 1):
                self.sc_tree.insert("", "end", iid=str(i), text=str(i), values=(s, "waiting"), tags=("wait",))
            self.sc_bar.config(maximum=total, value=0, style="Ok.Horizontal.TProgressbar")
            required = f", required: {', '.join(sc['required'])}" if sc.get("required") else ""
            self.sc_title.config(text=f"{name}: running ({sc.get('mode', 'sequential')}{required})")
            self._done_steps = 0
            self._set_scenario_buttons("disabled")      # one scenario at a time
        elif name != self.sc_name:
            return
        elif word.startswith(("DONE", "STOPPED")):
            self.sc_title.config(text=f"{name}: {word}")
            if word.startswith("STOPPED") or "failed" in word:
                self.sc_bar.config(style="Bad.Horizontal.TProgressbar")
            elif "offline" in word:
                self.sc_bar.config(style="Offline.Horizontal.TProgressbar")
            self._set_scenario_buttons("normal")
        elif self.sc_tree.exists(str(step)):
            tag = {"OK": "ok", "E_OFFLINE": "offline"}.get(word, "bad")
            self.sc_tree.item(str(step), values=(body, word), tags=(tag,))
            self._done_steps += 1
            self.sc_bar.config(value=self._done_steps)

    def _set_scenario_buttons(self, state):
        for b in self.sc_buttons:
            b.config(state=state)

    # -------------------------------------------------------- Rules tab --
    def _build_rules(self, tabs):
        ttk = self.ttk
        f = ttk.Frame(tabs, padding=8)
        tabs.add(f, text="Rules")
        ttk.Label(f, text="Automation: WHEN a device sends this event (and IF ...) THEN send these commands."
                          "  Double-click a rule to turn it on/off.", wraplength=600).pack(anchor="w")
        self.rule_tree = ttk.Treeview(f, columns=("when", "if", "then", "fired"), height=12)
        for col, text, w in (("#0", "On", 40), ("when", "When", 155), ("if", "If", 100),
                             ("then", "Then", 280), ("fired", "Fired", 50)):
            self.rule_tree.heading(col, text=text)
            self.rule_tree.column(col, width=w, stretch=col == "then")
        self.rule_tree.pack(fill="both", expand=True, pady=6)
        self.rule_tree.bind("<Double-1>", self._toggle_rule)
        self._refresh_rules()

    def _refresh_rules(self):
        self.rule_tree.delete(*self.rule_tree.get_children())
        for i, r in enumerate(self.core.rules):
            cond = r.get("if")
            cond_txt = f"{cond['key']} {cond.get('op', '==')} {cond['value']}" if cond else "-"
            self.rule_tree.insert("", "end", iid=str(i), text="✔" if r.get("enabled", True) else "✘",
                                  values=(r["when"], cond_txt, " ; ".join(r["then"]), r.get("fired", 0)))

    def _toggle_rule(self, _event):
        sel = self.rule_tree.focus()
        if sel:
            r = self.core.rules[int(sel)]
            r["enabled"] = not r.get("enabled", True)
            self._refresh_rules()

    # ---------------------------------------------------------- Log tab --
    def _build_log(self, tabs):
        tk, ttk = self.tk, self.ttk
        f = ttk.Frame(tabs, padding=8)
        tabs.add(f, text="Log")
        bar = ttk.Frame(f)
        bar.pack(fill="x")
        ttk.Label(bar, text="Show").pack(side="left")
        # "ALL - STATE" hides the EVT STATE lines (sent every second by
        # some devices); they are still kept in the log and in the exports
        self.filter_var = tk.StringVar(value="ALL - STATE")
        flt = ttk.Combobox(bar, textvariable=self.filter_var, state="readonly", width=12,
                           values=["ALL - STATE", "ALL", "CMD", "ACK", "ERR", "EVT", "HELLO", "INFO"])
        flt.pack(side="left", padx=4)
        flt.bind("<<ComboboxSelected>>", lambda e: self._reload_log())
        ttk.Button(bar, text="Export CSV", command=lambda: self._export("csv")).pack(side="right")
        ttk.Button(bar, text="Export XML", command=lambda: self._export("xml")).pack(side="right", padx=4)
        self.log_tree = ttk.Treeview(f, columns=("dir", "peer", "line"), show="headings", height=20)
        for col, text, w in (("dir", "Dir", 45), ("peer", "Peer", 90), ("line", "Message", 520)):
            self.log_tree.heading(col, text=text)
            self.log_tree.column(col, width=w, stretch=col == "line")
        for tag, color in (("ERR", "#c62828"), ("EVT", "#ef6c00"), ("ACK", "#2e7d32"),
                           ("CMD", "#1565c0"), ("INFO", "#757575"), ("HELLO", "#6a1b9a")):
            self.log_tree.tag_configure(tag, foreground=color)
        self.log_tree.pack(fill="both", expand=True, pady=6)

    def _log_visible(self, e):
        f = self.filter_var.get()
        kind = "INFO" if e["direction"] == "INFO" else e["kind"]
        if f == "ALL - STATE":
            return not (kind == "EVT" and e["command"] == "STATE")
        return f == "ALL" or f == kind

    def _add_log_row(self, e):
        if not self._log_visible(e):
            return
        kind = "INFO" if e["direction"] == "INFO" else e["kind"]
        self.log_tree.insert("", "end", values=(e["direction"], e["peer"], f"{e['time'][11:]}  {e['line']}"),
                             tags=(kind,))
        rows = self.log_tree.get_children()
        if len(rows) > 800:
            self.log_tree.delete(*rows[:100])
        self.log_tree.see(self.log_tree.get_children()[-1])

    def _reload_log(self):
        self.log_tree.delete(*self.log_tree.get_children())
        for e in self.core.log.snapshot()[-700:]:
            self._add_log_row(e)

    def _export(self, kind):
        from tkinter import filedialog
        os.makedirs(LOG_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=LOG_DIR, defaultextension=f".{kind}",
            initialfile=time.strftime(f"log_%Y%m%d_%H%M%S.{kind}"),
            filetypes=[(kind.upper(), f"*.{kind}")])
        if path:
            n = self.core.log.export_xml(path) if kind == "xml" else self.core.log.export_csv(path)
            self.core.info(f"exported {n} messages to {path}")

    # -------------------------------------------------------- floor plan --
    def draw_plan(self):
        c = self.canvas
        c.delete("all")
        online, viewers, states = self.core.snapshot()
        light = states.get("LIGHT", {}) if "LIGHT" in online else {}
        for room, (x1, y1, x2, y2) in ROOMS.items():
            k = room.lower()
            fill = "#a5d6a7" if room == "GARDEN" else ROOM_OFF
            if light.get(k) == "ON":
                bright = int(light.get(f"{k}_brightness", 100)) / 100
                color = LIGHT_COLORS.get(light.get(f"{k}_color", "WARM"), "#ffe082")
                fill = blend(ROOM_OFF, color, 0.35 + 0.65 * bright)
            c.create_rectangle(x1, y1, x2, y2, fill=fill, outline="#455a64", width=3)
            c.create_text(x2 - 6, y2 - 4, text=room, anchor="se", fill="#455a64", font=("Segoe UI", 9, "bold"))
        c.create_line(10, 330, 10, 390, fill="#8d6e63", width=8)       # front door
        # light bulbs (one per room)
        for room, (x, y) in BULBS.items():
            on = light.get(room.lower()) == "ON"
            c.create_oval(x - 9, y - 9, x + 9, y + 9, fill="#ffeb3b" if on else "#78909c",
                          outline="#37474f", tags=("dev", "dev:LIGHT"))
        # device boxes
        for dev, entry in self.core.catalog.items():
            if dev == "LIGHT":
                continue
            x, y = PLACES.get(dev, self._auto_place(dev, entry))
            is_on = dev in online
            col = entry.get("color", "#90a4ae") if is_on else "#bdbdbd"
            tag = ("dev", f"dev:{dev}")
            c.create_rectangle(x - 38, y - 15, x + 38, y + 15, fill=col,
                               outline="#263238" if is_on else "#9e9e9e", width=2,
                               dash=() if is_on else (3, 2), tags=tag)
            c.create_text(x, y, text=dev, font=("Segoe UI", 9, "bold"), tags=tag)
            line = summary(dev, states.get(dev, {})) if is_on else "offline"
            c.create_text(x, y + 18, text=line, anchor="n", width=84, justify="center",
                          font=("Segoe UI", 8), fill="#263238" if is_on else "#9e9e9e")
        c.create_text(615, 472, anchor="se", fill="#607d8b", font=("Segoe UI", 8),
                      text=f"viewers: {', '.join(viewers) or 'none'}   (click a device to control it)")

    def _auto_place(self, dev, entry):
        """A device that is not in PLACES (a new one): put it in its room."""
        x1, y1, x2, y2 = ROOMS.get(entry.get("room", "BEDROOM"), ROOMS["BEDROOM"])
        i = list(self.core.catalog).index(dev)
        return (x1 + 50 + (i * 85) % max(85, x2 - x1 - 90), (y1 + y2) // 2)

    def _on_plan_click(self, event):
        for item in self.canvas.find_overlapping(event.x - 2, event.y - 2, event.x + 2, event.y + 2):
            for tag in self.canvas.gettags(item):
                if tag.startswith("dev:"):
                    name = tag[4:]
                    self.tabs.select(0)
                    self._select_device(name)
                    self.dev_tree.selection_set(name)
                    return

    def refresh_devices(self):
        online, viewers, states = self.core.snapshot()
        for d in self.core.catalog:
            st = P.kv_encode(states.get(d, {})) if d in online else ""
            self.dev_tree.item(d, values=("yes" if d in online else "no", st),
                               tags=() if d in online else ("off",))
        self.status.config(text=f"TCP {self.core.port}  |  LAN IP {self.ip}  |  "
                                f"devices online {len(online)}/{len(self.core.catalog)}  |  "
                                f"viewers {len(viewers)}  |  {self.last_event}")

    # ----------------------------------------------------------- loop ---
    def poll(self):
        """Every 100 ms: take everything the threads put in the queue."""
        try:
            while True:
                kind, data = self.q.get_nowait()
                if kind == "log":
                    self._add_log_row(data)
                elif kind in ("device", "clients"):
                    self.dirty = True
                elif kind == "event":
                    dev, ev, params = data
                    self.last_event = f"last event: {dev}:{ev}:{params}"
                    self.dirty = True
                elif kind == "scenario":
                    self._on_scenario(data)
                elif kind == "rules":
                    self._refresh_rules()
                elif kind == "my_result":
                    body, r = data
                    text = f"{'ACK' if r.ok else 'ERR'}  {body}  ->  {r.code} {r.detail}"
                    self.result_lbl.config(text=text[:110], fg="#2e7d32" if r.ok else "#c62828")
        except queue.Empty:
            pass
        if self.dirty:                  # redraw at most 10 times per second
            self.dirty = False
            self.draw_plan()
            self.refresh_devices()
        self.root.after(100, self.poll)

    def run(self):
        try:
            self.core.start()
        except OSError as e:
            from tkinter import messagebox
            messagebox.showerror("Central app", f"Cannot open port {self.core.port}: {e}\n"
                                                "Is another central app (or the mock server) running?")
            return
        self.dev_var.set("LOCK")
        self._fill_commands()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self.poll)
        self.root.mainloop()

    def close(self):
        autosave(self.core)
        self.core.stop()
        self.root.destroy()


# =======================================================================
#  Console mode (no window) - handy for tests and for a server laptop
# =======================================================================

def autosave(core):
    """Save the whole session log as CSV + XML in logs/ when closing."""
    os.makedirs(LOG_DIR, exist_ok=True)
    base = os.path.join(LOG_DIR, time.strftime("session_%Y%m%d_%H%M%S"))
    core.log.export_csv(base + ".csv")
    core.log.export_xml(base + ".xml")
    print(f"log saved: {base}.csv / .xml")


def run_console(core_args):
    def show(kind, data):
        if kind == "log":
            e = data
            print(f"{e['time'][11:]} {e['direction']:<4} {e['peer']:<10} {e['line']}", flush=True)
        elif kind == "scenario" and data[3]:
            print(f"    scenario {data[0]} step {data[1]}/{data[2]} {data[3]} -> {data[4]}", flush=True)

    core = CentralCore(notify=show, **core_args)
    try:
        core.start()
    except OSError as e:
        print(f"cannot open port {core.port}: {e}\nIs another central app (or the mock server) running?")
        return
    print("type: DEVICE:COMMAND:PARAMS | scenario NAME | list | export | quit", flush=True)
    try:
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            word = line.split()
            if word[0].lower() == "quit":
                break
            if word[0].lower() == "list":
                online, viewers, states = core.snapshot()
                for d in core.catalog:
                    print(f"  {d:<10} {'ONLINE ' if d in online else 'offline'} {P.kv_encode(states.get(d, {}))}")
                print("  viewers:", viewers)
            elif word[0].lower() == "scenario" and len(word) > 1:
                print(core.sys_command("RUN_SCENARIO", word[1]))
            elif word[0].lower() == "export":
                autosave(core)
            else:
                core.send_body(line, callback=lambda r: print("   ->", r, flush=True))
    except KeyboardInterrupt:
        pass
    autosave(core)
    core.stop()


def main():
    ap = argparse.ArgumentParser(description="Smart Home central control app")
    ap.add_argument("--port", type=int, default=P.TCP_PORT)
    ap.add_argument("--no-discovery", action="store_true", help="do not answer UDP discovery")
    ap.add_argument("--nogui", action="store_true", help="console mode")
    args = ap.parse_args()
    core_args = {"port": args.port,
                 "discovery_port": None if args.no_discovery else P.DISCOVERY_PORT}
    if args.nogui:
        run_console(core_args)
    else:
        CentralWindow(core_args).run()


if __name__ == "__main__":
    main()
