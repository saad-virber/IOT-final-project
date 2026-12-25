"""panels.py - the four tabs of the central app.

    ControlPanel    the devices, the state of the selected one, its commands
    ScenarioPanel   one card per scenario; the running one shows every result
    RulePanel       one card per automation rule
    ActivityPanel   every protocol message, with filters and export

Every panel gets `app` (the CentralWindow) and uses only app.send(...),
app.core and app.house. The commands and scenarios are NOT written here:
they are read from device_catalog.json, scenarios.json and rules.json.
"""

import os
import time
import tkinter as tk

import protocol as P

from . import images as I
from . import theme as T
from . import widgets as W
from .house import summary
from .theme import px

ROOM_NAMES = {"LIVING": "Living room", "KITCHEN": "Kitchen", "BEDROOM": "Bedroom", "HALL": "Hall",
              "GARDEN": "Garden", "ALL": "All rooms"}


def nice(word):
    """'FAST_COOL' -> 'Fast cool'"""
    return str(word).replace("_", " ").capitalize()


# =======================================================================
#  Control
# =======================================================================

class Tile(tk.Canvas):
    """A small device button: icon, name, online or not."""

    def __init__(self, parent, device, command):
        super().__init__(parent, width=px(58), height=px(50), bg=T.BG, highlightthickness=0, bd=0, cursor="hand2")
        self.device, self.look = device, None
        self.bind("<Button-1>", lambda e: command(device))

    def show(self, online, selected):
        look = (online, selected, self.winfo_width())
        if look == self.look:
            return
        self.look = look
        w, h = max(px(58), self.winfo_width()), px(50)
        self.delete("all")
        border = T.CYAN if selected else T.LINE if online else T.LINE_SOFT
        self.create_image(0, 0, anchor="nw", image=I.panel(w, h, px(8), "#17455a" if selected else T.RAISED if online else T.SURFACE,
                                                           T.RAISED if online else T.SURFACE, border, T.BG))
        self.create_image(w // 2, px(19), image=I.icon(self.device, 24, "on" if online else "off"))
        self.create_text(w // 2, px(40), text=self.device, fill=T.TEXT if online else T.OFF, font=T.text(9, True))
        if not online:                                       # a line through it, not only grey
            self.create_line(w // 2 - px(11), px(28), w // 2 + px(11), px(9), fill=T.OFF, width=px(2))


class ControlPanel(tk.Frame):
    # state key that shows the value of a parameter, when the names differ
    STATE_KEY = {("LOCK", "seconds"): "auto_lock", ("DOORBELL", "mode"): "night_vision"}
    UNIT = {"temp": "°C", "room": "°C", "inside": "°C", "battery": "%", "progress": "%", "volume": "%", "position": "% closed",
            "auto_lock": " s", "remaining": " s", "water_l": " L"}
    LABEL = {"pm25": "PM2.5", "water_l": "Water used", "wrong": "Wrong PINs", "room": "Room now", "temp": "Target"}

    def __init__(self, parent, app):
        super().__init__(parent, bg=T.BG)
        self.app, self.device, self.room = app, None, "LIVING"
        self.online, self.states = set(), {}
        grid = tk.Frame(self, bg=T.BG)
        grid.pack(fill="x")
        self.tiles = {}
        for i, device in enumerate(app.core.catalog):
            t = self.tiles[device] = Tile(grid, device, app.select_device)
            t.grid(row=i // 6, column=i % 6, sticky="ew", padx=(0 if i % 6 == 0 else px(4), 0), pady=(0, px(4)))
            t.bind("<Configure>", lambda e: self._show_tiles())
            grid.columnconfigure(i % 6, weight=1, uniform="t")

        # typed commands stay at the bottom, always visible
        box = tk.Frame(self, bg=T.BG)
        box.pack(side="bottom", fill="x", pady=(px(6), 0))
        self.answer_icon = tk.Label(box, bg=T.BG, bd=0, image=I.icon("wait", 14, "dim"))
        self.answer_icon.grid(row=0, column=0, sticky="nw", pady=px(3))
        self.answer = W.label(box, "No command sent yet", color=T.MUTED, font=T.mono(11), anchor="w", justify="left",
                              wraplength=px(360), height=2)
        self.answer.grid(row=0, column=1, columnspan=2, sticky="ew", padx=(px(6), 0))
        self.typed = tk.StringVar(value="LIGHT:SET_BRIGHTNESS:LIVING,70")
        W.Entry(box, self.typed, self._send_typed).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(4), 0))
        W.Button(box, "SEND", self._send_typed, kind="primary", width=64).grid(row=1, column=2, padx=(px(6), 0), pady=(px(4), 0))
        box.columnconfigure(1, weight=1)

        self.scroll = W.Scroll(self)
        self.scroll.pack(fill="both", expand=True, pady=(px(4), 0))
        self.watch = []                 # functions(state) that update the controls

    # ------------------------------------------------ the selected device --
    def select(self, device, room=None):
        self.device = device
        self.room = room or self.room
        self._build()
        self._show_tiles()
        self._show_device()

    def _build(self):
        """Make the controls of one device from the catalog."""
        for child in self.scroll.body.winfo_children():
            child.destroy()
        self.watch, self.values = [], {}
        entry = self.app.core.catalog[self.device]
        card = W.Card(self.scroll.body)
        card.pack(fill="x")
        head = W.row(card.body)
        self.big_icon = tk.Label(head, bg=T.RAISED, bd=0)
        self.big_icon.pack(side="left", padx=(0, px(10)))
        names = tk.Frame(head, bg=T.RAISED)
        names.pack(side="left")
        W.label(names, entry["name"], 15, bold=True).pack(anchor="w")
        W.label(names, ROOM_NAMES.get(entry["room"], nice(entry["room"])), 11, T.MUTED).pack(anchor="w")
        self.pill = W.Pill(head)
        self.pill.pack(side="right")
        self.headline = W.label(card.body, "", font=T.display(20), anchor="w")
        self.headline.pack(fill="x", pady=(px(8), px(2)))
        self.facts = tk.Frame(card.body, bg=T.RAISED)
        self.facts.pack(fill="x")

        box = tk.Frame(self.scroll.body, bg=T.BG)
        box.pack(fill="x", pady=(px(8), 0))
        commands = [c for c in entry["commands"] if c["cmd"] != "STATUS"]
        if any(p["name"] == "room" for c in commands for p in c.get("params", [])):
            self._room_controls(box, commands)
            commands = [c for c in commands if not c.get("params")]
        simple = [c for c in commands if not c.get("params")]
        for c in commands:
            if c.get("params"):
                self._param_control(box, c)
        self._buttons(box, simple + [{"cmd": "STATUS", "label": "Refresh"}])

    def _buttons(self, box, commands):
        """Commands without parameters: ON, OFF, START, OPEN ..."""
        grid = tk.Frame(box, bg=T.BG)
        grid.pack(fill="x", pady=px(4))
        for i, c in enumerate(commands):
            b = W.Button(grid, c["label"], lambda cmd=c["cmd"]: self._send(cmd), height=32, width=40)
            b.grid(row=i // 3, column=i % 3, sticky="ew", padx=(0 if i % 3 == 0 else px(5), 0), pady=(0, px(5)))
            grid.columnconfigure(i % 3, weight=1, uniform="b")
            if c["cmd"] in ("ON", "OFF"):
                self.watch.append(lambda s, b=b, cmd=c["cmd"]: b.config_state(selected=s.get("power") == cmd))

    def _param_control(self, box, c):
        """One command with one parameter: a slider, a choice, or a text field."""
        p, cmd = c["params"][0], c["cmd"]
        key = self.STATE_KEY.get((self.device, p["name"]), p["name"])
        row = W.line(box, c["label"].split()[0], width=12)
        if p["type"] == "choice":
            w = W.Choice(row, p["options"], lambda v: self._send(cmd, v), labels={o: nice(o) for o in p["options"]})
            self.watch.append(lambda s: w.show(s.get(key)))
        elif p["max"] - p["min"] > 1000:                    # the PIN: type it, do not slide it
            text = tk.StringVar()
            W.Button(row, "SEND PIN", lambda: self._send(cmd, text.get().strip()), width=84).pack(side="right", padx=(px(6), 0))
            w = W.Entry(row, text, lambda: self._send(cmd, text.get().strip()))
        elif p["max"] <= 9:
            w = W.Choice(row, range(p["min"], p["max"] + 1), lambda v: self._send(cmd, v))
            self.watch.append(lambda s: w.show(s.get(key)))
        else:
            unit = p.get("unit", "")
            w = W.Slider(row, p["min"], p["max"], lambda v: self._send(cmd, v), unit if len(unit) < 3 else " " + unit if unit == "min" else "%")
            w.show(p.get("default", p["min"]))
            self.watch.append(lambda s: s.get(key, "").lstrip("-").isdigit() and w.show(s[key]))
        w.pack(fill="x")

    def _room_controls(self, box, commands):
        """LIGHT: choose a room, then power, brightness and color of that room."""
        rooms = next(p["options"] for c in commands for p in c.get("params", []) if p["name"] == "room")
        pick = W.Choice(W.line(box, "Room", width=12), rooms, self._pick_room, labels={r: nice(r) for r in rooms})
        pick.pack(fill="x")
        self.watch.append(lambda s: pick.show(self.room))
        for c in commands:
            others = [p for p in c.get("params", []) if p["name"] != "room"]
            if not others:
                continue
            p, cmd = others[0], c["cmd"]
            row = W.line(box, c["label"], width=12)
            if p["type"] == "choice":
                w = W.Choice(row, p["options"], lambda v, cmd=cmd: self._send(cmd, f"{self.room},{v}"), dots=T.LAMP, size=10,
                             labels={o: nice(o) for o in p["options"]})
                self.watch.append(lambda s, w=w, k=p["name"]: w.show(s.get(f"{self.room.lower()}_{k}")))
            else:
                w = W.Slider(row, p["min"], p["max"], lambda v, cmd=cmd: self._send(cmd, f"{self.room},{v}"), p.get("unit", ""), T.AMBER)
                self.watch.append(lambda s, w=w, k=p["name"]: w.show(s.get(f"{self.room.lower()}_{k}", 0)))
            w.pack(fill="x")
        power = W.Choice(W.line(box, "Power", width=12), ("ON", "OFF"), lambda v: self._send(v, self.room))
        power.pack(fill="x")
        self.watch.append(lambda s: power.show(s.get(self.room.lower())))

    def _pick_room(self, room):
        self.room = room
        self.app.house.select(self.device, room)
        self._show_device()

    # --------------------------------------------------------------- live --
    def refresh(self, online, states):
        self.online, self.states = online, states
        self._show_tiles()
        self._show_device()

    def _show_tiles(self):
        for device, tile in self.tiles.items():
            tile.show(device in self.online, device == self.device)

    def _show_device(self):
        if not self.device:
            return
        on = self.device in self.online
        state = self.states.get(self.device, {}) if on else {}
        self.big_icon.configure(image=I.icon(self.device, 36, "on" if on else "off"))
        self.pill.show("ONLINE" if on else "OFFLINE", T.GREEN if on else T.RED, "link" if on else "offline")
        if state:
            text, color = summary(self.device, state)
            self.headline.config(text=text[:1].upper() + text[1:], fg=T.blend(color, "#ffffff", 0.35))
        else:
            self.headline.config(text="Waiting for its state" if on else "Not connected", fg=T.FAINT)
        self._show_facts(state)
        for update in self.watch:
            update(state)

    def _show_facts(self, state):
        """All the values the device reported, two per line."""
        if self.device == "LIGHT":
            room = self.room.lower()
            state = {k: v for k, v in state.items() if k.startswith(room)}
            state = {k[len(room) + 1:] or "power": v for k, v in state.items()}
        if list(self.values) != list(state):
            for child in self.facts.winfo_children():
                child.destroy()
            self.values = {}
            for i, key in enumerate(state):
                cell = tk.Frame(self.facts, bg=T.RAISED)
                cell.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, px(10)), pady=px(1))
                self.facts.columnconfigure(i % 2, weight=1, uniform="f")
                W.label(cell, self.LABEL.get(key, nice(key)), 11, T.FAINT).pack(side="left")
                self.values[key] = W.label(cell, "", 11, bold=True)
                self.values[key].pack(side="right")
        for key, value in state.items():
            unit = "" if self.device == "LIGHT" else self.UNIT.get(key, "")
            text = f"{value}{'%' if key == 'brightness' else unit}"
            if self.values[key].cget("text") != text:
                self.values[key].config(text=text)

    # ------------------------------------------------------------ sending --
    def _send(self, command, params=""):
        self._send_body(P.build("CMD", 0, self.device, command, params).split("|", 2)[2])

    def _send_typed(self):
        text = self.typed.get().strip()
        try:
            m = P.parse_body(text)
        except P.ProtocolError as e:
            self._answer(f"E_FORMAT  {e}", False)
            return
        self._send_body(P.build("CMD", 0, m.device, m.command, m.params).split("|", 2)[2])

    def _send_body(self, body):
        self.answer_icon.config(image=I.icon("wait", 14, "on"))
        self.answer.config(text=f"{body}\nwaiting for the answer", fg=T.MUTED)
        self.app.send(body)

    def show_result(self, body, r):
        self._answer(f"{body}\n{'ACK' if r.ok else 'ERR'} {r.code}  {'' if r.ok else r.detail}", r.ok)

    def _answer(self, text, ok):
        self.answer_icon.config(image=I.icon("ok" if ok else "bad", 14, "good" if ok else "bad"))
        self.answer.config(text=text, fg=T.GREEN if ok else T.RED)


# =======================================================================
#  Scenarios
# =======================================================================

WORDS = {     # result of a step: (icon, icon color, text color)
    "OK": ("ok", "good", T.GREEN), "E_OFFLINE": ("offline", "amber", T.AMBER), "SKIPPED": ("bad", "dim", T.FAINT),
    "waiting": ("wait", "dim", T.FAINT), "sent": ("wait", "on", T.CYAN),
}


class ScenarioCard(W.Card):
    def __init__(self, parent, name, scenario, run):
        super().__init__(parent)
        self.name, self.scenario = name, scenario
        head = W.row(self.body)
        tk.Label(head, image=I.icon(name, 24, "violet"), bg=T.RAISED, bd=0).pack(side="left", padx=(0, px(9)))
        W.label(head, nice(name), 13, bold=True).pack(side="left")
        together = scenario.get("mode") == "parallel"
        W.label(head, f"{len(scenario['steps'])} commands, {'all together' if together else 'one by one'}", 10, T.FAINT).pack(
            side="left", padx=px(8), pady=(px(2), 0))
        self.button = W.Button(head, "RUN", lambda: run(name), kind="violet", width=58, height=28)
        self.button.pack(side="right")
        text = scenario.get("description", "")
        W.label(self.body, text, 11, T.MUTED, anchor="w", justify="left", wraplength=px(340)).pack(fill="x", pady=(px(3), 0))
        self.result = W.label(self.body, "", 11, bold=True, anchor="w")
        self.steps_box = tk.Frame(self.body, bg=T.RAISED)
        self.rows = []

    def start(self):
        """Open the card: a progress bar and one line per command."""
        for child in self.steps_box.winfo_children():
            child.destroy()
        self.result.pack(fill="x", pady=(px(7), px(3)))
        self.steps_box.pack(fill="x")
        self.bar = W.Bar(self.steps_box, 6)
        self.bar.pack(fill="x", pady=(0, px(5)))
        self.rows, self.words = [], []
        together = self.scenario.get("mode") == "parallel"
        for body in self.scenario["steps"]:
            row = W.row(self.steps_box, 1)
            icon = tk.Label(row, bg=T.RAISED, bd=0)
            icon.pack(side="left", padx=(0, px(7)))
            must = "  (required)" if body in self.scenario.get("required", []) else ""
            W.label(row, body + must, font=T.mono(11), anchor="w").pack(side="left")
            word = W.label(row, "", 11, bold=True)
            word.pack(side="right")
            self.rows.append((icon, word))
            self.words.append("")
        for i in range(len(self.rows)):
            self.step(i, "sent" if together or i == 0 else "waiting")
        self.outline(T.VIOLET)
        self.progress()

    def step(self, i, word):
        icon, color, ink = WORDS.get(word, ("bad", "bad", T.RED))
        self.words[i] = word
        self.rows[i][0].config(image=I.icon(icon, 14, color))
        self.rows[i][1].config(text=word, fg=ink)
        if word not in ("sent", "waiting", "SKIPPED") and i + 1 < len(self.rows) and self.words[i + 1] == "waiting":
            self.step(i + 1, "sent")

    def progress(self):
        done = sum(w not in ("sent", "waiting") for w in self.words)
        bad = [w for w in self.words if w not in ("sent", "waiting", "OK")]
        color = T.VIOLET if not bad else T.AMBER if set(bad) == {"E_OFFLINE"} else T.RED
        self.bar.show(done / len(self.words), color)
        self.result.config(text=f"Running: {done} of {len(self.words)} answered", fg=T.TEXT)
        return done

    def finish(self, text):
        bad = text.startswith("STOPPED") or "failed" in text
        color = T.RED if bad else T.AMBER if "offline" in text else T.GREEN
        self.result.config(text=f"{text}   at {time.strftime('%H:%M:%S')}", fg=color)
        self.bar.show(self.bar.share, color)
        self.outline(color)
        return color

    def close(self):
        """Fold the steps away (another scenario starts); the last result stays."""
        self.steps_box.pack_forget()
        self.outline(T.LINE)


class ScenarioPanel(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=T.BG)
        self.app, self.running = app, None
        W.label(self, "One click sends several commands. Every result below is the real answer of the device.", 11, T.MUTED,
                wraplength=px(380), justify="left", anchor="w").pack(fill="x", pady=(0, px(6)))
        self.scroll = W.Scroll(self)
        self.scroll.pack(fill="both", expand=True)
        self.cards = {}
        for name, scenario in app.core.scenarios.items():
            self.cards[name] = ScenarioCard(self.scroll.body, name, scenario, app.core.run_scenario)
            self.cards[name].pack(fill="x", pady=(0, px(7)))
        self.open_card = None

    def on_progress(self, name, step, total, body, word):
        """Called for every scenario message of the core."""
        card = self.cards.get(name)
        if card is None:
            return
        if word == "STARTED":
            if self.open_card and self.open_card is not card:
                self.open_card.close()
            self.open_card, self.running = card, name
            card.start()
            for c in self.cards.values():               # one scenario at a time
                c.button.config_state(enabled=False, text="..." if c is card else "RUN")
            self.scroll.reveal(card)
            self.app.house.caption(f"{nice(name).upper()}   0 of {total}")
        elif name != self.running:
            return
        elif word == "WAITING":
            self.app.house.caption(f"{nice(name).upper()}   the door locks when everybody is out")
        elif word.startswith(("DONE", "STOPPED")):
            color = card.finish(word)
            for c in self.cards.values():
                c.button.config_state(enabled=True, text="RUN")
            self.running = None
            self.app.house.caption(f"{nice(name).upper()}   {word}", color)
            self.app.root.after(6000, lambda: self.running is None and self.app.house.caption(""))
        else:
            card.step(step - 1, word)
            self.app.house.caption(f"{nice(name).upper()}   {card.progress()} of {total}")


# =======================================================================
#  Rules
# =======================================================================

class RulePanel(tk.Frame):
    OPS = {"==": "is", "!=": "is not", ">": "is above", "<": "is below", ">=": "is at least", "<=": "is at most"}

    def __init__(self, parent, app):
        super().__init__(parent, bg=T.BG)
        self.app = app
        W.label(self, "When a device reports an event, the central app sends these commands by itself.", 11, T.MUTED,
                wraplength=px(380), justify="left", anchor="w").pack(fill="x", pady=(0, px(6)))
        self.scroll = W.Scroll(self)
        self.scroll.pack(fill="both", expand=True)
        self.cards = [self._card(rule) for rule in app.core.rules]
        self.flash = None
        self.refresh()

    def _card(self, rule):
        card = W.Card(self.scroll.body)
        card.pack(fill="x", pady=(0, px(7)))
        head = W.row(card.body)
        W.label(head, rule["name"].replace("->", "\u2192"), 13, bold=True).pack(side="left")
        switch = W.Button(head, "", lambda: self._toggle(rule), icon="power", width=64, height=26)
        switch.pack(side="right")
        device = rule["when"].split(":")[0]
        row = W.line(card.body, "When", 1)
        tk.Label(row, image=I.icon(device, 24, "dim"), bg=T.RAISED, bd=0).pack(side="left", padx=(0, px(6)))
        W.label(row, rule["when"], font=T.mono(11), color=T.AMBER).pack(side="left")
        cond = rule.get("if")
        text = f"{cond['key']} {self.OPS.get(cond.get('op', '=='), cond.get('op'))} {cond['value']}" if cond else "always"
        W.label(W.line(card.body, "If", 1), text, font=T.mono(11), color=T.TEXT if cond else T.FAINT).pack(side="left")
        row = W.line(card.body, "Then", 1)
        column = tk.Frame(row, bg=T.RAISED)
        column.pack(side="left", fill="x", expand=True)
        results = []
        for body in rule["then"]:
            r = W.row(column)
            W.label(r, body, font=T.mono(11), color=T.CYAN).pack(side="left")
            results.append(W.label(r, "", 11, bold=True))
            results[-1].pack(side="right")
        last = W.label(card.body, "", 11, T.FAINT, anchor="w", justify="left", wraplength=px(340))
        last.pack(fill="x", pady=(px(4), 0))
        return rule, card, switch, results, last

    def _toggle(self, rule):
        rule["enabled"] = not rule.get("enabled", True)
        self.refresh()

    def _flash_end(self, rule):
        if self.flash is rule:
            self.flash = None
            self.refresh()

    def refresh(self, fired=None):
        """fired = the rule that fired just now: its card lights up for 2.5 s."""
        if fired is not None:
            self.flash = fired
            self.app.root.after(2500, self._flash_end, fired)
            self.scroll.reveal(next(card for rule, card, *_ in self.cards if rule is fired))
        for rule, card, switch, results, last in self.cards:
            on = rule.get("enabled", True)
            switch.config_state(selected=on, text="ON" if on else "OFF")
            card.outline(T.AMBER if rule is self.flash else T.LINE if on else T.LINE_SOFT)
            info = rule.get("last")
            if info:
                n = rule.get("fired", 0)
                last.config(text=f"Fired {n} time{'s' if n > 1 else ''}, last at {info['time']} by {info['cause']}", fg=T.MUTED)
                for label, code in zip(results, info["results"]):
                    label.config(text=code or "sent", fg=T.CYAN if code is None else T.GREEN if code == "OK" else T.RED)
            else:
                last.config(text="Not fired yet" if on else "Switched off", fg=T.FAINT)


# =======================================================================
#  Activity
# =======================================================================

def category(e):
    """Group of a log entry: CMD, ACK, ERR, EVT, or LINK (connection changes)."""
    if e["direction"] == "INFO":
        text = e["line"]
        if any(w in text for w in ("connect", "online", "discovery", "listening")):
            return "LINK"
        return "ERR" if " failed: " in text else "NOTE"
    return "LINK" if e["kind"] == "HELLO" or e["params"] == "registered" else e["kind"]


class ActivityPanel(tk.Frame):
    KINDS = ("ALL", "CMD", "ACK", "ERR", "EVT", "LINK")
    NAMES = {"ALL": "All", "CMD": "Commands", "ACK": "Answers", "ERR": "Errors", "EVT": "Events", "LINK": "Links"}
    COLOR = {"CMD": "CMD", "ACK": "ACK", "ERR": "ERR", "EVT": "EVT", "LINK": "HELLO", "NOTE": "INFO"}
    ARROW = {"IN": "\u2190", "OUT": "\u2192", "INFO": "\u2022"}

    def __init__(self, parent, app):
        super().__init__(parent, bg=T.BG)
        self.app, self.kind, self.states = app, "ALL", False
        self.filter_row = W.Choice(self, self.KINDS, self._pick, labels=self.NAMES, height=26, size=10, per_row=6)
        self.filter_row.pack(fill="x")
        row = W.row(self, px(6))
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *a: self.reload())
        W.label(row, "Find", 11, T.FAINT).pack(side="left", padx=(0, px(6)))
        W.Entry(row, self.search, width=12).pack(side="left", fill="x", expand=True)
        # "EVT STATE" lines come every second from some devices: hidden here at
        # first, but always kept in the log and in the exports
        self.state_btn = W.Button(row, "State updates", self._toggle_states, height=26, size=10)
        self.state_btn.pack(side="left", padx=(px(6), 0))
        self.wide_btn = W.Button(row, "Wide", self._wide, icon="expand", height=26, size=10)
        self.wide_btn.pack(side="left", padx=(px(6), 0))
        foot = tk.Frame(self, bg=T.BG)
        foot.pack(side="bottom", fill="x", pady=(px(6), 0))
        W.Button(foot, "Export CSV", lambda: self._export("csv")).pack(side="right")
        W.Button(foot, "Export XML", lambda: self._export("xml")).pack(side="right", padx=px(6))
        self.count = W.label(foot, "", 11, T.FAINT)
        self.count.pack(side="left")
        self.console = W.Console(self, height=10, size=11)
        self.console.text.configure(spacing3=px(3))
        self.console.text.tag_configure("hang", lmargin2=px(76))
        self.console.pack(fill="both", expand=True)
        self.shown = 0
        self.filter_row.show("ALL")

    def _visible(self, e):
        kind = category(e)
        if not self.states and e["kind"] == "EVT" and e["command"] == "STATE":
            return False
        if self.kind != "ALL" and kind != self.kind:
            return False
        want = self.search.get().strip().upper()
        return want in f"{e['time']} {e['peer']} {e['line']}".upper()

    def add(self, e):
        if self._visible(e):
            kind = category(e)
            self.console.add((e["time"][11:] + " ", ("time", "hang")), (self.ARROW.get(e["direction"], " ") + " ", ("bright", "hang")),
                             (f"{e['peer']:<9} ", ("bright", "hang")), (f"{kind:<4} " if e["direction"] == "INFO" else "", ("dim", "hang")),
                             (e["line"], (self.COLOR.get(kind, "dim"), "hang")))
            self.shown += 1
        self.count.config(text=f"{self.shown} shown of {len(self.app.core.log.entries)} recorded")

    def reload(self):
        """The filter changed: fill the console again from the recorded log."""
        self.console.clear()
        self.shown = 0
        for e in [e for e in self.app.core.log.snapshot() if self._visible(e)][-600:]:
            self.add(e)
        self.console.text.see("end")

    def opened(self):
        """The tab was opened: show the newest message."""
        self.update_idletasks()
        self.console.text.see("end")

    def _pick(self, kind):
        self.kind = kind
        self.filter_row.show(kind)
        self.reload()

    def _toggle_states(self):
        self.states = not self.states
        self.state_btn.config_state(selected=self.states)
        self.reload()

    def _wide(self):
        self.app.wide(not self.app.is_wide)

    def _export(self, kind):
        from tkinter import filedialog
        from central_core import LOG_DIR as folder
        os.makedirs(folder, exist_ok=True)
        path = filedialog.asksaveasfilename(
            initialdir=folder, defaultextension=f".{kind}", initialfile=time.strftime(f"log_%Y%m%d_%H%M%S.{kind}"),
            filetypes=[(kind.upper(), f"*.{kind}")])
        if path:
            log = self.app.core.log
            n = log.export_xml(path) if kind == "xml" else log.export_csv(path)
            self.app.core.info(f"exported {n} messages to {path}")
