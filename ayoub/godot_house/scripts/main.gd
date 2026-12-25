## Main scene: sets up the keys, wires the player to the HUD,
## and handles day / night and scenario hot-keys.
extends Node3D

@onready var player: CharacterBody3D = $Player
@onready var hud: CanvasLayer = $HUD
@onready var phone: CanvasLayer = $Phone
@onready var sun: DirectionalLight3D = $Sun
@onready var world_env: WorldEnvironment = $WorldEnvironment

var night := true  ## start at night: the smart lights look best
var plan_view := false  ## M: the house seen from above, like the central app's plan
var _plan_cam: Camera3D


func _enter_tree() -> void:
	_setup_input()


func _ready() -> void:
	player.focus_changed.connect(hud.on_focus_changed)
	# E on a device = take the phone out on that device's page
	player.interact_requested.connect(func(d: SmartDevice, room: String): phone.open_device(d.device_id, room))
	phone.toggled.connect(func(open: bool):
		player.controls_enabled = not open
		player.hold_phone(open))
	_apply_time_of_day()
	# the owner and the guests, moved by the scenarios (people.gd)
	var crowd := PeopleView.new()
	add_child(crowd)
	player.collision_mask |= 8   # people (layer 4) block the player, not the camera
	if "--peopletest" in OS.get_cmdline_user_args():
		var pt := Node.new()
		pt.set_script(load("res://tools/people_test.gd"))
		add_child(pt)
	if "--peopleshots" in OS.get_cmdline_user_args():
		var ps := Node.new()
		ps.set_script(load("res://tools/people_shots.gd"))
		add_child(ps)
	if "--selftest" in OS.get_cmdline_user_args():
		_selftest()
	if "--walktest" in OS.get_cmdline_user_args():
		var wt := Node.new()
		wt.set_script(load("res://tools/walktest.gd"))
		add_child(wt)
	if "--vacuumcheck" in OS.get_cmdline_user_args():
		var vc := Node.new()
		vc.set_script(load("res://tools/vacuum_check.gd"))
		add_child(vc)
	if "--shots" in OS.get_cmdline_user_args():
		var shots := Node.new()
		shots.set_script(load("res://tools/shots.gd"))
		add_child(shots)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_night"):
		night = not night
		_apply_time_of_day()
	elif event.is_action_pressed("toggle_phone"):
		phone.toggle()
	elif event.is_action_pressed("toggle_plan"):
		set_plan_view(not plan_view)
	elif event.is_action_pressed("scenario_home"):
		IoT.send_command("SYS", "RUN_SCENARIO", "HOME")
	elif event.is_action_pressed("scenario_leave"):
		IoT.send_command("SYS", "RUN_SCENARIO", "LEAVE_HOME")


## M key: look at the house from above without roof and ceiling. The rooms,
## lamps and devices are where the central app's plan shows them.
func set_plan_view(on: bool) -> void:
	var changed := on != plan_view
	plan_view = on
	if _plan_cam == null:
		_plan_cam = Camera3D.new()
		_plan_cam.name = "PlanCamera"
		_plan_cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		_plan_cam.size = 16.0
		_plan_cam.far = 120.0
		# centre of the plan sheet (house + garden): u 465, v 280
		_plan_cam.position = Plan.at(465, 280, 40.0)
		_plan_cam.rotation_degrees = Vector3(-90, 0, 0)
		add_child(_plan_cam)
	for n in ["House/Roof", "House/Ceiling"]:
		get_node(n).visible = not on
	player.get_node("Model").visible = true
	if on:
		_plan_cam.current = true
	else:
		player.get_node("CameraPivot/SpringArm3D/Camera3D").current = true
	player.controls_enabled = not on and not phone.is_open
	# name plates: readable from above, like the labels on the plan
	for l in get_tree().get_nodes_in_group("dar_plates"):
		l.visibility_range_end = 0.0 if on else 11.0
		l.visibility_range_begin = 0.0 if on else 1.6
		l.scale = Vector3.ONE * (1.9 if on else 1.0)
		l.no_depth_test = on   # always on top, like the plates on the plan
	hud.show_log(not on)
	_apply_time_of_day()
	if changed:
		hud.show_toast("Plan view: the same rooms as the central app (M to go back)" if on else "Walking view")


func _apply_time_of_day() -> void:
	var env := world_env.environment
	var sky_mat := env.sky.sky_material as ProceduralSkyMaterial
	for l in get_tree().get_nodes_in_group("night_lights"):
		l.visible = night
	env.volumetric_fog_density = 0.012 if night else 0.004
	if night:
		sun.light_energy = 0.12  # moonlight
		sun.light_color = Color(0.55, 0.65, 1.0)
		env.ambient_light_energy = 0.22
		env.background_energy_multiplier = 0.08
		sky_mat.sky_top_color = Color(0.02, 0.03, 0.08)
		sky_mat.sky_horizon_color = Color(0.08, 0.09, 0.15)
	# plan view: a soft even light so every room can be read, like the plan
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR if plan_view else Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_color = Color(0.62, 0.68, 0.82)
	if plan_view:
		env.ambient_light_energy = 0.55
	if not night:
		sun.light_energy = 1.5
		sun.light_color = Color(1.0, 0.95, 0.88)
		env.ambient_light_energy = 0.45
		env.background_energy_multiplier = 1.0
		sky_mat.sky_top_color = Color(0.32, 0.52, 0.85)
		sky_mat.sky_horizon_color = Color(0.7, 0.78, 0.88)


func _setup_input() -> void:
	var keys := {
		"move_forward": [KEY_W, KEY_UP, KEY_Z],
		"move_back": [KEY_S, KEY_DOWN],
		"move_left": [KEY_A, KEY_LEFT, KEY_Q],
		"move_right": [KEY_D, KEY_RIGHT],
		"run": [KEY_SHIFT],
		"jump": [KEY_SPACE],
		"interact": [KEY_E],
		"toggle_mouse": [KEY_ESCAPE],
		"toggle_night": [KEY_N],
		"toggle_log": [KEY_L],
		"toggle_view": [KEY_V],
		"toggle_phone": [KEY_TAB],
		"scenario_home": [KEY_1],
		"scenario_leave": [KEY_2],
		"toggle_plan": [KEY_M],
	}
	for action in keys:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		for k in keys[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = k
			InputMap.action_add_event(action, ev)


## Headless check used while building the project:
##   godot --headless -- --selftest
## Connects, sends a few commands, prints the replies, then quits.
func _selftest() -> void:
	IoT.line_logged.connect(func(d, l): print("[%s] %s" % [d, l]))
	IoT.command_result.connect(func(id, ok, dev, code, detail): print("RESULT id=%d ok=%s %s %s %s" % [id, ok, dev, code, detail]))
	await get_tree().create_timer(1.5).timeout
	IoT.send_command("LOCK", "UNLOCK")
	IoT.send_command("AC", "SET_TEMP", "99")
	IoT.send_command("AC", "SET_TEMP", "22")
	IoT.send_command("LIGHT", "SET_COLOR", "LIVING,BLUE")
	IoT.send_command("VACUUM", "START")
	IoT.send_command("WASHER", "START", "QUICK")
	IoT.send_command("PURIFIER", "SET_SPEED", "AUTO")
	IoT.send_command("NOPE", "X")
	IoT.send_command("TV", "SET_CHANNEL", "3")
	IoT.send_command("CURTAIN", "CLOSE")
	IoT.send_command("FRIDGE", "OPEN_DOOR")
	IoT.send_command("DOORBELL", "RING")
	IoT.send_command("SPRINKLER", "START", "1")
	await get_tree().create_timer(3.0).timeout
	var lock := get_node("House/Devices/Lock")
	print("SELFTEST player anim=%s" % player._anim.current_animation)
	print("SELFTEST door angle=%.1f lock state=%s" % [lock.get_node("DoorPivot").rotation_degrees.y, lock.state])
	print("SELFTEST hall light energy=%.2f" % get_node("House/Devices/Lights/Lamp_HALL/Light").light_energy)
	print("SELFTEST living color=%s" % get_node("House/Devices/Lights/Lamp_LIVING/Light").light_color)
	print("SELFTEST vacuum pos=%s" % get_node("House/Devices/Vacuum/Robot").global_position)
	print("SELFTEST ac text=%s" % get_node("House/Devices/AC/Display").text.replace("\n", " | "))
	print("SELFTEST washer text=%s" % get_node("House/Devices/Washer/Display").text.replace("\n", " | "))
	print("SELFTEST catalog devices=%d scenarios=%s" % [IoT.catalog.size(), IoT.scenarios])
	print("SELFTEST tv input=%s" % get_node("House/Devices/TV").state.get("input"))
	print("SELFTEST curtain scale=%.2f" % get_node("House/Devices/Curtains").get_child(0).get_node("Left").scale.x)
	print("SELFTEST sprinkler emitting=%s" % get_node("House/Devices/Sprinkler/Head/Water").emitting)
	phone.open_home()
	await get_tree().process_frame
	phone.open_device("LIGHT", "KITCHEN")
	await get_tree().process_frame
	print("SELFTEST phone open=%s" % phone.is_open)
	for d in get_node("House/Devices").get_children():
		var tag: Label3D = d.find_child("Tag", true, false)
		if tag:
			print("SELFTEST plate %s" % tag.text)
	for room in ["LIVING", "KITCHEN", "BEDROOM", "HALL"]:
		print("SELFTEST plate %s" % get_node("House/Devices/Lights/Lamp_%s/Plate" % room).text)
	print("SELFTEST done")
	get_tree().quit()
