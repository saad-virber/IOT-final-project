## Checks for the people of the house. Run:
##   python tools/people_ref.py        (makes tools/people_ref.json from smart_ui/people.py)
##   godot --path . -- --peopletest [--ref=/path/people_ref.json]
## 1. same answers as smart_ui/people.py (reference file made by Python)
## 2. no walk of the plan goes through a wall or furniture of the 3D house
## 3. live: PARTY -> GOOD_NIGHT in the real scene (guests leave, owner in bed)
extends Node

var _fails := 0


func _ready() -> void:
	await get_tree().create_timer(1.0).timeout
	_compare()
	await get_tree().physics_frame
	_paths()
	await _live()
	print("PEOPLETEST ", "PASS" if _fails == 0 else "FAIL (%d)" % _fails)
	get_tree().quit()


func _check(ok: bool, what: String) -> void:
	print("  ", "PASS " if ok else "FAIL ", what)
	if not ok:
		_fails += 1


func _compare() -> void:
	var ref_path := ""
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--ref="):
			ref_path = a.substr(6)
	if ref_path == "":
		ref_path = ProjectSettings.globalize_path("res://tools/people_ref.json")   # made by tools/people_ref.py
	if not FileAccess.file_exists(ref_path):
		print("  (no --ref file: skip the compare with people.py)")
		return
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ref_path))
	var seq: Array = ref["seq"]
	var people := People.new(0.0)
	var cur := "AWAY"
	var since := 0.0
	var k := 0
	var worst := 0.0
	var wrong_action := 0
	var by_time := {}
	for row in ref["looks"]:
		var t: float = row[0]
		if not by_time.has(t):
			by_time[t] = []
		by_time[t].append(row)
	var times := by_time.keys()
	times.sort()
	for t in times:
		while k < seq.size() and float(seq[k][0]) <= t + 1e-9:
			people.follow(seq[k][1], cur, t - since, 0.0, t)
			cur = seq[k][1]
			since = t
			k += 1
		for row in by_time[t]:
			var lk := people.look(row[1], t)
			var d := Vector2(lk["x"], lk["y"]).distance_to(Vector2(row[2], row[3]))
			worst = maxf(worst, d)
			if lk["action"] != row[5]:
				wrong_action += 1
				if wrong_action <= 5:
					print("    t=%.2f %s godot %s python %s" % [t, row[1], lk["action"], row[5]])
	_check(worst < 0.01 and wrong_action == 0,
		"same as people.py: %d looks, worst distance %.4f plan units, %d different actions" % [ref["looks"].size(), worst, wrong_action])


## Every way between two nodes, and every spot to its node: a body of
## 0.36 m wide, 0.15..1.5 m high must not touch walls or solid furniture.
func _paths() -> void:
	var space := get_viewport().world_3d.direct_space_state
	var shape := BoxShape3D.new()
	shape.size = Vector3(0.36, 1.35, 0.36)
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.collision_mask = 1
	var segs := []
	for way in People.WAYS.split(","):
		var ab := way.strip_edges().split(" ", false)
		segs.append([ab[0] + "-" + ab[1], People.NODES[ab[0]], People.NODES[ab[1]]])
	for key in People.SPOTS:
		var s: Dictionary = People.SPOTS[key]
		if s["action"] in ["sit", "read", "sleep"]:
			continue   # the last step onto a seat or the bed goes into the furniture on purpose
		var to := Vector2(s["x"], s["y"])
		if s["action"] == "use":   # the last 30 cm: standing right at the counter / machine
			var from: Vector2 = People.NODES[s["node"]]
			to = to - (to - from).normalized() * 0.3 / Plan.SZ
		segs.append(["spot " + key, People.NODES[s["node"]], to])
	for key in People.MEET:
		var s: Dictionary = People.MEET[key]
		segs.append(["meet " + key, People.NODES[s["node"]], Vector2(s["x"], s["y"])])
	var bad := 0
	for seg in segs:
		var a := Plan.p3(seg[1], 0.825)
		var b := Plan.p3(seg[2], 0.825)
		var steps := maxi(1, int(a.distance_to(b) / 0.1))
		var hit := ""
		for i in steps + 1:
			q.transform = Transform3D(Basis.IDENTITY, a.lerp(b, float(i) / steps))
			var res := space.intersect_shape(q, 4)
			for r in res:
				var c: Node = r["collider"]
				if c and c.get_parent() and c.get_parent().name == "DoorPivot":
					continue   # the front door opens for people (people_view.gd)
				var n: String = String(c.name) if c else "?"
				if c and c.get_parent():
					n = String(c.get_parent().name) + "/" + n
				hit = "%s at %.0f%%" % [n, 100.0 * i / steps]
				break
			if hit != "":
				break
		if hit != "":
			bad += 1
			print("    blocked: %s  (%s)" % [seg[0], hit])
	_check(bad == 0, "%d walks checked against walls and furniture, %d blocked" % [segs.size(), bad])


func _scene(crowd: PeopleView, scene: String, before: String, lasted: float) -> void:
	if _central:
		IoT.send_command("SYS", "RUN_SCENARIO", scene)   # the central app answers with SYS:PEOPLE
	else:
		crowd.follow(scene, before, lasted, 0.0)


var _central := false


func _live() -> void:
	var crowd: PeopleView = get_tree().root.find_child("People", true, false)
	for i in 10:
		if IoT.is_connected_to_app():
			break
		await get_tree().create_timer(0.5).timeout
	_central = IoT.is_connected_to_app()
	print("  live test ", "with the central app" if _central else "without a central app")
	_scene(crowd, "HOME", "AWAY", 0.0)
	await get_tree().create_timer(1.0).timeout
	if _central:
		_check(crowd.got_people_line, "the central app sends SYS:PEOPLE (scene %s)" % crowd.people.scene)
	_scene(crowd, "PARTY", "HOME", 1.0)
	await get_tree().create_timer(14.0).timeout
	var n := crowd.count_visible()
	_check(n == 10, "PARTY: %d people in the house (10 expected)" % n)
	var dancing := 0
	for p in crowd.persons.values():
		if (p as Person).action == "dance":
			dancing += 1
	_check(dancing >= 3, "PARTY: %d people dancing" % dancing)
	_scene(crowd, "GOOD_NIGHT", "PARTY", 14.0)
	var door_seen := false
	for i in 40:
		await get_tree().create_timer(0.5).timeout
		var lock := get_tree().root.find_child("Lock", true, false)
		if lock and lock.get("_held"):
			door_seen = true
	_check(door_seen, "GOOD_NIGHT: the front door opened while the guests went out")
	n = crowd.count_visible()
	var owner: Person = crowd.persons["OWNER"]
	_check(n == 1, "GOOD_NIGHT: %d person left in the house (the owner)" % n)
	_check(owner.action == "sleep" and owner.position.distance_to(Plan.p3(Person.BED, Person.BED_Y)) < 0.05,
		"GOOD_NIGHT: the owner sleeps in the bed (%s)" % owner.action)
