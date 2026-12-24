## Checks that the 3D robot follows the reported progress along the plan route.
##   godot --headless --path . -- --vacuumcheck
extends Node

func _ready() -> void:
	var vac = get_parent().get_node("House/Devices/Vacuum")
	while not IoT.is_connected_to_app():
		await get_tree().create_timer(0.5).timeout
	IoT.send_body("VACUUM:SET_MODE:TURBO")
	IoT.send_body("VACUUM:START")
	var worst := 0.0
	for i in 12:
		await get_tree().create_timer(1.0).timeout
		var m = vac._motion
		var progress: float = vac.s("progress", "0").to_float() / 100.0
		worst = maxf(worst, absf(m.share - progress)) if i > 2 else worst
		print("VACUUM t=%2ds status=%s progress=%.2f share=%.3f spot=%s robot=%s" % [i + 1, vac.s("status"), progress, m.share, m.spot.round(), vac.get_node("Robot").global_position.snapped(Vector3.ONE * 0.01)])
	IoT.send_body("VACUUM:DOCK")
	await get_tree().create_timer(6.5).timeout
	var m2 = vac._motion
	print("VACUUM after DOCK: status=%s spot=%s (dock %s) -> %s" % [vac.s("status"), m2.spot.round(), Plan.PLACES["VACUUM"], "PASS" if m2.spot.distance_to(Plan.PLACES["VACUUM"]) < 1.0 else "FAIL"])
	print("VACUUM worst gap share/progress after 3 s = %.3f -> %s" % [worst, "PASS" if worst < 0.12 else "FAIL"])
	IoT.send_body("VACUUM:SET_MODE:NORMAL")
	await get_tree().create_timer(0.5).timeout
	get_tree().quit()
