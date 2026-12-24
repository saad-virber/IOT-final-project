## Motorised curtains. State: position (0 = open, 100 = closed)
## Each child "Window_*" has two panels "Left" and "Right" that slide.
extends SmartDevice

var _target := 0.0
var _now := 0.0


func _apply_state() -> void:
	if is_online:
		_target = s("position", "0").to_float() / 100.0


func _process(delta: float) -> void:
	_now = move_toward(_now, _target, delta * Motion.CURTAIN / 100.0)   # 40 % per second (motion.py)
	for w in get_children():
		if not w.has_meta("width"):
			continue
		var half: float = w.get_meta("width") / 2.0
		var cover := 0.12 + 0.88 * _now  # always a bit of fabric at the sides
		for side in [["Left", -1.0], ["Right", 1.0]]:
			var panel: Node3D = w.get_node(side[0])
			panel.scale.x = cover
			panel.position.x = side[1] * (half + 0.1 - half * cover / 2.0)
