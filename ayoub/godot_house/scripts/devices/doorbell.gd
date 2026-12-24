## Video doorbell next to the front door. State: night_vision, snapshots, last_ring
extends SmartDevice

@onready var ring_led: CSGTorus3D = $Ring
@onready var ir: OmniLight3D = $IR
@onready var bubble: Label3D = $Bubble
var _flash := 0.0


func _apply_state() -> void:
	ir.visible = is_online and s("night_vision") == "ON"
	set_emission(ring_led, Color(0.3, 0.7, 1.0) if is_online else Color(0.3, 0.3, 0.3), 2.0)


func _on_event(event: String, _kv: Dictionary, _raw: String) -> void:
	match event:
		"RING":
			_flash = Motion.RING_SECONDS   # rings 3 s, like the window and the plan
			bubble.text = "DING DONG!"
		"SNAPSHOT":
			_flash = 0.6
			bubble.text = "SNAP!"


func _process(delta: float) -> void:
	if _flash > 0.0:
		_flash -= delta
		var on := int(_flash * 6.0) % 2 == 0
		set_emission(ring_led, Color(1, 1, 1) if on else Color(0.3, 0.7, 1.0), 6.0 if on else 2.0)
		bubble.modulate.a = clamp(_flash, 0.0, 1.0)
		if _flash <= 0.0:
			bubble.text = ""
			_apply_state()
