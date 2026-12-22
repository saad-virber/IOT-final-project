import unittest
from light_device import SmartLighting
from purifier_device import AirPurifier
from protocol import DeviceError


class LightingTests(unittest.TestCase):
    def test_rooms_and_all(self):
        light = SmartLighting(headless=True)
        light.handle("ON", "LIVING")
        self.assertEqual(light.state()["living"], "ON")
        self.assertEqual(light.state()["hall"], "OFF")
        light.handle("ON_ALL", "")
        self.assertTrue(all(v["on"] for v in light.rooms.values()))
        light.handle("OFF_ALL", "")
        self.assertFalse(any(v["on"] for v in light.rooms.values()))

    def test_brightness_color_and_invalid_values(self):
        light = SmartLighting(headless=True)
        light.handle("SET_BRIGHTNESS", "LIVING,35")
        light.handle("SET_COLOR", "LIVING,BLUE")
        self.assertEqual(light.state()["living_brightness"], 35)
        self.assertEqual(light.state()["living_color"], "BLUE")
        with self.assertRaises(DeviceError) as err:
            light.handle("SET_BRIGHTNESS", "LIVING,101")
        self.assertEqual(err.exception.code, "E_RANGE")
        with self.assertRaises(DeviceError):
            light.handle("ON", "GARAGE")


    def test_brightness_switches_the_room(self):
        light = SmartLighting(headless=True)
        light.handle("SET_BRIGHTNESS", "LIVING,20")
        self.assertEqual(light.state()["living"], "ON")
        light.handle("SET_BRIGHTNESS", "LIVING,0")
        self.assertEqual(light.state()["living"], "OFF")


class PurifierTests(unittest.TestCase):
    def test_choosing_a_speed_switches_on(self):
        unit = AirPurifier(headless=True)
        unit.handle("SET_SPEED", "3")
        self.assertEqual((unit.state()["power"], unit.level), ("ON", 3))

    def test_speed_and_auto(self):
        unit = AirPurifier(headless=True)
        self.assertEqual(unit.level, 0)
        unit.handle("ON", "")
        self.assertEqual(unit.level, 1)
        unit.pm25 = 180
        self.assertEqual(unit.level, 3)
        unit.handle("SET_SPEED", "2")
        self.assertEqual(unit.level, 2)
        unit.tick()
        self.assertEqual(unit.pm25, 178)
        unit.handle("OFF", "")
        self.assertEqual(unit.level, 0)

    def test_aqi_event_and_invalid_speed(self):
        unit = AirPurifier(headless=True)
        for _ in range(5):
            unit.tick()
        self.assertIn(("AQI", str(unit.pm25)), unit._events)
        with self.assertRaises(DeviceError):
            unit.handle("SET_SPEED", "4")


if __name__ == "__main__":
    unittest.main()
