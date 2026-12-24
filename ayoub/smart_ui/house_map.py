"""house_map.py - the measurements of the house drawing (one place only).

The picture is drawn on a sheet of 900 x 560 "units". The art program
(bake/) and the live view (house.py) both read the positions from here, so
a device symbol is always exactly on top of its furniture.
"""

import math

SHEET = (900, 560)

ROOMS = {          # floor of each room: (x1, y1, x2, y2)
    "KITCHEN": (30, 30, 256, 246),
    "HALL": (30, 254, 256, 490),
    "LIVING": (264, 30, 634, 308),
    "BEDROOM": (264, 316, 634, 490),
    "GARDEN": (646, 8, 892, 552),
}
ROOM_LABELS = {"KITCHEN": (96, 232), "HALL": (40, 464), "LIVING": (300, 294),
               "BEDROOM": (274, 476), "GARDEN": (742, 536)}
ROOM_NAMES = {"KITCHEN": "KITCHEN", "HALL": "HALL", "LIVING": "LIVING ROOM",
              "BEDROOM": "BEDROOM", "GARDEN": "GARDEN"}

LAMPS = {"LIVING": (450, 166), "KITCHEN": (146, 152),      # ceiling lamps
         "BEDROOM": (450, 398), "HALL": (143, 366)}

PLACES = {         # centre of each device
    "AC": (450, 37), "TV": (450, 299), "CURTAIN": (633, 158), "PURIFIER": (604, 278),
    "VACUUM": (290, 52), "FRIDGE": (56, 58), "WASHER": (54, 202),
    "LOCK": (140, 493), "DOORBELL": (192, 502), "SPRINKLER": (800, 262),
}
TAGS = {           # centre of the small name plate of each device
    "AC": (450, 64), "TV": (450, 268), "CURTAIN": (568, 158), "PURIFIER": (540, 246),
    "VACUUM": (342, 84), "FRIDGE": (156, 76), "WASHER": (106, 170),
    "LOCK": (92, 520), "DOORBELL": (232, 520), "SPRINKLER": (800, 304),
}
HUB = (260, 250)   # the central app: where the message lights start

SPRAY = 62         # radius of the watered circle
DOOR = (112, 168)  # the entrance door goes from x=112 (hinge) to x=168
GLASS = (74, 242)  # the glass wall of the living room, y from..to

# The vacuum drives this route over the free floor of the living room.
VACUUM_ROUTE = [(290, 52), (290, 262), (313, 262), (313, 64), (336, 64), (336, 262), (359, 262), (359, 64),
                (359, 139), (540, 139), (540, 64), (563, 64), (563, 262), (386, 262), (386, 239), (540, 239),
                (540, 216), (386, 216), (386, 239), (586, 239), (586, 64), (608, 92), (608, 236)]


def route_point(route, share):
    """The point after `share` (0..1) of the length of a route, and its direction."""
    lengths = [math.dist(a, b) for a, b in zip(route, route[1:])]
    left = max(0.0, min(1.0, share)) * sum(lengths)
    for (a, b), length in zip(zip(route, route[1:]), lengths):
        if left <= length:
            t = left / length
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                    math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        left -= length
    a, b = route[-2:]
    return b[0], b[1], math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
