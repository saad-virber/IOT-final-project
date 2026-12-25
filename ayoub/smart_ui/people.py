"""people.py - the people who live in the house. ONE place for all windows.

The central app, the device windows and the 3D house (Godot) all show the
same people. Nobody sends positions over the network. The central app only says
which scene is on and how old it is:

    EVT|0|SYS:PEOPLE:scene=GOOD_NIGHT,before=PARTY,lasted=62.0,age=0.0

(before = the scene before it, lasted = how many seconds that one was on.)

From that, every window computes the same picture, because where a person is
depends only on the TIME since the scene began:

    people = People()
    people.follow("PARTY", "HOME", 62.0, 0.0, now)     # a new scene
    people.look("OWNER", now)                          # -> Look(x, y, heading, action ...)

A scene is a list of stops for each person. Between two stops the person walks
over the free floor: NODES are the crossroads, WAYS the paths between them, and
the shortest way is found with Dijkstra's algorithm. Positions are in the units
of house_map.py; headings in degrees, 0 = right, 90 = down.
"""

import heapq
import math
from collections import namedtuple

from .house_map import ROOMS

GUESTS = tuple(f"GUEST{i}" for i in range(1, 10))
NAMES = ("OWNER",) + GUESTS

WALK, LEAVE, RUN = 66, 92, 135       # speeds, units per second (38 units = 1 metre)
ARRIVE_EVERY, LEAVE_EVERY = 0.8, 0.45     # the guests do not come and go all at once
START = "AWAY"                       # before the first scenario nobody is at home

NODES = {
    "OUT": (140, 552), "PORCH": (140, 514), "ENTRY": (140, 464), "HALL": (150, 390), "HALL_N": (176, 288),
    "HALL_L": (240, 276), "LIVING_H": (286, 270), "LIVING_SW": (314, 258), "LIVING_W": (322, 182),
    "KITCHEN_D": (260, 182), "KITCHEN_E": (214, 196), "KITCHEN_NE": (214, 98), "KITCHEN_N": (146, 98),
    "KITCHEN_NW": (94, 106), "KITCHEN_W": (88, 152), "KITCHEN_SW": (98, 208), "KITCHEN_S": (150, 210),
    "SOFA_W": (352, 139), "SOFA_L": (406, 139), "SOFA_M": (450, 139), "SOFA_R": (494, 139), "SOFA_E": (552, 139),
    "LIVING_E": (552, 200), "LIVING_S": (450, 226), "RUG_W": (384, 226), "WINDOW": (592, 158),
    "BED_D": (240, 390), "BEDROOM_D": (290, 390), "BEDROOM_W": (352, 392), "BED_L": (388, 374),
    "BEDROOM_S": (384, 464), "BEDROOM_SE": (546, 462), "BED_R": (546, 392),
}
WAYS = """OUT PORCH, PORCH ENTRY, ENTRY HALL, HALL HALL_N, HALL_N HALL_L, HALL_L LIVING_H, LIVING_H LIVING_SW,
    LIVING_SW LIVING_W, LIVING_W KITCHEN_D, KITCHEN_D KITCHEN_E, KITCHEN_E KITCHEN_NE, KITCHEN_NE KITCHEN_N,
    KITCHEN_N KITCHEN_NW, KITCHEN_NW KITCHEN_W, KITCHEN_W KITCHEN_SW, KITCHEN_SW KITCHEN_S, KITCHEN_S KITCHEN_E,
    LIVING_W SOFA_W, SOFA_W SOFA_L, SOFA_L SOFA_M, SOFA_M SOFA_R, SOFA_R SOFA_E, SOFA_E LIVING_E, SOFA_E WINDOW,
    LIVING_E LIVING_S, LIVING_S RUG_W, RUG_W LIVING_SW, RUG_W LIVING_W, HALL BED_D, BED_D BEDROOM_D,
    BEDROOM_D BEDROOM_W, BEDROOM_W BED_L, BEDROOM_W BEDROOM_S, BEDROOM_S BEDROOM_SE, BEDROOM_SE BED_R"""

Spot = namedtuple("Spot", "x y node heading action")
SPOTS = {
    "OUT": Spot(140, 552, "OUT", 90, "out"),
    # the owner
    "KEYS": Spot(68, 342, "HALL", 180, "use"), "FRIDGE": Spot(94, 92, "KITCHEN_NW", 225, "use"),
    "COOK": Spot(190, 78, "KITCHEN_N", 270, "use"), "SINK": Spot(124, 78, "KITCHEN_N", 270, "use"),
    "WASHER": Spot(92, 203, "KITCHEN_SW", 180, "use"), "EAT": Spot(180, 172, "KITCHEN_E", 180, "sit"),
    "WIPE": Spot(146, 198, "KITCHEN_S", 270, "use"), "VIEW": Spot(612, 158, "WINDOW", 0, "stand"),
    "SOFA": Spot(450, 102, "SOFA_M", 90, "sit"), "READ": Spot(494, 102, "SOFA_R", 90, "read"),
    "BYE": Spot(176, 440, "ENTRY", 135, "wave"), "BED": Spot(434, 343, "BED_L", 90, "sleep"),
    # the party
    "DANCE1": Spot(450, 226, "LIVING_S", 90, "dance"), "DANCE2": Spot(412, 214, "RUG_W", 20, "dance"),
    "DANCE3": Spot(490, 214, "LIVING_S", 160, "dance"), "DANCE4": Spot(548, 194, "LIVING_E", 200, "dance"),
    "DANCE5": Spot(370, 206, "RUG_W", 340, "dance"),
    "SOFA_L": Spot(406, 102, "SOFA_L", 70, "sit"), "SOFA_R": Spot(494, 102, "SOFA_R", 110, "sit"),
    "TALK1": Spot(570, 98, "WINDOW", 50, "drink"), "TALK2": Spot(590, 124, "WINDOW", 235, "drink"),
    "BAR1": Spot(222, 84, "KITCHEN_NE", 100, "drink"), "BAR2": Spot(228, 118, "KITCHEN_NE", 260, "drink"),
    "TABLE": Spot(208, 152, "KITCHEN_E", 180, "drink"),
    "BEDROOM1": Spot(352, 360, "BEDROOM_W", 60, "drink"), "BEDROOM2": Spot(374, 398, "BEDROOM_W", 240, "drink"),
    "BEDROOM3": Spot(550, 420, "BED_R", 200, "dance"),
}
# in an emergency everybody meets in front of the house
MEET = {name: Spot(x, y, "PORCH", 270, "stand") for name, (x, y) in zip(NAMES, (
    (140, 534), (108, 520), (172, 520), (84, 536), (196, 538), (116, 544), (164, 546), (218, 526), (64, 516), (240, 544)))}

FOREVER = 1e9
# scene -> person -> stops (spot, seconds). After the last stop they begin again
# at stop number LOOP (or stay there, when it is the last one).
OWNER = {
    "AWAY": (("OUT", FOREVER),),
    "HOME": (("KEYS", 2), ("FRIDGE", 4), ("SOFA", 40)),
    "LEAVE_HOME": (("OUT", FOREVER),),
    "MOVIE": (("SOFA", FOREVER),),
    "GOOD_NIGHT": (("BED", FOREVER),),
    "MORNING": (("VIEW", 4), ("COOK", 8), ("EAT", FOREVER)),
    "CLEANING": (("WASHER", 5), ("COOK", 6), ("SINK", 6), ("WIPE", 6)),
    "STUDY": (("READ", FOREVER),),
    "PARTY": (("DANCE1", 20), ("BAR1", 6)),
    "VACATION": (("OUT", FOREVER),),
}
LOOP = {"HOME": 1, "CLEANING": 1, "PARTY": 0}
PARTY = {
    "GUEST1": (("DANCE2", FOREVER),), "GUEST2": (("DANCE3", FOREVER),), "GUEST3": (("SOFA_L", FOREVER),),
    "GUEST4": (("BAR2", FOREVER),), "GUEST5": (("BEDROOM1", FOREVER),), "GUEST6": (("BEDROOM2", FOREVER),),
    "GUEST7": (("DANCE4", 14), ("TABLE", 10)), "GUEST8": (("TALK1", FOREVER),), "GUEST9": (("TALK2", 16), ("DANCE5", 12)),
}

Look = namedtuple("Look", "x y heading action time")      # time = seconds since this action began
Leg = namedtuple("Leg", "start end points spot")          # points = a walk, None = being at a spot


def _graph():
    links = {n: [] for n in NODES}
    for way in WAYS.split(","):
        a, b = way.split()
        links[a].append((b, math.dist(NODES[a], NODES[b])))
        links[b].append((a, math.dist(NODES[a], NODES[b])))
    return links


LINKS = _graph()


def shortest(starts, goal):
    """Dijkstra: names of the nodes from one of `starts` {node: distance} to `goal`."""
    best, before, queue = dict(starts), {}, [(d, n) for n, d in starts.items()]
    heapq.heapify(queue)
    while queue:
        d, node = heapq.heappop(queue)
        if node == goal:
            break
        if d > best[node]:
            continue
        for other, length in LINKS[node]:
            if d + length < best.get(other, FOREVER):
                best[other], before[other] = d + length, node
                heapq.heappush(queue, (d + length, other))
    names = [goal]
    while names[-1] in before:
        names.append(before[names[-1]])
    return names[::-1]


def walk_length(points):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(points, points[1:]))


def room_of(x, y):
    """The room at a point: KITCHEN, HALL, LIVING, BEDROOM, or OUTSIDE."""
    if y > 493:
        return "OUTSIDE"
    if y < 250 and x < 260:
        return "KITCHEN"
    return "HALL" if x < 260 else "LIVING" if y < 312 else "BEDROOM"


class People:
    def __init__(self, now=0.0):
        self.scene, self.before, self.since, self.lasted = START, START, now, 0.0
        spot = SPOTS["OUT"]
        self.plans = {name: ([Leg(now, now + FOREVER, None, spot)], 0) for name in NAMES}

    # -------------------------------------------------------- the scenes --
    def follow(self, scene, before, lasted, age, now):
        """What the central app reported. A window that opened late, or missed
        a scene, first puts everybody where the scene before had them."""
        if scene == self.scene and abs(now - age - self.since) < 2:
            return
        if before != self.scene:
            self.__init__(now - age - lasted - 1)
            if before != START:
                self.play(before, now - age - lasted)
        self.play(scene, now - age)

    def play(self, scene, now):
        """A new scene begins: everybody gets a new plan, from where they are."""
        if scene not in OWNER and scene != "EMERGENCY":
            return                                   # a scenario of your own: nobody moves
        plans = {}
        for name in NAMES:
            stops, wait, speed, loop = self._wishes(name, scene, now)
            plans[name] = self._plan(name, stops, now, wait, speed, loop)
        self.lasted = now - self.since
        self.plans, self.before, self.scene, self.since = plans, self.scene, scene, now

    def _wishes(self, name, scene, now):
        """(stops, seconds before the first step, speed, loop) of a person."""
        number, away = NAMES.index(name), self.look(name, now).action == "out"
        if scene == "EMERGENCY":
            return ((("OUT" if away else name, FOREVER),), 0.1 * number, RUN, 0)
        if name == "OWNER":
            stops = OWNER[scene]
            if scene == "GOOD_NIGHT" and self.guests_inside(now):
                stops = (("BYE", 4),) + stops        # say goodbye at the door first
            return stops, 0, LEAVE if stops[0][0] == "OUT" else WALK, LOOP.get(scene, len(stops) - 1)
        if scene == "PARTY":
            return PARTY[name], ARRIVE_EVERY * number, WALK, 0
        return (("OUT", FOREVER),), 0 if away else LEAVE_EVERY * number, LEAVE, 0

    # ---------------------------------------------------------- one plan --
    def _plan(self, name, stops, now, wait, speed, loop):
        """The legs of a person, and the number of the leg where the loop begins."""
        look, leg = self.look(name, now), self._leg(name, now)[0]
        if leg.points:                               # on the way: both ends of this part are near
            nodes = {p[2]: math.dist(p[:2], (look.x, look.y)) for p in self._part(leg, look)}
        else:
            nodes = {leg.spot.node: 0}
        legs, here, time = [], (look.x, look.y), now
        if wait and not leg.points:
            legs.append(Leg(now, now + wait, None, leg.spot))
            time += wait
        aside = (NAMES.index(name) * 37 % 11) - 5    # everybody walks a little beside the others
        route = [spot for spot, _ in stops] + ([stops[loop][0]] if len(stops) > loop + 1 else [])
        begin = 0
        for i, key in enumerate(route):
            spot = MEET.get(key) or SPOTS[key]
            points = [(*here, None)]
            if here != (spot.x, spot.y):
                for node in shortest(nodes, spot.node):
                    x, y = NODES[node]
                    points.append((x + aside * .8, y + aside * .8, node))
                points.append((spot.x, spot.y, spot.node))
                points[0] = (*here, points[1][2])
                length = walk_length(points)
                legs.append(Leg(time, time + length / speed, points, spot))
                time += length / speed
            if i == len(stops):                      # back at the first stop of the loop
                break
            if i == loop:
                begin = len(legs)
            legs.append(Leg(time, time + stops[i][1], None, spot))
            time += stops[i][1]
            here, nodes = (spot.x, spot.y), {spot.node: 0}
        return legs, begin

    @staticmethod
    def _part(leg, look):
        """The two points of a walk with the person between them."""
        best = min(zip(leg.points, leg.points[1:]),
                   key=lambda ab: math.dist(ab[0][:2], (look.x, look.y)) + math.dist(ab[1][:2], (look.x, look.y))
                   - math.dist(ab[0][:2], ab[1][:2]))
        return best

    def _leg(self, name, now):
        """(leg, time inside the plan): the plan repeats from its loop leg."""
        legs, begin = self.plans[name]
        if now >= legs[-1].end:
            first = legs[begin].start
            now = first + (now - first) % (legs[-1].end - first)
        for leg in legs:
            if now < leg.end:
                return leg, max(now, legs[0].start)
        return legs[-1], legs[-1].end

    # ------------------------------------------------- where is everybody --
    def look(self, name, now):
        """Where a person is and what they do at this moment."""
        leg, time = self._leg(name, now)
        since = max(0.0, time - leg.start)
        if not leg.points:
            return Look(leg.spot.x, leg.spot.y, leg.spot.heading, leg.spot.action, since)
        speed = walk_length(leg.points) / (leg.end - leg.start)
        left = since * speed
        for a, b in zip(leg.points, leg.points[1:]):
            length = math.dist(a[:2], b[:2])
            if left < length:
                break
            left -= length
        t = left / length if length else 1
        return Look(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                    math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360, "run" if speed > 110 else "walk", since)

    def everybody(self, now):
        """{name: Look} of all the people that can be seen."""
        looks = {name: self.look(name, now) for name in NAMES}
        return {name: look for name, look in looks.items() if look.action != "out"}

    def in_room(self, room, now):
        return {n: k for n, k in self.everybody(now).items() if room_of(k.x, k.y) == room}

    def guests_inside(self, now):
        return any(n != "OWNER" for n in self.everybody(now))

    def leaving(self, now):
        """Seconds until the last person who goes away is through the door."""
        longest = 0.0
        for name in NAMES:
            last = self.plans[name][0][-1]
            if last.spot.action == "out" and self.look(name, now).action != "out":
                longest = max(longest, last.start - 0.7 - now)       # 0.7 s: from the door to the street
        return longest

    def at_door(self, now):
        """True while somebody goes through the entrance door."""
        return any(445 < k.y < 520 and 110 < k.x < 170 and k.action in ("walk", "run") for k in self.everybody(now).values())


WATCHES = {     # the part of the house that a device window talks about
    "AC": "LIVING", "PURIFIER": "LIVING", "VACUUM": "LIVING", "TV": "LIVING", "CURTAIN": "LIVING", "LIGHT": "HOUSE",
    "WASHER": "KITCHEN", "FRIDGE": "KITCHEN", "LOCK": "HALL", "DOORBELL": "OUTSIDE", "SPRINKLER": "HOUSE"}
TITLES = {"LIVING": "Living room", "KITCHEN": "Kitchen", "HALL": "Hall", "OUTSIDE": "Front door", "HOUSE": "At home"}
DOING = {"sit": "sitting", "read": "studying", "sleep": "sleeping", "dance": "dancing", "drink": "having a drink", "use": "busy",
         "wave": "saying goodbye", "stand": "standing", "walk": "walking", "run": "running out"}


def sentence(people, room, now):
    """One short line about a room: 'Kitchen: owner busy', 'Living room: 6 people'."""
    here = {n: k for n, k in people.everybody(now).items()
            if room == "HOUSE" and room_of(k.x, k.y) != "OUTSIDE" or room_of(k.x, k.y) == room}
    title = TITLES[room] + ": "
    if not here:
        return title + "nobody"
    if len(here) > 1:
        return title + f"{len(here)} people"
    name, look = next(iter(here.items()))
    doing = "watching TV" if people.scene == "MOVIE" and look.action == "sit" else DOING[look.action]
    return title + ("owner " if name == "OWNER" else "guest ") + doing


# ---- the pictures of a person (drawn by bake/art_people.py, shown by people_view.py)
TOP = ("stand", "walk1", "walk2", "dance1", "dance2", "use", "sit", "read", "drink")       # from above, 16 directions
FRONT = ("stand", "walk1", "walk2", "dance1", "dance2", "use", "sit", "read", "drink", "wave",
         "asleep", "back_stand", "back_walk1", "back_walk2")                                         # from the front
STYLES = ("short", "long", "scarf")
MATERIALS = ("shadow", "skin", "hair", "top", "legs", "prop")
SHADES = 8
