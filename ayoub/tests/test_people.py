"""Tests of the people who live in the house (smart_ui/people.py).

    python -m unittest tests.test_people -v
"""

import math
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import protocol as P  # noqa: E402
from central_core import CentralCore, load_json  # noqa: E402
from smart_ui.people import NAMES, OWNER, RUN, People, room_of, sentence  # noqa: E402
from test_integration import FakeViewer, SmartLock, run_device_in_thread  # noqa: E402

WALLS = [(256, 24, 264, 150), (256, 214, 264, 262), (256, 302, 264, 366), (256, 414, 264, 496), (24, 246, 264, 254),
         (256, 308, 640, 316), (24, 490, 112, 496), (168, 490, 640, 496)]
SCENES = list(OWNER) + ["EMERGENCY"]


class PeopleTests(unittest.TestCase):
    def rooms(self, people, now):
        out = {}
        for look in people.everybody(now).values():
            out[room_of(look.x, look.y)] = out.get(room_of(look.x, look.y), 0) + 1
        return out

    def test_every_scenario_has_people(self):
        self.assertEqual(set(load_json("scenarios.json")) - set(SCENES), set())

    def test_party_fills_the_house_then_only_the_owner_stays(self):
        p = People(0)
        p.play("PARTY", 0)
        rooms = self.rooms(p, 25)
        self.assertEqual(sum(rooms.values()), 10)
        self.assertGreaterEqual(rooms["LIVING"], 4)
        self.assertGreaterEqual(rooms["KITCHEN"], 1)
        self.assertGreaterEqual(rooms["BEDROOM"], 2)
        p.play("GOOD_NIGHT", 60)
        self.assertTrue(8 < p.leaving(60) < 15)
        self.assertEqual(self.rooms(p, 85), {"BEDROOM": 1})
        self.assertEqual(p.look("OWNER", 85).action, "sleep")

    def test_movie_owner_sits_alone_in_front_of_the_tv(self):
        p = People(0)
        p.play("MOVIE", 0)
        self.assertEqual(list(p.everybody(30)), ["OWNER"])
        self.assertEqual(p.look("OWNER", 30)[:4], (450, 102, 90, "sit"))
        self.assertEqual(sentence(p, "LIVING", 30), "Living room: owner watching TV")

    def test_emergency_everybody_runs_out(self):
        p = People(0)
        p.play("PARTY", 0)
        p.play("EMERGENCY", 40)
        self.assertEqual(self.rooms(p, 52), {"OUTSIDE": 10})

    def test_nobody_walks_through_a_wall_or_jumps(self):
        for first in SCENES:
            for second in SCENES:
                for change in (4.3, 41):                     # in the middle of a walk, and later
                    p, before = People(0), None
                    p.play(first, 0)
                    p.play(second, change)
                    for step in range(300):
                        now = change + step / 10
                        looks = {n: p.look(n, now) for n in NAMES}
                        for n, k in looks.items():
                            for x1, y1, x2, y2 in WALLS:
                                self.assertFalse(x1 < k.x < x2 and y1 < k.y < y2, (first, second, n, k))
                            if before:
                                self.assertLess(math.dist(before[n][:2], k[:2]), RUN / 10 + 1, (first, second, n))
                        before = looks

    def test_a_window_that_opens_late_shows_the_same(self):
        here, late = People(0), People(68)
        here.play("PARTY", 5)
        here.play("GOOD_NIGHT", 65)
        late.follow("GOOD_NIGHT", "PARTY", 60, 3, 68)
        for name in NAMES:
            for now in (68.5, 72, 80, 120):
                a, b = here.look(name, now), late.look(name, now)
                self.assertLess(math.dist(a[:2], b[:2]), 0.01, name)
                self.assertEqual(a.action, b.action)

    def test_own_scenario_moves_nobody(self):
        p = People(0)
        p.play("MOVIE", 0)
        p.play("MY_OWN_SCENARIO", 20)
        self.assertEqual(p.scene, "MOVIE")


class CentralPeopleTests(unittest.TestCase):
    def test_message_and_door_waits_for_the_guests(self):
        core = CentralCore(port=0, discovery_port=None)
        core.start()
        lock = run_device_in_thread(SmartLock("127.0.0.1", core.port, headless=True))
        lock.log = lambda text: None                             # keep the test output clean
        view = FakeViewer(core.port)
        try:
            first = view.wait_for(lambda m: m.device == "SYS" and m.command == "PEOPLE")
            self.assertEqual(P.kv_decode(first.params)["scene"], "AWAY")
            end = time.time() + 5
            while "LOCK" not in core.states and time.time() < end:
                time.sleep(0.05)
            core.people.play("PARTY", time.monotonic() - 40)          # a party since 40 s
            started = time.time()
            core.run_scenario("GOOD_NIGHT")
            news = view.wait_for(lambda m: m.device == "SYS" and m.command == "PEOPLE")
            values = P.kv_decode(news.params)
            self.assertEqual((values["scene"], values["before"]), ("GOOD_NIGHT", "PARTY"))
            step = view.wait_for(lambda m: m.command == "SCENARIO_STEP", 16)
            self.assertIn("cmd=LOCK LOCK,result=OK", step.params)
            self.assertGreater(time.time() - started, 8)              # not before the guests are out
            self.assertFalse(core.people.guests_inside(time.monotonic() + 0.8))
        finally:
            view.close()
            lock.conn.stop()
            core.stop()


if __name__ == "__main__":
    unittest.main()
