"""animate.py - one animation clock per window.

    clock = Clock(root)
    clock.play("fan", turn_fan)       # turn_fan(dt) is called every frame
                                      # it returns False when it is finished

There is ONE root.after() loop for all animations of a window. It stops by
itself when nothing moves, so a quiet window costs nothing. Animations never
wait and never touch the network: they only move pictures.
"""

import time


class Clock:
    FRAME_MS = 50            # 20 pictures per second: smooth, and light for a laptop

    def __init__(self, root):
        self.root = root
        self.jobs = {}       # name -> function(dt) -> bool
        self.running = False
        self.last = 0.0

    def play(self, name, job):
        """Start (or replace) an animation."""
        self.jobs[name] = job
        if not self.running:
            self.running = True
            self.last = time.monotonic()
            self.root.after(self.FRAME_MS, self._frame)

    def stop(self, name):
        self.jobs.pop(name, None)

    def _frame(self):
        now = time.monotonic()
        dt, self.last = min(0.25, now - self.last), now
        try:
            for name, job in list(self.jobs.items()):
                if job(dt) is False and self.jobs.get(name) is job:
                    del self.jobs[name]
        finally:                                         # an error in one drawing must not stop the clock
            self._next(now)

    def _next(self, now):
        if self.jobs:
            spent = int((time.monotonic() - now) * 1000)
            self.root.after(max(15, self.FRAME_MS - spent), self._frame)
        else:
            self.running = False


def approach(now, goal, step):
    """Move `now` towards `goal` by at most `step`."""
    return now + max(-step, min(step, goal - now))


def ease(t):
    """0..1 -> 0..1, slow at the start and at the end."""
    return t * t * (3 - 2 * t)
