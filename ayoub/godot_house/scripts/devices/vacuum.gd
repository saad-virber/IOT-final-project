## Robot vacuum. It moves EXACTLY like the robot on the central app's plan
## and in the vacuum window: the same VacuumMotion as smart_ui/motion.py.
## Progress 40 % = the point at 40 % of the length of Plan.VACUUM_ROUTE.
## PAUSED / IDLE: stands still. DOCKING: drives home around the sofa and
## table in 5 s. A new START first drives to the dock, then the route.
## The floor it has already cleaned is shown as a light trail.
## State keys: status (IDLE, CLEANING, PAUSED, DOCKING, DOCKED), battery,
##             progress, mode
extends SmartDevice

@onready var robot: Node3D = $Robot
@onready var ring: CSGTorus3D = $Robot/Ring

var _motion := Motion.VacuumMotion.new()   # same logic as smart_ui/motion.py
var _trail: MeshInstance3D
var _trail_mesh := ImmediateMesh.new()
var _trail_drawn := -1.0


func _dock() -> Vector3:
	return Plan.p3(Plan.PLACES["VACUUM"], 0.07)


func _ready() -> void:
	super()
	robot.global_position = _dock()
	robot.rotation.y = Plan.yaw(90.0)
	if _tag:
		_tag.reparent(robot, false)
		_tag.position = Vector3(0, 0.55, 0)
	# the cleaned-floor trail
	_trail = MeshInstance3D.new()
	_trail.name = "Trail"
	_trail.mesh = _trail_mesh
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(Color("#9fe9f2"), 0.16)
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	_trail.material_override = m
	_trail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_trail)
	_trail.global_transform = Transform3D.IDENTITY


func _apply_state() -> void:
	var c := Dar.OFF
	if is_online:
		match s("status"):
			"CLEANING", "DOCKING": c = Dar.CYAN
			"PAUSED": c = Dar.AMBER
			"IDLE": c = Dar.MUTED
			_: c = Dar.TEAL
		if s("battery", "100").to_int() < 15:
			c = Dar.RED
	set_emission(ring, c, 3.0 if is_online else 0.0)


func _on_event(event: String, _kv: Dictionary, _raw: String) -> void:
	if event == "BATTERY_LOW" and _tag:
		_tag.text = "VACUUM  battery low, going home"
		_tag.modulate = Dar.RED


func _process(delta: float) -> void:
	if is_online:
		_motion.step(delta, s("status", "DOCKED"), s("progress", "0").to_float(), s("mode", "NORMAL"))
	robot.global_position = Plan.p3(_motion.spot, 0.07)
	robot.rotation.y = Plan.yaw(_motion.heading)
	# the trail of cleaned floor, like on the plan (house.py)
	var trail := _motion.share if s("status") in ["CLEANING", "PAUSED", "IDLE", "DOCKING"] else 0.0
	if absf(trail - _trail_drawn) > 0.002:
		_draw_trail(trail)


## Light ribbon over the part of the route already cleaned.
func _draw_trail(share: float) -> void:
	_trail_drawn = share
	_trail_mesh.clear_surfaces()
	if share <= 0.001:
		return
	var route: Array = Plan.VACUUM_ROUTE
	var pts: Array[Vector3] = []
	var total := 0.0
	for i in range(route.size() - 1):
		total += (route[i] as Vector2).distance_to(route[i + 1])
	var left := share * total
	pts.append(Plan.p3(route[0], 0.075))
	for i in range(route.size() - 1):
		var a: Vector2 = route[i]
		var b: Vector2 = route[i + 1]
		var length := a.distance_to(b)
		if left <= length:
			pts.append(Plan.p3(a.lerp(b, left / maxf(length, 0.001)), 0.075))
			break
		pts.append(Plan.p3(b, 0.075))
		left -= length
	var w := 0.22
	_trail_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(pts.size() - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var dir := b - a
		if dir.length() < 0.001:
			continue
		var side := dir.normalized().cross(Vector3.UP) * w
		var a2 := a - dir.normalized() * w   # overlap the corners
		var b2 := b + dir.normalized() * w
		for v in [a2 - side, b2 - side, b2 + side, a2 - side, b2 + side, a2 + side]:
			_trail_mesh.surface_add_vertex(v)
	_trail_mesh.surface_end()
