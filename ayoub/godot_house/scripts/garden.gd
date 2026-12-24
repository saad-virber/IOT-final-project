## Fills the front garden with thousands of grass blades (one MultiMesh,
## so it costs a single draw call) and builds a white picket fence.
## Done at run time so the scene file stays small.
extends Node3D

@export var blades := 120000
@export var area_min := Vector2(-22, -14.0)
@export var area_max := Vector2(24, 18.0)
## rectangles (x, z, width, depth) where no grass grows: the house + porch,
## path, driveway, terrace, fountain
@export var holes: Array[Rect2] = [Rect2(-8.6, -6.6, 17.2, 14.2), Rect2(-6.0, 6.0, 1.8, 13.0),
	Rect2(-12.4, 6.0, 3.8, 13.0), Rect2(8.2, -5.6, 1.8, 5.9), Rect2(8.65, 3.3, 2.85, 2.85)]
@export var fence_z := 18.4


func _ready() -> void:
	_grass()
	_fence()


func _grass() -> void:
	var mesh := ArrayMesh.new()
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# one blade = a thin tapered triangle pair, UV.y = 0 at the tip
	var w := 0.035
	var h := 0.24
	var verts := [Vector3(-w, 0, 0), Vector3(w, 0, 0), Vector3(w * 0.4, h * 0.6, 0), Vector3(-w * 0.4, h * 0.6, 0), Vector3(0, h, 0)]
	var uvs := [Vector2(0, 1), Vector2(1, 1), Vector2(1, 0.4), Vector2(0, 0.4), Vector2(0.5, 0)]
	for tri in [[0, 1, 2], [0, 2, 3], [3, 2, 4]]:
		for i in tri:
			st.set_normal(Vector3(0, 0, 1))
			st.set_uv(uvs[i])
			st.add_vertex(verts[i])
	st.commit(mesh)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/grass_blade.gdshader")
	mesh.surface_set_material(0, mat)

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	var xforms: Array[Transform3D] = []
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	while xforms.size() < blades:
		var p := Vector2(rng.randf_range(area_min.x, area_max.x), rng.randf_range(area_min.y, area_max.y))
		var blocked := false
		for r in holes:
			if r.has_point(p):
				blocked = true
				break
		if blocked:
			continue
		var b := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(0.6, 1.4))
		xforms.append(Transform3D(b, Vector3(p.x, 0.0, p.y)))
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
	var inst := MultiMeshInstance3D.new()
	inst.name = "Grass"
	inst.multimesh = mm
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(inst)


func _fence() -> void:
	var white := StandardMaterial3D.new()
	white.albedo_color = Color(0.95, 0.95, 0.93)
	white.roughness = 0.6
	var picket := BoxMesh.new()
	picket.size = Vector3(0.09, 0.9, 0.03)
	picket.material = white
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = picket
	var xs: Array[float] = []
	var x := area_min.x
	while x <= area_max.x:
		var gap := (x > -6.1 and x < -4.1) or (x > -12.6 and x < -8.4)  # path and driveway
		if not gap:
			xs.append(x)
		x += 0.2
	mm.instance_count = xs.size()
	for i in xs.size():
		mm.set_instance_transform(i, Transform3D(Basis(), Vector3(xs[i], 0.45, fence_z)))
	var inst := MultiMeshInstance3D.new()
	inst.name = "Pickets"
	inst.multimesh = mm
	add_child(inst)
	# two rails + one collider per fence section
	for section in [[area_min.x, 3.9], [6.1, 8.4], [12.6, area_max.x]]:
		var x0: float = section[0]
		var x1: float = section[1]
		for y in [0.25, 0.7]:
			var rail := MeshInstance3D.new()
			var rm := BoxMesh.new()
			rm.size = Vector3(x1 - x0, 0.06, 0.03)
			rm.material = white
			rail.mesh = rm
			rail.position = Vector3((x0 + x1) / 2.0, y, fence_z - 0.03)
			add_child(rail)
		var body := StaticBody3D.new()
		var cs := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = Vector3(x1 - x0, 1.0, 0.1)
		cs.shape = box
		body.position = Vector3((x0 + x1) / 2.0, 0.5, fence_z)
		body.add_child(cs)
		add_child(body)
