## Screenshots of the people during the scenarios, with the central app:
##   godot --path . --resolution 1600x900 -- --peopleshots
## Runs PARTY, MOVIE, GOOD_NIGHT, EMERGENCY through the central app
## (SYS:RUN_SCENARIO) and takes pictures. Saved in user://shots/people_*.png
extends Node

# scenario to start ("" = keep), seconds to wait, name, player position, yaw, pitch, plan view
const STEPS := [
	# scenario, wait, name, player position, yaw, pitch, plan view, night
	["PARTY", 14.0, "people_1_party_living", Vector3(-0.9, 0.1, 0.7), -40.0, -16.0, false, true],
	["", 0.3, "people_2_party_plan", Vector3(-5.1, 0.1, 9.0), 0.0, -8.0, true, true],
	["", 0.3, "people_3_party_kitchen", Vector3(-0.9, 0.1, -0.9), 70.0, -18.0, false, true],
	["GOOD_NIGHT", 3.0, "people_4_goodnight_bye", Vector3(-3.2, 0.1, 1.2), 175.0, -14.0, false, true],
	["", 20.0, "people_5_goodnight_bed", Vector3(0.4, 0.1, 5.4), -25.0, -20.0, false, false],
	["MOVIE", 8.0, "people_6_movie", Vector3(3.1, 0.1, 0.4), 0.0, -12.0, false, true],
	["EMERGENCY", 6.0, "people_7_emergency", Vector3(-5.1, 0.1, 12.0), 0.0, -8.0, false, false],
]


func _ready() -> void:
	var main := get_parent()
	var player: Node3D = main.get_node("Player")
	DirAccess.make_dir_recursive_absolute("user://shots")
	while not IoT.is_connected_to_app():
		await get_tree().create_timer(0.5).timeout
	await get_tree().create_timer(1.0).timeout
	IoT.send_command("SYS", "RUN_SCENARIO", "HOME")
	await get_tree().create_timer(9.0).timeout
	for s in STEPS:
		if s[0] != "":
			IoT.send_command("SYS", "RUN_SCENARIO", s[0])
		main.night = s[7]
		main._apply_time_of_day()
		player.global_position = s[3]
		player.velocity = Vector3.ZERO
		main.set_plan_view(s[6])
		player.set_view(s[4], s[5])
		await get_tree().create_timer(s[1]).timeout
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := "user://shots/%s.png" % s[2]
		img.save_png(path)
		var crowd = main.get_node("People")
		print("shot ", s[2], "  people visible: ", crowd.count_visible(), "  scene: ", crowd.people.scene)
	get_tree().quit()
