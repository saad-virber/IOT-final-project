// Wooden plank floor, drawn from world position (works on any mesh).
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 wood_light : source_color = vec3(0.66, 0.47, 0.30);
uniform vec3 wood_dark : source_color = vec3(0.42, 0.27, 0.15);
uniform float plank_width = 0.2;
uniform float plank_length = 1.4;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz;
	float row = floor(p.y / plank_width);
	float offset = hash21(vec2(row, 3.0)) * plank_length;
	float col = floor((p.x + offset) / plank_length);
	vec2 local = vec2(fract((p.x + offset) / plank_length), fract(p.y / plank_width));
	float id = hash21(vec2(row, col));
	float grain = fbm(vec2(p.x * 3.0, p.y * 40.0) + id * 17.0);
	vec3 col_rgb = mix(wood_dark, wood_light, 0.35 + 0.5 * grain);
	col_rgb *= 0.85 + 0.3 * id;
	float seam = smoothstep(0.0, 0.03, local.y) * smoothstep(0.0, 0.03, 1.0 - local.y)
			* smoothstep(0.0, 0.006, local.x) * smoothstep(0.0, 0.006, 1.0 - local.x);
	ALBEDO = col_rgb * mix(0.45, 1.0, seam);
	ROUGHNESS = mix(0.75, 0.38, seam) + grain * 0.1;
	SPECULAR = 0.5;
}
