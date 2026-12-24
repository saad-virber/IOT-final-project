// Square floor tiles with grout lines.
shader_type spatial;
#include "res://shaders/common.gdshaderinc"

uniform vec3 tile_color : source_color = vec3(0.86, 0.86, 0.84);
uniform vec3 grout_color : source_color = vec3(0.45, 0.44, 0.42);
uniform float tile_size = 0.6;
uniform float grout = 0.012;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = wpos.xz / tile_size;
	vec2 f = fract(p);
	float id = hash21(floor(p));
	float g = grout / tile_size;
	float tile = step(g, f.x) * step(g, f.y);
	vec3 c = tile_color * (0.93 + 0.1 * id) * (0.95 + 0.08 * fbm(wpos.xz * 4.0));
	ALBEDO = mix(grout_color, c, tile);
	ROUGHNESS = mix(0.9, 0.12, tile);
	SPECULAR = 0.6;
}
