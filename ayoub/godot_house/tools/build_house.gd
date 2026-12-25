## Builds scenes/main.tscn (the whole house) from code.
##
## Run from the project folder:
##   godot --headless --path . res://tools/build_house.tscn
##
## Why a builder? Every wall, room and device position is written here as
## numbers you can read and change, then saved as a normal scene you can
## open and edit in the Godot editor. WARNING: running it again overwrites
## scenes/main.tscn, so edit either the builder or the scene, not both.
##
## Units are metres. X = east, Z = south (the street side), Y = up.
## House footprint: x -8..8, z -6..6, walls 3 m high.
##
##   z=-6 +------------------+-----------------+
##        |  BEDROOM         |  KITCHEN +      |
##        |                  |  LAUNDRY        |
##   z=-1 +---------door-----+                 |
##        |                  +-----door--------+ z=1
##        |  LIVING ROOM     arch   HALL       |
##        |                  |                 |
##   z=6  +------------------+----FRONT DOOR---+
##       x=-8               x=2      x=5      x=8
##
## 3D models: KayKit by Kay Lousberg (CC0) - see assets/*/LICENSE.txt
extends Node

const WALL_H := 3.6  ## high ceilings so the camera has room
const WALL_T := 0.2
const KK := 0.7      ## scale of KayKit furniture to real metres
const CITY := 4.8    ## scale of KayKit city props to real metres

var scene_root: Node3D
var M := {}  # materials


func _ready() -> void:
	_make_materials()
	scene_root = Node3D.new()
	scene_root.name = "Main"
	scene_root.set_script(load("res://scripts/main.gd"))

	_environment()
	_player()
	var hud := CanvasLayer.new()
	hud.name = "HUD"
	hud.set_script(load("res://scripts/ui/hud.gd"))
	scene_root.add_child(hud)
	var phone := CanvasLayer.new()
	phone.name = "Phone"
	phone.layer = 2
	phone.set_script(load("res://scripts/ui/phone.gd"))
	scene_root.add_child(phone)

	_outside()
	var house := _node(scene_root, "House")
	_structure(house)
	_furniture(house)
	var devices := _node(house, "Devices")
	_lights(devices)
	_lock(devices)
	_ac(devices)
	_purifier(devices)
	_washer(devices)
	_vacuum(devices)
	_tv(devices)
	_curtains(devices)
	_fridge(devices)
	_doorbell(devices)
	_sprinkler(devices)

	_set_owner(scene_root, scene_root)
	var scene := PackedScene.new()
	var err := scene.pack(scene_root)
	if err == OK:
		err = ResourceSaver.save(scene, "res://scenes/main.tscn")
	print("build_house: saved scenes/main.tscn -> ", error_string(err))
	scene_root.free()
	get_tree().quit(0 if err == OK else 1)


# ------------------------------------------------------------ helpers ---

func _mat(color: Color, rough := 0.85, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
	m.metallic = metal
	return m


func _shader(file: String, params := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/" + file)
	for k in params:
		m.set_shader_parameter(k, params[k])
	return m


func _make_materials() -> void:
	M.wall = _shader("plaster.gdshader")
	M.wall_out = _shader("plaster.gdshader", {"paint": Color(0.86, 0.82, 0.74), "strength": 0.1})
	M.ceiling = _shader("plaster.gdshader", {"paint": Color(0.97, 0.97, 0.96), "strength": 0.03})
	M.roof = _shader("roof.gdshader")
	M.wood_floor = _shader("planks.gdshader")
	M.bedroom_floor = _shader("planks.gdshader", {"wood_light": Color(0.75, 0.6, 0.45), "wood_dark": Color(0.55, 0.4, 0.28)})
	M.tile = _shader("tiles.gdshader")
	M.hall_floor = _shader("tiles.gdshader", {"tile_color": Color(0.22, 0.45, 0.42), "grout_color": Color(0.82, 0.78, 0.68), "tile_size": 0.35})
	M.deck = _shader("planks.gdshader", {"wood_light": Color(0.62, 0.48, 0.34), "wood_dark": Color(0.45, 0.33, 0.22)})
	M.cushion = _mat(Color(0.79, 0.54, 0.29), 0.95)
	M.teal = _mat(Color(0.18, 0.5, 0.53), 0.9)
	M.water = _mat(Color(0.12, 0.42, 0.5), 0.05, 0.2)
	M.tile_dark = _shader("tiles.gdshader", {"tile_color": Color(0.35, 0.36, 0.38), "tile_size": 0.5})
	M.grass = _shader("grass.gdshader")
	M.stone = _shader("paving.gdshader")
	M.door = _mat(Color(0.36, 0.22, 0.12), 0.45)
	M.frame = _mat(Color(0.18, 0.18, 0.2), 0.4, 0.3)
	M.metal = _mat(Color(0.75, 0.76, 0.78), 0.25, 0.9)
	M.dark = _mat(Color(0.06, 0.06, 0.07), 0.35)
	M.white = _mat(Color(0.95, 0.95, 0.95), 0.4)
	M.wood = _mat(Color(0.45, 0.3, 0.18), 0.5)
	M.wood_light = _mat(Color(0.78, 0.64, 0.45), 0.55)
	M.leaf = _mat(Color(0.18, 0.4, 0.16), 0.9)
	M.leaf2 = _mat(Color(0.25, 0.5, 0.2), 0.9)
	M.fabric = _mat(Color(0.3, 0.38, 0.5), 0.95)
	M.fabric2 = _mat(Color(0.75, 0.35, 0.3), 0.95)
	M.trunk = _mat(Color(0.33, 0.22, 0.14), 0.9)
	M.base = _mat(Color(0.5, 0.47, 0.43), 0.9)
	var glass := _mat(Color(0.75, 0.88, 1.0, 0.12), 0.02, 0.0)
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	M.glass = glass
	var screen := _mat(Color(0.02, 0.03, 0.05), 0.1)
	screen.emission_enabled = true
	screen.emission = Color(0.2, 0.45, 0.8)
	screen.emission_energy_multiplier = 0.8
	M.screen = screen
	var window_glow := _mat(Color(1, 0.8, 0.5), 0.5)
	M.window_glow = window_glow


## A fresh material each call, for parts whose colour changes at runtime.
func _glow(color: Color) -> StandardMaterial3D:
	var m := _mat(color, 0.4)
	m.emission_enabled = true
	m.emission = color
	m.emission_energy_multiplier = 1.0
	return m


## Plan point (smart_ui/house_map.py units) -> 3D position in metres.
func _P(u: float, v: float, y := 0.0) -> Vector3:
	return Plan.at(u, v, y)


func _node(parent: Node, n: String, pos := Vector3.ZERO, yaw := 0.0) -> Node3D:
	var x := Node3D.new()
	x.name = n
	x.position = pos
	x.rotation_degrees.y = yaw
	parent.add_child(x)
	return x


func _box(parent: Node, n: String, size: Vector3, pos: Vector3, mat: Material = null, collide := false, op := CSGShape3D.OPERATION_UNION) -> CSGBox3D:
	var b := CSGBox3D.new()
	b.name = n
	b.size = size
	b.position = pos
	b.material = mat
	b.use_collision = collide
	b.operation = op
	parent.add_child(b)
	return b


func _cyl(parent: Node, n: String, radius: float, height: float, pos: Vector3, mat: Material = null, sides := 24) -> CSGCylinder3D:
	var c := CSGCylinder3D.new()
	c.name = n
	c.radius = radius
	c.height = height
	c.sides = sides
	c.position = pos
	c.material = mat
	parent.add_child(c)
	return c


func _sphere(parent: Node, n: String, radius: float, pos: Vector3, mat: Material) -> CSGSphere3D:
	var s := CSGSphere3D.new()
	s.name = n
	s.radius = radius
	s.radial_segments = 16
	s.rings = 10
	s.position = pos
	s.material = mat
	parent.add_child(s)
	return s


func _torus(parent: Node, n: String, inner: float, outer: float, pos: Vector3, mat: Material) -> CSGTorus3D:
	var t := CSGTorus3D.new()
	t.name = n
	t.inner_radius = inner
	t.outer_radius = outer
	t.sides = 24
	t.ring_sides = 8
	t.position = pos
	t.material = mat
	parent.add_child(t)
	return t


func _label(parent: Node, n: String, pos: Vector3, text: String, font := 48, billboard := false) -> Label3D:
	var l := Label3D.new()
	l.name = n
	l.position = pos
	l.text = text
	l.font_size = font
	l.pixel_size = 0.003
	l.outline_size = 10
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED if billboard else BaseMaterial3D.BILLBOARD_DISABLED
	parent.add_child(l)
	return l


## A 3D model from assets/ (glTF). With collide=true it also gets a box
## collider that fits the model, so the character can't walk through it.
func _model(parent: Node, file: String, pos: Vector3, yaw := 0.0, s: Variant = KK, collide := true) -> Node3D:
	var scn: PackedScene = load("res://assets/" + file)
	var m: Node3D = scn.instantiate()
	m.name = file.get_file().get_basename().to_pascal_case()
	m.position = pos
	m.rotation_degrees.y = yaw
	m.scale = Vector3.ONE * s if typeof(s) == TYPE_FLOAT else s
	parent.add_child(m)
	if collide:
		var acc := [null]
		_aabb(m, Transform3D.IDENTITY, acc)
		var a: AABB = acc[0]
		var body := StaticBody3D.new()
		body.name = m.name + "_Collider"
		body.position = pos
		body.rotation_degrees.y = yaw
		var cs := CollisionShape3D.new()
		cs.name = "Shape"
		var box := BoxShape3D.new()
		box.size = a.size * m.scale * 0.92
		cs.shape = box
		cs.position = a.get_center() * m.scale
		body.add_child(cs)
		parent.add_child(body)
	return m


func _aabb(n: Node, xf: Transform3D, acc: Array) -> void:
	for c in n.get_children():
		var t := xf
		if c is Node3D:
			t = xf * c.transform
		if c is VisualInstance3D:
			var a: AABB = t * c.get_aabb()
			acc[0] = a if acc[0] == null else acc[0].merge(a)
		_aabb(c, t, acc)


## The invisible "hit box" the player's ray finds when you look at a device.
func _area(parent: Node, size: Vector3, pos: Vector3, room := "") -> Area3D:
	var a := Area3D.new()
	a.name = "Area" if room == "" else "Area_" + room
	a.position = pos
	a.collision_layer = 2
	a.collision_mask = 0
	a.monitoring = false
	if room != "":
		a.set_meta("room", room)
	var cs := CollisionShape3D.new()
	cs.name = "Shape"
	var shape := BoxShape3D.new()
	shape.size = size
	cs.shape = shape
	a.add_child(cs)
	parent.add_child(a)
	return a


func _device(parent: Node, n: String, script: String, id: String, title: String, cmds: Array, pos := Vector3.ZERO, yaw := 0.0) -> Node3D:
	var d := _node(parent, n, pos, yaw)
	d.set_script(load("res://scripts/devices/" + script))
	d.set("device_id", id)
	d.set("display_name", title)
	d.set("quick_commands", PackedStringArray(cmds))
	return d


## Every node must be "owned" by the root to be saved. Nodes inside an
## imported model belong to that model, so we don't go inside it.
func _set_owner(n: Node, owner_node: Node) -> void:
	for c in n.get_children():
		c.owner = owner_node
		if c.scene_file_path == "":
			_set_owner(c, owner_node)


# -------------------------------------------------------- environment ---

func _environment() -> void:
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sun_angle_max = 20.0
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.45
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_white = 8.0
	# Real-time global illumination: light bounces off walls and floors
	env.sdfgi_enabled = true
	env.sdfgi_use_occlusion = true
	env.sdfgi_cascades = 4
	env.sdfgi_min_cell_size = 0.1
	env.sdfgi_energy = 1.0
	# Reflections, ambient occlusion, indirect light, bloom, light shafts
	env.ssr_enabled = true
	env.ssr_max_steps = 48
	env.ssao_enabled = true
	env.ssao_radius = 1.0
	env.ssao_intensity = 1.6
	env.ssil_enabled = true
	env.glow_enabled = true
	env.glow_intensity = 0.5
	env.glow_bloom = 0.04
	env.glow_hdr_threshold = 1.2
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.01
	env.volumetric_fog_albedo = Color(0.85, 0.88, 0.95)
	env.volumetric_fog_length = 48.0
	env.adjustment_enabled = true
	env.adjustment_saturation = 1.08
	env.adjustment_contrast = 1.04
	we.environment = env
	scene_root.add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.rotation_degrees = Vector3(-35, -40, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 70.0
	sun.directional_shadow_blend_splits = true
	sun.light_angular_distance = 0.6
	sun.light_energy = 1.5
	sun.light_volumetric_fog_energy = 0.6
	scene_root.add_child(sun)


func _player() -> void:
	var p := CharacterBody3D.new()
	p.name = "Player"
	p.position = Vector3(Plan.at(140, 0).x, 0.1, 16)  # on the path, facing the front door
	p.floor_snap_length = 0.25
	p.set_script(load("res://scripts/player.gd"))
	scene_root.add_child(p)
	var cs := CollisionShape3D.new()
	cs.name = "Collision"
	var cap := CapsuleShape3D.new()
	cap.radius = 0.3
	cap.height = 1.7
	cs.shape = cap
	cs.position.y = 0.85
	p.add_child(cs)
	var model: Node3D = (load("res://assets/character/Rogue.glb") as PackedScene).instantiate()
	model.name = "Model"
	model.scale = Vector3.ONE * 0.8
	p.add_child(model)
	var pivot := _node(p, "CameraPivot", Vector3(0, 1.45, 0))
	var arm := SpringArm3D.new()
	arm.name = "SpringArm3D"
	arm.spring_length = 3.0
	arm.margin = 0.2
	arm.collision_mask = 1
	arm.shape = SphereShape3D.new()
	(arm.shape as SphereShape3D).radius = 0.22  # smaller than the body (0.3) so it never starts inside a wall
	pivot.add_child(arm)
	var cam := Camera3D.new()
	cam.name = "Camera3D"
	cam.fov = 70
	cam.near = 0.05
	cam.current = true
	arm.add_child(cam)
	var ray := RayCast3D.new()
	ray.name = "InteractRay"
	ray.target_position = Vector3(0, 0, -5.6)
	ray.collide_with_areas = true
	ray.collision_mask = 1 | 2
	cam.add_child(ray)


# ------------------------------------------------------------ outside ---

func _outside() -> void:
	var o := _node(scene_root, "Outside")
	# Ground: an endless plane for physics (you can never fall through it)
	# plus a big visible lawn.
	var ground := StaticBody3D.new()
	ground.name = "Ground"
	o.add_child(ground)
	var gs := CollisionShape3D.new()
	gs.name = "Plane"
	gs.shape = WorldBoundaryShape3D.new()
	ground.add_child(gs)
	var lawn := MeshInstance3D.new()
	lawn.name = "Lawn"
	var pm := PlaneMesh.new()
	pm.size = Vector2(300, 300)
	lawn.mesh = pm
	lawn.material_override = M.grass
	lawn.position.y = -0.005
	o.add_child(lawn)
	# Invisible walls at the edge of the map
	for b in [[Vector3(0, 5, -60), Vector3(120, 10, 1)], [Vector3(0, 5, 60), Vector3(120, 10, 1)],
			[Vector3(-60, 5, 0), Vector3(1, 10, 120)], [Vector3(60, 5, 0), Vector3(1, 10, 120)]]:
		var wall := StaticBody3D.new()
		wall.name = "MapEdge"
		wall.position = b[0]
		var ws := CollisionShape3D.new()
		ws.name = "Shape"
		var bs := BoxShape3D.new()
		bs.size = b[1]
		ws.shape = bs
		wall.add_child(ws)
		o.add_child(wall)

	# Path to the entrance door (plan: x 108..172), porch with a zellige mat, driveway west
	var dx := _P(140, 0).x
	_box(o, "Path", Vector3(1.7, 0.04, 12.4), Vector3(dx, 0.0, 12.4), M.stone, true)
	_box(o, "Porch", Vector3(3.0, 0.1, 1.4), Vector3(dx, 0.0, 6.8), M.stone, true)
	_box(o, "ZelligeMat", Vector3(1.15, 0.012, 0.45), Vector3(dx, 0.056, 6.55), M.hall_floor)
	_box(o, "Driveway", Vector3(3.6, 0.03, 12.4), Vector3(-10.5, 0.0, 12.4), M.tile_dark, true)
	# Street along the front of the plot
	for i in range(-6, 7):
		_model(o, "city/road_straight.gltf", Vector3(i * 9.6, 0.0, 25.0), 90.0, CITY, false)
	_box(o, "Sidewalk", Vector3(125, 0.12, 2.2), Vector3(0, 0.06, 19.3), M.stone, true)
	_model(o, "city/car_sedan.gltf", Vector3(-10.5, 0.0, 12.0), 0.0, CITY)
	_model(o, "city/car_hatchback.gltf", Vector3(-14.0, 0.0, 21.6), 90.0, CITY)
	# Moving traffic: two lanes, opposite directions
	var traffic := _node(o, "Traffic")
	traffic.set_script(load("res://scripts/traffic.gd"))
	var cars := [["car_taxi", -40.0, 23.4, 1.0, 10.0], ["car_police", 5.0, 23.4, 1.0, 12.0],
		["car_stationwagon", 30.0, 26.6, -1.0, 9.0], ["car_sedan", -15.0, 26.6, -1.0, 11.0],
		["car_hatchback", 55.0, 26.6, -1.0, 8.0]]
	for c in cars:
		# wrapper node = what moves; model + headlights inside it
		var car := _node(traffic, "Car_" + c[0], Vector3(c[1], 0.0, c[2]), 90.0 * c[3])
		_model(car, "city/%s.gltf" % c[0], Vector3.ZERO, 0.0, CITY, false)
		car.set_meta("dir", c[3])
		car.set_meta("speed", c[4])
		for side in [-0.55, 0.55]:
			var hl := SpotLight3D.new()
			hl.name = "Headlight"
			hl.position = Vector3(side, 0.6, 2.2)
			hl.rotation_degrees = Vector3(-6, 180, 0)  # look forward (+Z of the car)
			hl.light_color = Color(1.0, 0.95, 0.85)
			hl.light_energy = 5.0
			hl.spot_range = 18.0
			hl.spot_angle = 28.0
			hl.add_to_group("night_lights", true)
			car.add_child(hl)
	var garden := _node(o, "Garden")
	garden.set_script(load("res://scripts/garden.gd"))
	for x in [-20.0, 0.0, 20.0]:
		var sl := _model(o, "city/streetlight.gltf", Vector3(x, 0.1, 19.6), 180.0, CITY)
		var lamp := SpotLight3D.new()
		lamp.name = "StreetLamp"
		lamp.position = Vector3(x + 0.9, 4.4, 20.4)
		lamp.rotation_degrees.x = -90
		lamp.spot_range = 12.0
		lamp.spot_angle = 55.0
		lamp.light_energy = 6.0
		lamp.light_color = Color(1.0, 0.78, 0.5)
		lamp.shadow_enabled = true
		lamp.add_to_group("night_lights", true)
		o.add_child(lamp)
		sl.name = "StreetLight"
	_model(o, "city/bench.gltf", Vector3(-1.0, 0, 12), 0.0, CITY)
	_model(o, "city/firehydrant.gltf", Vector3(14, 0.1, 19.2), 0.0, CITY)
	_model(o, "city/trash_A.gltf", Vector3(-13.0, 0.0, 7.5), 0.0, CITY)
	# the hedge under the bedroom windows (plan x 290..610, y 526)
	for u in [290, 330, 370, 410, 450, 490, 530, 570, 610]:
		_model(o, "city/bush.gltf", _P(u, 526), u * 7.0, 3.0, false)

	_garden_east(o)

	# Trees (simple but layered so they look soft): the garden trees of the plan + some around
	var trees := []
	for t in [[856, 52, 34], [794, 40, 25], [866, 130, 24], [862, 392, 28], [852, 500, 38], [786, 512, 22], [742, 34, 17], [52, 530, 15]]:
		trees.append([_P(t[0], t[1]), t[2] / 26.0])
	for t in [Vector3(16, 0, 9), Vector3(-13, 0, -2), Vector3(-14, 0, 11), Vector3(0, 0, -12), Vector3(-7, 0, -11), Vector3(9, 0, -12), Vector3(-17, 0, 5)]:
		trees.append([t, 1.0])
	var i := 0
	for t in trees:
		var tr := _node(o, "Tree%d" % i, t[0], i * 40.0)
		var k: float = t[1]
		var trunk := _cyl(tr, "Trunk", 0.2 * k, 2.6 * k, Vector3(0, 1.3 * k, 0), M.trunk, 10)
		trunk.use_collision = true
		var r := (1.3 + 0.25 * (i % 3)) * k
		_sphere(tr, "Leaves", r, Vector3(0, 3.2 * k, 0), M.leaf)
		_sphere(tr, "Leaves2", r * 0.75, Vector3(0.6, 3.9, 0.3) * k, M.leaf2)
		_sphere(tr, "Leaves3", r * 0.7, Vector3(-0.5, 3.6, -0.5) * k, M.leaf2)
		i += 1
	# garden lamp by the path
	var gl := _node(o, "GardenLamp", Vector3(dx + 1.3, 0, 10.0))
	_cyl(gl, "Pole", 0.04, 1.0, Vector3(0, 0.5, 0), M.dark, 8)
	_cyl(gl, "Bulb", 0.1, 0.18, Vector3(0, 1.08, 0), _glow(Color(1, 0.85, 0.6)), 12)
	var gll := OmniLight3D.new()
	gll.name = "Light"
	gll.position = Vector3(0, 1.1, 0)
	gll.light_color = Color(1, 0.85, 0.6)
	gll.light_energy = 1.0
	gll.omni_range = 5.0
	gll.add_to_group("night_lights", true)
	gl.add_child(gll)


## The garden east of the living room, as on the plan: wooden terrace with two
## loungers and a round table, stepping stones, and the riad fountain (an
## eight-point star). The sprinkler stands at house_map.PLACES["SPRINKLER"].
func _garden_east(o: Node3D) -> void:
	var g := _node(o, "GardenEast")
	var a := _P(646, 52)
	var b := _P(704, 264)
	_box(g, "Terrace", Vector3(b.x - a.x, 0.12, b.z - a.z), Vector3((a.x + b.x) / 2.0, 0.06, (a.z + b.z) / 2.0), M.deck, true)
	for v in [100, 214]:
		var l := _P(674, v)
		_box(g, "Lounger%d" % v, Vector3(0.9, 0.28, 1.35), l + Vector3(0, 0.26, 0), M.white, true)
		_box(g, "Cushion%d" % v, Vector3(0.82, 0.08, 0.55), l + Vector3(0, 0.44, -0.35), M.teal)
	var tb := _P(674, 157)
	_cyl(g, "TableTop", 0.34, 0.05, tb + Vector3(0, 0.62, 0), M.wood_light, 20)
	_cyl(g, "TableLeg", 0.05, 0.5, tb + Vector3(0, 0.37, 0), M.frame, 8)
	var i := 0
	for s in [[716, 158], [737, 170], [752, 192], [756, 340], [748, 364], [734, 386]]:
		_cyl(g, "Stone%d" % i, 0.25, 0.05, _P(s[0], s[1], 0.02), M.stone, 10)
		i += 1
	# the riad fountain: a basin shaped as the eight-point star of Moroccan tiles
	var f := _node(g, "Fountain", _P(712, 440))
	var r := 47 * Plan.SX
	_star(f, "Basin", r, 0.45, 0.0, M.base, true)
	_star(f, "Water", r * 0.86, 0.02, 0.36, M.water, false)
	_star(f, "Center", r * 0.28, 0.6, 0.0, M.base, false)
	var jet := GPUParticles3D.new()
	jet.name = "Jet"
	jet.position = Vector3(0, 0.62, 0)
	jet.amount = 160
	jet.lifetime = 0.9
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 9.0
	pm.initial_velocity_min = 2.4
	pm.initial_velocity_max = 2.8
	pm.gravity = Vector3(0, -9.8, 0)
	jet.process_material = pm
	var drop := SphereMesh.new()
	drop.radius = 0.014
	drop.height = 0.028
	var dm := StandardMaterial3D.new()
	dm.albedo_color = Color(0.75, 0.9, 1.0, 0.6)
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	drop.material = dm
	jet.draw_pass_1 = drop
	f.add_child(jet)


## An eight-point star (two squares, one turned 45 degrees), standing on the ground.
func _star(parent: Node, n: String, radius: float, height: float, y: float, mat: Material, collide: bool) -> CSGCombiner3D:
	var c := CSGCombiner3D.new()
	c.name = n
	c.use_collision = collide
	parent.add_child(c)
	for k in 2:
		var b := _box(c, "Square%d" % k, Vector3(radius * 1.414, height, radius * 1.414), Vector3(0, y + height / 2.0, 0), mat)
		b.rotation_degrees.y = 45.0 * k
	return c


# ---------------------------------------------------------- structure ---

func _structure(house: Node3D) -> void:
	_box(house, "Foundation", Vector3(16.4, 0.3, 12.4), Vector3(0, -0.1, 0), M.base, true)
	var fin := _node(house, "FloorFinish")
	# floors: the same rooms as house_map.ROOMS (to the middle of the walls)
	for r in [["Kitchen", 30, 30, 260, 250, M.tile], ["Hall", 30, 250, 260, 490, M.hall_floor],
			["Living", 260, 30, 634, 312, M.wood_floor], ["Bedroom", 260, 312, 634, 490, M.bedroom_floor]]:
		var a := _P(r[1], r[2])
		var b := _P(r[3], r[4])
		_box(fin, r[0], Vector3(b.x - a.x, 0.02, b.z - a.z), Vector3((a.x + b.x) / 2.0, 0.06, (a.z + b.z) / 2.0), r[5])

	var walls := CSGCombiner3D.new()
	walls.name = "Walls"
	walls.use_collision = true
	house.add_child(walls)
	var h := WALL_H / 2.0
	var vx := _P(260, 0).x          # wall between kitchen/hall and living/bedroom
	var h1 := _P(0, 250).z          # kitchen | hall
	var h2 := _P(0, 312).z          # living | bedroom (the TV hangs on it)
	_box(walls, "North", Vector3(16.2, WALL_H, WALL_T), Vector3(0, h, -6), M.wall_out)
	_box(walls, "South", Vector3(16.2, WALL_H, WALL_T), Vector3(0, h, 6), M.wall_out)
	_box(walls, "West", Vector3(WALL_T, WALL_H, 12.2), Vector3(-8, h, 0), M.wall_out)
	_box(walls, "East", Vector3(WALL_T, WALL_H, 12.2), Vector3(8, h, 0), M.wall_out)
	_box(walls, "Middle", Vector3(WALL_T, WALL_H, 12), Vector3(vx, h, 0), M.wall)
	_box(walls, "KitchenHall", Vector3(vx + 8, WALL_H, WALL_T), Vector3((vx - 8) / 2.0, h, h1), M.wall)
	_box(walls, "LivingBedroom", Vector3(8 - vx, WALL_H, WALL_T), Vector3((vx + 8) / 2.0, h, h2), M.wall)
	# openings = the gaps of art_house.walls(): entrance door, three passages, glass wall
	var sub := CSGShape3D.OPERATION_SUBTRACTION
	var door_x := _P(140, 0).x
	_box(walls, "FrontDoorHole", Vector3(1.3, 2.2, 0.6), Vector3(door_x, 1.1, 6), null, false, sub)
	_box(walls, "KitchenLiving", Vector3(0.6, 2.4, 64 * Plan.SZ), Vector3(vx, 1.2, _P(0, 182).z), null, false, sub)
	_box(walls, "HallLiving", Vector3(0.6, 2.3, 40 * Plan.SZ), Vector3(vx, 1.15, _P(0, 282).z), null, false, sub)
	_box(walls, "HallBedroom", Vector3(0.6, 2.1, 48 * Plan.SZ), Vector3(vx, 1.05, _P(0, 390).z), null, false, sub)
	var gz := _P(0, 158).z
	var glen := 168 * Plan.SZ
	_box(walls, "GlassWallHole", Vector3(0.6, 3.0, glen), Vector3(8, 1.6, gz), null, false, sub)
	var windows := [
		# [position, along_x, size]  (the windows of art_house.house_lines)
		[Vector3(_P(123, 0).x, 1.85, -6), true, Vector2(1.6, 1.0)],     # kitchen, over the sink
		[Vector3(_P(360, 0).x, 1.6, -6), true, Vector2(1.5, 1.4)],      # living room north
		[Vector3(_P(545, 0).x, 1.6, -6), true, Vector2(1.8, 1.4)],
		[Vector3(_P(330, 0).x, 1.6, 6), true, Vector2(1.5, 1.4)],       # bedroom south
		[Vector3(_P(570, 0).x, 1.6, 6), true, Vector2(1.5, 1.4)],
		[Vector3(-8, 1.6, _P(0, 365).z), false, Vector2(1.7, 1.4)],     # hall west
	]
	var glass := _node(house, "Windows")
	var wi := 0
	for w in windows:
		var p: Vector3 = w[0]
		var ax: bool = w[1]
		var sz: Vector2 = w[2]
		var hole := Vector3(sz.x, sz.y, 0.6) if ax else Vector3(0.6, sz.y, sz.x)
		_box(walls, "Window%d" % wi, hole, p, null, false, sub)
		var win := _node(glass, "Window%d" % wi, p, 0.0 if ax else 90.0)
		_box(win, "Glass", Vector3(sz.x, sz.y, 0.02), Vector3.ZERO, M.glass, true)
		# dark aluminium frame + middle bar + sill
		_box(win, "Top", Vector3(sz.x + 0.08, 0.06, 0.12), Vector3(0, sz.y / 2.0, 0), M.frame)
		_box(win, "Bottom", Vector3(sz.x + 0.08, 0.06, 0.12), Vector3(0, -sz.y / 2.0, 0), M.frame)
		_box(win, "Left", Vector3(0.06, sz.y, 0.12), Vector3(-sz.x / 2.0, 0, 0), M.frame)
		_box(win, "Right", Vector3(0.06, sz.y, 0.12), Vector3(sz.x / 2.0, 0, 0), M.frame)
		_box(win, "Mullion", Vector3(0.04, sz.y, 0.06), Vector3.ZERO, M.frame)
		_box(win, "Sill", Vector3(sz.x + 0.2, 0.05, 0.36), Vector3(0, -sz.y / 2.0 - 0.04, 0), M.white)
		wi += 1
	# the glass wall of the living room, onto the garden terrace (house_map.GLASS)
	var gw := _node(house, "GlassWall", Vector3(8, 1.6, gz), 90.0)
	_box(gw, "Glass", Vector3(glen, 3.0, 0.03), Vector3.ZERO, M.glass, true)   # solid: you (and the camera) can't pass
	_box(gw, "Top", Vector3(glen + 0.08, 0.08, 0.14), Vector3(0, 1.5, 0), M.frame)
	_box(gw, "Bottom", Vector3(glen + 0.08, 0.08, 0.14), Vector3(0, -1.5, 0), M.frame)
	for i in 5:
		_box(gw, "Post%d" % i, Vector3(0.06, 3.0, 0.12), Vector3(-glen / 2.0 + i * glen / 4.0, 0, 0), M.frame)
	# front door frame
	_box(house, "DoorFrameL", Vector3(0.08, 2.28, 0.3), Vector3(door_x - 0.69, 1.14, 6), M.frame)
	_box(house, "DoorFrameR", Vector3(0.08, 2.28, 0.3), Vector3(door_x + 0.69, 1.14, 6), M.frame)
	_box(house, "DoorFrameT", Vector3(1.46, 0.08, 0.3), Vector3(door_x, 2.24, 6), M.frame)
	# porch roof (canopy) over the front door
	_box(house, "Canopy", Vector3(2.6, 0.12, 1.4), Vector3(door_x, 2.75, 6.75), M.frame, true)

	# Ceiling inside, pitched tiled roof outside
	_box(house, "Ceiling", Vector3(16.2, 0.15, 12.2), Vector3(0, WALL_H + 0.075, 0), M.ceiling, true)  # solid: the camera stops here
	var rise := 2.2
	var half := 6.9
	var slope := sqrt(half * half + rise * rise)
	var angle := rad_to_deg(atan2(rise, half))
	var roof := CSGCombiner3D.new()
	roof.name = "Roof"
	house.add_child(roof)
	var r1 := _box(roof, "SlopeSouth", Vector3(17.4, 0.18, slope), Vector3(0, WALL_H + 0.15 + rise / 2.0, half / 2.0), M.roof)
	r1.rotation_degrees.x = angle
	var r2 := _box(roof, "SlopeNorth", Vector3(17.4, 0.18, slope), Vector3(0, WALL_H + 0.15 + rise / 2.0, -half / 2.0), M.roof)
	r2.rotation_degrees.x = -angle
	for side in [-1.0, 1.0]:
		var gable := CSGPolygon3D.new()
		gable.name = "Gable"
		gable.polygon = PackedVector2Array([Vector2(-6.1, 0), Vector2(6.1, 0), Vector2(0, rise - 0.05)])
		gable.depth = 0.2
		gable.material = M.wall_out
		gable.position = Vector3(side * 8.0 + 0.1, WALL_H + 0.15, 0)
		gable.rotation_degrees.y = 90
		roof.add_child(gable)


# ---------------------------------------------------------- furniture ---
# KayKit models (CC0). Yaw 0 = the front of the model looks south (+Z),
# yaw 180 = north. Positions come from the plan (smart_ui/bake/art_house.py).

func _furniture(house: Node3D) -> void:
	var f := _node(house, "Furniture")
	var h2 := _P(0, 312).z
	# Living room: sofa on the north side facing the TV (south wall), Moroccan rug
	_model(f, "furniture/rug_rectangle_stripes_A.gltf", _P(450, 178, 0.07), 0.0, Vector3(1.5, 1, 1.4), false)
	_model(f, "furniture/couch_pillows.gltf", _P(450, 98, 0.07), 0.0, 0.9)
	_model(f, "furniture/table_low.gltf", _P(450, 178, 0.07), 0.0, 0.6)
	_model(f, "furniture/lamp_standing.gltf", _P(352, 58, 0.07), 0.0)
	_box(f, "TVStand", Vector3(3.2, 0.45, 0.42), Vector3(_P(450, 0).x, 0.25, h2 - 0.33), M.wood, true)
	_model(f, "furniture/cabinet_small_decorated.gltf", Vector3(_P(260, 0).x + 0.3, 0.07, _P(0, 236).z), 90.0)
	_model(f, "furniture/cactus_medium_A.gltf", _P(612, 52, 0.07), 0.0, 0.6)
	_model(f, "furniture/cactus_medium_A.gltf", _P(334, 294, 0.07), 0.0, 0.45)
	_box(f, "VacuumDock", Vector3(0.38, 0.14, 0.12), _P(290, 41, 0.14), M.dark)

	# Bedroom: bed against the living-room wall, wardrobe east, desk by the south window
	_model(f, "furniture/bed_double_A.gltf", Vector3(_P(460, 0).x, 0.07, h2 + 1.25), 0.0)
	for u in [385.0, 537.0]:
		_model(f, "furniture/cabinet_small_decorated.gltf", Vector3(_P(u, 0).x, 0.07, h2 + 0.4), 0.0)
	_model(f, "furniture/lamp_table.gltf", Vector3(_P(385, 0).x, 0.85, h2 + 0.4), 0.0, 0.35, false)
	_model(f, "furniture/rug_oval_A.gltf", _P(460, 430, 0.07), 0.0, KK, false)
	_model(f, "furniture/cabinet_medium_decorated.gltf", Vector3(7.6, 0.07, _P(0, 358).z), -90.0)
	var desk_x := _P(300, 0).x
	_box(f, "Desk", Vector3(1.3, 0.06, 0.65), Vector3(desk_x, 0.76, 5.5), M.wood_light, true)
	_box(f, "DeskLegs", Vector3(1.2, 0.72, 0.55), Vector3(desk_x, 0.42, 5.55), M.frame, true)
	_box(f, "Laptop", Vector3(0.38, 0.02, 0.26), Vector3(desk_x, 0.8, 5.5), M.dark)
	_model(f, "furniture/chair_A_wood.gltf", Vector3(desk_x, 0.07, 4.85), 0.0)
	_model(f, "furniture/pictureframe_medium.gltf", Vector3(_P(460, 0).x, 1.9, h2 + 0.11), 180.0, KK, false)
	_model(f, "furniture/cactus_medium_A.gltf", _P(612, 466, 0.07), 0.0, 0.5)

	# Kitchen: fridge in the north-west corner, counters along the north wall
	_model(f, "kitchen/fridge_A.gltf", Vector3(-7.45, 0.07, -5.5), 0.0, Vector3(0.62, 0.72, 0.55))
	var cz := -5.42   # counters close to the wall: people stand at them (people.py COOK, SINK)
	_model(f, "kitchen/kitchencounter_sink_backsplash.gltf", Vector3(_P(123, 0).x, 0.07, cz), 0.0, Vector3(0.7, 0.7, 0.6))
	_model(f, "kitchen/kitchencounter_straight_A_backsplash.gltf", Vector3(_P(176, 0).x, 0.07, cz), 0.0, Vector3(0.7, 0.7, 0.6))
	_model(f, "kitchen/kitchencounter_straight_A_backsplash.gltf", Vector3(_P(229, 0).x, 0.07, cz), 0.0, Vector3(0.7, 0.7, 0.6))
	_model(f, "kitchen/stove_single_countertop.gltf", Vector3(_P(176, 0).x, 0.07, cz), 0.0, Vector3(0.6, 0.7, 0.6), false)
	_model(f, "kitchen/kitchencabinet.gltf", Vector3(_P(176, 0).x, 0.0, -5.9), 0.0, Vector3(0.7, 0.62, 0.45), false)
	_model(f, "kitchen/kitchencabinet.gltf", Vector3(_P(229, 0).x, 0.0, -5.9), 0.0, Vector3(0.7, 0.62, 0.45), false)
	# dining table with four chairs, in the middle (plan: 146, 155)
	var t := _P(146, 155, 0.07)
	_model(f, "furniture/table_medium_long.gltf", t, 90.0, Vector3(0.55, 0.75, 0.6))
	for c in [[-0.65, 0.72, 180.0], [0.65, 0.72, 180.0], [-0.65, -0.72, 0.0], [0.65, -0.72, 0.0]]:  # tucked in: free way around the table
		_model(f, "furniture/chair_A_wood.gltf", t + Vector3(c[0], 0, c[1]), c[2])
	_model(f, "furniture/cactus_medium_A.gltf", _P(236, 226, 0.07), 0.0, 0.45)

	# Hall: sideboard on the west wall, bench by the door, plants
	_model(f, "furniture/cabinet_small_decorated.gltf", Vector3(-7.62, 0.07, _P(0, 300).z), 90.0)
	_model(f, "furniture/pictureframe_medium.gltf", Vector3(_P(260, 0).x - 0.12, 1.6, _P(0, 330).z), -90.0, KK, false)
	_box(f, "Doormat", Vector3(1.0, 0.01, 0.6), Vector3(_P(140, 0).x, 0.075, 5.45), M.wood)
	var bench := _P(223, 470)
	_box(f, "BenchLegs", Vector3(1.3, 0.38, 0.5), bench + Vector3(0, 0.26, 0), M.wood, true)
	_box(f, "BenchSeat", Vector3(1.42, 0.08, 0.62), bench + Vector3(0, 0.49, 0), M.wood_light)
	_box(f, "BenchCushion", Vector3(1.3, 0.07, 0.52), bench + Vector3(0, 0.56, 0), M.cushion)
	_box(f, "ShoeRack", Vector3(0.62, 0.32, 0.3), _P(84, 483, 0.23), M.wood, true)
	_model(f, "furniture/cactus_medium_A.gltf", _P(50, 276, 0.07), 0.0, 0.55)
	_model(f, "furniture/cactus_medium_A.gltf", _P(236, 436, 0.07), 0.0, 0.4)


# ------------------------------------------------------------ devices ---

func _lights(devices: Node3D) -> void:
	var lights := _device(devices, "Lights", "light_system.gd", "LIGHT", "Smart lights", [
		"ON:{room}", "OFF:{room}", "ON_ALL",
		"SET_BRIGHTNESS:{room},30", "SET_BRIGHTNESS:{room},70", "SET_BRIGHTNESS:{room},100",
		"SET_COLOR:{room},WARM", "SET_COLOR:{room},COOL", "SET_COLOR:{room},RED",
		"SET_COLOR:{room},BLUE", "OFF_ALL", "STATUS"])
	lights.set("show_tag", false)  # one plate per room instead (light_system.gd)
	# room, lamp position, light range, switch position, switch facing (yaw)
	# lamps at house_map.LAMPS; switches next to the passages
	var vx := _P(260, 0).x
	var rooms := [
		["LIVING", Plan.p3(Plan.LAMPS["LIVING"]), 11.0, Vector3(vx + 0.11, 1.3, -0.12), 90.0],
		["BEDROOM", Plan.p3(Plan.LAMPS["BEDROOM"]), 8.0, Vector3(vx + 0.11, 1.3, 4.3), 90.0],
		["KITCHEN", Plan.p3(Plan.LAMPS["KITCHEN"]), 8.0, Vector3(vx - 0.11, 1.3, -0.95), -90.0],
		["HALL", Plan.p3(Plan.LAMPS["HALL"]), 7.0, Vector3(-6.85, 1.3, 5.89), 180.0],
	]
	for r in rooms:
		var room: String = r[0]
		var lamp := _node(lights, "Lamp_" + room, r[1])
		_cyl(lamp, "Cord", 0.01, 0.2, Vector3(0, WALL_H - 0.1, 0), M.dark, 6)
		_cyl(lamp, "Shade", 0.32, 0.12, Vector3(0, WALL_H - 0.24, 0), _glow(Color(1, 0.85, 0.6)))
		var l := OmniLight3D.new()
		l.name = "Light"
		l.position = Vector3(0, WALL_H - 0.45, 0)
		l.omni_range = r[2]
		l.light_energy = 0.0
		l.shadow_enabled = true
		l.light_color = Color(1, 0.82, 0.6)
		l.set_meta("max_energy", 4.5 if room == "LIVING" else 2.4)
		lamp.add_child(l)
		_area(lamp, Vector3(0.9, 0.5, 0.9), Vector3(0, WALL_H - 0.25, 0), room)
		# wall switch
		var sw := _node(lamp, "Switch", r[3] - r[1], r[4])
		_box(sw, "Plate", Vector3(0.1, 0.14, 0.02), Vector3.ZERO, M.white)
		_box(sw, "Led", Vector3(0.03, 0.03, 0.012), Vector3(0, 0.03, 0.012), _glow(Color(1, 0.3, 0.2)))
		_area(sw, Vector3(0.45, 0.45, 0.45), Vector3.ZERO, room)


func _lock(devices: Node3D) -> void:
	var lock := _device(devices, "Lock", "door_lock.gd", "LOCK", "Smart door lock", [
		"UNLOCK", "LOCK", "STATUS", "SET_AUTO_LOCK:10", "SET_AUTO_LOCK:30",
		"SET_AUTO_LOCK:120", "KEYPAD:1234", "KEYPAD:0000"])
	var dx := _P(140, 0).x   # the entrance door of the plan (hinge on the left, x = 112)
	lock.set("tag_offset", Vector3(dx, 2.55, 6.35))
	var pivot := _node(lock, "DoorPivot", Vector3(dx - 0.63, 0, 6.0))
	var door := _box(pivot, "Door", Vector3(1.24, 2.16, 0.07), Vector3(0.62, 1.08, 0), M.door, true)
	_box(door, "HandleOut", Vector3(0.14, 0.03, 0.04), Vector3(0.47, -0.05, 0.06), M.metal)
	_box(door, "HandleIn", Vector3(0.14, 0.03, 0.04), Vector3(0.47, -0.05, -0.06), M.metal)
	for side in [["KeypadOutside", Vector3(dx - 1.0, 1.3, 6.115), 0.0], ["KeypadInside", Vector3(dx + 1.0, 1.3, 5.885), 180.0]]:
		var k := _node(lock, side[0], side[1], side[2])
		_box(k, "Plate", Vector3(0.14, 0.22, 0.03), Vector3.ZERO, M.dark)
		_box(k, "Led", Vector3(0.1, 0.02, 0.01), Vector3(0, 0.08, 0.017), _glow(Color(1, 0.2, 0.2)))
		for row in 3:
			for col in 3:
				_box(k, "Key%d%d" % [row, col], Vector3(0.03, 0.025, 0.01), Vector3(-0.04 + col * 0.04, 0.03 - row * 0.04, 0.017), M.metal)
		_label(k, "Display", Vector3(0, 0.2, 0.02), "LOCKED", 32)
		_area(k, Vector3(0.5, 0.5, 0.4), Vector3.ZERO)
	# the door itself is also clickable
	_area(pivot, Vector3(1.24, 2.2, 0.3), Vector3(0.62, 1.1, 0))


func _ac(devices: Node3D) -> void:
	var ac := _device(devices, "AC", "ac.gd", "AC", "Smart air conditioner", [
		"ON", "OFF", "STATUS", "SET_TEMP:18", "SET_TEMP:22", "SET_TEMP:26",
		"SET_MODE:COOL", "SET_MODE:HEAT", "SET_MODE:AUTO", "SET_FAN:LOW", "SET_FAN:MID", "SET_FAN:HIGH"],
		Vector3(_P(450, 0).x, 2.9, -5.9), 0.0)  # north wall of the living room (plan 450, 37)
	ac.set("tag_offset", Vector3(0, -0.55, 0.5))
	_box(ac, "Body", Vector3(1.0, 0.32, 0.24), Vector3(0, 0, 0.12), M.white)
	_box(ac, "Led", Vector3(0.04, 0.02, 0.01), Vector3(0.4, -0.08, 0.245), _glow(Color(1, 0.2, 0.2)))
	var louver := _node(ac, "Louver", Vector3(0, -0.15, 0.22))
	_box(louver, "Blade", Vector3(0.9, 0.02, 0.08), Vector3(0, 0, 0.04), M.white)
	_label(ac, "Display", Vector3(0, 0.33, 0.2), "AC", 40)
	var air := GPUParticles3D.new()
	air.name = "Air"
	air.position = Vector3(0, -0.2, 0.3)
	air.amount = 80
	air.lifetime = 1.3
	air.emitting = false
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0, -0.5, 1)
	pm.spread = 18.0
	pm.initial_velocity_min = 1.0
	pm.initial_velocity_max = 1.4
	pm.gravity = Vector3(0, -0.4, 0)
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(0.4, 0.01, 0.02)
	pm.scale_min = 0.5
	pm.scale_max = 1.2
	pm.color = Color(0.35, 0.75, 1.0)
	air.process_material = pm
	var dot := SphereMesh.new()
	dot.radius = 0.012
	dot.height = 0.024
	var dm := StandardMaterial3D.new()
	dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.vertex_color_use_as_albedo = true
	dm.albedo_color = Color(1, 1, 1, 0.45)
	dot.material = dm
	air.draw_pass_1 = dot
	ac.add_child(air)
	_area(ac, Vector3(1.1, 0.6, 0.6), Vector3(0, 0.05, 0.2))


func _purifier(devices: Node3D) -> void:
	var p := _device(devices, "Purifier", "purifier.gd", "PURIFIER", "Air purifier", [
		"ON", "OFF", "STATUS", "SET_SPEED:1", "SET_SPEED:2", "SET_SPEED:3", "SET_SPEED:AUTO"],
		_P(604, 272, 0.07))
	p.set("tag_offset", Vector3(0, 1.35, 0))
	_cyl(p, "Body", 0.22, 0.9, Vector3(0, 0.45, 0), M.white)
	_cyl(p, "Grill", 0.225, 0.5, Vector3(0, 0.4, 0), M.metal)
	_torus(p, "Ring", 0.17, 0.23, Vector3(0, 0.91, 0), _glow(Color(0.2, 0.9, 0.3)))
	var fan := _node(p, "Fan", Vector3(0, 0.92, 0))
	for i in 3:
		var blade := _box(fan, "Blade%d" % i, Vector3(0.3, 0.01, 0.05), Vector3.ZERO, M.dark)
		blade.rotation_degrees.y = i * 60.0
	_label(p, "Display", Vector3(0, 1.3, 0), "PURIFIER", 36, true).visible = false
	_area(p, Vector3(0.6, 1.2, 0.6), Vector3(0, 0.6, 0))


func _washer(devices: Node3D) -> void:
	var w := _device(devices, "Washer", "washer.gd", "WASHER", "Washing machine", [
		"START:COTTON", "START:QUICK", "START:WOOL", "PAUSE", "RESUME", "STOP", "STATUS"],
		Vector3(-7.55, 0.07, _P(0, 202).z), 90.0)  # kitchen, west wall, facing east (plan 54, 202)
	w.set("tag_offset", Vector3(0, 1.3, 0.2))
	_box(w, "Body", Vector3(0.65, 0.85, 0.62), Vector3(0, 0.425, 0), M.white)
	_box(w, "Panel", Vector3(0.65, 0.1, 0.02), Vector3(0, 0.78, 0.31), M.metal)
	_box(w, "Led", Vector3(0.08, 0.03, 0.01), Vector3(0.2, 0.78, 0.322), _glow(Color(0.6, 0.6, 0.6)))
	var door := _torus(w, "DoorRing", 0.17, 0.23, Vector3(0, 0.42, 0.315), M.metal)
	door.rotation_degrees.x = 90
	var drum := _node(w, "Drum", Vector3(0, 0.42, 0.3))
	var glass := _cyl(drum, "Glass", 0.17, 0.02, Vector3.ZERO, M.dark)
	glass.rotation_degrees.x = 90
	_box(drum, "Clothes1", Vector3(0.12, 0.08, 0.02), Vector3(0.06, 0.07, 0.012), M.fabric2)
	_box(drum, "Clothes2", Vector3(0.1, 0.07, 0.02), Vector3(-0.07, -0.05, 0.012), M.fabric)
	_box(drum, "Paddle", Vector3(0.3, 0.02, 0.015), Vector3(0, 0, 0.014), M.metal)
	_label(w, "Display", Vector3(0, 0.95, 0.33), "WASHER", 22)
	_area(w, Vector3(0.8, 1.0, 0.8), Vector3(0, 0.5, 0))


func _vacuum(devices: Node3D) -> void:
	var v := _device(devices, "Vacuum", "vacuum.gd", "VACUUM", "Robot vacuum", [
		"START", "PAUSE", "STOP", "DOCK", "STATUS", "SET_MODE:QUIET", "SET_MODE:NORMAL", "SET_MODE:TURBO"])
	var robot := _node(v, "Robot", Plan.p3(Plan.PLACES["VACUUM"], 0.07))
	_cyl(robot, "Body", 0.17, 0.08, Vector3(0, 0.045, 0), M.dark)
	_cyl(robot, "Top", 0.12, 0.01, Vector3(0, 0.09, 0), M.metal)
	_torus(robot, "Ring", 0.12, 0.15, Vector3(0, 0.09, 0), _glow(Color(0.3, 0.6, 1.0)))
	_box(robot, "Bumper", Vector3(0.2, 0.04, 0.03), Vector3(0, 0.05, -0.165), M.metal)
	_area(robot, Vector3(0.6, 0.5, 0.6), Vector3(0, 0.2, 0))


func _tv(devices: Node3D) -> void:
	var tv := _device(devices, "TV", "tv.gd", "TV", "Smart TV", [],
		Vector3(_P(450, 0).x, 1.35, _P(0, 312).z - 0.13), 180.0)  # on the living-room side of the bedroom wall
	tv.set("tag_offset", Vector3(0, 0.75, 0.2))
	_box(tv, "Frame", Vector3(1.74, 1.0, 0.05), Vector3.ZERO, M.dark)
	var screen := MeshInstance3D.new()
	screen.name = "Screen"
	var q := QuadMesh.new()
	q.size = Vector2(1.64, 0.92)
	screen.mesh = q
	screen.position.z = 0.027
	screen.material_override = _shader("tv_screen.gdshader")
	tv.add_child(screen)
	_label(tv, "Info", Vector3(0, 0.36, 0.04), "", 36)
	_area(tv, Vector3(1.8, 1.1, 0.4), Vector3(0, 0, 0.15))


func _curtains(devices: Node3D) -> void:
	# one wide curtain in front of the glass wall (plan 633, 158; 168 units long)
	var cur := _device(devices, "Curtains", "curtain.gd", "CURTAIN", "Curtains", [], Vector3(7.72, 0, _P(0, 158).z), 90.0)
	cur.set("tag_offset", Vector3(0, 3.35, 0.3))
	var fabric := _mat(Color(0.82, 0.74, 0.6), 1.0)
	var width := 168 * Plan.SZ
	var w := _node(cur, "Window_Glass")
	w.set_meta("width", width)
	_cyl(w, "Rod", 0.025, width + 0.4, Vector3(0, 3.2, 0), M.frame, 8).rotation_degrees.z = 90
	for side in ["Left", "Right"]:
		var panel := _node(w, side)
		_box(panel, "Cloth", Vector3(width / 2.0 + 0.1, 3.05, 0.05), Vector3(0, 1.62, 0), fabric)
	_area(w, Vector3(width, 3.0, 0.3), Vector3(0, 1.6, 0))


func _fridge(devices: Node3D) -> void:
	var fr := _device(devices, "Fridge", "fridge.gd", "FRIDGE", "Smart fridge", [], Vector3(-7.45, 0.07, -5.5))
	fr.set("tag_offset", Vector3(0, 2.2, 0.5))
	_box(fr, "Led", Vector3(0.12, 0.04, 0.01), Vector3(0.2, 1.45, 0.62), _glow(Color(0.3, 0.9, 1.0)))
	_label(fr, "Display", Vector3(0, 2.0, 0.4), "FRIDGE", 32, true).visible = false
	var l := OmniLight3D.new()
	l.name = "InnerLight"
	l.position = Vector3(0, 1.0, 0.9)
	l.light_color = Color(0.8, 0.9, 1.0)
	l.light_energy = 2.0
	l.omni_range = 2.5
	l.visible = false
	fr.add_child(l)
	_area(fr, Vector3(1.0, 1.8, 1.0), Vector3(0, 0.9, 0.2))


func _doorbell(devices: Node3D) -> void:
	var db := _device(devices, "Doorbell", "doorbell.gd", "DOORBELL", "Doorbell camera", [], Vector3(_P(140, 0).x + 1.0, 1.35, 6.13))
	db.set("tag_offset", Vector3(0, 0.55, 0.15))
	_box(db, "Body", Vector3(0.09, 0.18, 0.04), Vector3.ZERO, M.dark)
	var lens := _cyl(db, "Lens", 0.022, 0.02, Vector3(0, 0.045, 0.022), M.metal, 16)
	lens.rotation_degrees.x = 90
	var ring := _torus(db, "Ring", 0.022, 0.032, Vector3(0, -0.04, 0.022), _glow(Color(0.3, 0.7, 1.0)))
	ring.rotation_degrees.x = 90
	var ir := OmniLight3D.new()
	ir.name = "IR"
	ir.position = Vector3(0, 0, 0.4)
	ir.light_color = Color(1.0, 0.3, 0.3)
	ir.light_energy = 0.4
	ir.omni_range = 3.0
	db.add_child(ir)
	_label(db, "Bubble", Vector3(0, 0.85, 0.05), "", 48, true)
	_area(db, Vector3(0.4, 0.5, 0.4), Vector3.ZERO)


func _sprinkler(devices: Node3D) -> void:
	var sp := _device(devices, "Sprinkler", "sprinkler.gd", "SPRINKLER", "Garden sprinkler", [], Plan.p3(Plan.PLACES["SPRINKLER"]))
	sp.set("tag_offset", Vector3(0, 0.9, 0))
	_cyl(sp, "Base", 0.08, 0.1, Vector3(0, 0.05, 0), M.dark, 12)
	var head := _node(sp, "Head", Vector3(0, 0.05, 0))
	_cyl(head, "Nozzle", 0.03, 0.12, Vector3(0, 0.06, 0), M.metal, 10)
	var water := GPUParticles3D.new()
	water.name = "Water"
	water.position = Vector3(0, 0.12, 0)
	water.amount = 400
	water.lifetime = 1.4
	water.emitting = false
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(1, 1.2, 0)
	pm.spread = 12.0
	pm.initial_velocity_min = 3.8   # lands about 1.6 m away = house_map.SPRAY
	pm.initial_velocity_max = 4.2
	pm.gravity = Vector3(0, -9.8, 0)
	pm.scale_min = 0.6
	pm.scale_max = 1.0
	water.process_material = pm
	var drop := SphereMesh.new()
	drop.radius = 0.015
	drop.height = 0.03
	var dm := StandardMaterial3D.new()
	dm.albedo_color = Color(0.7, 0.85, 1.0, 0.6)
	dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dm.roughness = 0.05
	drop.material = dm
	water.draw_pass_1 = drop
	head.add_child(water)
	_label(sp, "Display", Vector3(0, 0.7, 0), "SPRINKLER", 32, true).visible = false
	_area(sp, Vector3(0.6, 0.6, 0.6), Vector3(0, 0.2, 0))
