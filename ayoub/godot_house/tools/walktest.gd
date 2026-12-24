## Physics check on the plan layout: walk from the hall into the bedroom,
## into the locked front door, far outside, and keep the camera indoors.
##   godot --headless --path . -- --walktest
extends Node

func _ready() -> void:
	var p: CharacterBody3D = get_parent().get_node("Player")
	var vx := Plan.at(260, 0).x          # the wall with the three passages
	await get_tree().create_timer(0.5).timeout
	# hall -> bedroom through the passage (plan y 366..414)
	p.global_position = Vector3(vx - 1.6, 0.2, Plan.at(0, 390).z)
	p.set_view(-90, -10)                 # look east
	Input.action_press("move_forward")
	await get_tree().create_timer(2.5).timeout
	Input.action_release("move_forward")
	print("WALKTEST hall -> bedroom: x=%.2f (needs > %.2f) -> %s" % [p.global_position.x, vx + 0.4, "PASS" if p.global_position.x > vx + 0.4 else "FAIL"])
	# hall -> living room (plan y 262..302)
	p.global_position = Vector3(vx - 1.6, 0.2, Plan.at(0, 282).z)
	p.set_view(-90, -10)
	Input.action_press("move_forward")
	await get_tree().create_timer(2.5).timeout
	Input.action_release("move_forward")
	print("WALKTEST hall -> living: x=%.2f -> %s" % [p.global_position.x, "PASS" if p.global_position.x > vx + 0.4 else "FAIL"])
	# the locked front door stops you
	p.global_position = Vector3(Plan.at(140, 0).x, 0.2, 9)
	p.set_view(0, -10)
	Input.action_press("move_forward")
	await get_tree().create_timer(3.0).timeout
	Input.action_release("move_forward")
	print("WALKTEST front door (locked) stops you: z=%.2f -> %s" % [p.global_position.z, "PASS" if p.global_position.z > 6.1 else "FAIL (door open?)"])
	# the glass wall stops you
	p.global_position = Vector3(6.6, 0.2, Plan.at(0, 158).z)
	p.set_view(-90, -10)
	Input.action_press("move_forward")
	await get_tree().create_timer(2.5).timeout
	Input.action_release("move_forward")
	print("WALKTEST glass wall stops you: x=%.2f -> %s" % [p.global_position.x, "PASS" if p.global_position.x < 8.0 else "FAIL"])
	p.global_position = Vector3(40, 3.0, 40)
	Input.action_press("move_right")
	await get_tree().create_timer(6.0).timeout
	Input.action_release("move_right")
	print("WALKTEST outside: pos=%s on_floor=%s -> %s" % [p.global_position.snapped(Vector3.ONE * 0.01), p.is_on_floor(), "PASS" if p.global_position.y > -0.1 and p.global_position.x < 60 else "FAIL"])
	# Camera checks in every room (ceiling at 3.6 m)
	var cam: Camera3D = p.get_node("CameraPivot/SpringArm3D/Camera3D")
	var worst := ""
	var spots := [Vector3(5.6, 0.2, -1.0), Vector3(7.3, 0.2, -2.6), Vector3(-1.4, 0.2, -3.5), Vector3(-3.2, 0.2, -1.0),
		Vector3(-5.0, 0.2, 3.0), Vector3(6.2, 0.2, 4.8), Vector3(-1.2, 0.2, 2.2)]
	for spot in spots:
		for yaw in [0.0, 90.0, 180.0, 270.0]:
			for pitch in [-70.0, 0.0, 45.0]:
				p.global_position = spot
				p.velocity = Vector3.ZERO
				p.set_view(yaw, pitch)
				for i in 4:
					await get_tree().physics_frame
				var c := cam.global_position
				var inside := c.y < 3.6 and c.y > 0.05 and c.x > -7.95 and c.x < 7.95 and c.z > -5.95 and c.z < 5.95
				if not inside:
					worst += " %s/%d/%d->%s" % [spot, yaw, pitch, c.snapped(Vector3.ONE * 0.01)]
	print("WALKTEST camera stays inside the house: %s%s" % ["PASS" if worst == "" else "FAIL", worst])
	get_tree().quit()
