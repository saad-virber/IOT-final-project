## The people who live in the house. A line-by-line port of
## ayoub/smart_ui/people.py, so the central app, the device windows and the
## 3D house all show the same people at the same place.
##
## Nobody sends positions over the network. The central app only says which
## scene is on and how old it is:
##     EVT|0|SYS:PEOPLE:scene=GOOD_NIGHT,before=PARTY,lasted=62.0,age=0.0
## follow() takes that line; look(name, now) says where a person is and what
## they do, from the TIME since the scene began. Same numbers as people.py:
## if people.py changes, change this file too.
## Positions in plan units of house_map.py, headings in degrees (0 = east, 90 = south).
class_name People
extends RefCounted

const GUESTS := ["GUEST1", "GUEST2", "GUEST3", "GUEST4", "GUEST5", "GUEST6", "GUEST7", "GUEST8", "GUEST9"]
const NAMES := ["OWNER", "GUEST1", "GUEST2", "GUEST3", "GUEST4", "GUEST5", "GUEST6", "GUEST7", "GUEST8", "GUEST9"]

const WALK := 66.0     # speeds, units per second (38 units = 1 metre)
const LEAVE := 92.0
const RUN := 135.0
const ARRIVE_EVERY := 0.8   # the guests do not come and go all at once
const LEAVE_EVERY := 0.45
const START := "AWAY"       # before the first scenario nobody is at home
const FOREVER := 1e9

const NODES := {
	"OUT": Vector2(140, 552), "PORCH": Vector2(140, 514), "ENTRY": Vector2(140, 464), "HALL": Vector2(150, 390),
	"HALL_N": Vector2(176, 288), "HALL_L": Vector2(240, 276), "LIVING_H": Vector2(286, 270),
	"LIVING_SW": Vector2(314, 258), "LIVING_W": Vector2(322, 182),
	"KITCHEN_D": Vector2(260, 182), "KITCHEN_E": Vector2(214, 196), "KITCHEN_NE": Vector2(214, 98),
	"KITCHEN_N": Vector2(146, 98), "KITCHEN_NW": Vector2(94, 106), "KITCHEN_W": Vector2(88, 152),
	"KITCHEN_SW": Vector2(98, 208), "KITCHEN_S": Vector2(150, 210),
	"SOFA_W": Vector2(352, 139), "SOFA_L": Vector2(406, 139), "SOFA_M": Vector2(450, 139), "SOFA_R": Vector2(494, 139),
	"SOFA_E": Vector2(552, 139), "LIVING_E": Vector2(552, 200), "LIVING_S": Vector2(450, 226), "RUG_W": Vector2(384, 226),
	"WINDOW": Vector2(592, 158),
	"BED_D": Vector2(240, 390), "BEDROOM_D": Vector2(290, 390), "BEDROOM_W": Vector2(352, 392), "BED_L": Vector2(388, 374),
	"BEDROOM_S": Vector2(384, 464), "BEDROOM_SE": Vector2(546, 462), "BED_R": Vector2(546, 392),
}
const WAYS := "OUT PORCH, PORCH ENTRY, ENTRY HALL, HALL HALL_N, HALL_N HALL_L, HALL_L LIVING_H, LIVING_H LIVING_SW,
	LIVING_SW LIVING_W, LIVING_W KITCHEN_D, KITCHEN_D KITCHEN_E, KITCHEN_E KITCHEN_NE, KITCHEN_NE KITCHEN_N,
	KITCHEN_N KITCHEN_NW, KITCHEN_NW KITCHEN_W, KITCHEN_W KITCHEN_SW, KITCHEN_SW KITCHEN_S, KITCHEN_S KITCHEN_E,
	LIVING_W SOFA_W, SOFA_W SOFA_L, SOFA_L SOFA_M, SOFA_M SOFA_R, SOFA_R SOFA_E, SOFA_E LIVING_E, SOFA_E WINDOW,
	LIVING_E LIVING_S, LIVING_S RUG_W, RUG_W LIVING_SW, RUG_W LIVING_W, HALL BED_D, BED_D BEDROOM_D,
	BEDROOM_D BEDROOM_W, BEDROOM_W BED_L, BEDROOM_W BEDROOM_S, BEDROOM_S BEDROOM_SE, BEDROOM_SE BED_R"

## Spot = {x, y, node, heading, action}
static func _s(x: float, y: float, node: String, heading: float, action: String) -> Dictionary:
	return {"x": x, "y": y, "node": node, "heading": heading, "action": action}

static var SPOTS := {
	"OUT": _s(140, 552, "OUT", 90, "out"),
	# the owner
	"KEYS": _s(68, 342, "HALL", 180, "use"), "FRIDGE": _s(94, 92, "KITCHEN_NW", 225, "use"),
	"COOK": _s(190, 78, "KITCHEN_N", 270, "use"), "SINK": _s(124, 78, "KITCHEN_N", 270, "use"),
	"WASHER": _s(92, 203, "KITCHEN_SW", 180, "use"), "EAT": _s(180, 172, "KITCHEN_E", 180, "sit"),
	"WIPE": _s(146, 198, "KITCHEN_S", 270, "use"), "VIEW": _s(612, 158, "WINDOW", 0, "stand"),
	"SOFA": _s(450, 102, "SOFA_M", 90, "sit"), "READ": _s(494, 102, "SOFA_R", 90, "read"),
	"BYE": _s(176, 440, "ENTRY", 135, "wave"), "BED": _s(434, 343, "BED_L", 90, "sleep"),
	# the party
	"DANCE1": _s(450, 226, "LIVING_S", 90, "dance"), "DANCE2": _s(412, 214, "RUG_W", 20, "dance"),
	"DANCE3": _s(490, 214, "LIVING_S", 160, "dance"), "DANCE4": _s(548, 194, "LIVING_E", 200, "dance"),
	"DANCE5": _s(370, 206, "RUG_W", 340, "dance"),
	"SOFA_L": _s(406, 102, "SOFA_L", 70, "sit"), "SOFA_R": _s(494, 102, "SOFA_R", 110, "sit"),
	"TALK1": _s(570, 98, "WINDOW", 50, "drink"), "TALK2": _s(590, 124, "WINDOW", 235, "drink"),
	"BAR1": _s(222, 84, "KITCHEN_NE", 100, "drink"), "BAR2": _s(228, 118, "KITCHEN_NE", 260, "drink"),
	"TABLE": _s(208, 152, "KITCHEN_E", 180, "drink"),
	"BEDROOM1": _s(352, 360, "BEDROOM_W", 60, "drink"), "BEDROOM2": _s(374, 398, "BEDROOM_W", 240, "drink"),
	"BEDROOM3": _s(550, 420, "BED_R", 200, "dance"),
}
## in an emergency everybody meets in front of the house
static var MEET := _meet()

static func _meet() -> Dictionary:
	var at := [Vector2(140, 534), Vector2(108, 520), Vector2(172, 520), Vector2(84, 536), Vector2(196, 538),
		Vector2(116, 544), Vector2(164, 546), Vector2(218, 526), Vector2(64, 516), Vector2(240, 544)]
	var m := {}
	for i in NAMES.size():
		m[NAMES[i]] = _s(at[i].x, at[i].y, "PORCH", 270, "stand")
	return m

## scene -> person -> stops [spot, seconds]. After the last stop they begin
## again at stop number LOOP (or stay there, when it is the last one).
const OWNER := {
	"AWAY": [["OUT", FOREVER]],
	"HOME": [["KEYS", 2], ["FRIDGE", 4], ["SOFA", 40]],
	"LEAVE_HOME": [["OUT", FOREVER]],
	"MOVIE": [["SOFA", FOREVER]],
	"GOOD_NIGHT": [["BED", FOREVER]],
	"MORNING": [["VIEW", 4], ["COOK", 8], ["EAT", FOREVER]],
	"CLEANING": [["WASHER", 5], ["COOK", 6], ["SINK", 6], ["WIPE", 6]],
	"STUDY": [["READ", FOREVER]],
	"PARTY": [["DANCE1", 20], ["BAR1", 6]],
	"VACATION": [["OUT", FOREVER]],
}
const LOOP := {"HOME": 1, "CLEANING": 1, "PARTY": 0}
const PARTY := {
	"GUEST1": [["DANCE2", FOREVER]], "GUEST2": [["DANCE3", FOREVER]], "GUEST3": [["SOFA_L", FOREVER]],
	"GUEST4": [["BAR2", FOREVER]], "GUEST5": [["BEDROOM1", FOREVER]], "GUEST6": [["BEDROOM2", FOREVER]],
	"GUEST7": [["DANCE4", 14], ["TABLE", 10]], "GUEST8": [["TALK1", FOREVER]], "GUEST9": [["TALK2", 16], ["DANCE5", 12]],
}

static var LINKS := _graph()

static func _graph() -> Dictionary:
	var links := {}
	for n in NODES:
		links[n] = []
	for way in WAYS.split(","):
		var ab := way.strip_edges().split(" ", false)
		var a: String = ab[0]
		var b: String = ab[1]
		var d: float = (NODES[a] as Vector2).distance_to(NODES[b])
		links[a].append([b, d])
		links[b].append([a, d])
	return links


## Dijkstra: names of the nodes from one of `starts` {node: distance} to `goal`.
static func shortest(starts: Dictionary, goal: String) -> Array:
	var best := starts.duplicate()
	var before := {}
	var queue := []
	for n in starts:
		queue.append([starts[n], n])
	while not queue.is_empty():
		# pop the smallest (distance, name), like heapq
		var k := 0
		for i in range(1, queue.size()):
			if queue[i][0] < queue[k][0] or (queue[i][0] == queue[k][0] and queue[i][1] < queue[k][1]):
				k = i
		var item: Array = queue.pop_at(k)
		var d: float = item[0]
		var node: String = item[1]
		if node == goal:
			break
		if d > best[node]:
			continue
		for link in LINKS[node]:
			var other: String = link[0]
			var length: float = link[1]
			if d + length < best.get(other, FOREVER):
				best[other] = d + length
				before[other] = node
				queue.append([d + length, other])
	var names := [goal]
	while before.has(names[-1]):
		names.append(before[names[-1]])
	names.reverse()
	return names


## points = [[x, y, node], ...]
static func walk_length(points: Array) -> float:
	var total := 0.0
	for i in range(points.size() - 1):
		total += Vector2(points[i][0], points[i][1]).distance_to(Vector2(points[i + 1][0], points[i + 1][1]))
	return total


## The room at a point: KITCHEN, HALL, LIVING, BEDROOM, or OUTSIDE.
static func room_of(x: float, y: float) -> String:
	if y > 493:
		return "OUTSIDE"
	if y < 250 and x < 260:
		return "KITCHEN"
	return "HALL" if x < 260 else ("LIVING" if y < 312 else "BEDROOM")


var scene := START
var before := START
var since := 0.0
## name -> [legs, begin]. Leg = {start, end, points (Array or null), spot}
var plans := {}


func _init(now := 0.0) -> void:
	_reset(now)


func _reset(now: float) -> void:
	scene = START
	before = START
	since = now
	var spot: Dictionary = SPOTS["OUT"]
	plans = {}
	for name in NAMES:
		plans[name] = [[_leg_of(now, now + FOREVER, null, spot)], 0]


static func _leg_of(start: float, end: float, points, spot: Dictionary) -> Dictionary:
	return {"start": start, "end": end, "points": points, "spot": spot}


# ------------------------------------------------------------ the scenes --

## What the central app reported. A window that opened late, or missed a
## scene, first puts everybody where the scene before had them.
func follow(new_scene: String, was: String, lasted: float, age: float, now: float) -> void:
	if new_scene == scene and absf(now - age - since) < 2:
		return
	if was != scene:
		_reset(now - age - lasted - 1)
		if was != START:
			play(was, now - age - lasted)
	play(new_scene, now - age)


## A new scene begins: everybody gets a new plan, from where they are.
func play(new_scene: String, now: float) -> void:
	if not OWNER.has(new_scene) and new_scene != "EMERGENCY":
		return   # a scenario of your own: nobody moves
	var new_plans := {}
	for name in NAMES:
		var w := _wishes(name, new_scene, now)
		new_plans[name] = _plan(name, w[0], now, w[1], w[2], w[3])
	plans = new_plans
	before = scene
	scene = new_scene
	since = now


## [stops, seconds before the first step, speed, loop] of a person.
func _wishes(name: String, new_scene: String, now: float) -> Array:
	var number := NAMES.find(name)
	var away: bool = look(name, now)["action"] == "out"
	if new_scene == "EMERGENCY":
		return [[["OUT" if away else name, FOREVER]], 0.1 * number, RUN, 0]
	if name == "OWNER":
		var stops: Array = OWNER[new_scene]
		if new_scene == "GOOD_NIGHT" and guests_inside(now):
			stops = [["BYE", 4]] + stops   # say goodbye at the door first
		return [stops, 0.0, LEAVE if stops[0][0] == "OUT" else WALK, LOOP.get(new_scene, stops.size() - 1)]
	if new_scene == "PARTY":
		return [PARTY[name], ARRIVE_EVERY * number, WALK, 0]
	return [[["OUT", FOREVER]], 0.0 if away else LEAVE_EVERY * number, LEAVE, 0]


# --------------------------------------------------------------- one plan --

## [legs, number of the leg where the loop begins] of a person.
func _plan(name: String, stops: Array, now: float, wait: float, speed: float, loop: int) -> Array:
	var lk := look(name, now)
	var leg: Dictionary = _leg(name, now)[0]
	var nodes := {}
	if leg["points"]:   # on the way: both ends of this part are near
		for p in _part(leg, lk):
			nodes[p[2]] = Vector2(p[0], p[1]).distance_to(Vector2(lk["x"], lk["y"]))
	else:
		nodes = {leg["spot"]["node"]: 0.0}
	var legs := []
	var here := Vector2(lk["x"], lk["y"])
	var time := now
	if wait != 0.0 and not leg["points"]:
		legs.append(_leg_of(now, now + wait, null, leg["spot"]))
		time += wait
	var aside := (NAMES.find(name) * 37 % 11) - 5   # everybody walks a little beside the others
	var route := []
	for st in stops:
		route.append(st[0])
	if stops.size() > loop + 1:
		route.append(stops[loop][0])
	var begin := 0
	for i in route.size():
		var key: String = route[i]
		var spot: Dictionary = MEET.get(key, SPOTS.get(key))
		var points := [[here.x, here.y, null]]
		if here != Vector2(spot["x"], spot["y"]):
			for node in shortest(nodes, spot["node"]):
				var n: Vector2 = NODES[node]
				points.append([n.x + aside * 0.8, n.y + aside * 0.8, node])
			points.append([spot["x"], spot["y"], spot["node"]])
			points[0] = [here.x, here.y, points[1][2]]
			var length := walk_length(points)
			legs.append(_leg_of(time, time + length / speed, points, spot))
			time += length / speed
		if i == stops.size():   # back at the first stop of the loop
			break
		if i == loop:
			begin = legs.size()
		legs.append(_leg_of(time, time + stops[i][1], null, spot))
		time += stops[i][1]
		here = Vector2(spot["x"], spot["y"])
		nodes = {spot["node"]: 0.0}
	return [legs, begin]


## The two points of a walk with the person between them.
static func _part(leg: Dictionary, lk: Dictionary) -> Array:
	var pts: Array = leg["points"]
	var me := Vector2(lk["x"], lk["y"])
	var best := []
	var best_cost := INF
	for i in range(pts.size() - 1):
		var a := Vector2(pts[i][0], pts[i][1])
		var b := Vector2(pts[i + 1][0], pts[i + 1][1])
		var cost := a.distance_to(me) + b.distance_to(me) - a.distance_to(b)
		if cost < best_cost:
			best_cost = cost
			best = [pts[i], pts[i + 1]]
	return best


## [leg, time inside the plan]: the plan repeats from its loop leg.
func _leg(name: String, now: float) -> Array:
	var legs: Array = plans[name][0]
	var begin: int = plans[name][1]
	if now >= legs[-1]["end"]:
		var first: float = legs[begin]["start"]
		now = first + fposmod(now - first, legs[-1]["end"] - first)
	for leg in legs:
		if now < leg["end"]:
			return [leg, maxf(now, legs[0]["start"])]
	return [legs[-1], legs[-1]["end"]]


# ---------------------------------------------------- where is everybody --

## Where a person is and what they do at this moment:
## {x, y, heading, action, time} (time = seconds since this action began).
func look(name: String, now: float) -> Dictionary:
	var r := _leg(name, now)
	var leg: Dictionary = r[0]
	var since_leg := maxf(0.0, r[1] - leg["start"])
	var spot: Dictionary = leg["spot"]
	if not leg["points"]:
		return {"x": spot["x"], "y": spot["y"], "heading": spot["heading"], "action": spot["action"], "time": since_leg}
	var pts: Array = leg["points"]
	var speed: float = walk_length(pts) / (leg["end"] - leg["start"])
	var left: float = since_leg * speed
	var a: Array = pts[0]
	var b: Array = pts[1]
	var length := 0.0
	for i in range(pts.size() - 1):
		a = pts[i]
		b = pts[i + 1]
		length = Vector2(a[0], a[1]).distance_to(Vector2(b[0], b[1]))
		if left < length:
			break
		left -= length
	var t: float = left / length if length != 0.0 else 1.0
	return {"x": a[0] + (b[0] - a[0]) * t, "y": a[1] + (b[1] - a[1]) * t,
		"heading": fposmod(rad_to_deg(atan2(b[1] - a[1], b[0] - a[0])), 360.0),
		"action": "run" if speed > 110 else "walk", "time": since_leg}


## {name: look} of all the people that can be seen.
func everybody(now: float) -> Dictionary:
	var looks := {}
	for name in NAMES:
		var lk := look(name, now)
		if lk["action"] != "out":
			looks[name] = lk
	return looks


func guests_inside(now: float) -> bool:
	for n in everybody(now):
		if n != "OWNER":
			return true
	return false


## True while somebody goes through the entrance door.
func at_door(now: float) -> bool:
	for k in everybody(now).values():
		if 445 < k["y"] and k["y"] < 520 and 110 < k["x"] and k["x"] < 170 and k["action"] in ["walk", "run"]:
			return true
	return false
