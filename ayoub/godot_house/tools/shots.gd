## Takes screenshots from a few viewpoints (used to check the scene):
##   godot --path . -- --shots
## Pictures go to user://shots/ (see README for where that is).
extends Node

const VIEWS := [
	# name, player position, camera yaw (deg), camera pitch (deg), night, phone page ("" = closed, "PLAN" = plan view)
	["00_plan_view", Vector3(-5.1, 0.1, 9.0), 0.0, -8.0, true, "PLAN"],
	["01_front_day", Vector3(-5.1, 0.1, 15), 0.0, -8.0, false, ""],
	["02_street_night", Vector3(-3, 0.1, 21.5), -12.0, -6.0, true, ""],
	["03_phone_home", Vector3(-5.1, 0.1, 12), 0.0, -8.0, true, "HOME"],
	["04_phone_vacuum", Vector3(0.0, 0.1, -0.5), -70.0, -14.0, true, "VACUUM"],
	["05_living_tv", Vector3(3.1, 0.1, -2.6), 180.0, -12.0, true, ""],
	["06_kitchen", Vector3(-2.9, 0.1, -0.9), 50.0, -14.0, true, ""],
	["07_garden_day", Vector3(9.4, 0.1, 8.4), -8.0, -14.0, false, ""],
	["08_bedroom", Vector3(0.0, 0.1, 5.2), -120.0, -10.0, true, ""],
	["09_hall", Vector3(-3.0, 0.1, 4.8), 60.0, -8.0, true, ""],
]


func _ready() -> void:
	var main := get_parent()
	var player: Node3D = main.get_node("Player")
	DirAccess.make_dir_recursive_absolute("user://shots")
	while not IoT.is_connected_to_app():
		await get_tree().create_timer(0.5).timeout
	await get_tree().create_timer(1.0).timeout
	for body in ["LOCK:UNLOCK", "LIGHT:ON_ALL", "LIGHT:SET_COLOR:BEDROOM,BLUE", "AC:SET_TEMP:22",
			"PURIFIER:SET_SPEED:2", "VACUUM:START", "TV:SET_CHANNEL:2", "SPRINKLER:START:5", "CURTAIN:SET_POSITION:50"]:
		IoT.send_body(body)
	await get_tree().create_timer(2.5).timeout
	for v in VIEWS:
		main.night = v[4]
		main._apply_time_of_day()
		player.global_position = v[1]
		player.velocity = Vector3.ZERO
		var phone = main.get_node("Phone")
		main.set_plan_view(v[5] == "PLAN")
		if v[5] == "" or v[5] == "PLAN":
			if phone.is_open:
				phone.close()
		elif v[5] == "HOME":
			phone.open_home()
		else:
			phone.open_device(v[5], "LIVING")
		player.set_view(v[2], v[3])
		await get_tree().create_timer(2.5).timeout
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := "user://shots/%s.png" % v[0]
		img.save_png(path)
		print("shot ", ProjectSettings.globalize_path(path))
	get_tree().quit()
