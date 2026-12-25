"""Tests of the new user interface.

    python -m unittest tests.test_ui -v

The window tests really open windows (they need Tkinter and a screen); on a
computer without them they are skipped. No central app is needed.
"""

import importlib
import json
import math
import os
import sys
import time
import unittest
import zipfile
from unittest import mock

AYOUB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, AYOUB)
sys.path.insert(0, os.path.join(AYOUB, "tools"))

import protocol as P  # noqa: E402
from central_core import CentralCore, load_json  # noqa: E402

ASSETS = os.path.join(AYOUB, "smart_ui", "assets")
DEVICES = {"AC": ("ac_device", "AirConditioner"), "LIGHT": ("light_device", "SmartLighting"),
           "PURIFIER": ("purifier_device", "AirPurifier"), "VACUUM": ("vacuum_device", "RobotVacuum"),
           "WASHER": ("washer_device", "WashingMachine"), "LOCK": ("lock_device", "SmartLock"),
           "TV": ("tv_device", "SmartTV"), "CURTAIN": ("curtain_device", "SmartCurtain"),
           "FRIDGE": ("fridge_device", "SmartFridge"), "DOORBELL": ("doorbell_device", "DoorbellCamera"),
           "SPRINKLER": ("sprinkler_device", "GardenSprinkler")}


def screen():
    """True if a window can be opened here."""
    try:
        import tkinter as tk
        tk.Tk().destroy()
        return True
    except Exception:                     # no Tkinter, or no display
        return False


def close(root):
    """Close a window and forget its timers (they would print errors later)."""
    for timer in root.tk.call("after", "info"):
        root.after_cancel(timer)
    root.destroy()


HAS_SCREEN = screen()


class FileTests(unittest.TestCase):
    def test_copies_in_all_devices_are_up_to_date(self):
        import sync_devices
        self.assertEqual(sync_devices.different(), [], "run: python tools/sync_devices.py")

    def test_pictures_exist_in_every_size(self):
        from smart_ui.house import HOUSE_SCALES
        from smart_ui.theme import UI_SCALES
        for kind, scales in (("house", HOUSE_SCALES), ("ui", UI_SCALES)):
            names = [set(os.listdir(os.path.join(ASSETS, f"{kind}-{s:g}"))) for s in scales]
            for s, have in zip(scales, names):
                with self.subTest(kind=kind, scale=s):
                    self.assertEqual(have, names[0])

    def test_every_device_and_scenario_has_an_icon(self):
        have = os.listdir(os.path.join(ASSETS, "ui-1"))
        for device in P.load_catalog():
            self.assertIn(f"i24_{device}_on.png", have)
        for name in load_json("scenarios.json"):
            self.assertIn(f"i24_{name}_violet.png", have)

    def test_house_has_a_lamp_for_every_room(self):
        from smart_ui import house_map
        with zipfile.ZipFile(os.path.join(ASSETS, "house-1", "house.lit")) as z:
            lamps = json.loads(z.read("scene.json"))["lights"]
        self.assertTrue(set(house_map.LAMPS) | {"DAY", "TV", "SPILL"} == set(lamps))
        for device in P.load_catalog():
            self.assertTrue(device == "LIGHT" or device in house_map.PLACES)


class RuleMemoryTest(unittest.TestCase):
    def test_a_rule_remembers_when_why_and_the_real_answers(self):
        rule = {"name": "x", "when": "PURIFIER:AQI", "if": {"key": "value", "op": ">", "value": 150},
                "then": ["PURIFIER:SET_SPEED:3"], "enabled": True}
        core = CentralCore(port=0, discovery_port=None, rules=[rule])     # nothing is connected
        core.check_rules("PURIFIER", "AQI", "90")
        self.assertNotIn("last", rule)
        core.check_rules("PURIFIER", "AQI", "180")
        self.assertEqual(rule["last"]["cause"], "PURIFIER:AQI:180")
        self.assertEqual(rule["last"]["results"], ["E_OFFLINE"])          # not shown as a success


@unittest.skipUnless(HAS_SCREEN, "needs Tkinter and a screen")
class DeviceWindowTests(unittest.TestCase):
    """Every command of the catalog, on the real window of every device."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(AYOUB, "all_devices"))

    def open(self, device):
        module, name = DEVICES[device]
        app = getattr(importlib.import_module(module), name)()
        errors = []
        app._open_window()                                    # no network, no mainloop
        app.root.report_callback_exception = lambda *e: errors.append(e)
        return app, errors

    def test_all_commands_draw_without_error(self):
        for device, entry in P.load_catalog().items():
            with self.subTest(device=device):
                app, errors = self.open(device)
                for c in entry["commands"]:
                    values = [[p["min"], p["max"]] if p["type"] == "int" else p["options"] for p in c.get("params", [])]
                    first = values[0] if values else [""]
                    for v in first:
                        params = ",".join([str(v)] + [str(x[-1]) for x in values[1:]])
                        app.local_action(c["cmd"], params)
                        app.tick()
                        app.refresh_ui()
                        for job in list(app.win.clock.jobs.values()):
                            job(0.05)
                        app.root.update()
                close(app.root)
                self.assertEqual(errors, [])

    def test_wrong_pin_is_visible_and_the_pin_is_not(self):
        app, _ = self.open("LOCK")
        app.typed = "9876"
        app._key("OK")
        self.assertIn("E_AUTH", app.win.feedback_text.cget("text"))
        self.assertNotIn("9876", app.win.feedback_text.cget("text") + app.win.console.text.get("1.0", "end"))
        self.assertEqual(app.screen.cget("text"), "WRONG PIN")
        close(app.root)


@unittest.skipUnless(HAS_SCREEN, "needs Tkinter and a screen")
class CentralWindowTests(unittest.TestCase):
    def setUp(self):
        from central_app import CentralWindow
        self.app = CentralWindow({"port": 0, "discovery_port": None})
        self.app.select_device("LOCK")
        self.app.root.update()
        while not self.app.house.ready:
            self.app.root.update()

    def tearDown(self):
        close(self.app.root)

    def test_house_shows_only_reported_state(self):
        house, state = self.app.house, {"LIGHT": {"living": "ON", "living_brightness": "100", "living_color": "BLUE"}}
        house.update_state({"LIGHT"}, state)
        self.assertGreater(house.scene.goal["LIVING"][2], house.scene.goal["LIVING"][0])      # more blue than red
        self.assertEqual(house.scene.goal["KITCHEN"], [0, 0, 0])
        house.update_state(set(), state)                                # the lights went offline
        self.assertEqual(house.scene.goal["LIVING"], [0, 0, 0])

    def test_scenario_card_waits_for_the_real_results(self):
        panel = self.app.pages["scenarios"]
        steps = self.app.core.scenarios["HOME"]["steps"]
        panel.on_progress("HOME", 0, len(steps), "", "STARTED")
        card = panel.cards["HOME"]
        self.assertEqual(set(card.words), {"sent"})
        panel.on_progress("HOME", 3, len(steps), steps[2], "E_OFFLINE")
        self.assertEqual(card.words[2], "E_OFFLINE")
        self.assertEqual(card.words.count("OK"), 0)

    def test_every_device_can_be_selected(self):
        for device in self.app.core.catalog:
            self.app.select_device(device)
            self.app.root.update()
            self.assertEqual(self.app.pages["control"].device, device)

    def test_log_filter_does_not_change_the_log(self):
        log = self.app.core.log
        for line in ("CMD|1|AC:ON", "ERR|1|AC:E_RANGE:x", "EVT|0|AC:STATE:power=ON"):
            self.app.pages["activity"].add(log.add("IN", "AC", line))
        self.app.pages["activity"]._pick("ERR")
        text = self.app.pages["activity"].console.text.get("1.0", "end")
        self.assertIn("E_RANGE", text)
        self.assertNotIn("CMD|1", text)
        self.assertEqual(len(log.snapshot()), 3)


class NoScreenNeeded(unittest.TestCase):
    def test_vpn_address_is_not_shown(self):
        from central_core import best_ip
        self.assertEqual(best_ip("172.18.0.1", ["172.18.0.1", "10.118.104.39"]), "10.118.104.39")
        self.assertEqual(best_ip("192.168.1.20", ["10.0.0.5"]), "192.168.1.20")
        self.assertEqual(best_ip("172.20.3.4", ["172.20.3.4"]), "172.20.3.4")   # a real 172 Wi-Fi

    def test_a_late_window_catches_up_with_the_people(self):
        """The window hangs for 2.5 s while the scene changes: afterwards everybody is where they should be."""
        from smart_ui.people import NAMES, People
        module, name = DEVICES["LIGHT"]
        device = getattr(importlib.import_module(module), name)()
        device._open_window()
        self.addCleanup(close, device.root)
        start = time.monotonic()
        real = People(start - 40)
        for age, scene in ((30, "PARTY"), (0, "GOOD_NIGHT")):
            before, lasted = real.scene, start - age - real.since
            real.play(scene, start - age)
            line = P.build("EVT", 0, "SYS", "PEOPLE", f"scene={scene},before={before},lasted={lasted:.1f},age=0.0")
            device.inbox.put(("msg", P.parse(line), start - age))
        time.sleep(2.5)                                              # Tk is not running
        device._pump()
        device._people_frame(0.05)
        now = time.monotonic()
        for person in NAMES:
            a, b = real.look(person, now), device.people.look(person, now)
            self.assertLess(math.dist(a[:2], b[:2]), 10, person)     # 10 units = 0.1 s of walking
        self.assertIn("people", device.win.clock.jobs)

    def test_a_drawing_error_does_not_stop_the_clock(self):
        import tkinter as tk
        from smart_ui.animate import Clock
        root = tk.Tk()
        self.addCleanup(close, root)
        root.report_callback_exception = lambda *error: None
        clock, frames = Clock(root), []

        def job(dt):
            frames.append(dt)
            if len(frames) == 1:
                raise ValueError("a drawing error")

        clock.play("job", job)
        end = time.monotonic() + 1
        while len(frames) < 3 and time.monotonic() < end:
            root.update()
            time.sleep(0.01)
        self.assertGreaterEqual(len(frames), 3)

    def test_vacuum_moves_the_same_in_both_windows(self):
        """The device window and the central app: other speed of drawing, a
        network delay, but the robot must be at the same place."""
        import random
        from smart_ui.motion import VacuumMotion
        for seed in range(12):
            rnd = random.Random(seed)
            dev = importlib.import_module("vacuum_device").RobotVacuum(headless=True)
            dev.emit = lambda *a: None
            near, far, sent = VacuumMotion(), VacuumMotion(), []
            worst = apart = 0.0
            for ms in range(0, 90000, 10):
                if ms % 1000 == 0:
                    dev.tick()
                if ms % 7000 == 500:
                    try:
                        dev.handle(*rnd.choice((("START", ""), ("START", ""), ("PAUSE", ""), ("STOP", ""), ("DOCK", ""), ("SET_MODE", "TURBO"))))
                    except P.DeviceError:
                        pass
                sent.append((dev.status, dev.progress, dev.mode))
                if ms % 50 == 0:
                    near.step(0.05, *sent[-1])
                if ms % 70 == 0:
                    far.step(0.07, *sent[max(0, len(sent) - 5)])          # 40 ms later
                    d = math.dist(near.spot, far.spot)
                    apart = apart + 0.07 if d > 25 else 0.0
                    worst = max(worst, apart)
            self.assertLess(worst, 0.35, f"seed {seed}: the two robots were apart for {worst:.2f} s")

    def test_exe_name_chooses_the_program(self):
        import dar_app
        self.assertEqual(sorted(dar_app.DEVICES), sorted(P.load_catalog()))
        with mock.patch.object(dar_app, "FROZEN", True), mock.patch.object(sys, "argv", ["x"]):
            for exe, role in (("DAR.exe", "home"), ("DAR Central only.exe", "central"),
                              ("DAR Devices only.exe", "devices"), ("Device - AC.exe", "AC")):
                with mock.patch.object(sys, "executable", os.path.join("folder", exe)):
                    self.assertEqual(dar_app.my_role(), role)

    def test_windows_shrink_before_they_hide_each_other(self):
        from smart_ui.layout import plan
        scale, places = plan(11, 2560, 1540, 1.5, (1, 1.25, 1.5))
        self.assertEqual(scale, 1.25)
        self.assertEqual(len(set(places)), 11)
        self.assertEqual(plan(3, 2560, 1540, 1.5, (1, 1.25, 1.5))[0], 1.5)


if __name__ == "__main__":
    unittest.main()
