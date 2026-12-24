## Smart fridge. State: temp (target), inside (measured), mode, door
extends SmartDevice

@onready var display: Label3D = $Display
@onready var inner_light: OmniLight3D = $InnerLight
@onready var led: CSGBox3D = $Led


func _apply_state() -> void:
	if not is_online:
		display.text = "FRIDGE\nOFFLINE"
		inner_light.visible = false
		return
	var open := s("door") == "OPEN"
	inner_light.visible = open
	display.text = "%s°C  (set %s)\n%s%s" % [s("inside", "?"), s("temp", "?"), s("mode"), "\nDOOR OPEN" if open else ""]
	display.modulate = Dar.AMBER if open else Dar.CYAN
	set_emission(led, Dar.AMBER if open else Dar.CYAN, 3.0)


func _on_event(event: String, _kv: Dictionary, _raw: String) -> void:
	if event == "DOOR_ALARM":
		display.text += "\nCLOSE THE DOOR!"
		if _tag:
			_tag.text = "FRIDGE  close the door!"
			_tag.modulate = Dar.RED
