## One person in the 3D house (the owner or a guest).
##
## The person does not decide anything: people_view.gd gives it, every
## frame, the "look" that people.gd (= smart_ui/people.py) computes:
## {x, y, heading, action, time}. This script only shows it: places the
## model, turns it, and plays the animation of the action.
## Seats: people.py places a sitting person near a chair or the sofa; here
## we snap them onto the nearest real seat of the 3D furniture (visual only).
class_name Person
extends Node3D

## Animations of the KayKit characters that must repeat
const LOOPING := ["Idle", "Walking_A", "Running_A", "Sit_Chair_Idle", "Lie_Idle", "Cheer", "Interact",
		"Spellcasting", "Unarmed_Idle"]
## Seats of the 3D house, plan units: position, heading (90 = facing south)
const SEATS := [
	[Vector2(406, 101), 90.0], [Vector2(450, 101), 90.0], [Vector2(494, 101), 90.0],   # sofa
	[Vector2(122, 127), 90.0], [Vector2(171, 127), 90.0],                              # dining chairs, north side
	[Vector2(122, 183), 270.0], [Vector2(171, 183), 270.0],                            # dining chairs, south side
	[Vector2(300, 446), 90.0],                                                         # desk chair
]
const SEAT_SNAP := 45.0    ## plan units
const BED := Vector2(460, 352)
const BED_Y := 0.42        ## the mattress, metres

var person_id := ""
var model: Node3D
var action := "out"
var _anim: AnimationPlayer
var _body: AnimatableBody3D
var _yaw := 0.0


## look_def = {model, scale, top, legs (colours), hide: [...]}
func setup(id: String, look_def: Dictionary) -> void:
	person_id = id
	name = id
	model = (load(look_def["model"]) as PackedScene).instantiate()
	model.name = "Model"
	model.scale = Vector3.ONE * float(look_def.get("scale", 0.8))
	add_child(model)
	for part in look_def.get("hide", []):
		var n := model.find_child(part, true, false)
		if n:
			n.visible = false
	# clothes colours: the body = the top, the legs = the trousers
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var c = null
		if String(mi.name).ends_with("_Body"):
			c = look_def.get("top")
		elif String(mi.name).contains("_Leg"):
			c = look_def.get("legs")
		if c != null:
			var m := StandardMaterial3D.new()
			m.albedo_color = c
			m.roughness = 0.85
			for i in (mi as MeshInstance3D).get_surface_override_material_count():
				(mi as MeshInstance3D).set_surface_override_material(i, m)
	_anim = model.find_child("AnimationPlayer", true, false)
	if _anim:
		for a in LOOPING:
			if _anim.has_animation(a):
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
		_anim.speed_scale = 0.94 + 0.03 * (absi(hash(id)) % 5)   # not everyone in step
	# a body so the player bumps into people (layer 4; the camera ignores it)
	_body = AnimatableBody3D.new()
	_body.collision_layer = 8
	_body.collision_mask = 0
	_body.sync_to_physics = false
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.25
	cap.height = 1.6
	cs.shape = cap
	cs.position.y = 0.8
	_body.add_child(cs)
	add_child(_body)
	visible = false


## Show one look of people.gd. delta = seconds since the last frame.
func show_look(lk: Dictionary, delta: float) -> void:
	var act: String = lk["action"]
	var was := action
	action = act
	if act == "out":
		visible = false
		_body.process_mode = Node.PROCESS_MODE_DISABLED
		return
	var first := not visible
	visible = true
	var p := Vector2(lk["x"], lk["y"])
	var heading: float = lk["heading"]
	var y := 0.0
	if act in ["sit", "read"]:
		var seat := _seat(p)
		if not seat.is_empty():
			p = seat[0]
			heading = seat[1]
	elif act == "sleep":
		p = BED
		heading = 90.0
		y = BED_Y
	position = Plan.at(p.x, p.y, y)
	_yaw = lerp_angle(_yaw, Plan.yaw(heading), 1.0 if first else minf(1.0, delta * 9.0))
	model.rotation.y = _yaw + PI   # the KayKit models look along +Z
	var solid := act in ["walk", "run", "stand", "dance", "drink", "use", "wave"]
	_body.process_mode = Node.PROCESS_MODE_INHERIT if solid else Node.PROCESS_MODE_DISABLED
	_body.global_transform = Transform3D(Basis.IDENTITY, global_position)
	_animate(act, float(lk["time"]), act != was or first)


func _seat(p: Vector2) -> Array:
	var best := []
	var best_d := SEAT_SNAP
	for s in SEATS:
		var d: float = p.distance_to(s[0])
		if d < best_d:
			best_d = d
			best = s
	return best


## The animation of an action. time = seconds since the action began, so
## a person who sat down long ago is already sitting (window opened late).
func _animate(act: String, time: float, changed: bool) -> void:
	if _anim == null:
		return
	match act:
		"walk":
			_play("Walking_A")
		"run":
			_play("Running_A")
		"sit", "read":
			_play_then("Sit_Chair_Down", "Sit_Chair_Idle", time, changed)
		"sleep":
			_play_then("Lie_Down", "Lie_Idle", time, changed)
		"dance":
			# change the move every few seconds, the same in every window
			_play(["Cheer", "Spellcasting"][int(time / 3.2) % 2])
		"drink":
			_play("Use_Item" if fmod(time, 5.0) < 1.4 else "Idle")   # a sip every 5 s
		"use":
			_play("Interact")
		"wave":
			_play("Cheer")
		_:
			_play("Idle")


func _play_then(first: String, then: String, time: float, changed: bool) -> void:
	if not _anim.has_animation(first):
		_play(then)
		return
	var length := _anim.get_animation(first).length
	if time < length:
		if changed or _anim.current_animation != first:
			_anim.play(first, 0.2)
			_anim.seek(time, true)
	else:
		_play(then)


func _play(anim_name: String) -> void:
	if _anim.has_animation(anim_name) and _anim.current_animation != anim_name:
		_anim.play(anim_name, 0.2)
