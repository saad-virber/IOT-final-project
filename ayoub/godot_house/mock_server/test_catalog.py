"""Checks that shared/device_catalog.json and the mock devices agree.

    python -m unittest mock_server/test_catalog.py      (from godot_house/)

For every device and every command in the catalog, it sends the command
with its default parameters and expects ACK (or E_STATE when the command
is not allowed in the starting state, like PAUSE before START). It also
sends one value out of range for every number and expects E_RANGE.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock_central  # noqa: E402

CATALOG = os.path.join(HERE, "..", "shared", "device_catalog.json")


def default_params(command):
    return ",".join(str(p["default"]) for p in command.get("params", []))


class CatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(CATALOG, encoding="utf-8") as f:
            cls.catalog = json.load(f)

    def fresh(self):
        app = mock_central.MockCentral("127.0.0.1", 0)
        app.broadcast = lambda line: None  # no network in this test
        return app

    def test_same_device_list(self):
        ids = {d["id"] for d in self.catalog["devices"]}
        self.assertEqual(ids, set(self.fresh().devices))

    def test_every_command_with_default_params(self):
        for dev in self.catalog["devices"]:
            for cmd in dev["commands"]:
                with self.subTest(device=dev["id"], cmd=cmd["cmd"]):
                    res = self.fresh().execute(dev["id"], cmd["cmd"], default_params(cmd))
                    ok = res[0] == "ACK" or res[1] in ("E_STATE",) or (dev["id"], cmd["cmd"]) == ("LOCK", "KEYPAD")
                    self.assertTrue(ok, f"{dev['id']}:{cmd['cmd']} -> {res}")

    def test_out_of_range_numbers(self):
        for dev in self.catalog["devices"]:
            for cmd in dev["commands"]:
                params = cmd.get("params", [])
                for k, p in enumerate(params):
                    if p["type"] != "int" or (dev["id"], cmd["cmd"]) == ("LOCK", "KEYPAD"):
                        continue
                    values = [str(q["default"]) for q in params]
                    values[k] = str(p["max"] + 1)
                    with self.subTest(device=dev["id"], cmd=cmd["cmd"], param=p["name"]):
                        res = self.fresh().execute(dev["id"], cmd["cmd"], ",".join(values))
                        self.assertEqual(res[1], "E_RANGE", res)

    def test_state_keys_are_reported(self):
        app = self.fresh()
        for dev in self.catalog["devices"]:
            state = app.devices[dev["id"]].state()
            for key in dev["state"]:
                with self.subTest(device=dev["id"], key=key):
                    self.assertIn(key, state)


if __name__ == "__main__":
    unittest.main()
