## Third-person character (press V for first person).
##
## WASD moves relative to the camera, the character turns to face where it
## walks, and the animations follow: Idle, Walking, Running, Jump.
## E uses the device under the crosshair (and plays the "Interact" move).
extends CharacterBody3D

signal focus_changed(device: SmartDevice, room: String)
signal interact_requested(device: SmartDevice, room: String)

@export var walk_speed := 2.4
@export var run_speed := 5.5
@export var jump_velocity := 4.6
@export var mouse_sensitivity := 0.0025
@export var camera_distance := 3.4
@export var use_reach := 2.6  ## how far in front of the character you can use a device

## Weapons that come with the character model: we hide them.
const HIDDEN_PARTS := ["Knife_Offhand", "1H_Crossbow", "2H_Crossbow", "Knife", "Throwable"]
const LOOPING := ["Idle", "Walking_A", "Running_A", "Jump_Idle", "Walking_Backwards"]

@onready var model: Node3D = $Model
@onready var pivot: Node3D = $CameraPivot
@onready var arm: SpringArm3D = $CameraPivot/SpringArm3D
@onready var camera: Camera3D = $CameraPivot/SpringArm3D/Camera3D
@onready var ray: RayCast3D = $CameraPivot/SpringArm3D/Camera3D/InteractRay

var controls_enabled := true
var first_person := false

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _anim: AnimationPlayer
var _spawn := Vector3.ZERO
var _yaw := 0.0
var _pitch := -0.3
var _busy := 0.0  ## seconds left of a one-shot animation (Interact)
var _air := 0.0   ## time since we left the floor (small bumps don't count)
var _phone: Node3D = null  ## phone model in the right hand
var _holding := false
var _focus: SmartDevice = null
var _focus_room := ""


func _ready() -> void:
	_spawn = global_position
	_yaw = rotation.y
	rotation.y = 0.0
	model.rotation.y = _yaw + PI
	ray.add_exception(self)
	arm.add_excluded_object(get_rid())
	for part in HIDDEN_PARTS:
		var n := model.find_child(part, true, false)
		if n:
			n.visible = false
	_anim = model.find_child("AnimationPlayer", true, false)
	if _anim:
		for a in LOOPING:
			if _anim.has_animation(a):
				_anim.get_animation(a).loop_mode = Animation.LOOP_LINEAR
		_play("Idle")
	_make_phone()
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_apply_view()


## A small phone glued to the right-hand bone of the model.
func _make_phone() -> void:
	var hand := model.find_child("handslot_r", true, false)
	if hand == null:
		return
	_phone = Node3D.new()
	_phone.name = "Phone"
	var body := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.1, 0.2, 0.015)
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.05, 0.05, 0.06)
	dark.metallic = 0.6
	dark.roughness = 0.25
	bm.material = dark
	body.mesh = bm
	_phone.add_child(body)
	var screen := MeshInstance3D.new()
	var sm := QuadMesh.new()
	sm.size = Vector2(0.088, 0.18)
	var glow := StandardMaterial3D.new()
	glow.albedo_color = Color(0.2, 0.5, 1.0)
	glow.emission_enabled = true
	glow.emission = Color(0.3, 0.6, 1.0)
	glow.emission_energy_multiplier = 2.0
	sm.material = glow
	screen.mesh = sm
	screen.position.z = 0.008
	_phone.add_child(screen)
	_phone.scale = Vector3.ONE * 1.6
	_phone.rotation_degrees = Vector3(0, 90, 90)
	_phone.visible = false
	hand.add_child(_phone)


## Take the phone out (true) or put it back (false).
func hold_phone(on: bool) -> void:
	_holding = on
	if _phone:
		_phone.visible = on
	velocity.x = 0
	velocity.z = 0
	if on and _anim and _anim.has_animation("Use_Item"):
		_anim.play("Use_Item", 0.2)
		_busy = 999.0
		await get_tree().create_timer(0.45).timeout
		if _holding:
			_anim.pause()  # freeze with the arm up, looking at the phone
	else:
		_busy = 0.0
		_play("Idle")


## Used by the screenshot tool.
func set_view(yaw_deg: float, pitch_deg: float) -> void:
	_yaw = deg_to_rad(yaw_deg)
	_pitch = deg_to_rad(pitch_deg)
	model.rotation.y = _yaw + PI
	pivot.rotation.y = _yaw
	arm.rotation.x = _pitch


func _unhandled_input(event: InputEvent) -> void:
	if not controls_enabled:
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_yaw -= event.relative.x * mouse_sensitivity
		_pitch = clamp(_pitch - event.relative.y * mouse_sensitivity, deg_to_rad(-70), deg_to_rad(45))
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			camera_distance = max(1.5, camera_distance - 0.3)
			_apply_view()
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			camera_distance = min(6.0, camera_distance + 0.3)
			_apply_view()
		else:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event.is_action_pressed("toggle_view"):
		first_person = not first_person
		_apply_view()
	elif event.is_action_pressed("toggle_mouse"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED else Input.MOUSE_MODE_CAPTURED
	elif event.is_action_pressed("interact") and _focus != null:
		_face(_focus.global_position - global_position)
		_play("Interact")
		_busy = 0.9
		interact_requested.emit(_focus, _focus_room)


func _apply_view() -> void:
	if first_person:
		arm.spring_length = 0.0
		arm.position = Vector3.ZERO
		camera.h_offset = 0.0
		pivot.position.y = 1.55
	else:
		arm.spring_length = camera_distance
		# Over-the-shoulder look comes from the camera's h_offset, NOT from
		# moving the arm sideways: a sideways arm starts inside the wall when
		# you stand next to one, and then the camera sees through it.
		arm.position = Vector3.ZERO
		camera.h_offset = 0.2
		pivot.position.y = 1.75


func _physics_process(delta: float) -> void:
	pivot.rotation.y = _yaw
	arm.rotation.x = _pitch

	if not is_on_floor():
		velocity.y -= _gravity * delta

	var input := Vector2.ZERO
	if controls_enabled:
		input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		if Input.is_action_just_pressed("jump") and is_on_floor():
			velocity.y = jump_velocity
			_play("Jump_Start")
			_busy = 0.25

	var running := Input.is_action_pressed("run")
	var speed := run_speed if running else walk_speed
	var dir := Vector3(input.x, 0, input.y).rotated(Vector3.UP, _yaw)
	velocity.x = move_toward(velocity.x, dir.x * speed, speed * delta * 8.0)
	velocity.z = move_toward(velocity.z, dir.z * speed, speed * delta * 8.0)
	move_and_slide()

	if first_person:
		model.rotation.y = _yaw + PI
	elif dir.length() > 0.1:
		_face(dir, delta)

	_animate(delta, dir.length() > 0.1, running)

	# Fell off the world? Come back to the start.
	if global_position.y < -10.0:
		global_position = _spawn
		velocity = Vector3.ZERO

	# The ray starts at the camera, so in third person it must also cover
	# the distance from the camera to the character.
	var reach := use_reach + (arm.get_hit_length() if not first_person else 0.0)
	ray.target_position = Vector3(0, 0, -reach)
	model.visible = (not first_person) and arm.get_hit_length() > 0.7
	_update_focus()


func _face(direction: Vector3, delta: float = 1.0) -> void:
	direction.y = 0
	if direction.length() < 0.01:
		return
	var target := atan2(direction.x, direction.z)  # the model looks along +Z
	model.rotation.y = lerp_angle(model.rotation.y, target, min(1.0, delta * 12.0))


func _animate(delta: float, moving: bool, running: bool) -> void:
	if _anim == null:
		return
	if _busy > 0.0:
		_busy -= delta
		if not moving:
			return
	_air = 0.0 if is_on_floor() else _air + delta
	if _air > 0.15:
		_play("Jump_Idle")
	elif moving:
		_play("Running_A" if running else "Walking_A")
	else:
		_play("Idle")


func _play(anim_name: String) -> void:
	if _anim and _anim.has_animation(anim_name) and _anim.current_animation != anim_name:
		_anim.play(anim_name, 0.2)


## What is under the crosshair? Devices have an Area3D (layer 2) inside
## them; walking up the parents finds the SmartDevice script.
func _update_focus() -> void:
	var device: SmartDevice = null
	var room := ""
	if ray.is_colliding():
		var n: Node = ray.get_collider()
		while n != null and not (n is SmartDevice):
			if room == "" and n.has_meta("room"):
				room = str(n.get_meta("room"))
			n = n.get_parent()
		device = n as SmartDevice
	if device != _focus or room != _focus_room:
		_focus = device
		_focus_room = room
		focus_changed.emit(device, room)
