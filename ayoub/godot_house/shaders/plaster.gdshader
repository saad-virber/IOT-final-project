// Painted wall with a subtle plaster texture (triplanar, world space).
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 paint : source_color = vec3(0.93, 0.91, 0.86);
uniform float strength = 0.06;

varying vec3 wpos;
varying vec3 wnrm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = abs(normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz));
}

void fragment() {
	vec3 w = wnrm / (wnrm.x + wnrm.y + wnrm.z);
	float n = fbm(wpos.yz * 6.0) * w.x + fbm(wpos.xz * 6.0) * w.y + fbm(wpos.xy * 6.0) * w.z;
	ALBEDO = paint * (1.0 - strength + strength * 2.0 * n);
	ROUGHNESS = 0.85;
}
