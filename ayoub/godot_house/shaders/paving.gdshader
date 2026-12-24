// Stone paving for the path and the porch.
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 stone : source_color = vec3(0.62, 0.60, 0.56);
uniform float size = 0.45;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz / size;
	p.x += step(1.0, mod(floor(p.y), 2.0)) * 0.5;
	vec2 f = fract(p);
	float id = hash21(floor(p));
	float joint = smoothstep(0.0, 0.05, f.x) * smoothstep(0.0, 0.05, 1.0 - f.x)
			* smoothstep(0.0, 0.05, f.y) * smoothstep(0.0, 0.05, 1.0 - f.y);
	vec3 c = stone * (0.82 + 0.3 * id) * (0.85 + 0.3 * fbm(wpos.xz * 5.0));
	ALBEDO = mix(c * 0.4, c, joint);
	ROUGHNESS = 0.8;
}
