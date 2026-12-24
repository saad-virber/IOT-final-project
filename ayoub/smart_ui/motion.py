"""motion.py - how things move. ONE place, used by the device windows AND by
the live house of the central app, so both always show the same movement.

The central app only knows what a device reported (its state). So nothing here
uses more than the state: the same state gives the same movement on every
laptop, and no position has to be sent over the network.
"""

import math

from .animate import approach
from .house_map import PLACES, VACUUM_ROUTE, route_point

AIR = {"LOW": 0.35, "MID": 0.6, "HIGH": 1.0}                         # AC: how fast the air leaves (per second)
FAN = 0.45                                                          # purifier: turns per second, for each fan level
DRUM = {"FILL": 25, "WASH": 110, "RINSE": 80, "SPIN": 700}          # washer: degrees per second
CURTAIN = 40                                                        # curtain: percent per second
BOLT = 16                                                           # lock: steps per second
JET_TURN, JET_FLOW = 1.5, 0.55                                      # sprinkler: turning, water speed
RING_SECONDS, RING_WAVES = 3.0, 0.9                                 # doorbell: how long it rings, waves per second
CLEANING = {"QUIET": 0.024, "NORMAL": 0.048, "TURBO": 0.096}        # vacuum: part of the route per second


def way_home(x, y):
    """Points from (x, y) to the dock of the vacuum, around the sofa and table."""
    dock = PLACES["VACUUM"]
    if x <= 380:                                 # the left side of the room is free
        return [(x, y), dock]
    lane = 139 if y < 178 else 239               # the free lanes above and below the table
    return [(x, y), (x, lane), (359, lane), dock]


class VacuumMotion:
    """Where the robot is on the floor plan, from status, progress and mode.

        moving = motion.step(dt, "CLEANING", 40, "TURBO")
        motion.spot, motion.heading, motion.share

    share = the cleaned part of VACUUM_ROUTE (0..1): progress 40 % = 40 % of
    the route. Positions are in the units of house_map.py.
    """
    DRIVE_HOME = 5.0             # seconds; the robot reports DOCKED after 5 to 6 s

    def __init__(self):
        self.spot, self.heading, self.share = PLACES["VACUUM"], 90.0, 0.0
        self.status = None       # None = nothing known yet
        self.home = None         # [points, length, driven, speed] while it drives to the dock

    def _go_home(self, seconds):
        points = way_home(*self.spot)
        length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        self.home = [points, length, 0.0, max(60.0, length / seconds)] if length > 1 else None

    def step(self, dt, status, progress, mode):
        """One frame. True while the robot still moves."""
        real, dock = progress / 100, PLACES["VACUUM"]
        first, changed = self.status is None, status != self.status
        self.status = status
        if first and status != "DOCKED":             # the window opened late: go there at once
            self.share = real
            self.spot = route_point(VACUUM_ROUTE, real)[:2]
        if status == "DOCKING":
            if changed:
                self._go_home(self.DRIVE_HOME)
        elif status == "DOCKED":
            self.share = 0.0
            if changed and not first and math.dist(self.spot, dock) > 1:
                self._go_home(1.0)                   # a little late: hurry
        elif status == "CLEANING":
            if real < self.share:                    # a new cleaning: begin at the dock again
                self.share = 0.0
            if (changed or not self.home) and math.dist(self.spot, route_point(VACUUM_ROUTE, self.share)[:2]) > 3:
                self._go_home(1.0)

        before, goal = self.spot, self.heading
        if status in ("PAUSED", "IDLE"):
            pass                                     # it stands still, wherever it is
        elif self.home:
            points, length, driven, speed = self.home
            driven = min(length, driven + speed * dt)
            x, y, goal = route_point(points, driven / length)
            self.home = [points, length, driven, speed] if driven < length else None
            self.spot = (x, y)
        elif status == "CLEANING":
            # follow the reported progress; far behind = faster
            pace = max(CLEANING.get(mode, 0.048), real - self.share)
            self.share = approach(self.share, real, pace * dt)
            x, y, goal = route_point(VACUUM_ROUTE, self.share)
            self.spot = (x, y)
        else:
            goal = 90.0                              # in the dock, looking down
        turn = (goal - self.heading + 180) % 360 - 180
        self.heading = (self.heading + max(-270 * dt, min(270 * dt, turn))) % 360
        return status in ("CLEANING", "DOCKING") or self.spot != before or abs(turn) > 2

    @property
    def picture(self):
        """Name of the robot picture for this heading (24 directions)."""
        return f"robot_{round(self.heading / 15) % 24}"
