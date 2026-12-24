## The house plan of the central app, in 3D.
##
## ayoub/smart_ui/house_map.py draws the house on a sheet of 900 x 560
## "units". This file uses the SAME numbers, so every room, door, lamp and
## device is at the same place in the 3D house as on the central app's plan.
##   plan (u, v)  ->  3D (x, z) in metres
##   u = left..right = west..east (x),  v = top..bottom = north..south (z)
## The house (u 30..634, v 30..490) becomes 16 m x 12 m (x -8..8, z -6..6).
class_name Plan

const SX := 16.0 / 604.0   # metres per plan unit, east-west
const SZ := 12.0 / 460.0   # metres per plan unit, north-south
const CU := 332.0          # plan centre of the house
const CV := 260.0

## Copied from house_map.py (keep both files the same)
const LAMPS := {"LIVING": Vector2(450, 166), "KITCHEN": Vector2(146, 152),
		"BEDROOM": Vector2(450, 398), "HALL": Vector2(143, 366)}
const PLACES := {
	"AC": Vector2(450, 37), "TV": Vector2(450, 299), "CURTAIN": Vector2(633, 158), "PURIFIER": Vector2(604, 278),
	"VACUUM": Vector2(290, 52), "FRIDGE": Vector2(56, 58), "WASHER": Vector2(54, 202),
	"LOCK": Vector2(140, 493), "DOORBELL": Vector2(192, 502), "SPRINKLER": Vector2(800, 262),
}
const SPRAY := 62.0        # radius of the watered circle (plan units)
const DOCK_SECONDS := 6.0  # the robot needs 6 s to drive home (vacuum_device.py)
## The vacuum drives this route over the free floor of the living room.
const VACUUM_ROUTE := [Vector2(290, 52), Vector2(290, 262), Vector2(313, 262), Vector2(313, 64), Vector2(336, 64),
	Vector2(336, 262), Vector2(359, 262), Vector2(359, 64), Vector2(359, 139), Vector2(540, 139), Vector2(540, 64),
	Vector2(563, 64), Vector2(563, 262), Vector2(386, 262), Vector2(386, 239), Vector2(540, 239), Vector2(540, 216),
	Vector2(386, 216), Vector2(386, 239), Vector2(586, 239), Vector2(586, 64), Vector2(608, 92), Vector2(608, 236)]


## Plan point -> 3D point (metres).
static func at(u: float, v: float, y := 0.0) -> Vector3:
	return Vector3((u - CU) * SX, y, (v - CV) * SZ)


static func p3(p: Vector2, y := 0.0) -> Vector3:
	return at(p.x, p.y, y)


## Same as house_map.route_point: the point after `share` (0..1) of the
## route length, and the heading in plan degrees (0 = east, 90 = south).
## Returns [Vector2 point, float heading].
static func route_point(route: Array, share: float) -> Array:
	var total := 0.0
	for i in range(route.size() - 1):
		total += (route[i] as Vector2).distance_to(route[i + 1])
	var left := clampf(share, 0.0, 1.0) * total
	for i in range(route.size() - 1):
		var a: Vector2 = route[i]
		var b: Vector2 = route[i + 1]
		var length := a.distance_to(b)
		if left <= length:
			var t := left / length if length > 0.0 else 0.0
			return [a.lerp(b, t), rad_to_deg(atan2(b.y - a.y, b.x - a.x))]
		left -= length
	var a2: Vector2 = route[route.size() - 2]
	var b2: Vector2 = route[route.size() - 1]
	return [b2, rad_to_deg(atan2(b2.y - a2.y, b2.x - a2.x))]


static func route_length(route: Array) -> float:
	var total := 0.0
	for i in range(route.size() - 1):
		total += (route[i] as Vector2).distance_to(route[i + 1])
	return total


## Plan heading (degrees, 90 = south) -> yaw of a 3D object whose front is -Z.
static func yaw(heading_deg: float) -> float:
	var h := deg_to_rad(heading_deg)
	return atan2(-cos(h), -sin(h))
