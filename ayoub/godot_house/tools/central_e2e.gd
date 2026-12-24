## End-to-end check: Godot (VIEW3D) <-> real central_app.py <-> devices.
## Start central_app.py + lock_device.py + sim_devices.py first, then:
##   godot --headless --path . res://tools/central_e2e.tscn
## Prints PASS/FAIL for each step and quits.
extends Node

var _results := {}
var _states := 0
var _events := []

func _ready() -> void:
	IoT.command_result.connect(func(id, ok, dev, code, detail): _results[id] = [ok, dev, code, detail])
	IoT.device_state.connect(func(_d, _s): _states += 1)
	IoT.device_event.connect(func(d, e, p): _events.append("%s:%s:%s" % [d, e, p]))
	await get_tree().create_timer(3.0).timeout
	_check("connected to central app", IoT._connected)
	_check("received device states", _states >= 5)
	var a := IoT.send_body("LOCK:UNLOCK")
	var b := IoT.send_body("AC:SET_TEMP:99")
	var c := IoT.send_command("SYS", "RUN_SCENARIO", "MOVIE")
	await get_tree().create_timer(4.0).timeout
	_check("LOCK:UNLOCK -> ACK", _results.has(a) and _results[a][0])
	_check("AC:SET_TEMP:99 -> ERR E_RANGE", _results.has(b) and not _results[b][0] and _results[b][2] == "E_RANGE")
	_check("SYS:RUN_SCENARIO:MOVIE -> ACK", _results.has(c) and _results[c][0])
	_check("lock state is UNLOCKED", IoT.states.get("LOCK", {}).get("state", "") == "UNLOCKED")
	_check("rule fired: hall light ON", IoT.states.get("LIGHT", {}).get("hall", "") == "ON")
	_check("TV on channel 3 (scenario)", str(IoT.states.get("TV", {}).get("channel", "")) == "3")
	_check("got UNLOCKED event", _events.any(func(e): return e.begins_with("LOCK:UNLOCKED")))
	_check("got SCENARIO_DONE", _events.any(func(e): return e.begins_with("SYS:SCENARIO_DONE")))
	print("events: ", _events)
	get_tree().quit()

func _check(name: String, ok: bool) -> void:
	print(("PASS  " if ok else "FAIL  ") + name)
