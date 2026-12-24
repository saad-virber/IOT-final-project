## motion.gd - how things move. The SAME numbers and the same logic as
## ayoub/smart_ui/motion.py, which the device windows and the central app's
## house use. So the 3D house, the plan and the windows show the same
## movement for the same state (nothing extra is sent on the network).
class_name Motion
extends RefCounted

const AIR := {"LOW": 0.35, "MID": 0.6, "HIGH": 1.0}                    # AC: how fast the air leaves (per second)
const FAN := 0.45                                                     # purifier: turns per second, for each fan level
const DRUM := {"FILL": 25.0, "WASH": 110.0, "RINSE": 80.0, "SPIN": 700.0}  # washer: degrees per second
const CURTAIN := 40.0                                                 # curtain: percent per second
const BOLT := 16.0                                                    # lock: steps per second
const JET_TURN := 1.5                                                 # sprinkler: turning
const JET_FLOW := 0.55                                                # sprinkler: water speed
const RING_SECONDS := 3.0                                             # doorbell: how long it rings
const RING_WAVES := 0.9                                               # doorbell: waves per second
const CLEANING := {"QUIET": 0.024, "NORMAL": 0.048, "TURBO": 0.096}   # vacuum: part of the route per second


static func approach(now: float, goal: float, step: float) -> float:
	return now + clampf(goal - now, -step, step)


## Points from p to the dock of the vacuum, around the sofa and table.
static func way_home(p: Vector2) -> Array:
	var dock: Vector2 = Plan.PLACES["VACUUM"]
	if p.x <= 380:                         # the left side of the room is free
		return [p, dock]
	var lane := 139.0 if p.y < 178 else 239.0   # the free lanes above and below the table
	return [p, Vector2(p.x, lane), Vector2(359, lane), dock]


## Where the robot is on the floor plan, from status, progress and mode
## (motion.py VacuumMotion). spot is in plan units, heading in degrees.
class VacuumMotion:
	const DRIVE_HOME := 5.0          # seconds; the robot reports DOCKED after 5 to 6 s
	var spot: Vector2 = Plan.PLACES["VACUUM"]
	var heading := 90.0
	var share := 0.0
	var status = null                # null = nothing known yet
	var home = null                  # [points, length, driven, speed] while it drives to the dock

	func _go_home(seconds: float) -> void:
		var points := Motion.way_home(spot)
		var length := Plan.route_length(points)
		home = [points, length, 0.0, maxf(60.0, length / seconds)] if length > 1 else null

	## One frame. True while the robot still moves.
	func step(dt: float, new_status: String, progress: float, mode: String) -> bool:
		var real := progress / 100.0
		var dock: Vector2 = Plan.PLACES["VACUUM"]
		var first: bool = status == null
		var changed: bool = new_status != status
		status = new_status
		if first and new_status != "DOCKED":           # the window opened late: go there at once
			share = real
			spot = Plan.route_point(Plan.VACUUM_ROUTE, real)[0]
		if new_status == "DOCKING":
			if changed:
				_go_home(DRIVE_HOME)
		elif new_status == "DOCKED":
			share = 0.0
			if changed and not first and spot.distance_to(dock) > 1:
				_go_home(1.0)                          # a little late: hurry
		elif new_status == "CLEANING":
			if real < share:                           # a new cleaning: begin at the dock again
				share = 0.0
			if (changed or home == null) and spot.distance_to(Plan.route_point(Plan.VACUUM_ROUTE, share)[0]) > 3:
				_go_home(1.0)

		var before := spot
		var goal := heading
		if new_status in ["PAUSED", "IDLE"]:
			pass                                       # it stands still, wherever it is
		elif home != null:
			var length: float = home[1]
			var driven: float = minf(length, home[2] + home[3] * dt)
			var rp := Plan.route_point(home[0], driven / length)
			spot = rp[0]
			goal = rp[1]
			home = [home[0], length, driven, home[3]] if driven < length else null
		elif new_status == "CLEANING":
			# follow the reported progress; far behind = faster
			var pace := maxf(Motion.CLEANING.get(mode, 0.048), real - share)
			share = Motion.approach(share, real, pace * dt)
			var rp := Plan.route_point(Plan.VACUUM_ROUTE, share)
			spot = rp[0]
			goal = rp[1]
		else:
			goal = 90.0                                # in the dock, looking down
		var turn := fposmod(goal - heading + 180.0, 360.0) - 180.0
		heading = fposmod(heading + clampf(turn, -270.0 * dt, 270.0 * dt), 360.0)
		return new_status in ["CLEANING", "DOCKING"] or spot != before or absf(turn) > 2
