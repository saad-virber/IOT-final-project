"""Integration tests: a real central app + real devices + a fake Godot, over TCP.

This is the "verification tests showing message exchange and scenario
execution" the brief asks from the protocol student.

    python -m unittest discover tests -v

Everything runs in one process on a free port (port 0 = the OS picks one),
so it does not disturb a central app that is already running on 5000.
"""

import json
import os
import socket
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import protocol as P  # noqa: E402
from central_core import CentralCore, load_json, rule_matches, scenario_summary  # noqa: E402
from lock_device import SmartLock  # noqa: E402
from sim_devices import LOGIC, SimDevice  # noqa: E402


class FakeViewer:
    """A tiny TCP client that behaves like Godot (VIEW3D)."""

    def __init__(self, port, name="VIEW3D"):
        self.sock = socket.create_connection(("127.0.0.1", port))
        self.sock.settimeout(0.2)
        self.buf = P.LineBuffer()
        self.lines = []
        self.send(f"HELLO|0|{name}:REGISTER:v1")

    def send(self, line):
        self.sock.sendall(P.encode(line))

    def wait_for(self, predicate, timeout=4.0):
        """Read until a line matches predicate(Message). Returns it or None."""
        end = time.time() + timeout
        while time.time() < end:
            for i, line in enumerate(self.lines):
                m = P.parse(line)
                if predicate(m):
                    del self.lines[: i + 1]
                    return m
            try:
                self.lines += self.buf.feed(self.sock.recv(65536))
            except socket.timeout:
                pass
        return None

    def reply_to(self, msg_id, timeout=4.0):
        return self.wait_for(lambda m: m.kind in ("ACK", "ERR") and m.id == msg_id, timeout)

    def close(self):
        self.sock.close()


def run_device_in_thread(dev):
    """Start a headless device and pump it in a background thread."""
    dev.conn.start()

    def loop():
        while dev.conn.running:
            dev.pump()
            time.sleep(0.05)

    threading.Thread(target=loop, daemon=True).start()
    return dev


class IntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = CentralCore(port=0, discovery_port=None)
        cls.core.start()
        port = cls.core.port
        cls.lock = run_device_in_thread(SmartLock("127.0.0.1", port, headless=True))
        cls.lock.log = lambda text: None          # keep the test output clean
        cls.others = []
        for name in ("LIGHT", "AC", "TV", "CURTAIN"):
            d = SimDevice(LOGIC[name](), "127.0.0.1", port, headless=True)
            d.log = lambda text: None
            cls.others.append(run_device_in_thread(d))
        end = time.time() + 5
        while time.time() < end and len(cls.core.snapshot()[0]) < 5:
            time.sleep(0.05)

    @classmethod
    def tearDownClass(cls):
        for d in [cls.lock] + cls.others:
            d.conn.stop()
        cls.core.stop()

    def setUp(self):
        self.v = FakeViewer(self.core.port)
        self.assertIsNotNone(self.v.wait_for(lambda m: m.kind == "ACK" and m.params == "registered"))

    def tearDown(self):
        self.v.close()

    # ------------------------------------------------------------------
    def test_01_devices_registered(self):
        online = self.core.snapshot()[0]
        self.assertTrue({"LOCK", "LIGHT", "AC"} <= online, online)

    def test_02_viewer_gets_full_picture(self):
        v = FakeViewer(self.core.port, "REMOTE")
        # same order as the catalog: ... WASHER, LOCK ...
        offline = v.wait_for(lambda m: m.device == "WASHER" and m.command == "OFFLINE")
        lock_state = v.wait_for(lambda m: m.device == "LOCK" and m.command == "STATE")
        v.close()
        self.assertIsNotNone(lock_state)
        self.assertIn("state=", lock_state.params)
        self.assertIsNotNone(offline, "a device that is not running must be reported OFFLINE")

    def test_03_command_routed_with_same_id(self):
        self.v.send("CMD|7|AC:SET_TEMP:22")
        r = self.v.reply_to(7)
        self.assertEqual((r.kind, r.device, r.command), ("ACK", "AC", "OK"))
        self.assertIn("temp=22", r.params)

    def test_04_id_remap_two_clients_same_id(self):
        other = FakeViewer(self.core.port, "REMOTE")
        other.wait_for(lambda m: m.params == "registered")
        self.v.send("CMD|5|TV:SET_CHANNEL:4")
        other.send("CMD|5|AC:SET_TEMP:26")
        mine, theirs = self.v.reply_to(5), other.reply_to(5)
        other.close()
        self.assertEqual(mine.device, "TV")       # each one gets ITS answer
        self.assertEqual(theirs.device, "AC")

    def test_05_errors(self):
        cases = {11: ("CMD|11|AC:SET_TEMP:99", "E_RANGE"),
                 12: ("CMD|12|AC:FLY", "E_UNKNOWN_CMD"),
                 13: ("CMD|13|FOO:ON", "E_UNKNOWN_DEVICE"),
                 14: ("CMD|14|WASHER:START:QUICK", "E_OFFLINE"),
                 15: ("CMD|15|LIGHT:ON:GARAGE", "E_BAD_PARAM")}
        for msg_id, (line, code) in cases.items():
            self.v.send(line)
        for msg_id, (line, code) in cases.items():
            with self.subTest(line=line):
                r = self.v.reply_to(msg_id)
                self.assertEqual((r.kind, r.command), ("ERR", code))

    def test_06_bad_format(self):
        self.v.send("this is not a protocol line")
        r = self.v.wait_for(lambda m: m.kind == "ERR" and m.command == "E_FORMAT")
        self.assertIsNotNone(r)

    def test_07_state_broadcast_after_ack(self):
        self.v.send("CMD|20|CURTAIN:SET_POSITION:50")
        self.assertEqual(self.v.reply_to(20).kind, "ACK")
        st = self.v.wait_for(lambda m: m.device == "CURTAIN" and m.command == "STATE")
        self.assertIsNotNone(st)

    def test_08_ping_pong(self):
        self.v.send("PING|0|SYS:PING")
        self.assertIsNotNone(self.v.wait_for(lambda m: m.kind == "PONG"))

    def test_09_lock_pin_and_rule(self):
        self.v.send("CMD|30|LOCK:LOCK")
        self.v.reply_to(30)
        self.v.send("CMD|31|LOCK:KEYPAD:1234")
        r = self.v.reply_to(31)
        self.assertEqual(r.kind, "ACK")
        self.assertIn("state=UNLOCKED", r.params)
        ev = self.v.wait_for(lambda m: m.device == "LOCK" and m.command == "UNLOCKED")
        self.assertEqual(P.kv_decode(ev.params)["source"], "KEYPAD")
        # rule "Welcome light": LOCK:UNLOCKED -> LIGHT:ON:HALL
        light = self.v.wait_for(lambda m: m.device == "LIGHT" and m.command == "STATE"
                                and P.kv_decode(m.params).get("hall") == "ON")
        self.assertIsNotNone(light, "the rule should switch the hall light on")

    def test_10_lock_lockout_after_3_wrong_pins(self):
        for i in range(3):
            self.v.send(f"CMD|{40 + i}|LOCK:KEYPAD:0000")
            self.assertEqual(self.v.reply_to(40 + i).command, "E_AUTH")
        alarm = self.v.wait_for(lambda m: m.device == "LOCK" and m.command == "ALARM")
        self.assertIsNotNone(alarm)
        self.v.send("CMD|43|LOCK:KEYPAD:1234")         # even the right PIN is refused
        r = self.v.reply_to(43)
        self.assertEqual((r.kind, r.command), ("ERR", "E_STATE"))
        self.lock.blocked_for = 0                      # end the lockout for other tests

    def test_11_sys_commands(self):
        self.v.send("CMD|50|SYS:LIST")
        r = self.v.reply_to(50)
        self.assertIn("LOCK=ONLINE", r.params)
        self.assertIn("WASHER=OFFLINE", r.params)

    def test_12_scenario_parallel(self):
        self.v.send("CMD|60|SYS:RUN_SCENARIO:MOVIE")
        self.assertEqual(self.v.reply_to(60).kind, "ACK")
        done = self.v.wait_for(lambda m: m.command == "SCENARIO_DONE", timeout=8)
        self.assertEqual(P.kv_decode(done.params), {"scenario": "MOVIE", "ok": "5", "failed": "0"})

    def test_13_scenario_sequential_continue_on_error(self):
        # the purifier and the vacuum are not running here: only THEIR steps fail
        results = self.core._scenario_worker("LEAVE_HOME")
        self.assertEqual([r.code for r in results],
                         ["OK", "OK", "E_OFFLINE", "OK", "OK", "OK", "E_OFFLINE"])
        self.assertEqual(scenario_summary(results), "DONE 5/7 OK, 2 offline")

    def test_14_scenario_stop_on_error(self):
        sc = {"mode": "sequential", "on_error": "stop", "delay": 0,
              "steps": ["AC:ON", "WASHER:START", "TV:ON"]}
        self.core.scenarios["TEST_STOP"] = sc
        results = self.core._scenario_worker("TEST_STOP")
        self.assertEqual([r.code for r in results], ["OK", "E_OFFLINE", "SKIPPED"])

    def test_14b_offline_device_does_not_block_good_night(self):
        # DOORBELL is offline, the step after it must still run
        results = self.core._scenario_worker("GOOD_NIGHT")
        self.assertEqual([r.code for r in results], ["OK", "OK", "OK", "OK", "E_OFFLINE", "OK"])

    def test_14c_required_step_failure_stops(self):
        # WASHER is offline and required: nothing after it may run
        self.core.scenarios["TEST_REQUIRED"] = {
            "mode": "sequential", "required": ["WASHER:START:QUICK"], "delay": 0,
            "steps": ["DOORBELL:RING", "WASHER:START:QUICK", "AC:ON"]}
        done = []
        self.core.notify = lambda kind, data: done.append(data[4]) if kind == "scenario" else None
        try:
            results = self.core._scenario_worker("TEST_REQUIRED")
        finally:
            self.core.notify = lambda *a: None
        self.assertEqual([r.code for r in results], ["E_OFFLINE", "E_OFFLINE", "SKIPPED"])
        self.assertEqual(done[-1], "STOPPED 0/3 OK (WASHER:START:QUICK E_OFFLINE)")

    def test_14d_one_scenario_at_a_time(self):
        self.core.scenarios["TEST_SLOW"] = {"mode": "sequential", "delay": 0.5, "steps": ["AC:ON", "AC:OFF"]}
        self.assertTrue(self.core.run_scenario("TEST_SLOW"))
        self.v.send("CMD|65|SYS:RUN_SCENARIO:MOVIE")
        r = self.v.reply_to(65)
        self.assertEqual((r.kind, r.command), ("ERR", "E_STATE"))
        end = time.time() + 5
        while self.core.active_scenario and time.time() < end:
            time.sleep(0.05)
        self.assertIsNone(self.core.active_scenario)

    def test_15_timeout(self):
        # a device that registers but never answers
        silent = socket.create_connection(("127.0.0.1", self.core.port))
        silent.sendall(P.encode("HELLO|0|FRIDGE:REGISTER:v1"))
        time.sleep(0.3)
        self.v.send("CMD|70|FRIDGE:OPEN_DOOR")
        r = self.v.reply_to(70, timeout=6)
        silent.close()
        self.assertEqual((r.kind, r.command), ("ERR", "E_TIMEOUT"))

    def test_16_device_disconnect_reports_offline(self):
        d = SimDevice(LOGIC["SPRINKLER"](), "127.0.0.1", self.core.port, headless=True)
        d.log = lambda text: None
        run_device_in_thread(d)
        self.assertIsNotNone(self.v.wait_for(lambda m: m.device == "SPRINKLER" and m.command == "ONLINE"))
        d.conn.stop()
        self.assertIsNotNone(self.v.wait_for(lambda m: m.device == "SPRINKLER" and m.command == "OFFLINE"))

    def test_17_log_export(self):
        import tempfile
        import xml.etree.ElementTree as ET
        folder = tempfile.mkdtemp()
        n_csv = self.core.log.export_csv(os.path.join(folder, "log.csv"))
        n_xml = self.core.log.export_xml(os.path.join(folder, "log.xml"))
        root = ET.parse(os.path.join(folder, "log.xml")).getroot()
        self.assertGreater(n_csv, 10)
        self.assertEqual(int(root.get("count")), n_xml)
        self.assertTrue(root.findall("message[@kind='CMD']"))


class ScenarioFileTest(unittest.TestCase):
    def test_every_step_is_valid(self):
        """A typing mistake in scenarios.json is found here, not in the demo."""
        catalog, scenarios = P.load_catalog(), load_json("scenarios.json")
        for name, sc in scenarios.items():
            for body in sc["steps"]:
                with self.subTest(scenario=name, step=body):
                    m = P.parse_body(body)
                    P.check_against_catalog(catalog, m.device, m.command, m.params)
            for body in sc.get("required", []):
                self.assertIn(body, sc["steps"])
                self.assertEqual(sc["mode"], "sequential")

    def test_catalog_lists_the_same_scenarios(self):
        with open(P.CATALOG_PATH, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["scenarios"], list(load_json("scenarios.json")))


class RuleTest(unittest.TestCase):
    def test_conditions(self):
        rule = {"when": "PURIFIER:AQI", "if": {"key": "value", "op": ">", "value": 150}, "then": []}
        self.assertTrue(rule_matches(rule, "PURIFIER", "AQI", "180"))
        self.assertFalse(rule_matches(rule, "PURIFIER", "AQI", "90"))
        self.assertFalse(rule_matches(rule, "AC", "AQI", "180"))
        rule2 = {"when": "LOCK:UNLOCKED", "if": {"key": "source", "value": "keypad"}, "then": []}
        self.assertTrue(rule_matches(rule2, "LOCK", "UNLOCKED", "source=KEYPAD"))
        self.assertFalse(rule_matches(rule2, "LOCK", "UNLOCKED", "source=APP"))
        rule2["enabled"] = False
        self.assertFalse(rule_matches(rule2, "LOCK", "UNLOCKED", "source=KEYPAD"))


if __name__ == "__main__":
    unittest.main()
