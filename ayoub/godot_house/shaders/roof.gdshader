// Roof tiles: rows across the slope.
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 tile : source_color = vec3(0.45, 0.2, 0.15);
varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float rows = wpos.z / 0.3;
	float cols = wpos.x / 0.25 + step(1.0, mod(floor(rows), 2.0)) * 0.5;
	float id = hash21(vec2(floor(rows), floor(cols)));
	float edge = smoothstep(0.0, 0.25, fract(abs(rows)));
	float side = smoothstep(0.0, 0.06, fract(cols)) * smoothstep(0.0, 0.06, 1.0 - fract(cols));
	ALBEDO = tile * (0.8 + 0.35 * id) * mix(0.55, 1.0, edge * side);
	ROUGHNESS = 0.7;
}
