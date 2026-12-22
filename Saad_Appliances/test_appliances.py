"""Offline appliance behavior tests; no central app or display required."""
import unittest

from ac_device import AirConditioner
from vacuum_device import RobotVacuum
from washer_device import WashingMachine
from protocol import DeviceError


class ApplianceTests(unittest.TestCase):
    def test_ac_temperature_and_limits(self):
        ac = AirConditioner(headless=True)
        ac.handle("SET_TEMP", "22")
        self.assertEqual(ac.state()["power"], "ON")
        before = ac.room
        ac.tick()
        self.assertLess(ac.room, before)
        with self.assertRaises(DeviceError) as err:
            ac.handle("SET_TEMP", "40")
        self.assertEqual(err.exception.code, "E_RANGE")
        self.assertEqual(ac.temp, 22)

    def test_ac_modes(self):
        ac = AirConditioner(headless=True)
        ac.handle("SET_MODE", "FAN")
        ac.handle("ON", "")
        room = ac.room
        ac.tick()
        self.assertEqual(ac.room, room)
        ac.handle("OFF", "")
        with self.assertRaises(DeviceError):
            ac.handle("SET_FAN", "FAST")

    def test_vacuum_cycle(self):
        bot = RobotVacuum(headless=True)
        bot.handle("START", "")
        bot.tick()
        bot.handle("PAUSE", "")
        progress = bot.progress
        bot.tick()
        self.assertEqual(bot.progress, progress)
        bot.handle("START", "")
        bot.handle("DOCK", "")
        for _ in range(6):
            bot.tick()
        self.assertEqual(bot.status, "DOCKED")
        bot.battery = 10
        with self.assertRaises(DeviceError) as err:
            bot.handle("START", "")
        self.assertEqual(err.exception.code, "E_STATE")

    def test_vacuum_completion(self):
        bot = RobotVacuum(headless=True)
        bot.handle("SET_MODE", "TURBO")
        bot.handle("START", "")
        for _ in range(40):
            bot.tick()
        self.assertEqual(bot.status, "DOCKED")
        self.assertIn("DONE", [event for event, _ in bot._events])

    def test_vacuum_start_while_docking(self):
        bot = RobotVacuum(headless=True)
        bot.handle("START", "")
        bot.handle("DOCK", "")
        bot.handle("START", "")
        self.assertEqual(bot.status, "CLEANING")

    def test_event_formats_follow_the_spec(self):
        ac = AirConditioner(headless=True)
        for _ in range(5):
            ac.tick()
        self.assertIn(("TEMP", "27.0"), ac._events)
        washer = WashingMachine(headless=True)
        washer.handle("START", "QUICK")
        self.assertIn(("PHASE", "FILL"), washer._events)
        bot = RobotVacuum(headless=True)
        bot.handle("START", "")
        bot.progress = 98
        bot.tick()
        self.assertIn(("DONE", "progress=100"), bot._events)
        bot.handle("START", "")
        bot.battery = 15
        bot.tick()
        self.assertIn(("BATTERY_LOW", "battery=13"), bot._events)

    def test_washer_cycle(self):
        washer = WashingMachine(headless=True)
        washer.handle("START", "QUICK")
        self.assertEqual(washer.phase, "FILL")
        washer.handle("PAUSE", "")
        before = washer.remaining
        washer.tick()
        self.assertEqual(washer.remaining, before)
        washer.handle("RESUME", "")
        for _ in range(30):
            washer.tick()
        self.assertEqual(washer.status, "DONE")
        self.assertIn("DONE", [event for event, _ in washer._events])

    def test_invalid_commands(self):
        for cls in (AirConditioner, RobotVacuum, WashingMachine):
            with self.subTest(device=cls.__name__):
                device = cls(headless=True)
                with self.assertRaises(DeviceError):
                    device.handle("UNKNOWN", "")
                with self.assertRaises(DeviceError):
                    device.handle("STATUS", "unexpected")


if __name__ == "__main__":
    unittest.main()
