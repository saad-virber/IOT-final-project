## Cars driving along the street in front of the house.
## Each child car drives along X and wraps around at the end of the road.
## Headlights (group "night_lights") only show at night.
extends Node3D

@export var road_half_length := 62.0

var _cars: Array = []  ## [{node, speed, dir}]


func _ready() -> void:
	for c in get_children():
		var dir: float = c.get_meta("dir", 1.0)
		_cars.append({"node": c, "speed": c.get_meta("speed", 9.0), "dir": dir})


func _process(delta: float) -> void:
	for car in _cars:
		var n: Node3D = car["node"]
		n.position.x += car["dir"] * car["speed"] * delta
		if n.position.x > road_half_length:
			n.position.x = -road_half_length
		elif n.position.x < -road_half_length:
			n.position.x = road_half_length
