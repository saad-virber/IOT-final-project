"""Unit tests for protocol.py  (python -m unittest discover tests)

Each test checks ONE rule of the spec, so a failing test tells you
exactly which rule is broken.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import protocol as P  # noqa: E402
from protocol import DeviceError, ProtocolError  # noqa: E402


class TestBuild(unittest.TestCase):
    def test_build_with_params(self):
        self.assertEqual(P.build("CMD", 7, "AC", "SET_TEMP", 25), "CMD|7|AC:SET_TEMP:25")

    def test_build_without_params(self):
        self.assertEqual(P.build("CMD", 3, "LIGHT", "ON_ALL"), "CMD|3|LIGHT:ON_ALL")

    def test_pipe_in_params_is_replaced(self):
        # a "|" inside an error text must not break the 3-part format
        line = P.build("ERR", 0, "SYS", "E_FORMAT", "need KIND|ID|BODY")
        self.assertEqual(len(line.split("|")), 3)

    def test_encode_adds_newline(self):
        self.assertEqual(P.encode("PING|0|SYS:PING"), b"PING|0|SYS:PING\n")

    def test_build_then_parse_gives_back_the_same(self):
        line = P.build("ACK", 12, "LOCK", "OK", "state=LOCKED,auto_lock=30")
        self.assertEqual(P.parse(line), ("ACK", 12, "LOCK", "OK", "state=LOCKED,auto_lock=30"))


class TestParse(unittest.TestCase):
    def test_simple_command(self):
        m = P.parse("CMD|7|AC:SET_TEMP:25")
        self.assertEqual((m.kind, m.id, m.device, m.command, m.params), ("CMD", 7, "AC", "SET_TEMP", "25"))

    def test_no_params(self):
        self.assertEqual(P.parse("CMD|1|LIGHT:OFF_ALL").params, "")

    def test_lower_case_and_spaces_are_accepted(self):
        m = P.parse("  cmd | 4 | ac : on \r\n")
        self.assertEqual((m.kind, m.device, m.command), ("CMD", "AC", "ON"))

    def test_params_may_contain_colons(self):
        # maxsplit=2: a time like 10:30:05 stays in PARAMS
        self.assertEqual(P.parse("EVT|0|DOORBELL:RING:time=10:30:05").params, "time=10:30:05")

    def test_several_params(self):
        m = P.parse("CMD|2|LIGHT:SET_BRIGHTNESS:LIVING,70")
        self.assertEqual(P.split_params(m.params), ["LIVING", "70"])

    def test_errors(self):
        bad = ["", "   ", "CMD|1", "CMD|1|AC:ON|x", "FOO|1|AC:ON", "CMD|x|AC:ON",
               "CMD|-1|AC:ON", "CMD|1|AC", "CMD|1|:ON", "CMD|1|AC:", "CMD|1|" + "A" * 2000]
        for line in bad:
            with self.subTest(line=line[:30]):
                with self.assertRaises(ProtocolError):
                    P.parse(line)

    def test_parse_body(self):
        self.assertEqual(P.parse_body("LOCK:UNLOCK").device, "LOCK")


class TestKeyValue(unittest.TestCase):
    def test_encode_keeps_order(self):
        self.assertEqual(P.kv_encode({"power": "ON", "temp": 24}), "power=ON,temp=24")

    def test_decode(self):
        self.assertEqual(P.kv_decode("power=ON, temp=24"), {"power": "ON", "temp": "24"})

    def test_decode_ignores_items_without_equal(self):
        self.assertEqual(P.kv_decode("hello,a=1"), {"a": "1"})

    def test_split_params_empty(self):
        self.assertEqual(P.split_params(""), [])


class TestValidation(unittest.TestCase):
    def test_need_int_ok(self):
        self.assertEqual(P.need_int("25", 16, 30, "temp"), 25)

    def test_need_int_range(self):
        with self.assertRaises(DeviceError) as cm:
            P.need_int("99", 16, 30, "temp")
        self.assertEqual(cm.exception.code, "E_RANGE")

    def test_need_int_not_a_number(self):
        for value in ("", "abc", "2.5"):
            with self.subTest(value=value):
                with self.assertRaises(DeviceError) as cm:
                    P.need_int(value, 16, 30, "temp")
                self.assertEqual(cm.exception.code, "E_BAD_PARAM")

    def test_need_choice(self):
        self.assertEqual(P.need_choice("cool", ["COOL", "HEAT"], "mode"), "COOL")
        with self.assertRaises(DeviceError):
            P.need_choice("ICE", ["COOL", "HEAT"], "mode")


class TestLineBuffer(unittest.TestCase):
    """The 'sticky packets' problem from the first course PDF."""

    def test_half_line_waits(self):
        buf = P.LineBuffer()
        self.assertEqual(buf.feed(b"CMD|1|AC:"), [])
        self.assertEqual(buf.feed(b"ON\n"), ["CMD|1|AC:ON"])

    def test_two_lines_in_one_recv(self):
        buf = P.LineBuffer()
        self.assertEqual(buf.feed(b"PING|0|SYS:PING\nCMD|2|AC:OFF\n"), ["PING|0|SYS:PING", "CMD|2|AC:OFF"])

    def test_utf8_split_in_the_middle(self):
        data = "EVT|0|AC:TEMP:24°C\n".encode()
        buf = P.LineBuffer()
        self.assertEqual(buf.feed(data[:17]), [])
        self.assertEqual(buf.feed(data[17:]), ["EVT|0|AC:TEMP:24°C"])

    def test_overflow_is_cleared(self):
        buf = P.LineBuffer()
        buf.feed(b"x" * (P.MAX_BUFFER + 10))
        self.assertEqual(buf.feed(b"CMD|1|AC:ON\n"), ["CMD|1|AC:ON"])


class TestCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = P.load_catalog()

    def test_six_required_devices_exist(self):
        for dev in ("AC", "LIGHT", "PURIFIER", "VACUUM", "WASHER", "LOCK"):
            self.assertIn(dev, self.cat)

    def test_valid_command(self):
        P.check_against_catalog(self.cat, "AC", "SET_TEMP", "25")
        P.check_against_catalog(self.cat, "LIGHT", "SET_BRIGHTNESS", "LIVING,70")

    def test_errors(self):
        cases = [("FOO", "ON", "", "E_UNKNOWN_DEVICE"), ("AC", "FLY", "", "E_UNKNOWN_CMD"),
                 ("AC", "SET_TEMP", "99", "E_RANGE"), ("AC", "SET_MODE", "ICE", "E_BAD_PARAM"),
                 ("AC", "ON", "1,2", "E_BAD_PARAM")]
        for dev, cmd, params, code in cases:
            with self.subTest(cmd=f"{dev}:{cmd}:{params}"):
                with self.assertRaises(DeviceError) as cm:
                    P.check_against_catalog(self.cat, dev, cmd, params)
                self.assertEqual(cm.exception.code, code)


if __name__ == "__main__":
    unittest.main()
