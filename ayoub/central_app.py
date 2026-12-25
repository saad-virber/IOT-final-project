"""central_app.py - the Central Control App (Ayoub's part): the dashboard.

    python central_app.py            window (dashboard)
    python central_app.py --nogui    console only (type LOCK:UNLOCK, scenario HOME ...)
    python central_app.py --port 5050

The logic (server, routing, scenarios, rules, logs) is in central_core.py.
The look (colors, buttons, pictures, the live house) is in smart_ui/.
This file connects the two:

    +--------------------------------------------------------------+
    | DAR   smart home control        server, devices online, time |
    +---------------------------------+----------------------------+
    |  THE HOUSE (smart_ui/house.py)  | Control Scenarios Rules    |
    |  shows the state every device   | Activity                   |
    |  REPORTED; a light runs along   |                            |
    |  the wires for every message    |                            |
    +---------------------------------+----------------------------+
    | last event, viewers, rules fired                             |

Threads and Tkinter: the core's threads NEVER touch widgets. They call
notify(), which only puts (kind, data) in a queue.Queue. The window reads
that queue every 50 ms with root.after() (same pattern as the course).
"""

import argparse
import os
import queue
import sys
import time

import protocol as P
from central_core import LOG_DIR, CentralCore, lan_ip


# =======================================================================
#  The window
# =======================================================================

class CentralWindow:
    TABS = (("control", "Control"), ("scenarios", "Scenarios"), ("rules", "Rules"), ("activity", "Activity"))

    def __init__(self, core_args, front=False):
        import tkinter as tk
        from smart_ui import images as I, theme as T, widgets as W
        from smart_ui.animate import Clock
        from smart_ui.house import HouseView
        from smart_ui import panels
        self.T = T
        self.front = front                   # come in front of the device windows at the start

        self.q = queue.Queue()
        # notify() is called from the network threads: it only puts in the queue
        self.core = CentralCore(notify=lambda kind, data: self.q.put((kind, data)), **core_args)

        T.sharp_text()
        T.taskbar_button("DAR")
        self.root = root = tk.Tk()
        T.setup(root, (1200, 660), big_screen=True)
        root.title(f"{T.BRAND} - {T.TAGLINE}")
        root.iconphoto(True, I.picture("app_DAR"))
        w = min(T.px(1366), root.winfo_screenwidth() - 20)
        h = min(T.px(760), root.winfo_screenheight() - 90)
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{max(0, (root.winfo_screenheight() - h) // 2 - 30)}")
        root.minsize(min(w, T.px(1120)), min(h, T.px(600)))
        self.clock = Clock(root)

        self._build_header(tk, W)
        self._build_status_bar(tk, W)
        main = tk.Frame(root, bg=T.BG)
        main.pack(fill="both", expand=True, padx=T.px(12))
        self.side = tk.Frame(main, bg=T.BG, width=T.px(392))
        self.side.pack(side="right", fill="y", padx=(T.px(12), 0))
        self.side.pack_propagate(False)
        self.house = HouseView(main, self.clock, self.core.catalog, self.select_device)
        self.house.pack(side="left", fill="both", expand=True)

        # navigation, and one panel per tab in the same place
        nav = tk.Frame(self.side, bg=T.BG)
        nav.pack(fill="x", pady=(0, T.px(8)))
        self.nav, self.pages = {}, {}
        holder = tk.Frame(self.side, bg=T.BG)
        holder.pack(fill="both", expand=True)
        make = {"control": panels.ControlPanel, "scenarios": panels.ScenarioPanel,
                "rules": panels.RulePanel, "activity": panels.ActivityPanel}
        for i, (key, title) in enumerate(self.TABS):
            self.nav[key] = W.Button(nav, title, lambda k=key: self.open_tab(k), height=34, width=40)
            self.nav[key].grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else T.px(5), 0))
            nav.columnconfigure(i, weight=1, uniform="nav")
            self.pages[key] = make[key](holder, self)
            root.bind(f"<Control-Key-{i + 1}>", lambda e, k=key: self.open_tab(k))
        root.bind("<F11>", self._full_screen)
        self.open_tab("control")

        self.last_event = "waiting for the first event"
        self.ip = lan_ip()
        self.dirty = True
        self.asked = {}                      # command id -> its parameters (which room?)

    # ------------------------------------------------- header and footer --
    def _build_header(self, tk, W):
        from smart_ui import images as I
        T = self.T
        head = tk.Frame(self.root, bg=T.BG)
        head.pack(fill="x", padx=T.px(14), pady=(T.px(8), T.px(8)))
        tk.Label(head, image=I.picture("logo"), bg=T.BG, bd=0).pack(side="left")
        W.label(head, T.BRAND, font=T.display(25)).pack(side="left", padx=(T.px(10), T.px(10)))
        W.label(head, T.TAGLINE, 12, T.FAINT).pack(side="left", pady=(T.px(6), 0))
        self.time_text = W.label(head, "", font=T.display(18), color=T.MUTED)
        self.time_text.pack(side="right", padx=(T.px(14), 0))
        self.count_pill, self.server_pill = W.Pill(head, 26), W.Pill(head, 26)
        self.count_pill.pack(side="right", padx=(T.px(8), 0))
        self.server_pill.pack(side="right")

    def _build_status_bar(self, tk, W):
        T = self.T
        bar = tk.Frame(self.root, bg=T.SURFACE)
        bar.pack(fill="x", side="bottom", pady=(T.px(8), 0))
        self.event_text = W.label(bar, "", 11, T.MUTED, anchor="w")
        self.event_text.pack(side="left", padx=T.px(14), pady=T.px(5))
        self.info_text = W.label(bar, "", 11, T.FAINT)
        self.info_text.pack(side="right", padx=T.px(14))
        self.home_text = W.label(bar, "", 11, T.MUTED)
        self.home_text.pack(side="right", padx=T.px(10))

    def _full_screen(self, _event):
        self.root.attributes("-fullscreen", not self.root.attributes("-fullscreen"))

    def refresh_header(self, online, viewers):
        T, total = self.T, len(self.core.catalog)
        self.server_pill.show(f"SERVER LIVE   {self.ip} : {self.core.port}", T.GREEN, "link")
        n = len(online)
        self.count_pill.show(f"{n} OF {total} DEVICES ONLINE", T.GREEN if n == total else T.AMBER if n else T.RED,
                             "ok" if n == total else "offline")
        self.event_text.config(text=f"Last event   {self.last_event}")
        fired = sum(r.get("fired", 0) for r in self.core.rules)
        self.info_text.config(text=f"Viewers: {', '.join(viewers) or 'none'}      Rules fired: {fired}      F11 full screen")

    # -------------------------------------------------------- navigation --
    def open_tab(self, key):
        for k, page in self.pages.items():
            self.nav[k].config_state(selected=k == key)
            if k == key:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        self.tab = key
        self.wide(False)
        if key == "activity":
            self.pages[key].opened()

    def wide(self, yes):
        """Activity log over the full window (the house is hidden meanwhile)."""
        if yes:
            self.house.pack_forget()
            self.side.pack_configure(fill="both", expand=True, padx=0)
        else:
            self.side.pack_configure(fill="y", expand=False, padx=(self.T.px(12), 0))
            self.house.pack(side="left", fill="both", expand=True)
        self.is_wide = yes
        self.pages["activity"].wide_btn.config_state(selected=yes)

    def select_device(self, device, room=None):
        """A click on the house or on a device tile."""
        self.house.select(device, room)
        self.pages["control"].select(device, room)
        if self.tab != "control":
            self.open_tab("control")

    def send(self, body, callback=None):
        """Send one command; the answer comes back through the queue."""
        self.core.send_body(body, callback=lambda r: self.q.put(("my_result", (body, r, callback))))

    # ----------------------------------------------------------- loop ---
    def _on_log(self, e):
        """One protocol line passed through the central app."""
        self.pages["activity"].add(e)
        if e["peer"] not in self.core.catalog:
            return
        if e["direction"] == "OUT" and e["kind"] == "CMD":
            self.asked[e["id"]] = e["params"]                # the answer has the same id
            self.house.message(e["device"], e["params"], "cmd")
        elif e["direction"] == "IN" and e["kind"] in ("ACK", "ERR"):
            self.house.message(e["device"], self.asked.pop(e["id"], ""), "ok" if e["kind"] == "ACK" else "bad")
        elif e["direction"] == "IN" and e["kind"] == "EVT" and e["command"] != "STATE":
            self.house.message(e["device"], "", "event")

    def _on_result(self, body, result):
        """The REAL answer to a command (also from scenarios, rules, Godot)."""
        device, _, rest = body.partition(":")
        self.house.mark(device, rest.partition(":")[2], result.code)

    def _on_event(self, device, event, params):
        self.last_event = f"{time.strftime('%H:%M:%S')}  {device}:{event}" + (f":{params}" if params else "")
        self.house.event(device, event)
        self.dirty = True

    def poll(self):
        """Every 50 ms. A drawing error must never stop the loop."""
        try:
            self._read_queue()
        finally:
            self.root.after(50, self.poll)

    def _read_queue(self):
        """Take what the threads put in the queue (at most 200 at a time)."""
        for _ in range(200):
            try:
                kind, data = self.q.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self._on_log(data)
            elif kind in ("device", "clients"):
                self.dirty = True
            elif kind == "event":
                self._on_event(*data)
            elif kind == "result":
                self._on_result(*data)
            elif kind == "people":
                self.house.follow_people(data)
            elif kind == "scenario":
                self.pages["scenarios"].on_progress(*data)
            elif kind == "rules":
                self.pages["rules"].refresh(data)
                self.dirty = True
            elif kind == "my_result":
                body, result, callback = data
                self.pages["control"].show_result(body, result)
                if callback:
                    callback(result)
        if self.dirty:                       # redraw at most 20 times per second
            self.dirty = False
            online, viewers, states = self.core.snapshot()
            self.house.update_state(online, states)
            self.pages["control"].refresh(online, states)
            self.refresh_header(online, viewers)
        self.time_text.config(text=time.strftime("%H:%M:%S"))
        self._show_people()

    def _show_people(self):
        """'At home: owner and 9 guests' in the status bar."""
        from smart_ui.people import room_of
        here = [n for n, k in self.house.people.everybody(time.monotonic()).items() if room_of(k.x, k.y) != "OUTSIDE"]
        guests = len(here) - ("OWNER" in here)
        names = ["owner"] * ("OWNER" in here) + [f"{guests} guest{'s' * (guests > 1)}"] * bool(guests)
        text = f"At home: {' and '.join(names) or 'nobody'}"
        if self.home_text.cget("text") != text:
            self.home_text.config(text=text)

    def run(self):
        try:
            self.core.start()
        except OSError as e:
            from tkinter import messagebox
            messagebox.showerror("Central app", f"Cannot open port {self.core.port}: {e}\n"
                                                "Is another central app (or the mock server) running?")
            return
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.select_device("LOCK")
        self.root.after(50, self.poll)
        if self.front:
            self.root.after(1000, self._come_to_front)
        self.root.mainloop()

    def _come_to_front(self, waited=1):
        """run_all.py and DAR.exe: when all the devices are online (or after
        12 s), show this window in front of theirs, once."""
        online, _, _ = self.core.snapshot()
        if len(online) < len(self.core.catalog) and waited < 12:
            self.root.after(1000, self._come_to_front, waited + 1)
            return
        # a device is online a moment before its window is visible: stay on top for 3 s
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.focus_force()
        self.root.after(3000, lambda: self.root.attributes("-topmost", False))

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
    ap.add_argument("--front", action="store_true", help="come in front when the devices are online")
    args = ap.parse_args()
    core_args = {"port": args.port,
                 "discovery_port": None if args.no_discovery else P.DISCOVERY_PORT}
    if args.nogui:
        run_console(core_args)
    else:
        CentralWindow(core_args, args.front).run()


if __name__ == "__main__":
    main()
